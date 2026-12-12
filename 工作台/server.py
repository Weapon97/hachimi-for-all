"""人人哈吉米本机工作台。只在回环地址提供界面和白名单音频。"""

import argparse
import csv
import errno
import io
import json
import logging
import mimetypes
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import webbrowser
from functools import lru_cache
from http.client import HTTPConnection, HTTPException
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, quote, unquote, urlsplit

import numpy as np
import prepare
import soundfile as sf
import storage
import studio
from filelock import FileLock

logger = logging.getLogger(__name__)
PROTOCOL = "hachimi-studio/1"
# Windows 可能从注册表把 .js 解析成 text/plain，WebView 会拒绝加载模块。
mimetypes.add_type("text/javascript", ".js")
mimetypes.add_type("audio/wav", ".wav")
WEB = Path(__file__).with_name("web")
EXPORTS = {
    "mp3": "改唱.mp3",
    "mix": "混音.wav",
    "bed": "伴奏.wav",
    "dry": "干声.wav",
    "plan": "工程.json",
}


@lru_cache(maxsize=1)
def samples():
    labels = {}
    if prepare.INDEX.exists():
        with prepare.INDEX.open(encoding="utf-8-sig") as f:
            labels = {row["采样"]: row for row in csv.DictReader(f)}
    result = {}
    for p in sorted(studio.vocal.bank.glob("*.wav")):
        info = labels.get(p.name, {})
        result[p.stem] = {
            "word": info.get("工程用字", ""),
            "voice": info.get("使用过的声线", ""),
            "duration": info.get("时长 ms", ""),
            "hz": info.get("FRQ 平均基频 Hz", ""),
        }
    return result


def desktop_export(key, track, version):
    """WebView 不依赖浏览器的 blob 下载器；只能向下载目录导出已有工程。"""
    if track not in EXPORTS:
        raise ValueError("未知导出格式")
    with studio.AUDIO_LOCK:
        project = studio.Project(key)
        if version != project.state["version"]:
            raise studio.Conflict("工程已更新，请刷新后再导出")
        if track == "plan":
            data = json.dumps(project.plan(), ensure_ascii=False, indent=2, allow_nan=False)
            source = io.BytesIO(data.encode("utf-8"))
        else:
            source = project.audio(track).open("rb")
    with source:
        folder = Path.home() / "Downloads" / "人人哈吉米"
        folder.mkdir(parents=True, exist_ok=True)
        title = re.sub(r'[\\/:*?"<>|\x00-\x1f]', "_", project.current["title"]).strip(". ")[:60]
        stem = f"{title}-{Path(EXPORTS[track]).stem}"
        suffix = Path(EXPORTS[track]).suffix
        for i in range(1, 10001):
            dest = folder / (stem + (f" ({i})" if i > 1 else "") + suffix)
            try:
                output = dest.open("xb")
            except FileExistsError:
                continue
            try:
                with output:
                    shutil.copyfileobj(source, output)
            except OSError:
                dest.unlink(missing_ok=True)
                raise
            return dest.name
        raise ValueError("同名文件过多，请换个工程名后再导出")


