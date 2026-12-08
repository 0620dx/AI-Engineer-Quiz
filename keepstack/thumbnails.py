"""缩略图与按需渲染。

图片生成真实的降采样缩略图；其余类型生成一张带类型图标的占位卡片，这样
素材网格视觉统一，也不用去调 ffmpeg / ghostscript。渲染结果按需生成，并
缓存在内容寻址的缩略图目录里。

生成策略是「入库异步、读取兜底」：

  * 入库时只把任务交给有界线程池，接口立刻返回，上传 100 张不必等 100 次
    解码缩放；
  * 读取缩略图时若文件还不存在，就地同步生成一次。这样即使进程在任务完成
    前重启、任务丢失，也不会留下永远空白的格子。

缓存键是内容 SHA-256，所以同一份内容永远只生成一次，内容不变就永不失效；
同一实物的多个版本各自独立（版本不同即内容不同）。
"""
from __future__ import annotations

import hashlib
import io
import logging
import os
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Optional

from PIL import Image, ImageDraw, ImageFont, ImageOps

from . import storage

log = logging.getLogger("keepstack.thumbs")

THUMB_MAX = 512        # longest edge for grid thumbnails
PREVIEW_MAX = 1600     # longest edge for the detail-view preview

# Two-tone palette mirrored from the web UI so placeholders match the app.
_BASE = (238, 241, 246)
_ACCENT = (77, 104, 214)
_GLYPH = {
    "video": "▶",
    "audio": "♪",
    "document": "≡",
    "other": "◆",
}


def _placeholder(media_type: str, label: str) -> bytes:
    img = Image.new("RGB", (THUMB_MAX, THUMB_MAX), _BASE)
    draw = ImageDraw.Draw(img)
    glyph = _GLYPH.get(media_type, _GLYPH["other"])
    try:
        font = ImageFont.truetype("arial.ttf", 180)
        small = ImageFont.truetype("arial.ttf", 34)
    except Exception:
        font = ImageFont.load_default()
        small = ImageFont.load_default()
    draw.text((THUMB_MAX / 2, THUMB_MAX / 2 - 30), glyph, font=font, fill=_ACCENT, anchor="mm")
    draw.text((THUMB_MAX / 2, THUMB_MAX - 70), label[:22], font=small, fill=(100, 112, 138), anchor="mm")
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=85)
    return buf.getvalue()


def make_thumbnail(blob: Path, media_type: str, ext: str, max_edge: int = THUMB_MAX) -> bytes:
    if media_type == "image":
        try:
            with Image.open(blob) as img:
                img = ImageOps.exif_transpose(img)
                img = img.convert("RGB") if img.mode not in ("RGB", "L") else img
                img.thumbnail((max_edge, max_edge), Image.LANCZOS)
                buf = io.BytesIO()
                img.save(buf, format="JPEG", quality=82)
                return buf.getvalue()
        except Exception:
            return _placeholder("other", ext.upper())
    return _placeholder(media_type, ext.upper())


def thumb_cache_key(sha: str) -> str:
    """列表缩略图在缓存目录里的相对键（纯计算，不触碰磁盘）。"""
    return f"{sha[:2]}/{sha[2:4]}/{sha}_thumb.jpg"


# ---------------------------------------------------------------------------
# 生成调度：有界线程池 + 每键互斥 + 背压
#
# PIL 的缩放与 JPEG 编码会释放 GIL，所以多线程确实能并行，不需要多进程。
# 线程池的提交队列本身是无界的，因此这里另加一个在飞计数：超过上限就改为
# 就地同步生成（背压），宁可让这一次上传慢，也不让队列无限膨胀吃掉内存。
# ---------------------------------------------------------------------------
def _worker_count() -> int:
    return max(2, min(8, os.cpu_count() or 2))


_executor = ThreadPoolExecutor(max_workers=_worker_count(), thread_name_prefix="thumb")
_MAX_INFLIGHT = 64
_inflight = 0
_inflight_guard = threading.Lock()

# 每个缓存键一把锁，避免「后台任务」与「读取兜底」同时为同一张图做重复劳动，
# 也保证读到的文件一定是写完的完整文件。
_key_locks: dict[str, threading.Lock] = {}
_key_locks_guard = threading.Lock()


def _lock_for(key: str) -> threading.Lock:
    with _key_locks_guard:
        lock = _key_locks.get(key)
        if lock is None:
            lock = threading.Lock()
            _key_locks[key] = lock
        return lock


def _release_lock(key: str) -> None:
    with _key_locks_guard:
        _key_locks.pop(key, None)


def _write_atomic(out: Path, data: bytes) -> None:
    """先写临时文件再改名，避免读取方读到半个 JPEG。"""
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_name(out.name + f".{threading.get_ident()}.tmp")
    tmp.write_bytes(data)
    tmp.replace(out)


def ensure_thumbnail(sha: str, blob_key: str, media_type: str, ext: str) -> str:
    """同步生成并缓存列表缩略图（已存在则直接返回），返回其缓存键。"""
    key = thumb_cache_key(sha)
    out = storage.thumb_path(key)
    if out.exists():
        return key

    lock = _lock_for(key)
    try:
        with lock:
            # 双重检查：等锁期间可能已被另一个线程生成好了
            if out.exists():
                return key
            data = make_thumbnail(storage.blob_path(blob_key), media_type, ext)
            _write_atomic(out, data)
    finally:
        _release_lock(key)
    return key


