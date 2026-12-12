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

ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / ".cache"
sys.path[:0] = [str(ROOT.parent / demo / "制作底稿") for demo in ("生日快乐", "中英文双曲")]

from vocal import ix, sr

from sing import edit, sing


def stems(track, start, end):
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
    with torch.inference_mode():
        for i in list(range(0, len(x) - win, 5 * sr)) + [len(x) - win]:
            sl = slice(i, i + win)
            block = model(xx[None, :, sl])[0].numpy() * gain + bias / len(model.sources)
            vox[sl] += w[:, None] * block[v].T
            music[sl] += w[:, None] * sum(y for j, y in enumerate(block) if j != v).T
            weight[sl] += w[:, None]
    crop = slice(a - left, b - left)
    return vox[crop] / weight[crop], music[crop] / weight[crop]


def loudness_gain(wav):
    stats = subprocess.run(
        [
            "ffmpeg",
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
        text=True,
    ).stderr
    level = float(re.findall(r"I:\s*(-?[\d.]+) LUFS", stats)[-1])
    peak = float(re.findall(r"Peak:\s*(-?[\d.]+) dBFS", stats)[-1])
    return round(min(-14 - level, -1.6 - peak), 2)


def save(folder, plan, bed, name):
    if len(bed) / sr < plan["notes"][-1]["start"] + plan["notes"][-1]["length"] - 0.001:
        raise ValueError("最后一个字超出了伴奏范围")
    mix, dry = sing(plan, bed.astype("float64"))
    folder.mkdir(parents=True, exist_ok=False)
    for title, y, kind in [("混音", mix, "PCM_24"), ("干声", dry, "PCM_24"), ("伴奏", bed, "FLOAT")]:
        sf.write(folder / (title + ".wav"), y, sr, kind)
    if "mp3_gain_db" not in plan:
        plan["mp3_gain_db"] = loudness_gain(folder / "混音.wav")
    subprocess.run(
        [
            "ffmpeg",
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
        from arrange import score
        from transcribe import Game, melody

        print("分离原唱和伴奏", flush=True)
        vox, bed = stems(a.song, a.start, a.end)
        print("自动识别、排词和试唱", flush=True)
        mono = vox.astype("float64").mean(axis=1)
        raw = melody(Game(a.model), mono, a.language)
        plan = score(raw, mono, bed.astype("float64"))
        plan["source"] = dict(file=a.song.name, start=a.start, end=a.end, language=a.language)
        save(a.output, plan, bed, "自动初稿")
        (a.output / "识别音符.json").write_text(json.dumps(raw, indent=2) + "\n")
        sf.write(a.output / "分离原唱.wav", vox, sr, "FLOAT")
    else:
        plan = json.loads((a.base / "工程.json").read_text())
        bed, rate = sf.read(a.base / "伴奏.wav")
        if rate != sr or bed.ndim != 2 or bed.shape[1] != 2:
            raise ValueError("请使用原工程的双声道伴奏")
        changes = json.loads(a.changes.read_text())
        edit(plan, changes)
        save(a.output, plan, bed, "修改版")
        (a.output / "本次修改.json").write_text(json.dumps(changes, ensure_ascii=False, indent=2) + "\n")


if __name__ == "__main__":
    main()