class LocalServer(ThreadingHTTPServer):
    # Windows 的 SO_REUSEADDR 可能允许两个进程同时监听相同端口。
    allow_reuse_address = sys.platform != "win32"


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def headers_for(self, kind, filename=None):
        self.send_header("Content-Type", kind)
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; media-src 'self' blob:; style-src 'self' 'unsafe-inline'; img-src 'self' data:; object-src 'none'; frame-ancestors 'none'; base-uri 'none'",
        )
        if filename:
            self.send_header(
                "Content-Disposition", "attachment; filename*=UTF-8''" + quote(filename, safe="")
            )

    def send_json(self, data, code=200, name=None):
        body = json.dumps(data, ensure_ascii=False, allow_nan=False).encode()
        self.send_response(code)
        self.headers_for("application/json; charset=utf-8", name)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def send_file(self, path):
        with path.open("rb") as f:
            self.stream(f)

    def stream(self, f, filename=None):
        size = os.fstat(f.fileno()).st_size
        start, end = 0, size - 1
        req = self.headers.get("Range")
        if req:
            m = re.fullmatch(r"bytes=(\d*)-(\d*)", req)
            if m and m[1]:
                start = int(m[1])
                if m[2]:
                    end = min(end, int(m[2]))
            elif m and m[2]:
                start = max(0, size - int(m[2]))
            else:
                start = size
            if start > end:
                self.send_response(416)
                self.send_header("Content-Range", f"bytes */{size}")
                self.end_headers()
                return
        self.send_response(206 if req else 200)
        self.headers_for(mimetypes.guess_type(f.name)[0] or "application/octet-stream", filename)
        self.send_header("Content-Length", str(end - start + 1))
        self.send_header("Accept-Ranges", "bytes")
        if req:
            self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        self.end_headers()
        f.seek(start)
        left = end - start + 1
        while left:
            block = f.read(min(128 * 1024, left))
            if not block:
                break
            self.wfile.write(block)
            left -= len(block)

    def events(self):
        self.send_response(200)
        self.headers_for("application/x-ndjson")
        self.end_headers()

    def emit(self, **obj):
        self.wfile.write((json.dumps(obj, ensure_ascii=False) + "\n").encode())
        self.wfile.flush()

    def prepare_resources(self, action, length):
        if not studio.IMPORT_LOCK.acquire(blocking=False):
            raise ValueError("正在准备资源或生成歌曲，请稍后再试")
        try:
            if action == "bank":
                prepare.install_bank(self.rfile, self.headers.get("Content-Type", ""), length)
                samples.cache_clear()
                return self.send_json({"count": len(samples())})
            self.events()
            try:
                prepare.install_models(self.emit)
                self.emit(ready=True)
            except (BrokenPipeError, ConnectionResetError):
                return
            except Exception:
                logger.exception("下载模型失败")
                self.emit(error="模型下载未完成，请检查网络后重试。已装好的模型会保留。")
        finally:
            studio.IMPORT_LOCK.release()

    def upload(self, params, length):
        if not 0 < length <= 150 * 1024 * 1024:
            raise ValueError("请上传不超过 150 MB 的歌曲")
        if not studio.IMPORT_LOCK.acquire(blocking=False):
            raise ValueError("另一首歌曲还在生成，请稍后再试")
        try:
            studio.LOCAL.mkdir(parents=True, exist_ok=True)
            with tempfile.TemporaryDirectory(dir=studio.LOCAL) as folder:
                source = Path(folder) / "audio"
                with source.open("wb") as f:
                    while length:
                        block = self.rfile.read(min(1024 * 1024, length))
                        if not block:
                            return
                        f.write(block)
                        length -= len(block)
                self.events()
                emit = self.emit

                try:
                    if ("start" in params) != ("end" in params):
                        raise ValueError("截取片段时请同时填写起点和终点")
                    emit(stage="读取歌曲")
                    role = params.get("role", [""])[0]
                    voice = studio.custom_voice(role) if role else None
                    if not voice:
                        prepare.生成索引.validate(prepare.BANK)
                    key = studio.create(
                        source,
                        params["name"][0],
                        params["lang"][0],
                        float(params["start"][0]) if "start" in params else 0,
                        float(params["end"][0]) if "end" in params else None,
                        lambda step: emit(stage=step),
                        lambda done, total: emit(done=done, total=total),
                        voice=voice,
                    )
                    emit(id=key)
                except subprocess.CalledProcessError:
                    emit(error="无法解码或导出音频，请检查文件格式和 FFmpeg")
                except (ValueError, FileNotFoundError) as e:
                    emit(error=str(e))
                except (BrokenPipeError, ConnectionResetError):
                    return
                except Exception:
                    logger.exception("生成改唱初稿失败")
                    emit(error="生成失败。请检查模型、音源，并选一段有清晰人声的歌曲")
        finally:
            studio.IMPORT_LOCK.release()

    def voice(self, action, params, length):
        if action == "decode":
            if not 0 < length <= 30 * 1024 * 1024:
                raise ValueError("请选 30 MB 以内的录音")
            with tempfile.TemporaryDirectory() as folder:
                source = Path(folder) / "录音"
                source.write_bytes(self.rfile.read(length))
                target = Path(folder) / "单声道.wav"
                studio.decode_voice(source, target)
                return self.send_file(target)
        if not 0 < length <= studio.vocal.ix(3) * 4 or length % 4:
            raise ValueError("请截取 0.1 至 3 秒的录音")
        x = np.frombuffer(self.rfile.read(length), dtype="<f4").astype(float)
        profile = studio.personal.analyze(x)
        info = profile[0]
        if action == "save":
            role = params.get("role", [""])[0].strip()
            word = params.get("word", [""])[0].strip()
            if role in (*studio.roles.values(), "混合"):
                raise ValueError("这是已有的经典角色，请给自己的录音换个角色名")
            with studio.STATE_LOCK:
                saved = studio.personal.save(x, info, role, word)
            return self.send_json(saved)
        out = io.BytesIO()
        sf.write(out, studio.personal.preview(profile), studio.vocal.sr, format="WAV")
        self.send_response(200)
        self.headers_for("audio/wav")
        self.send_header("X-Voice-Hz", str(info["hz"] or 0))
        self.send_header("Content-Length", str(out.tell()))
        self.end_headers()
        self.wfile.write(out.getvalue())

    def route(self):
        host = self.headers.get("Host")
        if host not in {f"127.0.0.1:{self.server.server_port}", f"localhost:{self.server.server_port}"}:
            return self.send_json({"error": "仅限本机访问"}, 403)
        if self.headers.get("Origin", f"http://{host}") != f"http://{host}":
            return self.send_json({"error": "只接受来自本工作台的操作"}, 403)
        url = urlsplit(self.path)
        parts = unquote(url.path).strip("/").split("/")
        q = parse_qs(url.query)
        if self.command == "POST":
            if self.headers.get("X-Studio") != "1":
                return self.send_json({"error": "请从工作台打开"}, 403)
            length = int(self.headers.get("Content-Length", 0))
            if (
                len(parts) == 3
                and parts[:2] == ["api", "voice"]
                and parts[2] in ("decode", "preview", "save")
            ):
                return self.voice(parts[2], q, length)
            if parts in (["api", "setup", "models"], ["api", "setup", "bank"]):
                return self.prepare_resources(parts[-1], length)
            if parts == ["api", "import"]:
                return self.upload(q, length)
            if parts[:2] == ["api", "export"] and len(parts) == 4:
                name = desktop_export(parts[2], parts[3], int(q["v"][0]))
                return self.send_json({"name": name})
            if parts[:2] == ["api", "change"] and len(parts) == 3 and 0 < length < 65536:
                data = json.loads(self.rfile.read(length))
                with studio.STATE_LOCK:
                    return self.send_json(studio.Project(parts[2]).apply(data))
            raise ValueError("无法保存这次修改")
        match parts:
            case ["api", "health"]:
                self.send_json({"service": PROTOCOL})
            case ["api", "library"]:
                setup = prepare.status()
                self.send_json(
                    {
                        "songs": studio.song_list(),
                        "count": len(samples()) + len(studio.personal.samples()),
                        "setup": setup,
                        **studio.catalog(classic=setup["bank"]),
                    }
                )
            case ["api", "project", key]:
                self.send_json(studio.Project(key).view())
            case ["api", "samples"]:
                self.send_json({**studio.personal.samples(), **samples()})
            case ["sample", stem] if stem in studio.personal.samples():
                self.send_file(studio.personal.path(stem))
            case ["sample", stem] if stem in samples():
                self.send_file(studio.vocal.bank / (stem + ".wav"))
            case ["audio", key, track]:
                # 在锁内打开当前版本，随后允许其他音轨渲染，不等浏览器读完。
                with studio.AUDIO_LOCK:
                    project = studio.Project(key)
                    if "v" in q and int(q["v"][0]) != project.state["version"]:
                        raise studio.Conflict("版本已更新，请刷新后试听")
                    name = None
                    if "download" in q and track in EXPORTS:
                        name = project.current["title"] + "-" + EXPORTS[track]
                    if track != "plan":
                        audio = project.audio(track).open("rb")
                if track == "plan":
                    return self.send_json(project.plan(), name=name)
                with audio:
                    self.stream(audio, name)
            case [file] if re.fullmatch(r"[a-z0-9_-]+\.(?:html|js|css|svg)", file):
                self.send_file(WEB / file)
            case [""]:
                self.send_file(WEB / "index.html")
            case _:
                raise FileNotFoundError

    def do_GET(self):
        try:
            self.route()
        except (BrokenPipeError, ConnectionResetError):
            return
        except studio.Conflict as e:
            self.send_json({"error": str(e)}, 409)
        except FileNotFoundError:
            self.send_json({"error": "未找到工程、音频或依赖文件"}, 404)
        except (ValueError, IndexError, KeyError, TypeError, AttributeError) as e:
            self.send_json({"error": str(e)}, 400)
        except Exception:
            logger.exception("工作台请求处理失败")
            self.send_json({"error": "处理失败，请查看本地工作台日志"}, 500)

    do_POST = do_GET


