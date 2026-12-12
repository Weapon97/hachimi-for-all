"""从分离出的歌声推断音符，输入中不含歌词、谱面或人工落字点。"""

import json
from pathlib import Path

import numpy as np
import onnxruntime as ort


class Game:
    def __init__(self, root):
        root = Path(root)
        self.config = json.loads((root / "config.json").read_text(encoding="utf-8"))
        # GAME 的分段器含 RandomUniformLike；在创建会话前固定初始采样。
        ort.set_seed(7)
        opts = ort.SessionOptions()
        opts.intra_op_num_threads = 5
        self.modules = {
            key: ort.InferenceSession(
                str(root / f"{key}.onnx"), opts, providers=["CPUExecutionProvider"]
            )
            for key in ["encoder", "segmenter", "bd2dur", "estimator"]
        }

    def predict(self, waveform, language):
        dur = len(waveform) / self.config["samplerate"]
        data = dict(waveform=waveform[None].astype("float32"), duration=np.array([dur], "float32"))
        seg, est, valid = self.modules["encoder"].run(None, data)
        params = dict(
            x_seg=seg,
            maskT=valid,
            language=np.array([self.config["languages"][language]], "int64"),
            known_boundaries=np.zeros_like(valid),
            threshold=np.array(0.2, "float32"),
            radius=np.array(2, "int64"),
        )
        cuts = np.zeros_like(valid)
        for k in range(8):
            (cuts,) = self.modules["segmenter"].run(
                None, dict(**params, prev_boundaries=cuts, t=np.array([k / 8], "float32"))
            )
        inputs = dict(boundaries=cuts, maskT=valid)
        durations, notes = self.modules["bd2dur"].run(None, inputs)
        voiced, pitch = self.modules["estimator"].run(
            None, dict(**inputs, x_est=est, maskN=notes, threshold=np.array(0.2, "float32"))
        )
        time = 0.0
        result = []
        for d, active, p in zip(durations[0], voiced[0], pitch[0]):
            end = time + float(d)
            if active:
                result.append((round(time, 3), round(end, 3), round(float(p), 3)))
            time = end
        return result


def melody(model, vocals, language, on_window=None):
    # 窗口两侧提供上下文，仅保留中间的预测；缝隙两侧只取一次。
    sr = model.config["samplerate"]
    limit = len(vocals) / sr
    found = []
    starts = np.arange(0, limit, 10.0)
    for index, start in enumerate(starts, 1):
        lo = max(0, start - 2.5)
        hi = min(limit, start + 12.5)
        clip = vocals[round(lo * sr) : round(hi * sr)]
        for onset, end, note in model.predict(clip, language):
            center = (onset + end) / 2 + lo
            if start <= center < start + 10:
                found.append([round(onset + lo, 3), round(end + lo, 3), note])
        if on_window:
            on_window(index, len(starts))
    return found
