"""查询与导出的性能基准，可复现。

在临时数据目录里造 N 条素材（默认 2 万），量出各条查询路径的耗时，回答
「这套方案到多大规模还成立」。不触碰真实库，跑完即弃。

    python scripts/bench_query.py            # 2 万条
    python scripts/bench_query.py 100000

输出包含每一次查询的毫秒数与结果行数，以及分页翻到最后一页的耗时——那是最
容易退化的一步（OFFSET 越大越慢）。
"""
from __future__ import annotations

import os
import sys
import tempfile
import time

os.environ.setdefault("KEEPSTACK_DATA_DIR", tempfile.mkdtemp(prefix="keepstack-bench-"))
os.environ.setdefault("KEEPSTACK_AI_ENABLED", "false")
os.environ.setdefault("KEEPSTACK_OCR_ENABLED", "false")

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from keepstack import quizdata, search  # noqa: E402
from keepstack.db import get_conn, init_db  # noqa: E402


def bench(label: str, fn, repeat: int = 5) -> None:
    best = float("inf")
    result = None
    for _ in range(repeat):
        t0 = time.perf_counter()
        result = fn()
        best = min(best, (time.perf_counter() - t0) * 1000)
    size = result.get("total") if isinstance(result, dict) else "—"
    print(f"  {label:38} {best:8.1f} ms   rows={size}")
    return best


def main() -> None:
    count = int(sys.argv[1]) if len(sys.argv) > 1 else 20_000
    t0 = time.perf_counter()
    init_db()
    quizdata.load_fixture(count, reset=True)
    print(f"造数 {count} 条，耗时 {time.perf_counter() - t0:.1f}s")
    conn = get_conn()
    n_assets = conn.execute("SELECT COUNT(*) c FROM assets WHERE status='active'").fetchone()["c"]
    n_links = conn.execute("SELECT COUNT(*) c FROM asset_tags").fetchone()["c"]
    n_tags = conn.execute("SELECT COUNT(DISTINCT name) c FROM tags").fetchone()["c"]
    print(f"active={n_assets}  标签关系={n_links}  去重标签={n_tags}\n")

    print("查询路径：")
    bench("无条件第一页 (24)", lambda: search.search(sort="newest", limit=24, offset=0))
    bench("单标签筛选 + 首页", lambda: search.search(tags_all=["harbor"], limit=24))
    bench("包含 + 排除 (IN 集合)", lambda: search.search(tags_all=["harbor", "approved"], tags_none=["internal"], limit=24))
    bench("关键词 (FTS5)", lambda: search.search(q="harbor", limit=24))
    bench("关键词 + 时间排序", lambda: search.search(q="harbor", sort="newest", limit=24))
    bench("关键词 + 含 + 排 + 首页", lambda: search.search(q="harbor", tags_all=["approved"], tags_none=["internal"], limit=24))
    bench("按名称排序", lambda: search.search(sort="name", limit=24))
    bench("翻到最后一页 (OFFSET 大)", lambda: search.search(sort="newest", limit=24, offset=max(0, n_assets - 24)))

    def export_all():
        n = sum(1 for _ in search.iter_export(sort="newest"))
        return {"total": n}

    bench("导出全量（迭代全部行）", export_all, repeat=1)

    print("\n辅助查询：")
    bench("facet 类型聚合", lambda: {"total": len(search._facets("active")["media_types"])})
    bench("标签清单前缀过滤 q='h'", lambda: {"total": len(search.list_tags(q="h", limit=500)["tags"])})
    bench("标签清单全量 limit=500", lambda: {"total": len(search.list_tags(limit=500)["tags"])})


if __name__ == "__main__":
    main()
