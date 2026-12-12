"""从双声道歌曲生成自动初稿，或在已有逐字工程上另存一版。"""

import argparse
import csv
import json
import re
import subprocess
import sys
from pathlib import Path

import numpy as np
import soundfile as sf

if not getattr(sys, "frozen", False):
    root = Path(__file__).resolve().parents[2]
    sys.path[:0] = [str(root / demo / "制作底稿") for demo in ("生日快乐", "中英文双曲")]

from sing import bed_level, edit, sing
from vocal import data_root, filt, ix, sr

CACHE = data_root / "试听/自动初稿/.cache"
FFMPEG = (
    str(Path(sys._MEIPASS) / ("ffmpeg.exe" if sys.platform == "win32" else "ffmpeg"))
    if getattr(sys, "frozen", False)
    else "ffmpeg"
)


def ffmpeg(args, *, check, **options):
    if sys.platform == "win32":
        options["creationflags"] = subprocess.CREATE_NO_WINDOW
    return subprocess.run([FFMPEG, *args], check=check, **options)


def stems(track, start, end, on_window=None):
    import torch
    import torchaudio

    if (CACHE / "torch").exists():
        torch.hub.set_dir(str(CACHE / "torch" / "hub"))
    info = sf.info(track)
    if info.samplerate != sr or info.channels != 2:
        raise ValueError("试唱输入需要 44.1 kHz 双声道 WAV")
    if not 0 <= start < end <= info.duration:
        raise ValueError("请核对原曲起止时间")
    a, b = ix(start), ix(end)
    left = max(0, a - 3 * sr)
    x, _ = sf.read(track, start=left, stop=min(b + 3 * sr, info.frames), dtype="float32")
    ref = x.mean(axis=1)
    bias, gain = ref.mean(), ref.std()
    if gain < 1.0e-6:
        raise ValueError("所选片段无有效声音")
    torch.set_num_threads(6)
    model = torchaudio.pipelines.HDEMUCS_HIGH_MUSDB_PLUS.get_model().eval()
    v = model.sources.index("vocals")
    xx = torch.from_numpy((x.T - bias) / gain)
    win = min(10 * sr, len(x))
    w = np.sin(np.linspace(0, np.pi, win)) ** 2 + 0.00001
    vox = np.zeros_like(x)
    music = np.zeros_like(x)
    weight = np.zeros((len(x), 1), "f4")
    starts = [*range(0, len(x) - win, 5 * sr), len(x) - win]
    with torch.inference_mode():
        for index, i in enumerate(starts, 1):
            sl = slice(i, i + win)
            block = model(xx[None, :, sl])[0].numpy() * gain + bias / len(model.sources)
            vox[sl] += w[:, None] * block[v].T
            music[sl] += w[:, None] * sum(y for j, y in enumerate(block) if j != v).T
            weight[sl] += w[:, None]
            if on_window:
                on_window(index, len(starts))
    crop = slice(a - left, b - left)
    return vox[crop] / weight[crop], music[crop] / weight[crop]


def loudness_gain(wav):
    stats = ffmpeg(
        [
            "-nostdin",
            "-hide_banner",
            "-i",
            str(wav),
            "-af",
            "ebur128=peak=true",
            "-f",
            "null",
            "-",
        ],
        capture_output=True,
        check=True,
        encoding="utf-8",
        errors="replace",
    ).stderr
    level = float(re.findall(r"I:\s*(-?[\d.]+) LUFS", stats)[-1])
    peak = float(re.findall(r"Peak:\s*(-?[\d.]+) dBFS", stats)[-1])
    return round(min(-14 - level, -1.6 - peak), 2)


def render(plan, bed, mix_path, dry_path, *, original=None, on_window=None):
    """长曲共用全曲伴奏电平。窗口重叠区只供混响、压限和字头使用，不重复写入。"""
    frames = len(bed)
    if frames <= 60 * sr:
        mix, dry = sing(plan, bed.astype("float64", copy=False))
        sf.write(mix_path, mix, sr, "PCM_24")
        sf.write(dry_path, dry, sr, "PCM_24")
        return

    if "bed_level" not in plan:
        plan["bed_level"] = bed_level(filt(bed, 27))
    starts = range(0, frames, 20 * sr)
    margin = ix(2 * plan["beat"] + 0.75)

    def window(notes, left, right):
        return [n for n in notes if n["start"] + n["length"] >= left / sr and n["start"] < right / sr]

    with (
        sf.SoundFile(mix_path, "w", sr, 2, subtype="PCM_24") as mix,
        sf.SoundFile(dry_path, "w", sr, 2, subtype="PCM_24") as dry,
    ):
        for index, start in enumerate(starts, 1):
            stop = min(start + starts.step, frames)
            left, right = max(0, start - margin), min(frames, stop + margin)
            notes = window(plan["notes"], left, right)
            if original is not None and notes == window(original["notes"], left, right):
                # 未编辑的窗口直接复用初稿，改一个字不必重新合成整首歌。
                music = sf.read(original["mix"], start=start, stop=stop)[0]
                voice = sf.read(original["dry"], start=start, stop=stop)[0]
            else:
                piece = bed[left:right].astype("float64", copy=False)
                music, voice = sing(dict(plan, notes=notes), piece, offset=left)
                keep = slice(start - left, stop - left)
                music, voice = music[keep], voice[keep]
            mix.write(music)
            dry.write(voice)
            if on_window:
                on_window(index, len(starts))


