"""个人单字录音。原声与标注成对保存，工程始终引用同一条录音。"""

import json
import re
import tempfile
from functools import lru_cache
from pathlib import Path
from uuid import uuid4

import numpy as np
import pyworld as pw
import soundfile as sf
from scipy.ndimage import uniform_filter1d
from vocal import filt, hz, ix, rms, smooth, sr

BANK = Path(__file__).resolve().parents[3] / "本地制作" / "个人音源"
STEP = 0.005


def path(key):
    if not re.fullmatch(r"u-[0-9a-f]{32}", key):
        raise ValueError("个人录音编号无效")
    return BANK / key / "原声.wav"


@lru_cache(maxsize=1)
def samples():
    result = {}
    for folder in sorted(BANK.glob("u-*"), key=lambda p: p.stat().st_mtime_ns):
        if path(folder.name).is_file():
            result[folder.name] = json.loads((folder / "标注.json").read_text(encoding="utf-8"))
    return result


def voices():
    result = {}
    for key, item in samples().items():
        words = result.setdefault(item["voice"], {})
        words.setdefault(item["word"], []).append(key)
    return result


def save(x, info, role, word):
    if not 1 <= len(role) <= 8 or not role.isalnum():
        raise ValueError("角色名请用 1 至 8 个汉字、字母或数字")
    if len(word) != 1 or not word.isalnum():
        raise ValueError("每条录音对应一个字，例如「汪」")
    key = "u-" + uuid4().hex
    data = dict(info, word=word, voice=role, personal=True)
    BANK.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=BANK) as folder:
        tmp = Path(folder)
        sf.write(tmp / "原声.wav", x, sr, "FLOAT")
        (tmp / "标注.json").write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        tmp.rename(BANK / key)
    samples.cache_clear()
    return dict(data, sample=key)


def analyze(x):
    """保留字头和收尾，把最长的一段稳定发声留给长音。"""
    if not ix(0.1) <= len(x) <= ix(3) or not np.isfinite(x).all() or np.max(abs(x)) > 1.01:
        raise ValueError("请截取 0.1 至 3 秒的有效录音")
    y = filt(x, 55)
    level = uniform_filter1d(y * y, ix(0.012))
    if level.max() < 1e-6:
        raise ValueError("选区里没有听得清的声音，试试移动选区或换一段录音")
    active = np.flatnonzero(level > level.max() * 0.002)
    begin = max(0, active[0] / sr - 0.01)
    end = min(len(x) / sr, active[-1] / sr + 0.018)
    f0, t = pw.dio(y, sr, f0_floor=65, f0_ceil=1000)
    f0 = pw.stonemask(y, f0, t, sr)
    voiced = (f0 > 60) & (f0 < 1100) & (t >= begin) & (t <= end)
    edges = np.flatnonzero(np.diff(np.r_[False, voiced, False]))
    info = {"duration": round(len(x) * 1000 / sr), "hz": None, "region": [begin, end]}
    if len(edges):
        a, b = max(edges.reshape(-1, 2), key=lambda pair: pair[1] - pair[0])
        if b - a >= 8:
            inset = (b - a) // 5
            info.update(
                hz=round(float(np.median(f0[a:b])), 1),
                region=[begin, t[a + inset], t[b - 1 - inset], end],
            )
            y = y / (7 * rms(y))
            return info, (t, f0, pw.cheaptrick(y, f0, t, sr), pw.d4c(y, f0, t, sr))
    return info, y


@lru_cache(maxsize=12)
def profile(key):
    x, _ = sf.read(path(key))
    return analyze(x)


def synthesize(profile, pitch, duration, tone=0, curve=()):
    info, data = profile
    if info["hz"] is None:
        # 气声、敲击和部分动物叫声没有可供拉长的元音，保留瞬态并按拍触发。
        begin, end = info["region"]
        rate = 2 ** ((pitch - 65 + tone) / 12)
        positions = ix(begin) + np.arange(ix(duration)) * rate
        y = np.interp(positions, np.arange(len(data)), data, right=0)
        y[positions >= ix(end)] = 0
    else:
        t, f0, sp, ap = data
        begin, a, b, end = info["region"]
        attack = min(duration * 0.34, a - begin)
        tail = min(duration * 0.30, end - b)
        out = np.arange(0, duration + STEP, STEP)
        source = np.interp(out, [0, attack, duration - tail, duration], info["region"])
        pos = source / STEP
        i = np.minimum(pos.astype(int), len(t) - 2)
        w = np.clip(pos - i, 0, 1)[:, None]

        def stretch(frames):
            return frames[i] * (1 - w) + frames[i + 1] * w

        spectrum = stretch(sp)
        if tone:
            bins = np.arange(sp.shape[1]) * 2 ** (-tone / 12)
            j = np.minimum(bins.astype(int), sp.shape[1] - 2)
            frac = np.clip(bins - j, 0, 1)
            spectrum = spectrum[:, j] * (1 - frac) + spectrum[:, j + 1] * frac
        delta = np.interp(out / duration, *zip(*curve)) if curve else 0
        freq = np.where(f0[i] > 0, hz(pitch + delta), 0.0)
        y = pw.synthesize(freq, np.ascontiguousarray(spectrum), stretch(ap), sr)[: ix(duration)]
    times = np.arange(len(y)) / sr
    y *= smooth(times / 0.004) * smooth((duration - times) / min(0.035, duration * 0.2))
    return np.tanh(y * (0.122 / rms(y)))


def preview(profile):
    gap = np.zeros(ix(0.055))
    return np.concatenate(
        [np.r_[synthesize(profile, p, d), gap] for p, d in ((62, 0.28), (65, 0.28), (69, 0.64))]
    )
