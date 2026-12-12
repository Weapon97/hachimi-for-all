#!/bin/sh
set -e
cd "$(dirname "$0")"
export PATH="$PWD/.tmp/uv:/opt/homebrew/bin:/usr/local/bin:$HOME/.local/bin:$PATH"

url=http://127.0.0.1:8766
if curl --noproxy '*' -fs --max-time 3 "$url/api/library" | grep -q '"voices":'; then
  if command -v open >/dev/null; then open "$url/"; else echo "$url/"; fi
  exit 0
fi

if [ ! -x .venv/bin/python ]; then
  if ! command -v uv >/dev/null && ! command -v python3.12 >/dev/null; then
    printf '需要 Python 3.12。是否从 astral.sh 安装项目专用的 uv 来获取 Python？[y/N] '
    read -r answer
    case "$answer" in
      y|Y) mkdir -p .tmp
           curl -fsSL --proto '=https' https://astral.sh/uv/install.sh -o .tmp/install-uv.sh
           UV_UNMANAGED_INSTALL="$PWD/.tmp/uv" sh .tmp/install-uv.sh ;;
      *) echo '安装 uv 或 Python 3.12 后重新运行即可。'; exit 1 ;;
    esac
  fi
  if command -v uv >/dev/null; then
    uv venv --python 3.12 .venv
  else
    python3.12 -m venv .venv
  fi
fi

export PATH="$PWD/.venv/bin:$PATH"
install_packages() {
  if command -v uv >/dev/null; then
    uv pip install --python .venv/bin/python "$@"
  else
    .venv/bin/python -m pip install "$@"
  fi
}
if [ ! -f .venv/.hachimi-ready ] || [ requirements.txt -nt .venv/.hachimi-ready ]; then
  echo '正在准备工作台依赖，首次安装需要联网…'
  if ! install_packages -r requirements.txt; then
    echo '安装未完成。请检查网络和 C++ 编译工具，排除问题后重新运行。'
    exit 1
  fi
  touch .venv/.hachimi-ready
fi
if ! command -v ffmpeg >/dev/null; then
  echo '正在为工作台安装 FFmpeg…'
  install_packages imageio-ffmpeg==0.6.0
  binary=$(.venv/bin/python -c 'import imageio_ffmpeg; print(imageio_ffmpeg.get_ffmpeg_exe())')
  ln -s "$binary" .venv/bin/ffmpeg
fi
if ! ffmpeg -version >/dev/null; then
  echo '无法运行 FFmpeg，请按 README 检查安装。'
  exit 1
fi

echo '工作台将在浏览器中打开。使用时请保留此窗口，按 Control + C 停止。'
exec .venv/bin/python 工作台/server.py --open