def save(folder, plan, bed, name, on_window=None):
    if len(bed) / sr < plan["notes"][-1]["start"] + plan["notes"][-1]["length"] - 0.001:
        raise ValueError("最后一个字超出了伴奏范围")
    folder.mkdir(parents=True, exist_ok=False)
    render(plan, bed, folder / "混音.wav", folder / "干声.wav", on_window=on_window)
    sf.write(folder / "伴奏.wav", bed, sr, "FLOAT")
    if "mp3_gain_db" not in plan:
        plan["mp3_gain_db"] = loudness_gain(folder / "混音.wav")
    ffmpeg(
        [
            "-nostdin",
            "-loglevel",
            "error",
            "-i",
            str(folder / "混音.wav"),
            "-af",
            f"volume={plan['mp3_gain_db']}dB",
            "-b:a",
            "256k",
            str(folder / (name + ".mp3")),
        ],
        check=True,
    )
    (folder / "工程.json").write_text(
        json.dumps(plan, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    with (folder / "逐字表.csv").open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(
            [
                "字序",
                "句号",
                "字",
                "声线",
                "起点（秒）",
                "时长（秒）",
                "音高（MIDI）",
                "音色偏移",
                "相对音量",
                "采样",
            ]
        )
        for i, n in enumerate(plan["notes"], 1):
            writer.writerow(
                [
                    i,
                    n["phrase"],
                    n["word"],
                    n["role"],
                    n["start"],
                    n["length"],
                    n["pitch"],
                    n["tone"],
                    n["gain"],
                    n["sample"] + ".wav",
                ]
            )
    print(
        folder, len(plan["notes"]), "字", round(60 / plan["beat"], 1), "BPM", plan["mp3_gain_db"], "dB"
    )


def generate(song, language, start, end, output, model, progress=print, on_window=None, *, voice=None):
    """命令行和工作台使用相同的识别、编排与导出流程。"""
    from arrange import score
    from transcribe import Game, melody

    progress("分离原唱和伴奏")
    vox, bed = stems(song, start, end, on_window)
    progress("识别主唱旋律")
    mono = vox.astype("float64").mean(axis=1)
    raw = melody(Game(model), mono, language, on_window)
    progress("编排台词和声线")
    plan = score(raw, mono, bed.astype("float64"))
    if voice:
        # 轮唱编排中的大狗低八度只适用于原来的角色。
        for i, n in enumerate(plan["notes"]):
            if n["role"] == "大狗" and n["pitch"] < 60:
                n["pitch"] += 12
            n.update(voice[i % len(voice)])
    plan["source"] = {"file": song.name, "start": start, "end": end, "language": language}
    progress("合成改唱和分轨")
    save(output, plan, bed, "自动初稿", on_window)
    (output / "识别音符.json").write_text(json.dumps(raw, indent=2) + "\n")
    sf.write(output / "分离原唱.wav", vox, sr, "FLOAT")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    commands = p.add_subparsers(dest="action", required=True)
    new = commands.add_parser("make", help="从立体声歌曲生成新工程")
    new.add_argument("song", type=Path)
    new.add_argument("language", choices=("zh", "en"))
    new.add_argument("start", type=float)
    new.add_argument("end", type=float)
    new.add_argument("output", type=Path)
    new.add_argument("--model", type=Path, default=CACHE / "GAME-1.0.3-medium-onnx")
    revision = commands.add_parser("edit", help="只读已有工程和伴奏，在新目录里输出修改版")
    revision.add_argument("base", type=Path)
    revision.add_argument("changes", type=Path)
    revision.add_argument("output", type=Path)
    a = p.parse_args()
    if a.output.exists():
        p.error("请指定不存在的新目录，保留之前的版本")
    if a.action == "make":
        generate(
            a.song, a.language, a.start, a.end, a.output, a.model, lambda msg: print(msg, flush=True)
        )
    else:
        plan = json.loads((a.base / "工程.json").read_text(encoding="utf-8"))
        bed, rate = sf.read(a.base / "伴奏.wav")
        if rate != sr or bed.ndim != 2 or bed.shape[1] != 2:
            raise ValueError("请使用原工程的双声道伴奏")
        changes = json.loads(a.changes.read_text(encoding="utf-8"))
        edit(plan, changes)
        save(a.output, plan, bed, "修改版")
        (a.output / "本次修改.json").write_text(json.dumps(changes, ensure_ascii=False, indent=2) + "\n")


if __name__ == "__main__":
    main()
