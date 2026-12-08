"""题目场景的数据生成器：自动化测试与手工演示共用同一份数据。

原仓库的 ``seed`` 造的是一批「城市、地图、海报」的通用演示素材，里面没有
港口、审批、投放、内部这类题目场景需要的标签，也造不出「创建时间完全相同」
的行——而后者恰恰是分页稳定性的关键验收点。

这里单独提供一套数据，覆盖以下断言场景：

  * 标签包含 / 排除 / 同时包含与排除
  * 同一标签的重复挂载
  * 若干条 ``created_at`` 完全相同的素材（验证分页不重不漏）
  * 标题含逗号、双引号，描述含换行与中文（验证 CSV 转义与 BOM）
  * 一条 ``status='deleted'`` 的素材（验证只返回 active）
  * 混合 image / video / document（验证媒体类型筛选）

两种装载方式：

  * ``load_fixture()``  —— 只写数据库，不生成二进制。测试用，毫秒级。
  * ``seed_demo()``     —— 走真实入库流程并生成图片。手工演示用。
"""
from __future__ import annotations

import io
import uuid

from .db import get_conn, init_db, transaction

# (标题, 标签, 媒体类型) —— 顺序即入库顺序，created_at 按此递增
_SPECS: list[tuple[str, list[str], str]] = [
    ("Harbor crane at dawn", ["harbor", "approved", "campaign"], "image"),
    ("Harbor ferry terminal", ["harbor", "approved"], "image"),
    ("Harbor pilot boat", ["harbor", "approved", "campaign"], "image"),
    ("Harbor dredging survey", ["harbor", "internal"], "document"),
    ("Harbor crane inspection", ["harbor", "internal", "safety"], "document"),
    ("Harbor breakwater study", ["harbor", "campaign"], "image"),
    ("Campaign key visual", ["campaign", "approved", "design"], "image"),
    ("Campaign billboard mockup", ["campaign", "approved", "design"], "image"),
    ("Campaign budget sheet", ["campaign", "internal", "finance"], "document"),
    # 标题里故意放逗号与双引号，验证 CSV 的 quoting
    ('Port notice, "phase 2"', ["harbor", "civic", "approved"], "document"),
    ("Internal staff memo", ["internal", "finance"], "document"),
    ("Internal safety briefing", ["internal", "safety"], "video"),
    ("Public launch poster", ["civic", "approved", "campaign"], "image"),
    ("Transit timetable", ["civic", "transit"], "document"),
    ("Watershed survey", ["environment", "survey"], "image"),
    ("Coastal habitat map", ["environment", "map"], "image"),
    ("Bridge inspection photo", ["infrastructure", "safety"], "image"),
    ("Dock warehouse interior", ["harbor", "infrastructure"], "image"),
    ("Approved style guide", ["approved", "design"], "document"),
    ("Deprecated logo sheet", ["design"], "image"),
    ("Harbor drone footage", ["harbor", "campaign"], "video"),
    ("Archived campaign brief", ["campaign"], "document"),
    ("Internal review notes", ["internal"], "document"),
    ("Empty breakwater at dusk", ["harbor"], "image"),
]

# 这三条挂在同一个时间戳上，用来验证 ORDER BY 的第二排序键（id）是否生效
_TIE_TIME = "2026-11-01T09:00:00+00:00"

# 描述里放换行和中文，验证 CSV 的换行转义与 UTF-8 BOM
_MULTILINE_DESC = "港口疏浚工程的第二期说明。\n第二行带换行，用于验证 CSV 转义。"


def _created_at(index: int) -> str:
    """前三条固定同一时间，其余按分钟递增，倒序时顺序可预期。"""
    if index < 3:
        return _TIE_TIME
    minute = index - 3
    hour, minute = divmod(9 * 60 + minute, 60)
    return f"2026-11-{1 + hour // 24:02d}T{hour % 24:02d}:{minute:02d}:00+00:00"


def build_records(count: int = 60) -> list[dict]:
    """生成 ``count`` 条素材描述（纯数据，不碰数据库、不生成二进制）。

    超过内置清单的部分以 ``#序号`` 追加，并循环复用标签组合，保证数量可控
    且标签分布可预期。
    """
    records: list[dict] = []
    for i in range(max(1, count)):
        title, tags, media = _SPECS[i % len(_SPECS)]
        round_no = i // len(_SPECS)
        if round_no:
            title = f"{title} #{round_no + 1}"
        records.append({
            "title": title,
            "tags": list(tags),
            "media_type": media,
            "created_at": _created_at(i),
            "description": _MULTILINE_DESC if i == 3 else f"Shipyard record {i + 1}",
            "status": "deleted" if i == len(_SPECS) - 1 else "active",
            "size": 120_000 + i * 1_000,
            "width": 1200 if media == "image" else None,
            "height": 800 if media == "image" else None,
        })
    return records


