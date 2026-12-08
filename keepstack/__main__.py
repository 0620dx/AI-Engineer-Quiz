"""启动 Keepstack：``python -m keepstack``（可先跑 ``... seed`` 造演示数据）。

可用环境变量：
  KEEPSTACK_HOST（默认 0.0.0.0）   KEEPSTACK_PORT（默认 8000）

注意：本机 Windows 上 8000 落在系统保留端口段内，绑定时会报
WSAEACCES 10013，实测改用 8080 即可。
"""
from __future__ import annotations

import json
import os
import sys

import uvicorn


def main() -> None:
    if len(sys.argv) > 1 and sys.argv[1] == "seed":
        from .seed import run_seed
        run_seed()
        return
    if len(sys.argv) > 1 and sys.argv[1] == "seed-quiz":
        # 题目场景数据：港口素材的审批与投放。默认 60 条，可传数量：
        #   python -m keepstack seed-quiz 20000
        from .quizdata import seed_demo

        count = 60
        if len(sys.argv) > 2 and sys.argv[2].isdigit():
            count = int(sys.argv[2])
        made = seed_demo(count)
        print(f"已生成题目场景数据 {made} 条（含港口 / approved / campaign / internal 标签）。")
        return
    if len(sys.argv) > 1 and sys.argv[1] == "reindex":
        from . import vision
        from .db import get_conn, init_db
        from .ingest import reindex_embedding, reindex_fts

        init_db()
        if vision.runtime_available() and not vision.model_present():
            vision.ensure_model()
        conn = get_conn()
        ids = [r["id"] for r in conn.execute("SELECT id FROM assets WHERE status != 'deleted'")]
        for i, asset_id in enumerate(ids, 1):
            reindex_embedding(asset_id)
            reindex_fts(asset_id)
            print(f"\rreindexing {i}/{len(ids)}", end="")
        print(f"\nReindexed {len(ids)} assets (local vision model: {'on' if vision.ready() else 'off'}).")
        return
    if len(sys.argv) > 1 and sys.argv[1] == "gc":
        from .db import init_db
        from .storage import collect_orphan_blobs

        init_db()
        result = collect_orphan_blobs(dry_run="--dry-run" in sys.argv[2:])
        print(json.dumps(result, indent=2))
        return
    host = os.environ.get("KEEPSTACK_HOST", "0.0.0.0")
    port = int(os.environ.get("KEEPSTACK_PORT", "8000"))
    uvicorn.run("keepstack.app:app", host=host, port=port, reload=False)


if __name__ == "__main__":
    main()
