"""浏览器与桌面版使用同一份用户数据，安装包只提供代码与界面。"""

import os
import shutil
import sys
import tempfile
from pathlib import Path

FROZEN = getattr(sys, "frozen", False)
ROOT = Path(sys._MEIPASS) if FROZEN else Path(__file__).resolve().parents[1]


def user_home():
    if sys.platform == "darwin":
        base = Path.home() / "Library/Application Support"
    elif sys.platform == "win32":
        base = Path(os.environ["LOCALAPPDATA"])
    else:
        base = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local/share"))
    return base / "Hachimi for All"


CUSTOM = os.environ.get("HACHIMI_DATA_DIR")
DATA = Path(CUSTOM).expanduser().resolve() if CUSTOM else user_home()


def import_legacy():
    """只从浏览器版所在的旧仓库迁入完整目录，不合并或覆盖同名工程。"""
    if FROZEN or CUSTOM:
        return
    songs = ROOT / "本地制作/工作台"
    voices = ROOT / "本地制作/个人音源"
    demos = ROOT / "试听/自动初稿"
    folders = [
        ROOT / "音源库/原始音源/ha ji mi",
        ROOT / "音源库/音源索引",
        demos / ".cache",
        *(p for p in (demos / "火力全开", demos / "PokerFace") if (p / "伴奏.wav").is_file()),
        *(file.parent for file in songs.glob("*/歌曲.json")),
        *(file.parent for file in songs.glob("*/工作记录.json")),
        *(file.parent for file in voices.glob("u-*/标注.json")),
    ]
    for src in folders:
        dest = DATA / src.relative_to(ROOT)
        if not src.is_dir() or dest.exists() or not any(src.iterdir()):
            continue
        dest.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
            staged = Path(tmp) / "copy"
            shutil.copytree(src, staged, ignore=shutil.ignore_patterns(".cache", "*.tmp", ".DS_Store"))
            # macOS 跨父目录移动只读目录需要写权限，只调整暂存目录本身。
            staged.chmod(0o700)
            staged.rename(dest)
