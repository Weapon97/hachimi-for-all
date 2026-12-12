"""本地工程：初稿只读，保存修改过的句子和可撤销的编辑记录。"""

import copy
import json
import math
import os
import re
import subprocess
import sys
import tempfile
from functools import lru_cache
from itertools import groupby
from pathlib import Path
from threading import Lock, RLock
from uuid import uuid4

import numpy as np
import soundfile as sf
from storage import DATA, FROZEN, ROOT

DEMOS = DATA / "试听" / "自动初稿"
LOCAL = DATA / "本地制作" / "工作台"
# 底稿单独运行时仍默认读取仓库内的素材。工作台只从代码目录载入模块。
os.environ["HACHIMI_DATA_DIR"] = str(DATA)
if not FROZEN:
    sys.path.insert(0, str(ROOT / "试听/自动初稿/制作底稿"))

# trial 先设置生日快乐、中英文双曲两个底稿的模块路径。
import trial

# isort: split
import personal
import sing
import vocal
from arrange import PATTERNS
from cast import glyph, name_for, roles

EXAMPLES = {
    "fire": ("火力全开", "火力全开", "王力宏"),
    "poker": ("PokerFace", "Poker Face", "Lady Gaga"),
}
MODEL = trial.CACHE / "GAME-1.0.3-medium-onnx"
STATE_LOCK = RLock()
AUDIO_LOCK = Lock()
IMPORT_LOCK = Lock()
FIELDS = {"length", "start", "tone", "pitch", "gain", "sample", "role", "word"}


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write(path, data):
    path.parent.mkdir(exist_ok=True, parents=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False), encoding="utf-8")
    tmp.replace(path)


def groups(plan):
    return {str(p): list(g) for p, g in groupby(plan["notes"], lambda n: n["phrase"])}


def catalog(*, classic=True):
    choices = {}
    presets = {}
    if classic:
        choices = {role: {} for role in roles.values()}
        for key, char in glyph.items():
            role = roles[name_for(key, 65, 0.25)[1]]
            choices[role][char] = sing.samples_for(key)
        presets = {
            roles[k]: ["".join(glyph[c] for c in s) for s in patterns]
            for k, patterns in PATTERNS.items()
        }
        presets["拼字"] = ["火力全开"]
    custom = personal.voices()
    for role, words in custom.items():
        presets[role] = ["".join(words)[:24]]
    return {"voices": {**choices, **custom}, "presets": presets, "personal": list(custom)}


def custom_voice(role):
    words = personal.voices().get(role)
    if not words:
        raise ValueError("请先在音源库添加这个角色的录音")
    return [{"word": word, "role": role, "sample": keys[0]} for word, keys in words.items()]


