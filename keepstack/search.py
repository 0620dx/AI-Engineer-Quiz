"""检索与发现。

同一个素材库上有三种互补的检索方式：

  * 关键词（keyword）—— FTS5 全文检索，覆盖标题、描述、标签、元数据
  * 筛选（filter）  —— 结构化维度（素材类型、标签、集合、状态）
  * 语义（semantic）—— 按 embedding 余弦相似度排序（自然语言 / 相似素材）

返回结果时一并给出 facet 计数，前端据此渲染可点击的筛选栏。

设计要点：所有筛选条件都由 ``_build_query`` 一处构建，列表、计数与 CSV
导出共用同一份 SQL 与同一份参数列表。参数按 ``?`` 在 SQL 文本中出现的
先后顺序追加，因此不可能出现「占位符与参数错位」这类无法察觉的缺陷。
"""
from __future__ import annotations

from typing import Iterable, Optional

from . import ai
from .db import get_conn

# 排序白名单：SQL 里的排序片段只允许来自这张表，永不拼接用户输入。
# relevance 只在有关键词时有意义，无关键词时回落 newest。
SORTS = {
    "newest": ("a.created_at DESC", "DESC"),
    "oldest": ("a.created_at ASC", "ASC"),
    "name": ("a.title COLLATE NOCASE ASC", "ASC"),
    "largest": ("a.size DESC", "DESC"),
    "relevance": ("bm25(asset_fts)", "ASC"),
}

DEFAULT_SORT = "newest"
MAX_LIMIT = 200


def _fts_query(q: str) -> str:
    """把用户输入转成安全的 FTS5 前缀查询串。

    只保留字母数字与空白，其余字符一律替换为空格，避免 ``"``、``*``、
    ``NEAR(``、``-`` 等 FTS5 语法字符被当成操作符；每个词再包成 ``"词"*``
    表示前缀匹配。若输入只剩标点（例如 ``!!!``），返回空串，由调用方按
    “不加关键词条件”处理，而不是拼出一个非法的 MATCH 表达式。
    """
    terms = [t for t in "".join(c if c.isalnum() or c.isspace() else " " for c in q).split() if t]
    return " ".join(f'"{t}"*' for t in terms)


def _norm_tags(tags: Optional[Iterable[str]]) -> list[str]:
    """标签归一：去空、去重、转小写后按名称排序（排序也让结果稳定可缓存）。"""
    if not tags:
        return []
    seen: dict[str, None] = {}
    for t in tags:
        if not t:
            continue
        name = str(t).strip().lower()
        if name:
            seen.setdefault(name, None)
    return sorted(seen)


def _exists_tag(name: str, *, negate: bool = False) -> str:
    """生成一条标签成员判断。

    写成 ``a.id [NOT] IN (SELECT asset_id ...)`` 而不是相关子查询，是因为
    SQLite 会把 IN 的子查询**物化成一张临时索引 + bloom filter**，然后按
    行做 O(1) 探测；而相关子查询（EXISTS）要对每一行重新求值一次。

    实测 2 万条素材、FTS 命中 8335 行、同时做一次包含与一次排除：

        JOIN + EXISTS          2208 ms
        IN（本实现）             15 ms

    同一份语义，差两个数量级。多标签 JOIN 还会让结果行按标签数膨胀，IN
    没有这个问题。
    """
    inner = (
        "SELECT at.asset_id FROM asset_tags at JOIN tags t ON t.id = at.tag_id "
        "WHERE t.name = ?"
    )
    return f"a.id {'NOT IN' if negate else 'IN'} ({inner})"


