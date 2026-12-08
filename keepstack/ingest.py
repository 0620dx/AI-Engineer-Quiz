"""入库流水线。

只有一个入口 ``ingest_stream``：接收原始字节和文件名，跑完整条入库流程——
内容寻址存储 + 去重、技术元数据抽取（EXIF/IPTC/XMP）、缩略图生成、描述
字段初值、可选 AI 增强、语义向量、全文索引。素材之所以能被检索到，全部
在这里一次性算好。
"""
from __future__ import annotations

import json
import uuid as uuidlib
from typing import BinaryIO, Optional

from . import ai, metadata, ocr, storage, thumbnails
from .audit import now_iso
from .config import config
from .db import get_conn, transaction


def _set_tags(conn, asset_id: int, tags: list[tuple[str, float]], source: str) -> None:
    for name, confidence in tags:
        name = name.strip().lower()
        if not name:
            continue
        conn.execute("INSERT OR IGNORE INTO tags (name) VALUES (?)", (name,))
        tag_id = conn.execute("SELECT id FROM tags WHERE name = ?", (name,)).fetchone()["id"]
        conn.execute(
            "INSERT OR IGNORE INTO asset_tags (asset_id, tag_id, source, confidence) VALUES (?, ?, ?, ?)",
            (asset_id, tag_id, source, confidence),
        )


def reindex_fts(asset_id: int) -> None:
    """按素材当前状态重建它的 FTS 行（标题/描述/标签/元数据都会被重写）。"""
    conn = get_conn()
    a = conn.execute("SELECT * FROM assets WHERE id = ?", (asset_id,)).fetchone()
    if not a:
        return
    tags = [r["name"] for r in conn.execute(
        "SELECT t.name FROM tags t JOIN asset_tags at ON at.tag_id = t.id WHERE at.asset_id = ?",
        (asset_id,),
    )]
    meta = conn.execute("SELECT raw_json FROM asset_metadata WHERE asset_id = ?", (asset_id,)).fetchone()
    meta_text = ""
    if meta and meta["raw_json"]:
        try:
            meta_text = metadata.metadata_text(json.loads(meta["raw_json"]))
        except Exception:
            meta_text = ""
    custom = [r["value"] for r in conn.execute(
        "SELECT value FROM asset_custom_values WHERE asset_id = ? AND value IS NOT NULL", (asset_id,)
    )]
    conn.execute("DELETE FROM asset_fts WHERE rowid = ?", (asset_id,))
    conn.execute(
        """INSERT INTO asset_fts (rowid, title, description, alt_text, filename, tags, metadata_text, custom_text)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
        (
            asset_id, a["title"] or "", a["description"] or "", a["alt_text"] or "",
            a["filename"] or "", " ".join(tags), meta_text, " ".join(custom),
        ),
    )
    conn.commit()


def reindex_embedding(asset_id: int) -> None:
    conn = get_conn()
    a = conn.execute("SELECT * FROM assets WHERE id = ?", (asset_id,)).fetchone()
    if not a:
        return
    tags = [r["name"] for r in conn.execute(
        "SELECT t.name FROM tags t JOIN asset_tags at ON at.tag_id = t.id WHERE at.asset_id = ?",
        (asset_id,),
    )]
    text = " ".join(filter(None, [a["title"], a["description"], a["alt_text"], a["filename"], " ".join(tags)]))
    vec = None
    if a["media_type"] == "image":
        # 视觉向量优先：装好本地模型时，文本查询可以直接命中图片内容
        # （两者共享同一个 CLIP 向量空间）
        vec = ai.embed_image(storage.blob_path(a["storage_key"]))
    if vec is None:
        vec = ai.embed(text or a["filename"])
    conn.execute("UPDATE assets SET embedding = ? WHERE id = ?", (ai.pack_embedding(vec), asset_id))
    conn.commit()


def ingest_stream(
    src: BinaryIO,
    filename: str,
    *,
    user: Optional[dict] = None,
    run_ai: bool = True,
    title: Optional[str] = None,
) -> dict:
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    sha, key, size = storage.store_stream(src, ext)

    conn = get_conn()
    existing = conn.execute(
        "SELECT * FROM assets WHERE sha256 = ? AND status != 'deleted'", (sha,)
    ).fetchone()
    if existing:
        # 字节级去重命中：库里已有完全相同的素材，直接复用
        out = dict(existing)
        out["duplicate"] = True
        return out

    blob = storage.blob_path(key)
    meta = metadata.extract(blob, filename)
    if meta["media_type"] == "image" and config.ocr_enabled and ocr.available():
        text = ocr.extract_text(blob)
        if text:
            meta["ocr_text"] = text
    # 缩略图只排队、不在此处等它做完：上传 100 张不该等 100 次解码缩放。
    # 若进程在任务完成前重启，读取端点会在首次访问时就地补生成一次。
    thumb_key = thumbnails.queue_thumbnail(sha, key, meta["media_type"], ext)

    desc = meta.get("descriptive", {})
    now = now_iso()
    asset_uuid = str(uuidlib.uuid4())
    with transaction() as conn:
        cur = conn.execute(
            """INSERT INTO assets
               (uuid, sha256, filename, original_filename, mime_type, media_type, ext,
                size, width, height, duration, title, description, alt_text, status,
                storage_key, thumb_key, dc_creator, dc_subject, dc_publisher, dc_date,
                credit, rights_statement,
                uploaded_by, created_at, updated_at)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (
                asset_uuid, sha, filename, filename, meta["mime"], meta["media_type"], ext,
                size, meta["width"], meta["height"], meta["duration"],
                title or desc.get("title") or filename,
                desc.get("description"), None, "active",
                key, thumb_key, desc.get("creator"),
                ", ".join(desc["keywords"]) if isinstance(desc.get("keywords"), list) else desc.get("keywords"),
                desc.get("publisher"), desc.get("date"),
                desc.get("credit"), desc.get("rights"),
                (user or {}).get("id"), now, now,
            ),
        )
        asset_id = cur.lastrowid
        conn.execute(
            "INSERT INTO asset_metadata (asset_id, exif_json, iptc_json, xmp_json, raw_json) VALUES (?,?,?,?,?)",
            (
                asset_id,
                json.dumps(meta.get("exif", {})),
                json.dumps(meta.get("iptc", {})),
                json.dumps(meta.get("xmp", {})),
                json.dumps(meta),
            ),
        )
        if desc.get("keywords"):
            kws = desc["keywords"]
            if isinstance(kws, str):
                kws = [kws]
            _set_tags(conn, asset_id, [(k, 1.0) for k in kws], "embedded")

    # AI 增强（仅图片）放在行落库之后做，失败也不影响素材可用性
    if run_ai and meta["media_type"] == "image":
        enr = ai.enrich_image(blob, meta["mime"])
        with transaction() as conn:
            if enr.get("tags"):
                _set_tags(conn, asset_id, enr["tags"], "ai")
            updates, vals = [], []
            a = conn.execute("SELECT alt_text, description FROM assets WHERE id = ?", (asset_id,)).fetchone()
            if enr.get("alt_text") and not a["alt_text"]:
                updates.append("alt_text = ?"); vals.append(enr["alt_text"])
            if enr.get("caption") and not a["description"]:
                updates.append("description = ?"); vals.append(enr["caption"])
            if updates:
                vals.append(asset_id)
                conn.execute(f"UPDATE assets SET {', '.join(updates)} WHERE id = ?", vals)

    reindex_fts(asset_id)
    reindex_embedding(asset_id)

    return dict(get_conn().execute("SELECT * FROM assets WHERE id = ?", (asset_id,)).fetchone())