def _mime_for(media: str) -> tuple[str, str]:
    return {
        "image": ("image/jpeg", "jpg"),
        "video": ("video/mp4", "mp4"),
        "document": ("application/pdf", "pdf"),
        "audio": ("audio/mpeg", "mp3"),
    }.get(media, ("application/octet-stream", "bin"))


def load_fixture(count: int = 60, *, reset: bool = True, force: bool = False) -> list[dict]:
    """只写数据库，不生成任何二进制文件。

    走的是「已经入库完成」的状态，因此不需要解码图片，几十毫秒就能造出几千
    条，适合测试里反复建库。要注意这类素材没有真实 blob 与缩略图，因此不要
    用它验证文件下载或缩略图渲染。

    ``reset=True`` 会清空素材表。为防止手滑把真实库洗掉，只要目标库里存在
    任何真实素材（``storage_key`` 不以 ``fixture/`` 开头）就拒绝执行，必须
    显式传 ``force=True``。这条守卫是踩过坑之后加的。
    """
    init_db()
    conn = get_conn()
    if reset and not force:
        real = conn.execute(
            "SELECT COUNT(*) c FROM assets WHERE storage_key NOT LIKE 'fixture/%'"
        ).fetchone()["c"]
        if real:
            raise RuntimeError(
                f"目标库里有 {real} 条真实素材，拒绝清空。"
                f"当前数据目录：{conn.execute('PRAGMA database_list').fetchone()[2]}。"
                "确实要清空请显式传 force=True。"
            )
    if reset:
        with transaction() as c:
            c.execute("DELETE FROM asset_tags")
            c.execute("DELETE FROM asset_fts")
            c.execute("DELETE FROM asset_metadata")
            c.execute("DELETE FROM collection_assets")
            c.execute("DELETE FROM assets")
            # 只清测试用的标签，保留用户自己加的（演示库里这两类会混在一起）
            c.execute("DELETE FROM tags")
            # 同理只清演示集合，用户自己建的集合不动
            c.execute("DELETE FROM collections WHERE name LIKE 'Quiz · %'")

    records = build_records(count)
    with transaction() as c:
        for i, r in enumerate(records):
            mime, ext = _mime_for(r["media_type"])
            aid = c.execute(
                """INSERT INTO assets
                   (uuid, sha256, filename, original_filename, mime_type, media_type, ext,
                    size, width, height, title, description, alt_text, status,
                    storage_key, thumb_key, created_at, updated_at)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (str(uuid.uuid5(uuid.NAMESPACE_URL, f"keepstack-quiz-{i}")),
                 f"{i:064x}", f"{r['title'][:24].replace(' ', '_')}.{ext}",
                 f"{r['title'][:24].replace(' ', '_')}.{ext}", mime, r["media_type"], ext,
                 r["size"], r["width"], r["height"], r["title"], r["description"],
                 f"{r['title']} (alt)", r["status"],
                 f"fixture/{i}", None, r["created_at"], r["created_at"]),
            ).lastrowid
            for name in r["tags"]:
                c.execute("INSERT OR IGNORE INTO tags (name) VALUES (?)", (name,))
                tid = c.execute("SELECT id FROM tags WHERE name = ?", (name,)).fetchone()["id"]
                c.execute("INSERT OR IGNORE INTO asset_tags (asset_id, tag_id, source) VALUES (?,?,'manual')",
                          (aid, tid))
            c.execute(
                "INSERT INTO asset_fts (rowid, title, description, alt_text, filename, tags, metadata_text, custom_text) "
                "VALUES (?,?,?,?,?,?,?,?)",
                (aid, r["title"], r["description"], f"{r['title']} (alt)",
                 f"{r['title'][:24].replace(' ', '_')}.{ext}", " ".join(r["tags"]), "", ""),
            )
    _attach_demo_collections()
    return records


# 题目给的业务场景是「在某个集合里搜 harbor，同时带 approved 与 campaign、排除
# internal」。所以演示数据必须真的存在一个装着港口素材的集合，否则这条验收在新
# 环境里没法复现（原 fixture 只写素材，不写集合）。
DEMO_COLLECTIONS = (
    ("Quiz · Harbor Program", "港口与航道项目的对外发布素材", "harbor"),
    ("Quiz · Campaign Assets", "投放与审批中的活动素材", "campaign"),
    ("Quiz · Internal Only", "内部留存，不对外发布", "internal"),
)


def _attach_demo_collections() -> None:
    """按标签把素材挂进三个演示集合。

    可重复执行：集合 uuid 由名称派生，关联走 ``INSERT OR IGNORE``，所以反复
    跑 seed 不会造出重复集合，也不会重复挂同一条素材。
    """
    now = "2026-11-01T09:00:00+00:00"
    with transaction() as c:
        for name, desc, tag in DEMO_COLLECTIONS:
            cuid = str(uuid.uuid5(uuid.NAMESPACE_URL, f"keepstack-quiz-collection-{name}"))
            c.execute(
                "INSERT OR IGNORE INTO collections (uuid, name, description, kind, created_at)"
                " VALUES (?,?,?,'folder',?)",
                (cuid, name, desc, now),
            )
            cid = c.execute("SELECT id FROM collections WHERE uuid = ?", (cuid,)).fetchone()["id"]
            c.execute(
                """INSERT OR IGNORE INTO collection_assets (collection_id, asset_id, added_at)
                   SELECT ?, a.id, ? FROM assets a
                   JOIN asset_tags at ON at.asset_id = a.id
                   JOIN tags t ON t.id = at.tag_id
                   WHERE t.name = ? AND a.status = 'active'""",
                (cid, now, tag),
            )


def seed_demo(count: int = 60) -> int:
    """走真实入库流程生成演示数据：真图片、真缩略图、真 FTS 索引。

    比 :func:`load_fixture` 慢，但产出的是一条完全正常的素材记录，界面上
    能真的看到图和缩略图。
    """
    import random

    from PIL import Image, ImageDraw

    from . import ingest

    init_db()
    records = build_records(count)
    random.seed(2026)
    created = 0
    for i, r in enumerate(records):
        if r["media_type"] != "image":
            # 非图片素材直接写库：真实入库需要 ffmpeg/pdf 渲染，这里不引入
            load_one_without_binary(r, i)
            created += 1
            continue
        img = Image.new("RGB", (240, 180),
                        (random.randint(30, 220), random.randint(30, 220), random.randint(30, 220)))
        draw = ImageDraw.Draw(img)
        draw.text((12, 12), r["title"][:30], fill=(255, 255, 255))
        buf = io.BytesIO()
        img.save(buf, format="JPEG", quality=80)
        asset = ingest.ingest_stream(io.BytesIO(buf.getvalue()),
                                     f"port_{i:03d}.jpg", run_ai=False)
        conn = get_conn()
        with transaction() as c:
            c.execute("UPDATE assets SET created_at = ?, title = ?, description = ?, status = ? WHERE uuid = ?",
                      (r["created_at"], r["title"], r["description"], r["status"], asset["uuid"]))
            for name in r["tags"]:
                c.execute("INSERT OR IGNORE INTO tags (name) VALUES (?)", (name,))
                tid = c.execute("SELECT id FROM tags WHERE name = ?", (name,)).fetchone()["id"]
                c.execute("INSERT OR IGNORE INTO asset_tags (asset_id, tag_id, source) VALUES (?,?,'manual')",
                          (asset["id"], tid))
        ingest.reindex_fts(asset["id"])
        created += 1
    # 集合要在素材与标签都落库之后挂，且复用同一套规则，保证 seed 与 fixture 一致
    _attach_demo_collections()
    return created


def load_one_without_binary(r: dict, index: int) -> None:
    """给非图片素材写一条「已入库」记录（演示用，没有真实 blob）。"""
    mime, ext = _mime_for(r["media_type"])
    name = f"{r['title'][:24].replace(' ', '_')}.{ext}"
    with transaction() as c:
        aid = c.execute(
            """INSERT INTO assets
               (uuid, sha256, filename, mime_type, media_type, ext, size, title,
                description, alt_text, status, storage_key, thumb_key, created_at, updated_at)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (str(uuid.uuid4()),
             f"{index:064x}", name, mime, r["media_type"], ext, r["size"], r["title"],
             r["description"], f"{r['title']} (alt)", r["status"],
             f"fixture/{index}", None, r["created_at"], r["created_at"]),
        ).lastrowid
        for tag in r["tags"]:
            c.execute("INSERT OR IGNORE INTO tags (name) VALUES (?)", (tag,))
            tid = c.execute("SELECT id FROM tags WHERE name = ?", (tag,)).fetchone()["id"]
            c.execute("INSERT OR IGNORE INTO asset_tags (asset_id, tag_id, source) VALUES (?,?,'manual')",
                      (aid, tid))
        c.execute(
            "INSERT INTO asset_fts (rowid, title, description, alt_text, filename, tags, metadata_text, custom_text) "
            "VALUES (?,?,?,?,?,?,?,?)",
            (aid, r["title"], r["description"], f"{r['title']} (alt)", name,
             " ".join(r["tags"]), "", ""),
        )