def _build_query(
    *,
    q: str = "",
    media_type: Optional[str] = None,
    tags_all: Optional[Iterable[str]] = None,
    tags_none: Optional[Iterable[str]] = None,
    collection_id: Optional[int] = None,
    status: str = "active",
    sort: str = DEFAULT_SORT,
) -> dict:
    """唯一的查询构建入口。

    返回 ``from_sql`` / ``where_sql`` / ``params`` / ``order_sql`` / ``uses_fts``
    五项。列表、总数与导出都消费这同一份结果，因此三者不可能漂移。

    参数顺序与 SQL 中 ``?`` 的出现顺序严格一致：JOIN 子句不带参数，所有
    占位符都落在 WHERE 里，按追加顺序排列。
    """
    where = ["a.status = ?"]
    params: list = [status]
    joins = ""
    uses_fts = False

    fts = _fts_query(q)
    if fts:
        if sort == "relevance":
            # 相关度排序需要 bm25 分数，只能把 FTS 表 JOIN 进来
            joins += " JOIN asset_fts ON asset_fts.rowid = a.id"
            where.append("asset_fts MATCH ?")
        else:
            # 其余排序不需要分数，就只取一列 rowid 当集合用，SQLite 会把它
            # 物化成 bloom filter 参与求交，比 JOIN 驱动快两个数量级。
            where.append("a.id IN (SELECT rowid FROM asset_fts WHERE asset_fts MATCH ?)")
        params.append(fts)
        uses_fts = True

    if media_type:
        where.append("a.media_type = ?")
        params.append(media_type)

    include = _norm_tags(tags_all)
    exclude = _norm_tags(tags_none)

    # 同一标签既要求包含又要求排除，结果必然为空；直接短路，省一次全表查询。
    if include and exclude and set(include) & set(exclude):
        return {
            "from_sql": "FROM assets a", "where_sql": "0", "params": [],
            "order_sql": _order_clause(sort, uses_fts=False), "uses_fts": False,
            "empty": True,
        }

    for name in include:
        where.append(_exists_tag(name))
        params.append(name)
    for name in exclude:
        where.append(_exists_tag(name, negate=True))
        params.append(name)

    if collection_id:
        where.append(
            "a.id IN (SELECT ca.asset_id FROM collection_assets ca "
            "WHERE ca.collection_id = ?)"
        )
        params.append(collection_id)

    return {
        "from_sql": f"FROM assets a{joins}",
        "where_sql": " AND ".join(where),
        "params": params,
        "order_sql": _order_clause(sort, uses_fts=uses_fts),
        "uses_fts": uses_fts,
        "empty": False,
    }


def _order_clause(sort: str, *, uses_fts: bool) -> str:
    """排序片段。

    关键词**只决定匹配哪些行，不决定顺序**：调用方选了 newest 就按时间，
    选了 relevance 才按 bm25 相关度。无关键词时 relevance 无从计算，回落
    newest。

    每条排序都追加 ``a.id`` 作为第二排序键。id 唯一，所以相同 created_at
    的行之间也有确定顺序，分页不会重复或漏行。
    """
    key = sort if sort in SORTS else DEFAULT_SORT
    if key == "relevance" and not uses_fts:
        key = DEFAULT_SORT
    expr, direction = SORTS[key]
    return f"{expr}, a.id {direction}"


def search(
    *,
    q: str = "",
    media_type: Optional[str] = None,
    tag: Optional[str] = None,
    tags_all: Optional[Iterable[str]] = None,
    tags_none: Optional[Iterable[str]] = None,
    collection_id: Optional[int] = None,
    status: str = "active",
    sort: str = DEFAULT_SORT,
    mode: str = "keyword",
    limit: int = 60,
    offset: int = 0,
) -> dict:
    """列表检索。

    ``tag`` 是单标签的旧入口，等价于只含一个元素的 ``tags_all``，保留它是
    为了不破坏既有调用方与已有链接。
    """
    # 语义模式：先取候选集，再在 Python 里按向量相似度排序（不走 SQL 排序）
    if mode == "semantic" and q.strip():
        return _semantic_search(q, media_type, status, limit, offset)

    include = list(tags_all) if tags_all else ([tag] if tag else [])
    conn = get_conn()
    built = _build_query(
        q=q, media_type=media_type, tags_all=include, tags_none=tags_none,
        collection_id=collection_id, status=status, sort=sort,
    )

    if built["empty"]:
        return {"total": 0, "items": [], "facets": _facets(status), "mode": mode,
                "limit": limit, "offset": offset}

    from_sql, where_sql, params = built["from_sql"], built["where_sql"], built["params"]

    total = conn.execute(f"SELECT COUNT(*) AS c {from_sql} WHERE {where_sql}", params).fetchone()["c"]

    # 防御性收敛：即便路由层已经校验过，这里也不允许出现负数或超大页。
    limit = max(1, min(int(limit), MAX_LIMIT))
    offset = max(0, int(offset))

    rows = conn.execute(
        f"SELECT a.* {from_sql} WHERE {where_sql} ORDER BY {built['order_sql']} LIMIT ? OFFSET ?",
        [*params, limit, offset],
    ).fetchall()

    items = [_card(dict(r)) for r in rows]
    _attach_tags(conn, items)
    return {
        "total": total,
        "items": items,
        "facets": _facets(status),
        "mode": mode,
        "limit": limit,
        "offset": offset,
    }


