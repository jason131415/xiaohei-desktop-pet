"""小黑桌面宠物 (Xiaohei Desktop Pet) 启动入口。

运行方式：
    python pet.py  或双击 start.bat
"""
from __future__ import annotations

import sys

from xiaohei.app import PetApp
from xiaohei.logging_util import install_excepthook, log
from xiaohei.win32_platform import SingleInstanceLock


def main() -> int:
    install_excepthook()
    lock = SingleInstanceLock()
    if not lock.acquire():
        log("[init] 检测到已有小黑实例在运行，本次启动自动退出。")
        return 0
    try:
        PetApp(instance_lock=lock)
    finally:
        lock.release()
    return 0


if __name__ == "__main__":
    sys.exit(main())