def running(port):
    conn = HTTPConnection("127.0.0.1", port, timeout=2)
    try:
        conn.request("GET", "/api/health")
        response = conn.getresponse()
        return response.status == 200 and json.loads(response.read(256)) == {"service": PROTOCOL}
    except (OSError, HTTPException, ValueError):
        return False
    finally:
        conn.close()


def acquire_engine(requested):
    """同一数据目录只启动一份引擎，浏览器和客户端可同时打开。"""
    storage.DATA.mkdir(parents=True, exist_ok=True)
    record = storage.DATA / "engine.port"
    with FileLock(storage.DATA / "startup.lock"):
        try:
            previous = int(record.read_text(encoding="ascii"))
        except (FileNotFoundError, ValueError):
            previous = 0
        if 0 < previous <= 65535 and running(previous):
            if requested and requested != previous:
                raise ValueError(f"当前工作台已在端口 {previous} 运行")
            return None, previous
        port = requested if requested is not None else (previous if 1024 <= previous <= 65535 else 8766)
        try:
            server = LocalServer(("127.0.0.1", port), Handler)
        except OSError as e:
            if requested is not None or e.errno not in (errno.EADDRINUSE, errno.EACCES):
                raise
            server = LocalServer(("127.0.0.1", 0), Handler)
        storage.import_legacy()
        record.write_text(str(server.server_port), encoding="ascii")
        return server, server.server_port


def watch_desktop(http):
    # 关闭窗口或父进程异常退出时收到 EOF，停止接收新任务。
    sys.stdin.buffer.read()
    http.shutdown()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--open", action="store_true", help="启动后打开默认浏览器")
    parser.add_argument("--desktop", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--port", type=int)
    args = parser.parse_args()
    try:
        server, port = acquire_engine(args.port)
    except (OSError, ValueError) as e:
        parser.error(str(e))
    url = f"http://127.0.0.1:{port}/"
    if args.desktop:
        print("HACHIMI-READY" if server else "HACHIMI-ATTACHED", port, flush=True)
    else:
        print("人人哈吉米 · " + url, flush=True)
    if args.open:
        webbrowser.open(url)
    if server is None:
        return
    with server as http:
        if args.desktop:
            http.daemon_threads = False
            threading.Thread(target=watch_desktop, args=(http,), daemon=True).start()
        try:
            http.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
