#!/bin/zsh
set -e
cd "${0:A:h}"
export PATH="/opt/homebrew/bin:/usr/local/bin:$HOME/.local/bin:$PATH"

url=http://127.0.0.1:8766
if curl --noproxy '*' -fs --max-time 3 "$url/api/library" | grep -q '"voices":'; then
  open "$url/"
  exit 0
fi

if [[ ! -x .venv/bin/python ]]; then
  print '请先按 README.md 的「准备运行环境」创建 .venv 并安装依赖。'
  exit 1
fi
if ! command -v ffmpeg >/dev/null; then
  print '未找到 FFmpeg。导入歌曲和导出 MP3 前，请先安装 FFmpeg。'
fi

print '工作台将在浏览器中打开。使用时请保留此窗口，按 Control + C 停止。'
exec .venv/bin/python 工作台/server.py --open
