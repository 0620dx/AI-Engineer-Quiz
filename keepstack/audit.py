"""基本防篡改的审计日志。

每个会改变状态的请求都记下「谁、做了什么、作用于什么、何时、从哪个 IP」。
政企与档案类部署把“完整可查的审计链路”当作硬性门槛，所以 Keepstack 在
每个写操作上都免费自带一条记录。
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

from .db import get_conn


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def log(
    action: str,
    *,
    user: Optional[dict] = None,
    target_type: Optional[str] = None,
    target_id: Optional[object] = None,
    detail: Optional[str] = None,
    ip: Optional[str] = None,
) -> None:
    conn = get_conn()
    conn.execute(
        """INSERT INTO audit_log (ts, user_id, username, action, target_type, target_id, detail, ip)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
        (
            now_iso(),
            (user or {}).get("id"),
            (user or {}).get("username"),
            action,
            target_type,
            str(target_id) if target_id is not None else None,
            detail,
            ip,
        ),
    )
    conn.commit()
