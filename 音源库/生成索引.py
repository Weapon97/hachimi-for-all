"""扫描当前试唱音源，为实际存在的 WAV 生成本地索引。"""

import csv
from collections import defaultdict
from pathlib import Path
from struct import unpack_from

import soundfile as sf

ROOT = Path(__file__).resolve().parent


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
    with path.open("rb") as f:
        header = f.read(20)
    if len(header) < 20 or header[:8] != b"FREQ0003":
        return "", "FRQ 格式不匹配"
    freq = unpack_from("<d", header, 12)[0]
    return (round(freq, 2), "") if freq > 0 else ("", "需要重新测音高")


def main():
    bank = ROOT / "原始音源" / "ha ji mi"
    if not bank.is_dir():
        raise SystemExit("请先把完整的 ha ji mi 音源包放入 音源库/原始音源/。")
    lines = (bank / "oto.ini").read_text(encoding="utf-8-sig").splitlines()
    labels = {line.partition("=")[0]: i for i, line in enumerate(lines, 1)}
    files = sorted(bank.glob("*.wav"))
    uses = used_samples()
    missing = set(uses) - {p.name for p in files}
    if missing:
        raise SystemExit("试听工程缺少采样：" + "、".join(sorted(missing)))

    target = ROOT / "音源索引" / (bank.name + ".csv")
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
    print(f"{target.name}：{len(files)} 条录音；现有试听工程用到 {len(uses)} 条。")


if __name__ == "__main__":
    main()
