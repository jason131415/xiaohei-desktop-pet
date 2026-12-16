"""文件日志与未捕获异常钩子（适配 pythonw.exe 无控制台场景）。"""
from __future__ import annotations

import os
import sys
import traceback

from .config import LOG_PATH


def log(msg: str) -> None:
    try:
        os.makedirs(os.path.dirname(LOG_PATH), exist_ok=True)
        with open(LOG_PATH, "a", encoding="utf-8") as f:
            f.write(msg + "\n")
    except Exception:
        pass


def install_excepthook() -> None:
    def _excepthook(etype, value, tb) -> None:
        log("UNCAUGHT EXCEPTION:\n" + "".join(traceback.format_exception(etype, value, tb)))

    sys.excepthook = _excepthook