def queue_thumbnail(sha: str, blob_key: str, media_type: str, ext: str) -> str:
    """把缩略图生成排进线程池，立即返回缓存键，不等它做完。

    队列积压超过上限时退化为同步生成：宁可让这次上传多花几百毫秒，也不让
    任务无限堆积。无论走哪条路，读取端都有兜底，不会出现永久空白。
    """
    global _inflight
    key = thumb_cache_key(sha)
    if storage.thumb_path(key).exists():
        return key

    with _inflight_guard:
        _inflight += 1
        overloaded = _inflight > _MAX_INFLIGHT

    def job() -> None:
        global _inflight
        try:
            ensure_thumbnail(sha, blob_key, media_type, ext)
        except Exception:  # 单张失败不能拖垮上传，也不能让计数泄漏
            log.exception("缩略图生成失败 sha=%s", sha[:12])
        finally:
            with _inflight_guard:
                _inflight -= 1

    if overloaded:
        log.warning("缩略图队列已满（在飞 %d），本次改为同步生成", _inflight)
        job()
    else:
        _executor.submit(job)
    return key


def queue_stats() -> dict:
    """当前在飞任务数，用于健康检查与压测观察。"""
    with _inflight_guard:
        return {"inflight": _inflight, "max_inflight": _MAX_INFLIGHT,
                "workers": _worker_count()}


def rendition(sha: str, blob_key: str, media_type: str, ext: str, max_edge: int) -> Optional[bytes]:
    """按需生成的缩放图（带缓存）；仅对图片有效。"""
    if media_type != "image":
        return None
    key = f"{sha[:2]}/{sha[2:4]}/{sha}_{max_edge}.jpg"
    out = storage.thumb_path(key)
    if out.exists():
        return out.read_bytes()
    data = make_thumbnail(storage.blob_path(blob_key), media_type, ext, max_edge=max_edge)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(data)
    return data


def _parse_region(img: Image.Image, region: str) -> tuple[int, int, int, int]:
    width, height = img.size
    if region == "full":
        return 0, 0, width, height
    if region == "square":
        edge = min(width, height)
        return (width - edge) // 2, (height - edge) // 2, edge, edge

    percent = region.startswith("pct:")
    raw = region[4:] if percent else region
    parts = raw.split(",")
    if len(parts) != 4:
        raise ValueError("IIIF region must be full, square, x,y,w,h, or pct:x,y,w,h")

    try:
        values = [float(p) for p in parts]
    except ValueError as exc:
        raise ValueError("IIIF region values must be numeric") from exc

    if percent:
        x = round(width * values[0] / 100)
        y = round(height * values[1] / 100)
        w = round(width * values[2] / 100)
        h = round(height * values[3] / 100)
    else:
        x, y, w, h = [round(v) for v in values]

    if x < 0 or y < 0 or w <= 0 or h <= 0 or x >= width or y >= height:
        raise ValueError("IIIF region is outside the image")

    w = min(w, width - x)
    h = min(h, height - y)
    return x, y, w, h


def _apply_size(img: Image.Image, size: str) -> Image.Image:
    if size in ("full", "max"):
        return img

    best_fit = size.startswith("!")
    raw = size[1:] if best_fit else size
    parts = raw.split(",")
    if len(parts) != 2:
        raise ValueError("IIIF size must be full, max, w,, ,h, w,h, or !w,h")

    try:
        target_w = int(parts[0]) if parts[0] else None
        target_h = int(parts[1]) if parts[1] else None
    except ValueError as exc:
        raise ValueError("IIIF size values must be integers") from exc

    if target_w is not None and target_w <= 0:
        raise ValueError("IIIF width must be positive")
    if target_h is not None and target_h <= 0:
        raise ValueError("IIIF height must be positive")
    if target_w is None and target_h is None:
        raise ValueError("IIIF size must include width or height")

    width, height = img.size
    if target_w is None:
        target_w = max(1, round(width * target_h / height))
    elif target_h is None:
        target_h = max(1, round(height * target_w / width))
    elif best_fit:
        scale = min(target_w / width, target_h / height)
        target_w = max(1, round(width * scale))
        target_h = max(1, round(height * scale))

    return img.resize((target_w, target_h), Image.LANCZOS)


def _apply_rotation(img: Image.Image, rotation: str) -> Image.Image:
    mirror = rotation.startswith("!")
    raw = rotation[1:] if mirror else rotation
    try:
        degrees = float(raw)
    except ValueError as exc:
        raise ValueError("IIIF rotation must be numeric") from exc

    if mirror:
        img = ImageOps.mirror(img)
    if degrees % 360:
        img = img.rotate(-degrees, expand=True, resample=Image.BICUBIC)
    return img


def iiif_rendition(
    sha: str,
    blob_key: str,
    media_type: str,
    region: str,
    size: str,
    rotation: str,
) -> Optional[bytes]:
    """按 IIIF Image API level-2 生成区域、尺寸与旋转的组合渲染。"""
    if media_type != "image":
        return None

    token = hashlib.sha256(f"{region}|{size}|{rotation}".encode("utf-8")).hexdigest()[:16]
    key = f"{sha[:2]}/{sha[2:4]}/{sha}_iiif_{token}.jpg"
    out = storage.thumb_path(key)
    if out.exists():
        return out.read_bytes()

    with Image.open(storage.blob_path(blob_key)) as img:
        img = ImageOps.exif_transpose(img)
        img = img.convert("RGB") if img.mode not in ("RGB", "L") else img
        x, y, w, h = _parse_region(img, region)
        img = img.crop((x, y, x + w, y + h))
        img = _apply_size(img, size)
        img = _apply_rotation(img, rotation)
        buf = io.BytesIO()
        img.save(buf, format="JPEG", quality=82)
        data = buf.getvalue()

    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(data)
    return data
