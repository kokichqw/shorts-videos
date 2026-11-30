"""Shared frame rules, writer and sound for every format.

Frame rules (the channel owner's requirements):
  1080x1920, 30 fps; everything centred in the frame; two contestants left and right;
  nothing important in the bottom 25% (Shorts/Reels caption) or near the edges;
  question on top, result card at the end, then a crossfade back to the first frame (loop).
"""
import math, subprocess, wave
import numpy as np
from PIL import Image, ImageDraw, ImageFont

OW, OH, FPS = 1080, 1920, 30
CX = OW // 2
SAFE_TOP, SAFE_BOTTOM = 160, 1440           # keep content between these
COL_W = 430                                  # width of one contestant column
COL_X = {"L": CX - 15 - COL_W, "R": CX + 15}  # columns are symmetric around the centre
BG = (13, 17, 30); PANEL = (22, 28, 46)
WHITE = (240, 244, 255); GREY = (140, 150, 175)
PALETTES = [((255, 138, 61), (61, 214, 255)), ((255, 92, 160), (140, 235, 90)),
            ((255, 205, 60), (170, 120, 255)), ((255, 85, 85), (60, 220, 190)),
            ((90, 170, 255), (255, 150, 60))]
FONT = "/usr/share/fonts/opentype/inter/"
_fc = {}


def F(size, bold=True):
    key = (size, bold)
    if key not in _fc:
        _fc[key] = ImageFont.truetype(FONT + ("Inter-Black.otf" if bold else "Inter-ExtraBold.otf"), size)
    return _fc[key]


def text(d, xy, s, size, fill, anchor="mm", bold=True):
    d.text(xy, s, font=F(size, bold), fill=fill, anchor=anchor)


def fit_text(d, xy, s, max_w, size, fill, anchor="mm", bold=True, min_size=20):
    while size > min_size and d.textlength(s, font=F(size, bold)) > max_w:
        size -= 2
    text(d, xy, s, size, fill, anchor, bold)


def mix(c, k, base=BG):
    k = max(0.0, min(1.0, k))
    return tuple(int(base[i] + (c[i] - base[i]) * k) for i in range(3))


def canvas():
    img = Image.new("RGB", (OW, OH), BG)
    return img, ImageDraw.Draw(img)


def header(d, question, sub=None):
    fit_text(d, (CX, 205), question, 900, 52, WHITE)
    if sub:
        fit_text(d, (CX, 268), sub, 900, 30, GREY, bold=False)


def result_card(base, k, lines):
    """lines: list of (text, size, colour, bold). Fades the frame and draws the card."""
    img = Image.blend(base, Image.new("RGB", (OW, OH), BG), 0.9 * min(1, k))
    if k < 0.6:
        return img
    d = ImageDraw.Draw(img)
    total = sum(int(s * 1.35) for _, s, _, _ in lines)
    y = 820 - total / 2
    for s, size, col, bold in lines:
        h = int(size * 1.35)
        fit_text(d, (CX, y + h / 2), s, 900, size, col, bold=bold)
        y += h
    return img


class Writer:
    """Pipe frames to ffmpeg; collects sound events; adds result card + loop at the end."""

    def __init__(self, path, preview=None):
        self.path, self.preview, self.fr, self.events = path, preview, 0, []
        self.first = None
        self.proc = None
        if path:
            self.proc = subprocess.Popen(
                ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                 "-s", f"{OW}x{OH}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "veryfast",
                 "-crf", "21", "-pix_fmt", "yuv420p", path + ".tmp.mp4"], stdin=subprocess.PIPE)

    @property
    def t(self):
        return self.fr / FPS

    def sound(self, kind, **kw):
        self.events.append((self.t, kind, kw))

    def sound_at(self, t, kind, **kw):
        """Sound at an exact time (not rounded to the frame grid) — for music/beat formats."""
        self.events.append((t, kind, kw))

    def emit(self, img):
        if self.first is None:
            self.first = img.copy()
        if self.preview is not None and self.fr in self.preview:
            img.save(f"prev_{self.fr:04d}.jpg", quality=90)
        if self.proc:
            self.proc.stdin.write(img.tobytes())
        self.fr += 1

    def finish(self, last_frame, card_lines, hold=4.4):
        self.sound("end")
        n = int(hold * FPS)
        for i in range(n):
            self.emit(result_card(last_frame, i / (0.4 * FPS), card_lines))
        last = result_card(last_frame, 1, card_lines)
        nx = int(0.6 * FPS)
        for i in range(nx):
            self.emit(Image.blend(last, self.first, (i + 1) / nx))
        if not self.proc:
            return self.t
        self.proc.stdin.close(); self.proc.wait()
        wav = self.path + ".wav"
        make_audio(self.events, self.t, wav)
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", self.path + ".tmp.mp4", "-i", wav,
                        "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "128k",
                        "-shortest", self.path], check=True)
        import os
        os.remove(self.path + ".tmp.mp4"); os.remove(wav)
        return self.t


