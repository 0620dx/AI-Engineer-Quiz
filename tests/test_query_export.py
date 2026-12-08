"""组合筛选、排序分页与 CSV 导出的端到端测试。

全部走 HTTP 层（TestClient），因为本题的验收点都是接口行为，而不是某个
内部函数的返回值。数据来自 :mod:`keepstack.quizdata`，与手工演示用的是
同一份生成器，所以「测试里绿的」和「界面上看到的」是同一批素材。

本文件独立指定一个临时数据目录，避免与 ``test_core`` 互相污染。
"""
from __future__ import annotations

import csv
import io
import tempfile
from pathlib import Path

import pytest

from keepstack import db as db_module
from keepstack.config import config as runtime_config

_REPO = Path(tempfile.mkdtemp(prefix="keepstack-quiz-test-"))
runtime_config.data_dir = _REPO
runtime_config.db_path = _REPO / "keepstack.db"
runtime_config.blob_dir = _REPO / "blobs"
runtime_config.thumb_dir = _REPO / "thumbnails"
runtime_config.cache_dir = _REPO / "cache"
# 丢掉可能已存在的线程本地连接，让它按新路径重连
if hasattr(db_module._local, "conn"):
    db_module._local.conn.close()
    delattr(db_module._local, "conn")

from fastapi.testclient import TestClient  # noqa: E402

from keepstack import quizdata  # noqa: E402
from keepstack.app import app  # noqa: E402
from keepstack.db import get_conn, init_db, transaction  # noqa: E402

FIXTURE_COUNT = 60


@pytest.fixture(scope="module")
def client():
    init_db()
    # force=True：本文件与 test_core 共用一个进程内的临时库，而 test_core 会
    # 在同一个库里造真实素材。这里明确表示「我知道要清空，这是我自己的临时
    # 库」；守卫存在的意义是防止误清真实数据库，而不是拦住测试。
    quizdata.load_fixture(FIXTURE_COUNT, reset=True, force=True)
    with TestClient(app) as c:
        # 登录一次，模块内复用这个 token
        r = c.post("/api/auth/login", json={"username": "admin", "password": "admin"})
        assert r.status_code == 200, r.text
        c.headers.update({"Authorization": "Bearer " + r.json()["token"]})
        yield c


def active_total(client) -> int:
    return client.get("/api/assets", params={"limit": 1}).json()["total"]


def ids(client, **params) -> list[int]:
    params.setdefault("limit", 200)
    r = client.get("/api/assets", params=params)
    assert r.status_code == 200, r.text
    return [i["id"] for i in r.json()["items"]]


def expected_ids(*, include=(), exclude=(), status="active") -> set[int]:
    """用纯 Python 从库里算出期望集合，与被测的 SQL 实现互为对照。"""
    conn = get_conn()
    rows = conn.execute("SELECT id FROM assets WHERE status = ?", (status,)).fetchall()
    out = set()
    for row in rows:
        tags = {r["name"] for r in conn.execute(
            "SELECT t.name FROM tags t JOIN asset_tags at ON at.tag_id = t.id WHERE at.asset_id = ?",
            (row["id"],))}
        if all(t in tags for t in include) and not any(t in tags for t in exclude):
            out.add(row["id"])
    return out


# ---------------------------------------------------------------------------
# 组合筛选
# ---------------------------------------------------------------------------
def test_tag_filter_returns_the_expected_set(client):
    """单标签筛选。原实现里这里恒为空（占位符与参数错位）。"""
    got = set(ids(client, tag="harbor"))
    assert got == expected_ids(include=["harbor"])
    assert len(got) > 0


def test_collection_filter_returns_the_expected_set(client):
    """集合筛选。原实现里同样恒为空。"""
    conn = get_conn()
    with transaction() as c:
        c.execute("INSERT OR IGNORE INTO collections (uuid, name, kind, created_at) VALUES ('c-quiz','Harbor set','folder','2026-11-01')")
        cid = c.execute("SELECT id FROM collections WHERE uuid='c-quiz'").fetchone()["id"]
        c.execute("DELETE FROM collection_assets WHERE collection_id = ?", (cid,))
        members = [r["id"] for r in c.execute("SELECT id FROM assets WHERE status='active' LIMIT 7")]
        for aid in members:
            c.execute("INSERT OR IGNORE INTO collection_assets (collection_id, asset_id, added_at) VALUES (?,?,'2026-11-01')", (cid, aid))

    got = set(ids(client, collection_id=cid))
    assert got == set(members)
    assert len(got) == 7


