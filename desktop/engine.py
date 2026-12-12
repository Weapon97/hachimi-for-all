"""打包入口；桌面进程的标准输入输出由 Tauri 启动器管理。"""

import multiprocessing
import os
import sys

if __name__ == "__main__":
    multiprocessing.freeze_support()
    import certifi

    os.environ.setdefault("SSL_CERT_FILE", certifi.where())
    sys.stdout.reconfigure(encoding="utf-8")
    if sys.stderr is not None:
        sys.stderr.reconfigure(encoding="utf-8")
    from server import main

    main()