@lru_cache(maxsize=48)
def waveform(path):
    x, rate = sf.read(path, dtype="float32")
    block = max(1, len(x) // 900)
    bars = x[: block * 900].reshape(900, -1)
    amp = np.sqrt(np.mean(bars**2, axis=1))
    amp = np.minimum(1, amp / max(0.001, np.percentile(amp, 99)))
    return {"duration": len(x) / rate, "wave": np.round(amp, 3).tolist()}


def song_list():
    ids = list(EXAMPLES)
    if LOCAL.is_dir():
        ids += [p.name for p in LOCAL.iterdir() if (p / "歌曲.json").is_file()]
    result = []
    for key in ids:
        try:
            project = Project(key)
        except FileNotFoundError:
            continue
        result.append(project.summary())
    return sorted(result, key=lambda item: -item["saved"])


def title(value):
    if not isinstance(value, str) or not value.strip() or len(value) > 80:
        raise ValueError("请填写 1 至 80 个字的工程名称")
    return value.strip()


def adapted_line(notes, words):
    """保留原句范围；加字时先拆最长的音，减字时沿用相邻音的旋律。"""
    if not 1 <= len(words) <= 24:
        raise ValueError("每句可放 1 到 24 个字")
    slots = copy.deepcopy(notes)
    while len(slots) < len(words):
        i = max(range(len(slots)), key=lambda j: slots[j]["length"])
        a = slots[i]
        if a["length"] < 0.205:
            raise ValueError("这句已经唱得很快了，少放一个字试试")
        b = a.copy()
        a["length"] = b["length"] = round((a["length"] - 0.015) / 2, 4)
        b["start"] = round(a["start"] + a["length"] + 0.015, 4)
        a.pop("curve", None)
        b.pop("curve", None)
        slots.insert(i + 1, b)
    # 句尾的长音优先留在最后一个字上。
    cuts = [round(i * len(slots) / len(words)) for i in range(len(words) + 1)]
    result = []
    for j, token in enumerate(words):
        part = slots[cuts[j] : cuts[j + 1]]
        note = part[0]
        role, word = token["role"], token["word"]
        if len(part) > 1:
            duration = part[-1]["start"] + part[-1]["length"] - note["start"]
            points = []
            for old in part:
                t = (old["start"] - note["start"]) / duration
                offset = (old["pitch"] - note["pitch"] + 6) % 12 - 6
                points.extend([[t, offset], [t + old["length"] * 0.88 / duration, offset]])
            note.update(length=round(duration, 4), curve=points)
        if note["word"] != word or note["role"] != role:
            if role == "大狗" and note["role"] != role and note["pitch"] >= 60:
                note["pitch"] -= 12
            if role != "大狗" and note["role"] == "大狗" and note["pitch"] < 60:
                note["pitch"] += 12
            note.update(word=word, role=role)
            note["sample"] = sing.recordings(note)[0]
        note["tail"] = j == len(words) - 1
        result.append(note)
    return result


class Conflict(ValueError):
    pass


class Project:
    def __init__(self, key):
        if key not in EXAMPLES and not re.fullmatch("[0-9a-f]{32}", key):
            raise FileNotFoundError
        self.key = key
        self.home = LOCAL / key
        if key in EXAMPLES:
            folder, name, self.artist = EXAMPLES[key]
            self.base = DEMOS / folder
        else:
            self.base = self.home / "初稿"
            name = read(self.home / "歌曲.json")["name"]
            self.artist = ""
        if not (self.base / "伴奏.wav").is_file():
            raise FileNotFoundError
        self.original = read(self.base / "工程.json")
        self.lines = groups(self.original)
        self.path = self.home / "工作记录.json"
        self.state = (
            read(self.path)
            if self.path.exists()
            else {
                "version": 0,
                "undo": [],
                "redo": [],
                "current": {"title": name, "locks": [], "lines": {}},
            }
        )

    @property
    def current(self):
        return self.state["current"]

    def summary(self):
        ts = self.path if self.path.is_file() else self.home / "歌曲.json"
        return {
            "id": self.key,
            "name": self.current["title"],
            "artist": self.artist,
            "saved": ts.stat().st_mtime if ts.exists() else 0,
        }

    def plan(self, current=None):
        track = current if current is not None else self.current
        notes = [n for k, line in self.lines.items() for n in track["lines"].get(k, line)]
        return dict(self.original, notes=notes)

    def view(self):
        return dict(
            self.summary(),
            **waveform(self.base / "混音.wav"),
            plan=self.plan(),
            original=self.original["notes"],
            version=self.state["version"],
            locks=self.current["locks"],
            changed=list(self.current["lines"]),
            undo=bool(self.state["undo"]),
            redo=bool(self.state["redo"]),
        )

    def apply(self, data):
        if data["version"] != self.state["version"]:
            raise Conflict("工程在另一个窗口中已更新，请刷新后继续")
        op = data["op"]
        state = self.state
        old = self.current
        new = copy.deepcopy(old)
        if op in ("undo", "redo"):
            if not state[op]:
                raise ValueError("没有更多记录")
            state["redo" if op == "undo" else "undo"].append(old)
            new = state[op].pop()
        else:
            if op == "rename":
                new["title"] = title(data["title"])
            else:
                self.change_line(new, data)
            if new == old:
                return self.view()
            state["undo"] = state["undo"][-39:] + [old]
            state["redo"] = []
        state.update(current=new, version=state["version"] + 1)
        write(self.path, state)
        return self.view()

    def change_line(self, new, data):
        k, op = str(data["line"]), data["op"]
        if k not in self.lines:
            raise ValueError("没有这句台词")
        locks = new["locks"]
        if op == "lock":
            locks.remove(k) if k in locks else locks.append(k)
            return
        if k in locks:
            raise ValueError("这句已锁定，请先解锁")
        notes = copy.deepcopy(new["lines"].get(k, self.lines[k]))
        if op == "restore":
            notes = copy.deepcopy(self.lines[k])
        elif op == "replace":
            notes = adapted_line(notes, data["words"])
        elif op == "edit":
            changes = []
            for item in data["items"]:
                i, options = item["at"], item["set"]
                if type(i) is not int or not 0 <= i < len(notes) or not options.keys() <= FIELDS:
                    raise ValueError("请重新选择要改的字")
                for field, value in options.items():
                    if field in {"sample", "role", "word"}:
                        if not isinstance(value, str):
                            raise ValueError("请选择可用的字和声线")
                    elif type(value) not in (int, float) or not math.isfinite(value):
                        raise ValueError("请输入有效的调音数值")
                if not 0 <= options.get("gain", 1) <= 2:
                    raise ValueError("音量范围为 0 至 200%")
                changes.append({"index": i + 1, "was": notes[i]["word"], "set": options})
            sing.edit({"notes": notes}, changes)
        else:
            raise ValueError("未知编辑操作")
        if notes == self.lines[k]:
            new["lines"].pop(k, None)
        else:
            new["lines"][k] = notes
        plan = self.plan(new)
        sing.edit(plan, [])
        last = plan["notes"][-1]
        if last["start"] + last["length"] > waveform(self.base / "混音.wav")["duration"] + 0.001:
            raise ValueError("尾音超过伴奏长度，请稍微收短")

    def audio(self, track):
        if track == "bed":
            return self.base / "伴奏.wav"
        if track == "draft":
            return self.base / "混音.wav"
        if track == "source" and (self.base / "原曲.wav").is_file():
            return self.base / "原曲.wav"
        if track not in ("mix", "dry", "source", "mp3"):
            raise FileNotFoundError
        if not self.current["lines"]:
            if track == "mp3":
                return self.base / "自动初稿.mp3"
            if track in ("mix", "dry"):
                return self.base / ("混音.wav" if track == "mix" else "干声.wav")
        cache = self.home / ".cache"
        cache.mkdir(exist_ok=True, parents=True)
        if track == "source":
            output = cache / "原唱.wav"
            if not output.exists():
                bed = sf.read(self.base / "伴奏.wav")[0]
                vox = sf.read(self.base / "分离原唱.wav")[0]
                sf.write(output, np.clip(bed + vox, -1, 1), vocal.sr, "PCM_24")
            return output
        rev = str(self.state["version"])
        mix = cache / (rev + "-mix.wav")
        dry = cache / (rev + "-dry.wav")
        output = cache / (rev + ".mp3")
        if not mix.exists() or not dry.exists():
            bed = sf.read(self.base / "伴奏.wav", dtype="float32")[0]
            original = {
                "notes": self.original["notes"],
                "mix": self.base / "混音.wav",
                "dry": self.base / "干声.wav",
            }
            with tempfile.TemporaryDirectory(dir=cache) as staging:
                tmp = Path(staging)
                trial.render(self.plan(), bed, tmp / mix.name, tmp / dry.name, original=original)
                (tmp / dry.name).replace(dry)
                (tmp / mix.name).replace(mix)
            for file in cache.iterdir():
                if file not in (mix, dry) and re.fullmatch(r"\d+(?:-(?:mix|dry)\.wav|\.mp3)", file.name):
                    try:
                        file.unlink()
                    except PermissionError:
                        # Windows 上播放器仍可能占用上一版音频，下次渲染再清理。
                        if sys.platform != "win32":
                            raise
        if track == "mp3" and not output.exists():
            gain = trial.loudness_gain(mix)
            trial.ffmpeg(
                [
                    "-nostdin",
                    "-v",
                    "error",
                    "-i",
                    str(mix),
                    "-af",
                    f"volume={gain}dB",
                    "-b:a",
                    "256k",
                    str(output),
                ],
                check=True,
            )
        return {"mp3": output, "dry": dry, "mix": mix}[track]


def decode_voice(source, target):
    """在本机统一解码，包括浏览器不一定能直接播放的 M4A。"""
    try:
        trial.ffmpeg(
            [
                "-nostdin",
                "-v",
                "error",
                "-protocol_whitelist",
                "file",
                "-format_whitelist",
                "wav,mp3,mov,flac,aac",
                "-i",
                str(source),
                "-t",
                "181",
                "-vn",
                "-ac",
                "1",
                "-ar",
                str(vocal.sr),
                "-c:a",
                "pcm_s16le",
                str(target),
            ],
            capture_output=True,
            check=True,
            timeout=35,
        )
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as exc:
        raise ValueError("读不出录音，请换用 WAV、MP3、M4A 或 FLAC 文件") from exc
    duration = sf.info(target).duration
    if not 0.1 <= duration <= 180:
        raise ValueError("请选 0.1 秒至 3 分钟的录音，再从里面截取一个字")


def create(source, name, lang, start, end, notify, on_window=None, *, voice=None):
    if lang not in ("zh", "en"):
        raise ValueError("请选择中文或英文原唱")
    if end is not None and not (0 <= start < end and math.isfinite(end) and end - start >= 3):
        raise ValueError("请在歌曲范围内截取至少 3 秒")
    # 整首解码到文件末尾，不使用浏览器估算或取整后的时长。
    seek = [] if end is None else ["-ss", str(start)]
    length = [] if end is None else ["-t", str(end - start)]
    if not (MODEL / "config.json").exists():
        raise ValueError("缺少 GAME 模型，请按 README 安装后重试")
    key = uuid4().hex
    dest = LOCAL / key
    with tempfile.TemporaryDirectory(dir=LOCAL) as folder:
        tmp = Path(folder)
        clip = tmp / "原曲.wav"
        trial.ffmpeg(
            [
                "-nostdin",
                "-v",
                "error",
                "-protocol_whitelist",
                "file",
                "-format_whitelist",
                "wav,mp3,mov,ogg,flac,aac,aiff,matroska,webm",
                *seek,
                "-i",
                str(source),
                *length,
                "-vn",
                "-ar",
                "44100",
                "-ac",
                "2",
                "-c:a",
                "pcm_f32le",
                str(clip),
            ],
            check=True,
            capture_output=True,
        )
        duration = sf.info(clip).duration
        if duration < 2.99:
            raise ValueError("歌曲或选中的片段需要至少 3 秒")
        base = tmp / "初稿"
        trial.generate(clip, lang, 0, duration, base, MODEL, notify, on_window, voice=voice)
        clip.rename(base / "原曲.wav")
        plan = read(base / "工程.json")
        plan["source"].update(file=name, start=start, end=start + duration)
        write(base / "工程.json", plan)
        write(tmp / "歌曲.json", {"name": title(Path(name).stem[:80])})
        tmp.rename(dest)
    return key