def test_multi_tag_inclusion_requires_all(client):
    """多个 tags 取交集：必须同时拥有全部标签。"""
    got = set(ids(client, tags=["harbor", "approved"]))
    assert got == expected_ids(include=["harbor", "approved"])
    assert 0 < len(got) < len(expected_ids(include=["harbor"]))


def test_exclude_tag_removes_any_match(client):
    """排除标签：命中任一即排除。"""
    got = set(ids(client, exclude_tags=["internal"]))
    assert got == expected_ids(exclude=["internal"])
    assert not (got & expected_ids(include=["internal"]))


def test_include_and_exclude_the_same_tag_is_empty(client):
    """同一标签既包含又排除，结果必须为空（而不是报错或忽略一边）。"""
    r = client.get("/api/assets", params={"tags": ["harbor"], "exclude_tags": ["harbor"]})
    assert r.status_code == 200
    assert r.json()["total"] == 0
    assert r.json()["items"] == []


def test_duplicate_tags_do_not_change_the_result(client):
    """同一个标签重复传，等价于只传一次（不能把结果放大成重复行）。"""
    once = ids(client, tags=["harbor"], limit=200)
    twice = ids(client, tags=["harbor", "harbor", "HARBOR"], limit=200)
    assert once == twice
    assert len(once) == len(set(once))


def test_tag_match_is_case_insensitive(client):
    got_lower = set(ids(client, tag="approved"))
    got_upper = set(ids(client, tag="APPROVED"))
    assert got_lower == got_upper
    assert len(got_lower) > 0


def test_keyword_combines_with_tag(client):
    """关键词与标签取交集，不是并集。"""
    kw_only = set(ids(client, q="harbor"))
    both = set(ids(client, q="harbor", tags=["approved"]))
    assert both <= kw_only
    assert both == expected_ids(include=["approved"]) & kw_only


def test_media_type_filter(client):
    got = ids(client, media_type="document")
    conn = get_conn()
    expect = {r["id"] for r in conn.execute("SELECT id FROM assets WHERE status='active' AND media_type='document'")}
    assert set(got) == expect and expect


def test_deleted_assets_are_never_listed(client):
    """库里有一条 status='deleted' 的素材，列表与导出都不能出现它。"""
    conn = get_conn()
    deleted = {r["id"] for r in conn.execute("SELECT id FROM assets WHERE status='deleted'")}
    assert deleted, "测试数据里应当有一条已删除素材"
    assert not (set(ids(client, limit=200)) & deleted)


# ---------------------------------------------------------------------------
# 排序
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("sort,reverse", [("newest", True), ("oldest", False)])
def test_sort_by_time_with_and_without_keyword(client, sort, reverse):
    """排序在**有关键词**时也必须生效（原实现被 bm25 无条件覆盖）。"""
    for params in ({"sort": sort}, {"sort": sort, "q": "harbor"}):
        r = client.get("/api/assets", params={**params, "limit": 50})
        rows = r.json()["items"]
        stamps = [x["created_at"] for x in rows]
        assert stamps == sorted(stamps, reverse=reverse), f"{params} 时间顺序不对"
        # 相同时间戳时靠 id 兜底，且方向与主键一致
        for a, b in zip(rows, rows[1:]):
            if a["created_at"] == b["created_at"]:
                assert (a["id"] > b["id"]) == reverse


def test_sort_name_is_alphabetical(client):
    rows = client.get("/api/assets", params={"sort": "name", "limit": 50}).json()["items"]
    titles = [r["title"].lower() for r in rows]
    assert titles == sorted(titles)


# ---------------------------------------------------------------------------
# 分页
# ---------------------------------------------------------------------------
def test_pagination_covers_every_row_exactly_once(client):
    """逐页翻完，必须不重复、不遗漏，且与一次全量查询的集合一致。"""
    total = active_total(client)
    assert total > 24, "数据量应当大于一页"
    seen: list[int] = []
    for offset in range(0, total, 24):
        page = client.get("/api/assets", params={"sort": "newest", "limit": 24, "offset": offset}).json()
        seen += [i["id"] for i in page["items"]]
    assert len(seen) == total
    assert len(set(seen)) == total
    assert set(seen) == set(ids(client, limit=200))


