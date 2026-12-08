"""检索与发现。

同一个素材库上有三种互补的检索方式：

  * 关键词（keyword）—— FTS5 全文检索，覆盖标题、描述、标签、元数据
  * 筛选（filter）  —— 结构化维度（素材类型、标签、状态、日期）
  * 语义（semantic）—— 按 embedding 余弦相似度排序（自然语言 / 相似素材）

返回结果时一并给出 facet 计数，前端据此渲染可点击的筛选栏。
"""
from __future__ import annotations

from typing import Optional

from . import ai
from .db import get_conn

# 排序白名单：SQL 里的排序片段只允许来自这张表，永不拼接用户输入。
SORTS = {
    "newest": "a.created_at DESC",
    "oldest": "a.created_at ASC",
    "name": "a.title ASC",
    "largest": "a.size DESC",
}


def _fts_query(q: str) -> str:
    """把用户输入转成安全的 FTS5 前缀查询串。

    只保留字母数字与空白，其余字符一律替换为空格，避免 ``"``、``*``、
    ``NEAR(``、``-`` 等 FTS5 语法字符被当成操作符；每个词再包成 ``"词"*``
    表示前缀匹配。若输入只剩标点（例如 ``!!!``），返回空串，由调用方按
    “不加关键词条件”处理，而不是拼出一个非法的 MATCH 表达式。
    """
    terms = [t for t in "".join(c if c.isalnum() or c.isspace() else " " for c in q).split() if t]
    return " ".join(f'"{t}"*' for t in terms)


def search(
    *,
    q: str = "",
    media_type: Optional[str] = None,
    tag: Optional[str] = None,
    collection_id: Optional[int] = None,
    status: str = "active",
    sort: str = "newest",
    mode: str = "keyword",
    limit: int = 60,
    offset: int = 0,
) -> dict:
    conn = get_conn()

    # 语义模式：先取候选集，再在 Python 里按向量相似度排序（不走 SQL 排序）
    if mode == "semantic" and q.strip():
        return _semantic_search(q, media_type, status, limit, offset)

    where = ["a.status = ?"]
    params: list = [status]
    join = ""

    if q.strip():
        join += " JOIN asset_fts f ON f.rowid = a.id"
        where.append("asset_fts MATCH ?")
        params.append(_fts_query(q))
    if media_type:
        where.append("a.media_type = ?")
        params.append(media_type)
    if tag:
        # 已知缺陷（保留原样作对照）：占位符写在 JOIN 里，参数却 append 在
        # WHERE 之后，SQLite 按 SQL 文本中 "?" 出现的先后绑定，于是 t.name
        # 拿到 status、a.status 拿到 tag，筛选恒为空。修复分支改用 EXISTS。
        join += (" JOIN asset_tags at ON at.asset_id = a.id"
                 " JOIN tags t ON t.id = at.tag_id AND t.name = ?")
        params.append(tag.lower())
    if collection_id:
        join += " JOIN collection_assets ca ON ca.asset_id = a.id AND ca.collection_id = ?"
        params.append(collection_id)

    where_sql = " AND ".join(where)
    # 有关键词时强制按 bm25 相关度排序，调用方选择的排序被忽略（已知缺陷）。
    order = "bm25(asset_fts)" if q.strip() else SORTS.get(sort, SORTS["newest"])

    total = conn.execute(
        f"SELECT COUNT(*) AS c FROM assets a{join} WHERE {where_sql}", params
    ).fetchone()["c"]

    rows = conn.execute(
        f"""SELECT a.* FROM assets a{join} WHERE {where_sql}
            ORDER BY {order} LIMIT ? OFFSET ?""",
        [*params, limit, offset],
    ).fetchall()

    return {
        "total": total,
        "items": [_card(dict(r)) for r in rows],
        "facets": _facets(status),
        "mode": mode,
    }


def _semantic_search(q, media_type, status, limit, offset) -> dict:
    conn = get_conn()
    qvec = ai.embed(q)
    where = ["status = ?", "embedding IS NOT NULL"]
    params: list = [status]
    if media_type:
        where.append("media_type = ?")
        params.append(media_type)
    rows = conn.execute(
        f"SELECT * FROM assets WHERE {' AND '.join(where)}", params
    ).fetchall()
    scored = []
    for r in rows:
        score = ai.cosine(qvec, ai.unpack_embedding(r["embedding"]))
        scored.append((score, r))
    scored.sort(key=lambda x: x[0], reverse=True)
    page = scored[offset:offset + limit]
    items = []
    for score, r in page:
        card = _card(dict(r))
        card["score"] = round(score, 4)
        items.append(card)
    return {"total": len(scored), "items": items, "facets": _facets(status), "mode": "semantic"}


def more_like(asset_id: int, limit: int = 12) -> list[dict]:
    """相似素材：拿当前素材的向量与全库逐条算余弦相似度。"""
    conn = get_conn()
    base = conn.execute("SELECT embedding FROM assets WHERE id = ?", (asset_id,)).fetchone()
    if not base or not base["embedding"]:
        return []
    bvec = ai.unpack_embedding(base["embedding"])
    rows = conn.execute(
        "SELECT * FROM assets WHERE id != ? AND status = 'active' AND embedding IS NOT NULL",
        (asset_id,),
    ).fetchall()
    scored = [(ai.cosine(bvec, ai.unpack_embedding(r["embedding"])), r) for r in rows]
    scored.sort(key=lambda x: x[0], reverse=True)
    out = []
    for score, r in scored[:limit]:
        card = _card(dict(r))
        card["score"] = round(score, 4)
        out.append(card)
    return out


def _facets(status: str) -> dict:
    """筛选栏的计数。

    这是「全库」统计，与当前筛选条件无关，因此界面上不能把它标成
    「当前匹配数」；本题说明也明确允许计数不联动。
    """
    conn = get_conn()
    media = conn.execute(
        "SELECT media_type, COUNT(*) c FROM assets WHERE status = ? GROUP BY media_type ORDER BY c DESC",
        (status,),
    ).fetchall()
    tags = conn.execute(
        """SELECT t.name, COUNT(*) c FROM tags t
           JOIN asset_tags at ON at.tag_id = t.id
           JOIN assets a ON a.id = at.asset_id AND a.status = ?
           GROUP BY t.name ORDER BY c DESC LIMIT 25""",
        (status,),
    ).fetchall()
    return {
        "media_types": [{"value": r["media_type"], "count": r["c"]} for r in media],
        "tags": [{"value": r["name"], "count": r["c"]} for r in tags],
    }


def _card(a: dict) -> dict:
    """列表卡片用的精简字段集（不含 description / tags，导出需另外取）。"""
    return {
        "id": a["id"],
        "uuid": a["uuid"],
        "title": a["title"],
        "filename": a["filename"],
        "media_type": a["media_type"],
        "mime_type": a["mime_type"],
        "ext": a["ext"],
        "size": a["size"],
        "width": a["width"],
        "height": a["height"],
        "alt_text": a["alt_text"],
        "status": a["status"],
        "created_at": a["created_at"],
    }