def make_audio(events, dur, path):
    sr = 44100
    out = np.zeros(int(sr * (dur + 1)), np.float32)
    rng = np.random.default_rng(3)

    def add(t, sig, gain):
        i = int(t * sr); j = min(len(out), i + len(sig))
        if i < len(out):
            out[i:j] += sig[: j - i] * gain

    def tone(freq, length, decay, wave_="sin"):
        tt = np.arange(int(sr * length)) / sr
        s = np.sin(2 * np.pi * freq * tt)
        if wave_ == "tri":
            s = 2 / np.pi * np.arcsin(s)
        return s * np.exp(-tt * decay)

    for t, kind, kw in events:
        if kind == "tone":          # pitched blip (sorting, counters)
            add(t, tone(kw.get("f", 440), kw.get("len", 0.07), kw.get("decay", 30), "tri"), kw.get("gain", 0.2))
        elif kind == "tick":
            n = int(sr * 0.03)
            add(t, rng.standard_normal(n) * np.exp(-np.arange(n) / sr * 140), kw.get("gain", 0.15))
        elif kind == "thud":
            tt = np.arange(int(sr * 0.35)) / sr
            add(t, np.sin(2 * np.pi * (90 - 40 * tt) * tt) * np.exp(-tt * 10) * 0.7
                + rng.standard_normal(len(tt)) * np.exp(-tt * 25) * 0.25, kw.get("gain", 0.8))
        elif kind == "whoosh":
            tt = np.arange(int(sr * 0.9)) / sr
            add(t, np.sin(2 * np.pi * (300 + 900 * tt) * tt) * np.sin(np.pi * tt / 0.9), kw.get("gain", 0.35))
        elif kind == "clock":
            add(t, tone(1800, 0.04, 80), 0.25)
        elif kind == "kick":        # synthesized drums (no samples): light, short
            tt = np.arange(int(sr * 0.32)) / sr
            ph = 2 * np.pi * (48 * tt + 110 / 28 * (1 - np.exp(-tt * 28)))
            add(t, np.sin(ph) * np.exp(-tt * 9) + rng.standard_normal(len(tt)) * np.exp(-tt * 300) * 0.15, kw.get("gain", 0.9))
        elif kind == "snare":
            tt = np.arange(int(sr * 0.22)) / sr
            nz = rng.standard_normal(len(tt)); nz = nz - np.concatenate([[0], nz[:-1]]) * 0.6
            add(t, nz * np.exp(-tt * 22) * 0.45 + np.sin(2 * np.pi * 185 * tt) * np.exp(-tt * 30) * 0.5, kw.get("gain", 0.6))
        elif kind == "clap":
            tt = np.arange(int(sr * 0.2)) / sr
            env = sum(np.where(tt >= o, np.exp(-(tt - o) * 90), 0) for o in (0, 0.011, 0.023)) + np.exp(-tt * 18) * 0.4
            nz = rng.standard_normal(len(tt)); nz = nz - np.concatenate([[0], nz[:-1]]) * 0.9
            add(t, nz * env * 0.4, kw.get("gain", 0.55))
        elif kind == "hat":
            n = int(sr * 0.05); nz = rng.standard_normal(n); nz = nz - np.concatenate([[0], nz[:-1]])
            add(t, nz * np.exp(-np.arange(n) / sr * 90) * 0.25, kw.get("gain", 0.25))
        elif kind == "tom":
            tt = np.arange(int(sr * 0.3)) / sr
            f0 = kw.get("f", 160)
            add(t, np.sin(2 * np.pi * (f0 * tt - f0 * 0.3 * tt * tt / 0.3)) * np.exp(-tt * 12), kw.get("gain", 0.6))
        elif kind == "rim":
            tt = np.arange(int(sr * 0.06)) / sr
            add(t, (np.sin(2 * np.pi * 1700 * tt) + 0.6 * np.sin(2 * np.pi * 820 * tt)) * np.exp(-tt * 70), kw.get("gain", 0.3))
        elif kind == "end":
            for i, fq in enumerate((523, 659, 784, 1047)):
                add(t + i * 0.09, tone(fq, 0.6, 5), 0.25)
    out /= max(1e-6, np.abs(out).max()) / 0.85
    pcm = (out[: int(sr * dur)] * 32767).astype(np.int16)
    with wave.open(path, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr); w.writeframes(pcm.tobytes())
