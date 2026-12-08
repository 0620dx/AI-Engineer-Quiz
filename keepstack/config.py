"""运行时配置。

全部来自环境变量，并带安全的本地默认值，所以刚克隆下来不用配任何东西就能
跑起来。真实部署时把 ``KEEPSTACK_DATA_DIR`` 指到持久化目录即可——注意它
是相对「启动时的当前目录」解析的，换个目录启动就会得到一份全新的空库。
"""
from __future__ import annotations

import os
from pathlib import Path


def _env_bool(name: str, default: bool) -> bool:
    raw = os.environ.get(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


class Config:
    def __init__(self) -> None:
        self.data_dir = Path(os.environ.get("KEEPSTACK_DATA_DIR", "data")).resolve()
        self.db_path = self.data_dir / "keepstack.db"
        self.blob_dir = self.data_dir / "blobs"          # content-addressable store
        self.thumb_dir = self.data_dir / "thumbnails"
        self.cache_dir = self.data_dir / "cache"

        # 认证
        self.secret_key = os.environ.get("KEEPSTACK_SECRET_KEY", "")
        self.token_ttl_hours = int(os.environ.get("KEEPSTACK_TOKEN_TTL_HOURS", "168"))

        # 登录限流：窗口期内失败 N 次即锁定，per (用户名, IP) 与 per IP 两个维度
        # 同时生效。配置了可信代理时 client_ip 才会采信 X-Forwarded-For，否则
        # 一律用直连对端地址。
        self.login_max_attempts = int(os.environ.get("KEEPSTACK_LOGIN_MAX_ATTEMPTS", "5"))
        self.login_max_attempts_per_ip = int(os.environ.get("KEEPSTACK_LOGIN_MAX_ATTEMPTS_PER_IP", "20"))
        self.login_lockout_seconds = int(os.environ.get("KEEPSTACK_LOGIN_LOCKOUT_SECONDS", "300"))
        self.trusted_proxies = [p.strip() for p in
                                os.environ.get("KEEPSTACK_TRUSTED_PROXIES", "").split(",") if p.strip()]

        # 初始管理员（只在数据库首次创建时用一次）
        self.admin_user = os.environ.get("KEEPSTACK_ADMIN_USER", "admin")
        self.admin_password = os.environ.get("KEEPSTACK_ADMIN_PASSWORD", "admin")

        # 上传
        self.max_upload_mb = int(os.environ.get("KEEPSTACK_MAX_UPLOAD_MB", "1024"))

        # 可选 OCR：调用系统里的 tesseract 可执行文件（装了才生效）。
        self.ocr_enabled = _env_bool("KEEPSTACK_OCR_ENABLED", True)

        # 可选 AI 厂商。不配置时 Keepstack 完全离线运行，走确定性的本地兜底，
        # 不会有任何功能不可用。
        self.ai_enabled = _env_bool("KEEPSTACK_AI_ENABLED", False)
        self.ai_provider = os.environ.get("KEEPSTACK_AI_PROVIDER", "local")
        self.groq_api_key = os.environ.get("GROQ_API_KEY", "")
        self.cohere_api_key = os.environ.get("COHERE_API_KEY", "")

        # 实例标识（用于拼接 OAI-PMH / IIIF 里的绝对地址）
        self.base_url = os.environ.get("KEEPSTACK_BASE_URL", "http://localhost:8000")
        self.repository_name = os.environ.get("KEEPSTACK_REPOSITORY_NAME", "Keepstack Repository")
        self.admin_email = os.environ.get("KEEPSTACK_ADMIN_EMAIL", "admin@example.org")

    def ensure_dirs(self) -> None:
        for d in (self.data_dir, self.blob_dir, self.thumb_dir, self.cache_dir):
            d.mkdir(parents=True, exist_ok=True)


config = Config()
