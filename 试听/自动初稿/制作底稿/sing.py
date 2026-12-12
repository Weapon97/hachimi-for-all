"""同一个可修改的逐字工程用于自动初稿和局部返工。"""

import numpy as np
import personal
from cast import (
    busadd,
    delay,
    filt,
    glyph,
    ix,
    make,
    name_for,
    phoneme,
    pitchshape,
    regions,
    rms,
    rmsenv,
    roles,
    smooth,
    space,
    tt,
)
from scipy import ndimage


def letter(n):
    for w, c in glyph.items():
        if c == n["word"] and roles[name_for(w, n["pitch"], n["length"])[1]] == n["role"]:
            return w
    raise ValueError(f"{n['role']} 没有可用的「{n['word']}」")


def samples_for(w):
    candidates = {name_for(w, p, d)[0] for p in range(48, 78) for d in (0.15, 0.4)}
    if w == "B":
        candidates.update(("bo#F4", "boG4"))
    return sorted(candidates)


def recordings(n):
    """返回默认采样和可选原声；同一角色同一字可以有多个版本。"""
    if n["role"] in roles.values():
        w = letter(n)
        return name_for(w, n["pitch"], n["length"])[0], samples_for(w)
    candidates = personal.voices().get(n["role"], {}).get(n["word"])
    if not candidates:
        raise ValueError(f"{n['role']} 没有可用的「{n['word']}」")
    return candidates[0], candidates


def edit(plan, changes):
    """按从 1 开始的字序定位。只改指定的字；其他起点不随时长顺延。"""
    for change in changes:
        idx = change["index"]
        if not 1 <= idx <= len(plan["notes"]):
            raise ValueError(f"找不到第 {idx} 个字")
        n = plan["notes"][idx - 1]
        if n["word"] != change["was"]:
            raise ValueError(f"第 {idx} 字与修改前不符，请核对工程")
        opts = change["set"]
        unknown = set(opts) - {
            "word",
            "role",
            "length",
            "pitch",
            "tone",
            "start",
            "gain",
            "sample",
            "curve",
        }
        if unknown:
            raise ValueError(f"无法修改这些参数：{unknown}")
        n.update(opts)
        default, candidates = recordings(n)
        if {"word", "role"} & opts.keys() and "sample" not in opts:
            n["sample"] = default
        if n["sample"] not in candidates:
            raise ValueError(f"「{n['word']}」没有这条采样，请重新选择原声")
        if (
            n["length"] < 0.08
            or n["start"] < 0
            or not 30 <= n["pitch"] <= 95
            or not -12 <= n["tone"] <= 12
        ):
            raise ValueError(f"第 {idx} 字的时长、起点、音高或音色超出范围")
    for a, b in zip(plan["notes"], plan["notes"][1:]):
        if a["start"] + a["length"] > b["start"] + 0.0001:
            raise ValueError(f"「{a['word']}」挤到了后面的「{b['word']}」，请缩短或同时移动后一字")


def make_note(n):
    p = n["pitch"]
    d = n["length"]
    curve = tuple(tuple(q) for q in n.get("curve", ()))
    if n["role"] not in roles.values():
        profile = personal.profile(n["sample"])
        return personal.synthesize(profile, p, d, n["tone"], curve), 0
    w = letter(n)
    name, role = name_for(w, p, d)
    if n["tone"] == 0 and n["sample"] == name:
        return phoneme(w, p, d, curve)[2:]
    if n["sample"] not in regions:
        raise ValueError("这条采样还没有合用的延音区间：" + n["sample"])
    y, lead = make(n["sample"], p, d, role, "w", skew=n["tone"])
    y *= 0.114 / rms(y)
    if curve:
        y = pitchshape(y, lead, d, curve)
    return y, lead


def sing(plan, bed, *, offset=0):
    dry = np.zeros_like(bed)
    wide = np.zeros_like(bed)
    notes = plan["notes"]
    for n in notes:
        y, pre = make_note(n)
        w = letter(n) if n["role"] in roles.values() else None
        role = name_for(w, n["pitch"], n["length"])[1] if w else "tag"
        vol = {"cat": 1.0, "dog": 1.073, "chick": 0.907, "tag": 1.0}[role] * n["gain"]
        vol *= {"h": 0.975, "j": 0.945, "m": 1.0, "B": 1.016, "x": 0.92, "y": 0.96}.get(w, 1.0)
        if n["pitch"] > 71:
            vol *= 0.93
        pan = {"cat": -0.018, "dog": 0.098, "chick": -0.115, "tag": 0}[role]
        dur = n["length"]
        t = n["start"] - pre
        env = 1 - 0.145 * smooth((tt(len(y)) - pre - 0.038) / max(0.08, dur - 0.03))
        y = y * env
        busadd(dry, t, y, vol, pan, offset=offset)
        if n["tail"] or dur > 0.35:
            for side in (-1, 1):
                yr = np.interp(np.arange(len(y)) * (1 + side * 0.005), np.arange(len(y)), y)
                busadd(wide, t + 0.023 + side * 0.005, yr, vol * 0.178, side * 0.81, offset=offset)
    beat = plan["beat"]
    body = np.tanh((dry + wide) * 1.45) * 0.78
    body -= 0.128 * filt(body, (2310, 5320), "bandpass")
    direct = body + delay(body, [(0.021, 0.061, 0.64), (0.035, 0.067, -0.75)])
    wet = direct + space(body, 148, 0.024, beat * 1.91) * 0.182
    wet += delay(body, [(0.75 * beat, 0.114, -0.48), (1.5 * beat, 0.065, 0.48)])
    gate = ndimage.uniform_filter1d(np.minimum(1, rmsenv(dry) / 0.096), ix(0.089))[:, None]
    b = filt(bed, 27)
    # 用伴奏的常态电平确定声乐位置，避免低音强的曲子把人声压没。
    ref = plan.get("bed_level")
    if ref is None:
        ref = bed_level(b)
    b -= gate * 0.176 * filt(b, [410, 3700], "bandpass")
    b *= 0.151 / ref
    z = b + 0.828 * wet
    pk = np.max(abs(z), axis=1)
    g = np.minimum(1, 0.824 / np.maximum(0.1, ndimage.maximum_filter1d(pk, ix(0.04))))
    z *= ndimage.uniform_filter1d(g, ix(0.015))[:, None]
    t = tt(len(z))
    edge = (smooth(t / 0.075) * smooth((t[-1] - t) / 0.164))[:, None]
    return z * edge, dry


def bed_level(filtered):
    return float(np.percentile(rmsenv(filtered)[::441], 66))