def test_pagination_is_deterministic_across_repeats(client):
    """同一请求连发两次必须完全同序，否则翻页会飘。"""
    first = ids(client, sort="newest", limit=24, offset=24)
    second = ids(client, sort="newest", limit=24, offset=24)
    assert first == second


def test_rows_with_identical_created_at_do_not_repeat_across_pages(client):
    """专门打同一时间戳那一组：它们只能靠 id 分出先后。"""
    conn = get_conn()
    group = [r["id"] for r in conn.execute(
        "SELECT id FROM assets WHERE status='active' AND created_at = '2026-11-01T09:00:00+00:00' ORDER BY id DESC")]
    assert len(group) >= 3
    collected: list[int] = []
    for offset in range(0, active_total(client), 1):  # 每页 1 条，最容易暴露顺序不稳
        rows = client.get("/api/assets", params={"sort": "newest", "limit": 1, "offset": offset}).json()["items"]
        if not rows:
            break
        collected += [i["id"] for i in rows]
    assert len(collected) == len(set(collected))
    positions = [collected.index(g) for g in group]
    assert positions == sorted(positions)


@pytest.mark.parametrize("params", [{"limit": 0}, {"limit": -1}, {"limit": 201}, {"offset": -1}])
def test_invalid_pagination_returns_422(client, params):
    r = client.get("/api/assets", params=params)
    assert r.status_code == 422, f"{params} 应当被拒绝"


def test_special_characters_do_not_break_the_query(client):
    """纯标点的关键词不能让 FTS5 语法报错（原来会 500）。"""
    for q in ["!!!", "***", '"', "a AND b", "NEAR(", "-", "%", "_"]:
        r = client.get("/api/assets", params={"q": q})
        assert r.status_code == 200, f"q={q!r} 返回 {r.status_code}"


# ---------------------------------------------------------------------------
# 导出
# ---------------------------------------------------------------------------
def parse_csv(resp) -> tuple[list[dict], bytes]:
    assert resp.status_code == 200, resp.text
    raw = resp.content
    text = raw.decode("utf-8-sig")
    return list(csv.DictReader(io.StringIO(text))), raw


def test_export_row_count_equals_total(client):
    total = active_total(client)
    rows, _ = parse_csv(client.get("/api/assets/export.csv"))
    assert len(rows) == total


def test_export_row_order_matches_paged_list(client):
    """导出的行序必须与列表逐页翻完的顺序完全一致，便于逐行比对。"""
    total = active_total(client)
    order: list[str] = []
    for offset in range(0, total, 24):
        page = client.get("/api/assets", params={"sort": "newest", "limit": 24, "offset": offset}).json()
        order += [i["uuid"] for i in page["items"]]
    rows, _ = parse_csv(client.get("/api/assets/export.csv"))
    assert [r["uuid"] for r in rows] == order


def test_export_respects_filters(client):
    """导出的是筛选后的集合，不是整库。"""
    rows, _ = parse_csv(client.get("/api/assets/export.csv", params={"tags": ["harbor"]}))
    api_total = client.get("/api/assets", params={"tags": ["harbor"], "limit": 1}).json()["total"]
    assert len(rows) == api_total
    assert all("harbor" in (r["tags"] or "").split("|") for r in rows)


def test_export_has_header_and_columns(client):
    rows, _ = parse_csv(client.get("/api/assets/export.csv", params={"limit": 1}))
    expected = ["uuid", "title", "description", "filename", "media_type", "mime_type",
                "size", "width", "height", "tags", "created_at"]
    assert list(rows[0].keys()) == expected


def test_export_quotes_commas_quotes_and_newlines(client):
    """含逗号、双引号、换行的字段必须原样往返，不能被截断或串列。"""
    rows, _ = parse_csv(client.get("/api/assets/export.csv"))
    quoted = [r for r in rows if '"' in r["title"]]
    assert quoted, "测试数据里应当有含双引号的标题"
    assert all("," in r["title"] for r in quoted)

    multiline = [r for r in rows if "\n" in (r["description"] or "")]
    assert multiline, "测试数据里应当有含换行的描述"
    assert any("港口" in r["description"] for r in multiline)

    for r in rows:
        assert len(r) == 11, "每一行的列数都必须完整"


