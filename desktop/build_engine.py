"""在目标系统上冻结同一套工作台；只打包网页、代码、采样映射和 FFmpeg。"""

import shutil
import subprocess
import sys
from pathlib import Path

import imageio_ffmpeg

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / ".tmp/engine-build"
DIST = ROOT / "src-tauri/binaries"


def build():
    target = subprocess.check_output(["rustc", "--print", "host-tuple"], text=True).strip()
    WORK.mkdir(parents=True, exist_ok=True)
    ffmpeg = WORK / ("ffmpeg.exe" if sys.platform == "win32" else "ffmpeg")
    shutil.copy2(imageio_ffmpeg.get_ffmpeg_exe(), ffmpeg)
    args = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--onefile",
        "--noconfirm",
        "--noupx",
        "--name",
        f"hachimi-engine-{target}",
        "--specpath",
        str(WORK),
        "--workpath",
        str(WORK),
        "--distpath",
        str(DIST),
        "--copy-metadata",
        "pyworld",
        "--collect-binaries",
        "torchaudio",
        "--add-binary",
        f"{ffmpeg}:.",
    ]
    for folder in (
        "工作台",
        "音源库",
        "试听/生日快乐/制作底稿",
        "试听/中英文双曲/制作底稿",
        "试听/自动初稿/制作底稿",
    ):
        args.extend(["--paths", str(ROOT / folder)])
    # 仅从受版本控制的文件读取白名单，避免把本地音源、歌曲和缓存装进安装包。
    files = subprocess.check_output(
        ["git", "ls-files", "-z", "--", "工作台/web/*", "试听/*/逐字*.csv"], cwd=ROOT
    )
    for name in files.decode("utf-8").strip("\0").split("\0"):
        file = Path(name)
        if file.suffix == ".csv":
            dest = file.parent
        elif file.suffix in (".html", ".css", ".js", ".svg"):
            dest = file.parent.relative_to("工作台")
        else:
            continue
        args.extend(["--add-data", f"{ROOT / file}:{dest}"])
    subprocess.run([*args, str(ROOT / "desktop/engine.py")], cwd=ROOT, check=True)


if __name__ == "__main__":
    build()
