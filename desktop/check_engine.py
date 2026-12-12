"""在干净目录启动已打包的真实引擎，检查网页、FFmpeg 解码、个人音源合成和关闭。"""

import array
import io
import json
import math
import os
import subprocess
import sys
import tempfile
import wave
from pathlib import Path
from urllib.request import Request, urlopen


def check(binary, folder):
    def request(path, body=None):
        req = Request(url + path, data=body, headers={"X-Studio": "1"})
        with urlopen(req, timeout=60) as response:
            return response.read()

    env = dict(os.environ, HACHIMI_DATA_DIR=str(folder / "测试目录"))
    with subprocess.Popen(
        [binary, "--desktop", "--port", "0"],
        env=env,
        cwd=folder,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
    ) as process:
        try:
            status, port = process.stdout.readline().decode().split()
            assert status == "HACHIMI-READY" and 0 < int(port) <= 65535
            url = f"http://127.0.0.1:{port}"
            assert b"app.js" in request("/")
            library = json.loads(request("/api/library"))
            assert library["setup"]["ffmpeg"] and not library["songs"] and not library["setup"]["bank"]
            signal = [0.3 * math.sin(2 * math.pi * 330 * i / 44100) for i in range(13230)]
            wav = io.BytesIO()
            with wave.open(wav, "wb") as audio:
                audio.setparams((1, 2, 44100, 0, "NONE", ""))
                audio.writeframes(array.array("h", (round(x * 32767) for x in signal)).tobytes())
            assert request("/api/voice/decode", wav.getvalue()).startswith(b"RIFF")
            pcm = array.array("f", signal).tobytes()
            assert request("/api/voice/preview", pcm).startswith(b"RIFF")
            saved = json.loads(request("/api/voice/save?role=Test&word=A", pcm))
            assert abs(saved["hz"] - 330) < 5
            assert json.loads(request("/api/library"))["personal"] == ["Test"]
        finally:
            process.stdin.close()
            try:
                process.wait(timeout=15)
            except subprocess.TimeoutExpired:
                process.kill()
                raise
        assert process.returncode == 0


if __name__ == "__main__":
    binary = Path(sys.argv[1]).resolve()
    with tempfile.TemporaryDirectory() as folder:
        check(binary, Path(folder))
    print("Packaged audio engine passed:", binary.name)