def test_export_has_utf8_bom(client):
    _, raw = parse_csv(client.get("/api/assets/export.csv", params={"limit": 1}))
    assert raw.startswith(b"\xef\xbb\xbf"), "缺少 UTF-8 BOM，Excel 打开中文会乱码"


def test_export_filename_has_timestamp(client):
    r = client.get("/api/assets/export.csv", params={"limit": 1})
    disp = r.headers.get("content-disposition", "")
    assert "attachment" in disp and "keepstack-assets-" in disp and disp.endswith('.csv"')


def test_export_zero_results_emits_header_only(client):
    r = client.get("/api/assets/export.csv", params={"tags": ["no-such-tag"]})
    rows, raw = parse_csv(r)
    assert rows == []
    assert b"uuid" in raw


def test_export_requires_authentication(client):
    anonymous = TestClient(app)
    assert anonymous.get("/api/assets/export.csv").status_code == 401


def test_export_is_not_shadowed_by_the_uuid_route(client):
    """/api/assets/export.csv 必须命中导出，而不是被当成素材 UUID。"""
    r = client.get("/api/assets/export.csv")
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("text/csv")


# ---------------------------------------------------------------------------
# 改后即准
# ---------------------------------------------------------------------------
def test_edits_show_up_in_both_list_and_export(client):
    """改标题、描述、标签之后，下一次查询与导出都要反映修改。"""
    target = client.get("/api/assets", params={"limit": 1}).json()["items"][0]
    uuid = target["uuid"]
    marker = "Renamed by the edit test"

    r = client.patch(f"/api/assets/{uuid}", json={"title": marker, "description": "新的描述"})
    assert r.status_code == 200, r.text
    assert client.post(f"/api/assets/{uuid}/tags", json={"name": "quiz-edited"}).status_code in (200, 201, 204)

    hits = client.get("/api/assets", params={"tags": ["quiz-edited"], "limit": 5}).json()
    assert [i["uuid"] for i in hits["items"]] == [uuid]
    assert hits["items"][0]["title"] == marker

    rows, _ = parse_csv(client.get("/api/assets/export.csv", params={"tags": ["quiz-edited"]}))
    assert len(rows) == 1
    assert rows[0]["title"] == marker
    assert rows[0]["description"] == "新的描述"
    assert "quiz-edited" in rows[0]["tags"]


def test_export_respects_media_type_filter(client):
    """素材类型筛选也要作用于导出。

    README 单独提了「保留素材类型筛选，并将其应用于导出」——只测列表不算覆盖。
    """
    rows, _ = parse_csv(client.get("/api/assets/export.csv", params={"media_type": "video"}))
    api_total = client.get("/api/assets", params={"media_type": "video", "limit": 1}).json()["total"]
    assert rows, "演示数据里应当有视频素材"
    assert len(rows) == api_total
    assert all(r["media_type"] == "video" for r in rows)


def test_readme_business_scenario(client):
    """README 给的业务场景：集合内搜 harbor、同时带 approved 与 campaign、排除 internal。

    这条把四个条件放在一起跑，顺带守住「演示数据里必须存在这样一个集合」——
    否则场景在干净环境里没法复现，只能靠人手工挑数据。
    """
    conn = get_conn()
    row = conn.execute("SELECT id FROM collections WHERE name = 'Quiz · Harbor Program'").fetchone()
    assert row, "seed-quiz 应当生成 Harbor Program 集合"
    params = {"q": "harbor", "collection_id": row["id"],
              "tags": ["approved", "campaign"], "exclude_tags": ["internal"]}

    got = set(ids(client, **params))
    assert got, "场景必须命中素材，否则这条测试没有验证力"
    for aid in got:
        tags = {r["name"] for r in conn.execute(
            "SELECT t.name FROM tags t JOIN asset_tags at ON at.tag_id = t.id WHERE at.asset_id = ?",
            (aid,))}
        assert {"approved", "campaign"} <= tags
        assert "internal" not in tags

    # 导出与列表是同一个结果集
    rows, _ = parse_csv(client.get("/api/assets/export.csv", params=params))
    listed = client.get("/api/assets", params={**params, "limit": 200}).json()["items"]
    assert len(rows) == len(got) == len(listed)
    assert {r["uuid"] for r in rows} == {i["uuid"] for i in listed}
