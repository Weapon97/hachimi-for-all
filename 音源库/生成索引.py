"""扫描当前试唱音源，为实际存在的 WAV 生成本地索引。"""

import csv
import sys
from collections import defaultdict
from pathlib import Path
from struct import iter_unpack, unpack_from

import soundfile as sf

ROOT = Path(sys._MEIPASS) / "音源库" if getattr(sys, "frozen", False) else Path(__file__).resolve().parent


def used_samples():
    """角色记录来自试听工程的实际用法，同一录音可能有多种唱法。"""
    uses = defaultdict(set)
    for path in (ROOT.parent / "试听").rglob("逐字*.csv"):
        with path.open(encoding="utf-8-sig", newline="") as f:
            for row in csv.DictReader(f):
                sample = row.get("原始采样") or row.get("采样") or row["样本"]
                uses[sample].add((row["字"], row.get("声线") or row["声部"]))
    return uses


def pitch(path):
    if not path.is_file():
        return "", "缺 FRQ"
    raw = path.read_bytes()
    if len(raw) < 56 or raw[:8] != b"FREQ0003" or unpack_from("<I", raw, 8)[0] != 256:
        return "", "FRQ 格式不匹配"
    if len(raw) != 40 + 16 * unpack_from("<I", raw, 36)[0]:
        return "", "FRQ 不完整"
    freq = unpack_from("<d", raw, 12)[0]
    # vocal.analyze 需要至少一个可用的音高帧才能插值。
    if not any(freq * 0.76 < f < freq * 1.29 for f, _ in iter_unpack("<dd", raw[40:])):
        return "", "没有可用的音高帧"
    return round(freq, 2), ""


def validate(bank):
    oto = bank / "oto.ini"
    if not oto.is_file() or not oto.stat().st_size:
        raise ValueError("请选择含 oto.ini 的完整 ha ji mi 音源包")
    uses = used_samples()
    for filename in sorted(uses):
        wav = bank / filename
        if not wav.is_file() or not wav.stat().st_size:
            raise ValueError(f"音源包缺少有效录音 {filename}，请重新选择完整的音源包")
        frq = bank / (wav.stem + "_wav.frq")
        _, problem = pitch(frq)
        if problem:
            raise ValueError(f"{frq.name}：{problem}。请保留 WAV 旁的 FRQ 文件，重新导入完整包。")
    return uses


def build(bank, target):
    uses = validate(bank)
    lines = (bank / "oto.ini").read_text(encoding="utf-8-sig").splitlines()
    labels = {line.partition("=")[0]: i for i, line in enumerate(lines, 1)}
    files = sorted(bank.glob("*.wav"))

    target.parent.mkdir(exist_ok=True)
    with target.open("w", encoding="utf-8-sig", newline="") as out:
        writer = csv.writer(out)
        writer.writerow(["采样", "工程用字", "使用过的声线", "采样率 Hz", "时长 ms",
                         "FRQ 平均基频 Hz", "oto.ini 行号", "备注"])
        for wav in files:
            info = sf.info(wav)
            freq, note = pitch(wav.with_name(wav.stem + "_wav.frq"))
            roles = uses.get(wav.name, set())
            words = "、".join(sorted({w for w, _ in roles}))
            singers = "、".join(sorted({s for _, s in roles}))
            writer.writerow([wav.name, words, singers, info.samplerate, round(info.duration * 1000, 2),
                             freq, labels.get(wav.name, ""), note])
    return len(files), len(uses)


def main():
    bank = ROOT / "原始音源" / "ha ji mi"
    target = ROOT / "音源索引" / (bank.name + ".csv")
    try:
        count, used = build(bank, target)
    except ValueError as exc:
        raise SystemExit(str(exc)) from exc
    print(f"{target.name}：{count} 条录音；现有试听工程用到 {used} 条。")


if __name__ == "__main__":
    main()
