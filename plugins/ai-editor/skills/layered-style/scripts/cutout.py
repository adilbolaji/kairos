#!/usr/bin/env python3
"""The speaker cut out of the room: a grey half-size matte video, frame for frame (layers.py matte runs it).

    run.py cutout.py <video> <out.mkv> <first frame> <end frame> <fps> <chair box x0,y0,x1,y1 or ->

The model sees 16 frames before the first so its memory has settled. A chair box (full-size pixels) takes the chair
beside the neck out of the matte: inside it only skin, hair and warm or dark cloth stay.
"""
import subprocess
import sys
from fractions import Fraction
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "lib"))
WARM = 16


def person(crop):
    """1 where the crop (RGB) is the speaker, 0 where it is room or chair, reading in from the right edge."""
    import cv2
    import numpy as np
    e = cv2.GaussianBlur(crop.astype(np.float32), (0, 0), 1)
    warm = np.clip((e[..., 0] - e[..., 2] - 26) / 8, 0, 1)
    warm = np.minimum(warm, cv2.dilate(cv2.erode(warm, np.ones((3, 1))), np.ones((3, 1))))      # an ear stays, a speck does not
    dark = cv2.morphologyEx(np.clip((70 - e.mean(2)) / 12, 0, 1), cv2.MORPH_OPEN, np.ones((5, 5)))
    m = cv2.GaussianBlur(cv2.dilate(np.maximum(warm, dark), np.ones((3, 3))), (0, 0), .8)
    m = np.clip(np.maximum.accumulate(m[:, ::-1], axis=1)[:, ::-1] * 1.3, 0, 1)
    return cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((25, 1)), borderType=cv2.BORDER_REPLICATE)


def main(src, out, first, end, fps, chair):
    import cv2
    import numpy as np
    import onnxruntime as ort
    from ai_editor import models
    cv2.setNumThreads(4)
    o = ort.SessionOptions()
    o.intra_op_num_threads = 4
    net = ort.InferenceSession(str(models.fetch("rvm_mobilenetv3_fp32.onnx")), o, providers=["CPUExecutionProvider"])
    rec, ratio = [np.zeros((1, 1, 1, 1), np.float32)] * 4, np.array([.5], np.float32)
    w0 = max(0, first - WARM)
    rd = subprocess.Popen(["ffmpeg", "-v", "error", "-ss", f"{max(0, (w0 - .5) / float(fps)):.6f}", "-i", src, "-frames:v", str(end - w0), "-fps_mode",
                           "passthrough", "-vf", "scale=540:960:flags=area", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
    tmp = Path(out).with_suffix(".tmp.mkv")
    wr = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "gray", "-s", "540x960", "-r", str(fps), "-i", "-",
                           "-c:v", "ffv1", str(tmp)], stdin=subprocess.PIPE)
    box = [int(v) // 2 for v in chair.split(",")] if chair != "-" else None
    for f in range(w0, end):
        raw = rd.stdout.read(540 * 960 * 3)
        if len(raw) != 540 * 960 * 3:
            sys.exit(f"ERROR: the video ended at frame {f}, before {end}")
        s = np.frombuffer(raw, np.uint8).reshape(960, 540, 3)
        _, al, *rec = net.run(None, {"src": (s.astype(np.float32) / 255).transpose(2, 0, 1)[None], "r1i": rec[0], "r2i": rec[1], "r3i": rec[2],
                                     "r4i": rec[3], "downsample_ratio": ratio})
        if f < first:
            continue
        al = al[0, 0].copy()
        if box:
            x0, y0, x1, y1 = box
            edge = np.clip((x1 - x0 - 1 - np.arange(x1 - x0)) / 16, 0, 1) * np.clip((y1 - y0 - 1 - np.arange(y1 - y0)) / 16, 0, 1)[:, None]
            al[y0:y1, x0:x1] *= 1 - (1 - person(s[y0:y1, x0:x1])) * edge
        wr.stdin.write((al * 255).astype(np.uint8).tobytes())
    wr.stdin.close()
    if wr.wait():
        sys.exit("ERROR: could not write the matte")
    tmp.replace(out)


if __name__ == "__main__":
    if len(sys.argv) != 7:
        sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), Fraction(sys.argv[5]), sys.argv[6])
