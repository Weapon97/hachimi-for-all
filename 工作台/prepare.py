"""首次使用：从固定的上游地址下载模型，在本机验证和导入音源。"""

import shutil
import sys
import tempfile
import zipfile
from pathlib import Path, PurePosixPath
from urllib.request import urlopen

import soundfile as sf
import studio

sys.path.insert(0, str(studio.ROOT / "音源库"))
import 生成索引

INDEX = studio.DATA / "音源库/音源索引/ha ji mi.csv"
BANK = studio.vocal.bank
CACHE = studio.trial.CACHE
GAME = studio.MODEL
GAME_FILES = ("config.json", "bd2dur.onnx", "encoder.onnx", "segmenter.onnx", "estimator.onnx")
GAME_URL = f"https://github.com/openvpi/GAME/releases/download/v1.0.3/{GAME.name}.zip"
WEIGHTS = Path("torchaudio/models/hdemucs_high_trained.pt")
DEMUCS_URL = f"https://download.pytorch.org/{WEIGHTS.as_posix()}"
DEMUCS = CACHE / "torch/hub" / WEIGHTS
DEMUCS_BYTES = 334697255
BANK_LIMIT = 100 * 1024 * 1024


def demucs_ready():
    # 和 trial.stems 的选择一致：优先读取工程缓存，否则沿用 Torch 的共享缓存。
    path = DEMUCS
    if not (CACHE / "torch").exists():
        import torch

        path = Path(torch.hub.get_dir()) / WEIGHTS
    return path.is_file() and path.stat().st_size == DEMUCS_BYTES


def bank_ready():
    try:
        生成索引.validate(BANK)
    except ValueError:
        return False
    return True


def status():
    return {
        "bank": bank_ready(),
        "game": all((GAME / f).is_file() and (GAME / f).stat().st_size for f in GAME_FILES),
        "demucs": demucs_ready(),
        "ffmpeg": bool(shutil.which(studio.trial.FFMPEG)),
    }


def download(url, dest, emit):
    with urlopen(url, timeout=60) as response, dest.open("xb") as out:
        total = int(response.headers.get("Content-Length", 0))
        while block := response.read(1024 * 1024):
            out.write(block)
            emit(done=out.tell(), total=total)
        if total and out.tell() != total:
            raise ValueError("下载中断，请重试")


def install_models(emit):
    state = status()
    CACHE.mkdir(exist_ok=True, parents=True)
    with tempfile.TemporaryDirectory(dir=CACHE) as folder:
        tmp = Path(folder)
        if not state["game"]:
            from transcribe import Game

            emit(stage="GAME")
            archive = tmp / "game.zip"
            download(GAME_URL, archive, emit)
            model = tmp / GAME.name
            model.mkdir()
            with zipfile.ZipFile(archive) as z:
                for item in z.infolist():
                    name = PurePosixPath(item.filename).name
                    if name in (*GAME_FILES, "dur2bd.onnx"):
                        with z.open(item) as src, (model / name).open("xb") as dst:
                            shutil.copyfileobj(src, dst)
            Game(model)
            GAME.mkdir(exist_ok=True)
            for file in model.iterdir():
                file.replace(GAME / file.name)
            emit(installed="game")
        if not state["demucs"]:
            emit(stage="Hybrid Demucs")
            weights = tmp / WEIGHTS.name
            download(DEMUCS_URL, weights, emit)
            if weights.stat().st_size != DEMUCS_BYTES:
                raise ValueError("Hybrid Demucs 权重不完整，请重新下载")
            DEMUCS.parent.mkdir(parents=True, exist_ok=True)
            weights.replace(DEMUCS)
            emit(installed="demucs")


def bank_files(files):
    """只接收 oto.ini 所在目录的音频和频率文件，不使用压缩包中的路径写盘。"""
    allowed = []
    for name, source in files:
        path = PurePosixPath(name)
        if "__MACOSX" in path.parts or path.name.startswith("."):
            continue
        if path.name == "oto.ini" or path.suffix in (".wav", ".frq"):
            allowed.append((path, source))
    roots = [path.parent for path, _ in allowed if path.name == "oto.ini"]
    if len(roots) != 1:
        raise ValueError("请选择只含一套 ha ji mi 音源的目录或 ZIP，里面应有 oto.ini")
    return [(p.name, f) for p, f in allowed if p.parent == roots[0]]


def unpack(archive, target):
    with zipfile.ZipFile(archive) as z:
        files = bank_files((f.filename, f) for f in z.infolist() if not f.is_dir())
        if sum(f.file_size for _, f in files) > BANK_LIMIT:
            raise ValueError("解压后的音源超过 100 MB，请只选择 ha ji mi 子目录")
        for name, info in files:
            if info.flag_bits & 1:
                raise ValueError("请先在本机解密压缩包，再选择解压后的文件夹")
            with z.open(info) as src, (target / name).open("xb") as dst:
                shutil.copyfileobj(src, dst)


def install_bank(stream, content_type, size):
    from werkzeug.formparser import parse_form_data

    if not 0 < size <= BANK_LIMIT:
        raise ValueError("请选择 100 MB 以内的音源文件夹或 ZIP")
    if BANK.exists() and any(BANK.iterdir()):
        raise ValueError("本地已有音源，不会覆盖。若音源不完整，请先备份并移走 ha ji mi 目录。")
    env = {
        "REQUEST_METHOD": "POST",
        "wsgi.input": stream,
        "CONTENT_LENGTH": str(size),
        "CONTENT_TYPE": content_type,
    }
    _, _, files = parse_form_data(env, max_form_parts=4096, max_content_length=BANK_LIMIT)
    BANK.parent.mkdir(exist_ok=True, parents=True)
    try:
        with tempfile.TemporaryDirectory(dir=BANK.parent) as folder:
            tmp = Path(folder)
            bank = tmp / "bank"
            bank.mkdir()
            if "zip" in files:
                unpack(files["zip"].stream, bank)
            else:
                for name, src in bank_files((f.filename, f) for f in files.getlist("bank")):
                    with (bank / name).open("xb") as dest:
                        src.save(dest)
            index = tmp / "index.csv"
            生成索引.build(bank, index)
            INDEX.parent.mkdir(exist_ok=True, parents=True)
            bank.rename(BANK)
            index.replace(INDEX)
    except FileExistsError as exc:
        raise ValueError("音源中有重名文件，请只选择一套音源") from exc
    except (zipfile.BadZipFile, sf.LibsndfileError, UnicodeError, NotImplementedError) as exc:
        raise ValueError("无法读取音源包，请解压后选择含 oto.ini 的完整音源文件夹") from exc
    finally:
        for file in files.listvalues():
            for item in file:
                item.close()
