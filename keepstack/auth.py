"""认证、口令哈希与基于角色的访问控制（RBAC）。

token 是自签的 HMAC 载荷（一个最小号 JWT 方案），完全用标准库实现，所以
不需要安装任何密码学依赖。口令用 scrypt 加盐哈希。
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
import threading
import time
from typing import Optional

from .config import config
from .db import get_conn

# 角色层级：靠前的角色拥有靠后角色的全部权限
ROLES = ["admin", "editor", "contributor", "viewer"]
_RANK = {r: i for i, r in enumerate(ROLES)}


def role_at_least(role: str, minimum: str) -> bool:
    return _RANK.get(role, 99) <= _RANK.get(minimum, 99)


# ----------------------------------------------------------------------------
# 登录限流
#
# 每次尝试同时记两个桶，两者都要看，才能覆盖两种常见的暴力破解形态：
# per-(username, ip) 桶保护某一个被盯上的账号；per-ip 桶防止单台主机换着
# 用户名喷洒。这里的 ``ip`` 必须是可信的对端地址（见 app.py 的 client_ip），
# 绝不能直接用 X-Forwarded-For，否则攻击者轮换请求头就能不断拿到新桶。
# 仅进程内存储：多进程部署时要在前面放一个共享的限流器。
# ----------------------------------------------------------------------------
_login_lock = threading.Lock()
_login_attempts: dict[str, dict] = {}
_MAX_TRACKED = 20000


def _pair_key(username: str, ip: str) -> str:
    return "p:" + (username or "").strip().lower() + "|" + (ip or "")


def _ip_key(ip: str) -> str:
    return "i:" + (ip or "")


def _remaining(key: str, now: float) -> float:
    rec = _login_attempts.get(key)
    if rec and rec["until"] > now:
        return rec["until"] - now
    return 0.0


def _touch(key: str, now: float, threshold: int) -> bool:
    window = config.login_lockout_seconds
    rec = _login_attempts.get(key)
    if not rec or rec["reset"] <= now:
        rec = {"fails": 0, "reset": now + window, "until": 0.0}
    rec["fails"] += 1
    tripped = False
    if rec["fails"] >= threshold and rec["until"] <= now:
        rec["until"] = now + window
        tripped = True
    _login_attempts[key] = rec
    return tripped


def _purge_expired(now: float) -> None:
    if len(_login_attempts) < _MAX_TRACKED:
        return
    for key in [k for k, r in _login_attempts.items() if r["reset"] <= now and r["until"] <= now]:
        _login_attempts.pop(key, None)


def login_locked(username: str, ip: str, now: Optional[float] = None) -> float:
    """该用户名/IP 仍处于锁定时返回剩余秒数，未锁定返回 0.0。"""
    now = time.time() if now is None else now
    with _login_lock:
        return max(_remaining(_pair_key(username, ip), now), _remaining(_ip_key(ip), now))


def note_login_failure(username: str, ip: str, now: Optional[float] = None) -> bool:
    """记录一次失败尝试；若因此触发了新的锁定则返回 True。"""
    now = time.time() if now is None else now
    with _login_lock:
        _purge_expired(now)
        pair = _touch(_pair_key(username, ip), now, config.login_max_attempts)
        by_ip = _touch(_ip_key(ip), now, config.login_max_attempts_per_ip)
        return pair or by_ip


def note_login_success(username: str, ip: str) -> None:
    """登录成功后清掉该用户自己的锁定（不动共享的 per-IP 桶）。"""
    with _login_lock:
        _login_attempts.pop(_pair_key(username, ip), None)


def reset_login_throttle() -> None:
    """清空全部限流状态（测试用）。"""
    with _login_lock:
        _login_attempts.clear()


# ----------------------------------------------------------------------------
# 口令哈希（scrypt，标准库实现）
# ----------------------------------------------------------------------------
def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    dk = hashlib.scrypt(password.encode(), salt=salt, n=2 ** 14, r=8, p=1, dklen=32)
    return f"scrypt${salt.hex()}${dk.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        scheme, salt_hex, hash_hex = stored.split("$")
        if scheme != "scrypt":
            return False
        salt = bytes.fromhex(salt_hex)
        dk = hashlib.scrypt(password.encode(), salt=salt, n=2 ** 14, r=8, p=1, dklen=32)
        return hmac.compare_digest(dk.hex(), hash_hex)
    except Exception:
        return False


# ----------------------------------------------------------------------------
# token 签名
# ----------------------------------------------------------------------------
def _secret() -> bytes:
    if config.secret_key:
        return config.secret_key.encode()
    # 把生成的密钥持久化，开发时重启服务后旧 token 仍然有效。
    conn = get_conn()
    row = conn.execute("SELECT value FROM schema_meta WHERE key = 'secret_key'").fetchone()
    if row:
        return row["value"].encode()
    generated = secrets.token_hex(32)
    conn.execute(
        "INSERT OR REPLACE INTO schema_meta (key, value) VALUES ('secret_key', ?)",
        (generated,),
    )
    conn.commit()
    return generated.encode()


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def _unb64(text: str) -> bytes:
    pad = "=" * (-len(text) % 4)
    return base64.urlsafe_b64decode(text + pad)


def make_token(user_id: int, role: str) -> str:
    payload = {
        "sub": user_id,
        "role": role,
        "exp": int(time.time()) + config.token_ttl_hours * 3600,
    }
    body = _b64(json.dumps(payload, separators=(",", ":")).encode())
    sig = hmac.new(_secret(), body.encode(), hashlib.sha256).digest()
    return f"{body}.{_b64(sig)}"


def verify_token(token: str) -> Optional[dict]:
    try:
        body, sig = token.split(".")
        expected = hmac.new(_secret(), body.encode(), hashlib.sha256).digest()
        if not hmac.compare_digest(_unb64(sig), expected):
            return None
        payload = json.loads(_unb64(body))
        if payload.get("exp", 0) < int(time.time()):
            return None
        return payload
    except Exception:
        return None


# 一个用不上的哈希：用户不存在时也照样付一次 scrypt 的计算代价，让
# authenticate() 的耗时与“用户名是否存在”无关（否则响应快慢会泄露账号是否存在）。
_DUMMY_HASH = hash_password("keepstack-constant-time-placeholder")


def authenticate(username: str, password: str) -> Optional[dict]:
    conn = get_conn()
    row = conn.execute(
        "SELECT * FROM users WHERE username = ? AND is_active = 1", (username,)
    ).fetchone()
    if row is None:
        verify_password(password, _DUMMY_HASH)  # equalise timing, then fail
        return None
    if verify_password(password, row["password_hash"]):
        return dict(row)
    return None
