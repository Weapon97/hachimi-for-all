"""同一套规则将可发声的音符分句，再按现有音源分配台词。"""

import numpy as np
import pyworld as pw
from cast import filt, glyph, name_for, roles, sr
from scipy import ndimage, signal

# 同一角色内只使用有对应原声的字。两字的称呼和整句均可分配。
PATTERNS = {
    "cat": ("MB", "hjm", "axg", "MBMB", "hjmMB", "MBhjm", "hjmhjm", "hjmaxg", "MBMBhjm", "hjmMBMB"),
    "chick": ("DO", "DOJ", "DODO", "DODOJ", "DOJDOJ", "DOJccef"),
    "dog": ("du", "dui", "dudu", "dutny", "dudui", "duidui", "dudutny"),
}


def drum_period(bed):
    env = []
    for l, h in [(45, 145), (3900, 12500)]:
        y = filt(bed.mean(axis=1), (l, h), "bandpass")
        amp = np.sqrt(np.mean(y[: len(y) // 147 * 147].reshape(-1, 147) ** 2, axis=1))
        energy = np.log(0.008 + ndimage.gaussian_filter1d(amp, 1.5))
        onset = np.maximum(0, np.diff(energy))
        onset -= onset.mean()
        c = signal.correlate(onset, onset, method="fft")[len(onset) - 1 :]
        env.append(c / c[0])
    c = ndimage.gaussian_filter1d(np.mean(env, axis=0), 1.1)
    periods = np.arange(105, 237, 0.1)
    beat = max(
        periods, key=lambda p: sum(np.interp(p * n, np.arange(len(c)), c) / n**0.54 for n in range(1, 7))
    )
    return float(beat / 300)


def events(found, vox, beat):
    rms10 = np.sqrt(np.mean(vox[: len(vox) // 441 * 441].reshape(-1, 441) ** 2, axis=1))
    env = ndimage.gaussian_filter1d(rms10, 1.05)
    ref = np.percentile(env, 90)
    notes = []
    for a, b, p in found:
        start = round(100 * a)
        u = env[start : round(100 * b)]
        if b - a < 0.107 or not len(u) or u.max() < ref * 0.225 or np.percentile(u, 75) < ref * 0.19:
            continue
        hit = np.flatnonzero(u > max(ref * 0.185, u.max() * 0.235))
        if len(hit) < 7:
            continue
        a += min(0.08, hit[0] * 0.01)
        b = min(b, (start + hit[-1] + 5) / 100)
        if b - a < 0.104:
            continue
        # 同一拍里有两个明显的发声峰，且中间几乎静音时，才拆开。
        cuts = []
        if 0.78 * beat < b - a < 1.35 * beat:
            mid = round((a + b) * 50)
            window = round((b - a) * 15)
            trough = mid - window + np.argmin(env[mid - window : mid + window])
            if (
                env[trough] < ref * 0.145
                and min(env[round(100 * a) : trough].max(), env[trough : round(100 * b)].max())
                > ref * 0.48
            ):
                cuts = [trough / 100]
        for l, r in zip([a] + cuts, cuts + [b]):
            notes.append((round(float(l), 3), round(float(r), 3), float(p)))
    return repeated_attacks(notes, env, ref, beat)


def repeated_attacks(notes, env, ref, beat):
    # 连续同音的短句中，模型有时漏一个起音；只在能量也有独立峰时补。
    recovered = []
    for n in notes:
        a, b, p = n
        if recovered:
            t, end, q = recovered[-1]
            context = (
                len(recovered) > 1
                and abs(recovered[-2][2] - q) < 0.65
                or sum(abs(s[2] - q) < 0.65 and a < s[0] < a + beat * 1.7 for s in notes) >= 2
            )
            if context and abs(p - q) < 0.7 and abs(a - t - beat) < 0.08 and end < t + 0.68 * beat:
                l = round(100 * (t + 0.40 * beat))
                r = round(100 * (t + 0.76 * beat))
                peak = l + np.argmax(env[l:r])
                if (
                    env[peak] > 0.32 * ref
                    and min(env[l : peak + 1]) < env[peak] * 0.62
                    and min(env[peak : round(a * 100)]) < env[peak] * 0.54
                ):
                    recovered.append((round(t + 0.5 * beat, 3), round(a - 0.036, 3), p))
        recovered.append(n)
    return recovered


def repeated_trio(run, beat):
    if len(run) != 6:
        return False
    if abs(np.median([b[2] - a[2] for a, b in zip(run[:3], run[3:])])) > 6:
        return False
    gaps = [b[0] - a[0] for a, b in zip(run[:3], run[3:])]
    return max(gaps) - min(gaps) < beat * 0.28 and all(
        abs((a[2] - b[2] + 6) % 12 - 6) < 0.62 for a, b in zip(run[:3], run[3:])
    )


def phrases(notes, beat):
    # 除了换气和拖腔，优先保留节奏和音高都重复的短句。
    count = len(notes)
    best = [(0, [])]
    for end in range(1, count + 1):
        opts = []
        for n in (2, 3, 4, 5, 6, 7):
            start = end - n
            if start < 0 or not np.isfinite(best[start][0]):
                continue
            run = notes[start:end]
            spaces = [r[0] - l[1] for l, r in zip(run, run[1:])]
            dur = [z - a for a, z, p in run]
            span = (run[-1][1] - run[0][0]) / beat
            pause = notes[end][0] - run[-1][1] if end < count else 0.6
            cost = 1.12 + 0.11 * (span - 3.35) ** 2
            cost += sum(max(0, t - 0.115) * 6 for t in spaces)
            cost += sum(max(0, t / beat - 0.81) * 0.97 for t in dur[:-1])
            cost += {2: 0.48, 4: 0.19, 6: 0.08, 7: 0.24}.get(n, 0)
            if n == 3 and max(z[2] for z in run) - min(z[2] for z in run) > 3:
                cost -= 0.33
            if repeated_trio(run, beat):
                cost -= 3.5
            if end < count and abs(run[-1][2] - notes[end][2]) > 7:
                cost -= 0.65
            cost -= min(0.65, pause) * 2.7 + min(0.75, max(0, dur[-1] / beat - 0.48)) * 0.78
            opts.append((best[start][0] + cost, best[start][1] + [run]))
        best.append(min(opts, key=lambda x: x[0]) if opts else (np.inf, []))
    return best[-1][1]


def register(phrase, role):
    # 同时考虑声线的舒适音域与上下字之间的跳进。
    center = {"cat": 67, "chick": 69, "dog": 55}[role]
    orig = [round(n[2]) for n in phrase]
    low, high = (48, 64) if role == "dog" else (60, 76)
    shift = 12 * round((center - np.median(orig)) / 12)
    paths = [(0, [])]
    for p in orig:
        new = []
        for pitch in range(low + (p - low) % 12, high + 1, 12):
            penalty = 0.014 * (pitch - center) ** 2 + 0.46 * abs(pitch - p - shift) / 12

            def cost(q):
                prev, path = q
                interval = abs(pitch - path[-1]) if path else 0
                return prev + penalty + 0.025 * interval + 0.31 * max(0, interval - 7)

            score, path = min(paths, key=cost)
            new.append((cost((score, path)), path + [pitch]))
        paths = new
    return min(paths, key=lambda x: x[0])[1]


def assign(phrases):
    cycle = ("cat", "cat", "chick", "dog", "cat", "chick", "cat", "dog")
    result = []
    uses = {}
    last_low = False
    for j, run in enumerate(phrases):
        role = cycle[j % len(cycle)]
        # 原唱转为低声回答时，让低声线连续唱完。
        if (
            j
            and np.median([n[2] for n in run]) < 60
            and (last_low or np.median([n[2] for n in phrases[j - 1]]) > 63)
        ):
            role = "dog"
        last_low = (
            role == "dog"
            and np.median([n[2] for n in run]) < 60
            and len(set(round(n[2]) for n in run)) > 2
        )
        options = [s for s in PATTERNS[role] if len(s) == len(run)]
        key = (role, len(run))
        words = options[uses.get(key, 0) % len(options)]
        uses[key] = uses.get(key, 0) + 1
        pitches = register(run, role)
        if len(run) == 6 and all((x - y) % 12 == 0 for x, y in zip(pitches[:3], pitches[3:])):
            words = next(s for s in PATTERNS[role] if len(s) == 3) * 2
        for (a, b, p), w, m in zip(run, words, pitches):
            result.append((j + 1, a, b, p, w, m))
    return result


def arrange_passages(notes, beat):
    # 等音高、等间隔的密集连唱独立成句，不和前面的低声答句拼接。
    runs = []
    i = 0
    while i < len(notes):
        j = i + 1
        while (
            j < len(notes)
            and abs(notes[j][2] - notes[i][2]) < 0.72
            and abs(notes[j][0] - notes[j - 1][0] - 0.5 * beat) < 0.075
        ):
            j += 1
        if j - i >= 7:
            runs.append((i, j))
        i = j
    seq = []
    first = 0
    for idx, (a, b) in enumerate(runs + [(len(notes), len(notes))]):
        offset = seq[-1][0] if seq else 0
        regular = notes[first:a]
        if len(regular) == 1:
            t, e, p = regular[0]
            # 紧接连唱的短下滑算前一字的尾巴，不再起一个字头。
            if seq and t - seq[-1][2] < 0.055 and e - t < 0.42 * beat and 0 < seq[-1][3] - p < 6:
                group, st, _, pitch, w, m = seq[-1]
                seq[-1] = (group, st, e, pitch, w, m)
            else:
                seq.append((offset + 1, t, e, p, "h", register(regular, "cat")[0]))
        elif regular:
            seq.extend(
                (offset + j, t, e, p, w, m) for j, t, e, p, w, m in assign(phrases(regular, beat))
            )
        if a == b:
            break
        fast = notes[a:b]
        role = "cat" if idx % 2 == 0 else "chick"
        pattern = "hjm" if role == "cat" else "DOJ"
        words = ""
        size = len(fast)
        while size:
            count = size if size < 7 else size // 2 if size < 11 else 6
            words += pattern[0] * max(0, count - 3) + pattern[-min(3, count) :]
            size -= count
        group = seq[-1][0] + 1 if seq else 1
        for (a1, b1, p), m, w in zip(fast, register(fast, role), words):
            seq.append((group, a1, b1, p, w, m))
        first = b
    return seq


def inflections(vox, rows):
    # 只复制可信的局部滑音，防止和声被识别为远距离跳音。
    mono = signal.resample_poly(vox.astype("float64"), 1, 3)
    f, t = pw.dio(mono, sr // 3, f0_floor=90, f0_ceil=820, frame_period=5, allowed_range=0.14)
    pitch = 69 + 12 * np.log2(np.maximum(1, f) / 440)
    for row in rows:
        if row["length"] < 0.24:
            continue
        u = (t - row["start"]) / row["length"]
        delta = (pitch - row["pitch"] + 6) % 12 - 6
        keep = (u >= 0) & (u < 1) & (f > 0) & (abs(delta) < 2.56)
        if keep.sum() * 0.005 < row["length"] * 0.55:
            continue
        points = np.linspace(0, 1, 12)
        vals = np.interp(points, u[keep], ndimage.median_filter(delta[keep], size=5))
        vals = ndimage.gaussian_filter1d(vals, 0.63)
        vals = np.clip(vals - np.median(vals[3:8]), -1.95, 1.95) * 0.77
        if np.ptp(vals) > 0.28:
            row["curve"] = [[round(float(x), 3), round(float(y), 3)] for x, y in zip(points, vals)]


def score(found, vox, bed):
    beat = drum_period(bed)
    notes = events(found, vox, beat)
    ordered = arrange_passages(notes, beat)
    if not ordered:
        raise ValueError("未取得可编排的主唱乐句")
    rows = []
    for i, (j, a, b, p, w, m) in enumerate(ordered):
        next_a = ordered[i + 1][1] if i + 1 < len(ordered) else len(bed) / sr
        last = i + 1 == len(ordered) or ordered[i + 1][0] != j
        duration = min(b - a, next_a - a)
        d = max(0.092, duration - min(0.069, duration * 0.16))
        sample, role = name_for(w, m, d)
        rows.append(
            dict(
                phrase=j,
                start=round(a + 0.014, 4),
                length=round(d, 4),
                word=glyph[w],
                role=roles[role],
                sample=sample,
                pitch=m,
                source_pitch=p,
                gain=1.0,
                tone=0.0,
                tail=last,
            )
        )
    inflections(vox, rows)
    return {"beat": round(beat, 6), "notes": rows}