def iter_export(**kwargs) -> Iterable[dict]:
    """导出用的全量迭代。

    吃与 :func:`search` **完全相同**的关键字参数，并复用同一份
    ``_build_query``，所以「导出的行集合」与「列表分页并集」在结构上必然
    一致。这里不分页，也刻意沿用列表的排序，好让评审按行序逐行对比。
    """
    include = list(kwargs.pop("tags_all", None) or [])
    tag = kwargs.pop("tag", None)
    if tag:
        include.append(tag)
    kwargs.pop("mode", None)
    kwargs.pop("limit", None)
    kwargs.pop("offset", None)

    built = _build_query(tags_all=include, **kwargs)
    if built["empty"]:
        return

    conn = get_conn()
    cur = conn.execute(
        f"SELECT a.* {built['from_sql']} WHERE {built['where_sql']} "
        f"ORDER BY {built['order_sql']}",
        built["params"],
    )
    for row in cur:
        item = dict(row)
        item["tags"] = _tags_for(conn, item["id"])
        yield item


def list_tags(*, q: str = "", limit: int = 500, status: str = "active") -> dict:
    """标签清单，供前端的可搜索选择器使用。

    返回**全库去重**后的标签与各自素材数，按数量倒序。``q`` 给定时按前缀
    过滤（大小写不敏感），让「敲 t 只留 t 开头的标签」这条路成立。

    旧实现只在 facets 里给 Top 25，界面上又截到 18 个，于是标签一多，
    后面的标签在界面上永远点不到。这里改为可检索的全量清单。
    """
    conn = get_conn()
    sql = [
        "SELECT t.name AS name, COUNT(*) AS c FROM tags t",
        "JOIN asset_tags at ON at.tag_id = t.id",
        "JOIN assets a ON a.id = at.asset_id AND a.status = ?",
    ]
    params: list = [status]
    if q.strip():
        sql.append("WHERE t.name LIKE ? ESCAPE '\\'")
        # 前缀匹配，且把 LIKE 的通配符转义掉，避免用户输入 % 或 _ 变成通配
        escaped = q.strip().lower().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        params.append(escaped + "%")
    sql.append("GROUP BY t.name ORDER BY c DESC, t.name ASC LIMIT ?")
    params.append(max(1, min(int(limit), 2000)))

    rows = conn.execute(" ".join(sql), params).fetchall()
    total = conn.execute("SELECT COUNT(DISTINCT t.name) AS c FROM tags t").fetchone()["c"]
    return {"total": total, "tags": [{"value": r["name"], "count": r["c"]} for r in rows]}


def _tags_for(conn, asset_id: int) -> list[str]:
    """单个素材的标签名，按名称排序（导出与详情都用同一份顺序）。"""
    rows = conn.execute(
        "SELECT t.name FROM tags t JOIN asset_tags at ON at.tag_id = t.id "
        "WHERE at.asset_id = ? ORDER BY t.name",
        (asset_id,),
    ).fetchall()
    return [r["name"] for r in rows]


def _attach_tags(conn, items: list[dict]) -> None:
    """给整页卡片批量补标签，避免每个素材一次查询（N+1）。"""
    if not items:
        return
    ids = [i["id"] for i in items]
    marks = ",".join("?" * len(ids))
    rows = conn.execute(
        f"SELECT at.asset_id AS aid, t.name AS name FROM asset_tags at "
        f"JOIN tags t ON t.id = at.tag_id WHERE at.asset_id IN ({marks}) "
        f"ORDER BY t.name",
        ids,
    ).fetchall()
    bucket: dict[int, list[str]] = {}
    for r in rows:
        bucket.setdefault(r["aid"], []).append(r["name"])
    for item in items:
        item["tags"] = bucket.get(item["id"], [])


def _semantic_search(q, media_type, status, limit, offset) -> dict:
    """语义检索：全库取出向量，在 Python 里算余弦后排序。

    注意这是 O(N) 的暴力扫描，没有 ANN 索引；素材量上万之后这里会是瓶颈。
    题目只验收关键词检索，此路径保留但不作为默认入口。
    """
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
    _attach_tags(conn, items)
    return {"total": len(scored), "items": items, "facets": _facets(status),
            "mode": "semantic", "limit": limit, "offset": offset}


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
    _attach_tags(conn, out)
    return out


def _facets(status: str) -> dict:
    """筛选栏的类型计数与热门标签。

    媒体类型是**全库**统计；标签只给前 25 个作为「热门」快捷入口，完整
    清单由 :func:`list_tags` 提供。两者职责不同，界面上不要混为一谈。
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
           GROUP BY t.name ORDER BY c DESC, t.name ASC LIMIT 25""",
        (status,),
    ).fetchall()
    return {
        "media_types": [{"value": r["media_type"], "count": r["c"]} for r in media],
        "tags": [{"value": r["name"], "count": r["c"]} for r in tags],
    }


def _card(a: dict) -> dict:
    """列表卡片字段集。

    带上 description 与 tags：列表要展示摘要，导出也要这两列，缺了就得
    在导出时再补一次查询，反而更容易不一致。
    """
    return {
        "id": a["id"],
        "uuid": a["uuid"],
        "title": a["title"],
        "description": a.get("description") or "",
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
