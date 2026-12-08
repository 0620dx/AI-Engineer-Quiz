"""可选的 OCR：调用系统里的 Tesseract 命令行。

装了 ``tesseract`` 可执行文件时，Keepstack 直接起子进程调用它，因此不增加
任何 Python 依赖。没装时所有函数都静默不做事，入库流程照常继续。
"""
from __future__ import annotations

import shutil
import subprocess
from functools import lru_cache
from pathlib import Path

MAX_TEXT = 8000


@lru_cache(maxsize=1)
def available() -> bool:
    return shutil.which("tesseract") is not None


def extract_text(path: Path, timeout: int = 30) -> str:
    """对图片跑一次 Tesseract，返回把空白归一化之后的文本。"""
    if not available():
        return ""
    try:
        proc = subprocess.run(
            ["tesseract", str(path), "stdout"],
            capture_output=True,
            timeout=timeout,
        )
        if proc.returncode != 0:
            return ""
        text = proc.stdout.decode("utf-8", "replace")
        return " ".join(text.split())[:MAX_TEXT]
    except Exception:
        return ""
