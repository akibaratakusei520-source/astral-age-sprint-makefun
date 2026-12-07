#!/usr/bin/env python3
"""Astral Age Sprint — procedural 80s New Age space-magic video generator.

Everything is drawn from scratch with numpy + PIL: no borrowed footage,
art, music or characters. Renders a 45 s vertical (720x1280, 24 fps)
video in five scenes, plus an original ambient soundtrack, then assembles
video.mp4 with ffmpeg. Run: python3 generate_video.py
"""
import math
import os
import subprocess
import wave

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H = 720, 1280
FPS = 24
DUR = 45
NFRAMES = FPS * DUR
HERE = os.path.dirname(os.path.abspath(__file__))
FRAMES_DIR = os.path.join(HERE, "frames")
rng = np.random.default_rng(20261207)

# ---------------------------------------------------------------- palette
DEEP_TOP = (8, 5, 26)
DEEP_BOT = (26, 10, 46)
PALETTES = [  # per-scene nebula tint weights (magenta, teal, violet, gold)
    (0.55, 0.20, 0.55, 0.25),
    (0.45, 0.55, 0.45, 0.20),
    (0.60, 0.30, 0.60, 0.35),
    (0.40, 0.25, 0.75, 0.45),
    (0.55, 0.30, 0.40, 0.70),
]
NEB_COLORS = [
    (255, 94, 168),   # magenta
    (55, 224, 200),   # teal
    (139, 92, 246),   # violet
    (255, 209, 102),  # gold
]

# ---------------------------------------------------------------- helpers
def vgrad(top, bot):
    """Vertical gradient as a PIL RGB image."""
    t = np.linspace(0, 1, H, dtype=np.float32)[:, None, None]
    top_a = np.array(top, dtype=np.float32)
    bot_a = np.array(bot, dtype=np.float32)
    arr = (top_a + (bot_a - top_a) * t).astype(np.uint8)
    return Image.fromarray(np.repeat(arr, W, axis=1))


def radial_glow(size, color, peak=200):
    """Soft radial glow sprite (RGBA)."""
    s = size
    y, x = np.mgrid[0:s, 0:s].astype(np.float32)
    d = np.sqrt((x - s / 2) ** 2 + (y - s / 2) ** 2) / (s / 2)
    a = np.clip(1 - d, 0, 1) ** 2.2 * peak
    arr = np.zeros((s, s, 4), dtype=np.uint8)
    for i, c in enumerate(color):
        arr[..., i] = c
    arr[..., 3] = a.astype(np.uint8)
    return Image.fromarray(arr, "RGBA")


def make_nebula_keys():
    """Six slowly-morphing nebula fields (low-res noise, colorized)."""
    keys = []
    for k in range(6):
        base = rng.random((160, 90)).astype(np.float32)
        img = Image.fromarray((base * 255).astype(np.uint8)).filter(
            ImageFilter.GaussianBlur(9)
        )
        f = np.asarray(img, dtype=np.float32) / 255.0
        f = np.clip((f - 0.35) * 1.6, 0, 1)  # raise contrast, thin clouds
        rgb = np.zeros((160, 90, 3), dtype=np.float32)
        weights = np.array(PALETTES[k % len(PALETTES)], dtype=np.float32)
        for ci, col in enumerate(NEB_COLORS):
            rgb += (f * weights[ci])[..., None] * np.array(col, dtype=np.float32)
        rgb = np.clip(rgb, 0, 255).astype(np.uint8)
        keys.append(
            Image.fromarray(np.transpose(rgb, (1, 0, 2))).resize(
                (W, H), Image.BICUBIC
            )
        )
    return keys


NEB_KEYS = make_nebula_keys()
BASE_GRAD = vgrad(DEEP_TOP, DEEP_BOT)

# ---------------------------------------------------------------- starfield
N_STARS = 420
STARS = np.column_stack([
    rng.random(N_STARS) * W,
    rng.random(N_STARS) * H,
    rng.choice([1, 1, 2, 2, 3], N_STARS),
    0.45 + rng.random(N_STARS) * 0.55,
    rng.random(N_STARS) * 6.28,
    0.4 + rng.random(N_STARS) * 1.6,
])


def draw_stars(img, t, density=1.0):
    d = ImageDraw.Draw(img, "RGBA")
    for x, y, r, b, ph, sp in STARS:
        if rng.random() > density and False:
            continue
        tw = 0.55 + 0.45 * math.sin(2 * math.pi * sp * t + ph)
        a = int(255 * b * tw)
        r = int(r)
        d.ellipse([x - r, y - r, x + r, y + r], fill=(255, 250, 235, a))
        if r >= 3 and tw > 0.85:
            d.line([x - r - 3, y, x + r + 3, y], fill=(255, 250, 235, a // 2), width=1)
            d.line([x, y - r - 3, x, y + r + 3], fill=(255, 250, 235, a // 2), width=1)
    return img


# ---------------------------------------------------------------- sprites
def traveller_sprite(scale=1.0):
    """Hooded traveller with staff, drawn from scratch (RGBA)."""
    w, h = int(300 * scale), int(560 * scale)
    spr = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(spr)
    cx = w // 2
    # aura behind figure
    aura = radial_glow(int(420 * scale), (139, 92, 246), peak=70)
    spr.alpha_composite(aura, (cx - aura.width // 2, int(120 * scale) - aura.height // 2))
    # cloak
    cloak = [
        (cx - 52 * scale, 150 * scale), (cx + 52 * scale, 150 * scale),
        (cx + 95 * scale, h - 8), (cx - 95 * scale, h - 8),
    ]
    d.polygon(cloak, fill=(13, 9, 26, 255))
    d.ellipse([cx - 58 * scale, 120 * scale, cx + 58 * scale, 210 * scale],
              fill=(13, 9, 26, 255))
    # hood
    d.ellipse([cx - 46 * scale, 42 * scale, cx + 46 * scale, 138 * scale],
              fill=(10, 7, 22, 255))
    d.ellipse([cx - 30 * scale, 66 * scale, cx + 30 * scale, 122 * scale],
              fill=(2, 1, 6, 255))
    # gold rim light along cloak edge
    d.line([(cx - 52 * scale, 150 * scale), (cx - 95 * scale, h - 8)],
           fill=(255, 209, 102, 150), width=max(2, int(3 * scale)))
    d.line([(cx + 52 * scale, 150 * scale), (cx + 95 * scale, h - 8)],
           fill=(255, 209, 102, 110), width=max(2, int(3 * scale)))
    # staff + orb
    sx = cx + 108 * scale
    d.line([(sx, 90 * scale), (sx, h - 30)], fill=(60, 45, 90, 255),
           width=max(3, int(5 * scale)))
    orb = radial_glow(int(90 * scale), (255, 209, 102), peak=235)
    spr.alpha_composite(orb, (int(sx - orb.width // 2), int(46 * scale)))
    d.ellipse([sx - 9 * scale, 78 * scale, sx + 9 * scale, 96 * scale],
              fill=(255, 240, 200, 255))
    return spr


TRAVELLER = traveller_sprite(1.0)
TRAVELLER_BIG = traveller_sprite(1.35)


def rings_sprite():
    s = 620
    spr = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(spr)
    c = s // 2
    for r, col, wd in [(290, (255, 209, 102), 7), (238, (55, 224, 200), 5),
                       (186, (139, 92, 246), 6), (128, (255, 94, 168), 4)]:
        d.ellipse([c - r, c - r, c + r, c + r], outline=col + (220,), width=wd)
        for ang in range(0, 360, 47):
            a = math.radians(ang + r)
            x = c + r * math.cos(a)
            y = c + r * math.sin(a)
            d.ellipse([x - 5, y - 5, x + 5, y + 5], fill=col + (255,))
    return spr


RINGS = rings_sprite()
GLOW_GOLD = radial_glow(520, (255, 209, 102), peak=150)
GLOW_VIOLET = radial_glow(640, (139, 92, 246), peak=120)
GLOW_TEAL = radial_glow(560, (55, 224, 200), peak=110)


def nebula_frame(gt):
    """Blend nebula keyframes by global time 0..1."""
    pos = gt * (len(NEB_KEYS) - 1)
    i = min(int(pos), len(NEB_KEYS) - 2)
    f = pos - i
    return Image.blend(NEB_KEYS[i], NEB_KEYS[i + 1], f)


# ---------------------------------------------------------------- scenes
def scene_base(gt, scene):
    img = BASE_GRAD.copy()
    neb = nebula_frame(gt)
    img = Image.blend(img, neb, 0.55)
    return img


def draw_title(img, t):
    """Title card, first 3 s of scene 1."""
    if t > 3.2:
        return img
    a = 1.0 if t < 2.2 else max(0.0, (3.2 - t) / 1.0)
    a *= min(1.0, t / 0.8)
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    try:
        f_big = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf", 66)
        f_small = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 26)
    except OSError:
        f_big = ImageFont.load_default()
        f_small = ImageFont.load_default()
    title = "A S T R A L   A G E"
    bb = d.textbbox((0, 0), title, font=f_big)
    tw = bb[2] - bb[0]
    d.text(((W - tw) / 2, 300), title, font=f_big, fill=(255, 214, 130, int(255 * a)))
    sub = "a new age space fantasy"
    bb2 = d.textbbox((0, 0), sub, font=f_small)
    d.text(((W - (bb2[2] - bb2[0])) / 2, 400), sub, font=f_small,
           fill=(200, 190, 255, int(220 * a)))
    img.alpha_composite(ov)
    return img


def draw_comet(img, t, x0, y0, vx, vy, length=170):
    d = ImageDraw.Draw(img, "RGBA")
    x1, y1 = x0 + vx * t, y0 + vy * t
    for k in range(14):
        f = k / 14
        px, py = x1 - vx * f * length / 10, y1 - vy * f * length / 10
        a = int(200 * (1 - f))
        d.ellipse([px - 2, py - 2, px + 2, py + 2], fill=(255, 250, 230, a))
    d.ellipse([x1 - 4, y1 - 4, x1 + 4, y1 + 4], fill=(255, 255, 240, 255))
    return img


CONSTELLATION = [(150, 300), (260, 210), (380, 260), (500, 180), (590, 280),
                 (430, 360), (300, 380)]


def scene_frame(scene, st, gt):
    """Render one frame of a scene. st: 0..1 within scene, gt: 0..1 global."""
    img = scene_base(gt, scene).convert("RGBA")
    d = ImageDraw.Draw(img, "RGBA")
    if scene == 0:
        # ridge + traveller, comets, title
        d.polygon([(0, 1080), (240, 1000), (480, 1060), (720, 990), (720, 1280),
                   (0, 1280)], fill=(6, 4, 16, 255))
        img.alpha_composite(GLOW_VIOLET, (60, 620))
        draw_stars(img, gt * DUR)
        draw_comet(img, st, 80, 180, 55, 26)
        draw_comet(img, st, 500, 90, 48, 30)
        img.alpha_composite(TRAVELLER, (W // 2 - TRAVELLER.width // 2, 660))
        draw_title(img, st * 9)
    elif scene == 1:
        # aurora bands: drifting translucent ellipses
        for k, (col, yy, sp) in enumerate([
                ((255, 94, 168), 420, 0.9), ((55, 224, 200), 640, 1.3),
                ((139, 92, 246), 860, 0.7), ((255, 209, 102), 300, 1.1)]):
            xx = int(360 + 260 * math.sin(2 * math.pi * sp * st + k * 1.7))
            band = radial_glow(720, col, peak=78)
            img.alpha_composite(band, (xx - 360, yy - 360))
        draw_stars(img, gt * DUR, density=1.0)
        img.alpha_composite(GLOW_TEAL, (80, 900))
    elif scene == 2:
        # constellation forms above the traveller; orb brightens
        draw_stars(img, gt * DUR)
        n = len(CONSTELLATION) - 1
        shown = min(n, int(st * (n + 2)) + 1)
        for k in range(shown):
            p0, p1 = CONSTELLATION[k], CONSTELLATION[k + 1]
            d.line([p0, p1], fill=(255, 209, 102, 200), width=3)
        for (x, y) in CONSTELLATION[:shown + 1]:
            d.ellipse([x - 6, y - 6, x + 6, y + 6], fill=(255, 240, 200, 255))
            d.ellipse([x - 12, y - 12, x + 12, y + 12], outline=(255, 209, 102, 120), width=2)
        glow = GLOW_GOLD.copy()
        glow.putalpha(glow.split()[3].point(lambda v: int(v * (0.4 + 0.6 * st))))
        img.alpha_composite(glow, (W // 2 - 260 + 108, 660 - 40))
        img.alpha_composite(TRAVELLER, (W // 2 - TRAVELLER.width // 2, 660))
    elif scene == 3:
        # stargate rings, traveller walks toward it
        cx, cy = W // 2, 520
        img.alpha_composite(GLOW_VIOLET, (cx - 320, cy - 320))
        r1 = RINGS.rotate(st * 55, resample=Image.BICUBIC)
        img.alpha_composite(r1, (cx - r1.width // 2, cy - r1.height // 2))
        r2 = RINGS.rotate(-st * 38, resample=Image.BICUBIC)
        r2 = r2.resize((int(r2.width * 0.72), int(r2.height * 0.72)))
        img.alpha_composite(r2, (cx - r2.width // 2, cy - r2.height // 2))
        d.ellipse([cx - 26, cy - 26, cx + 26, cy + 26], fill=(255, 245, 220, 255))
        draw_stars(img, gt * DUR)
        sc = 0.8 + 0.35 * st
        tr = TRAVELLER.resize((int(TRAVELLER.width * sc), int(TRAVELLER.height * sc)))
        img.alpha_composite(tr, (W // 2 - tr.width // 2, int(1080 - tr.height + 40 * st)))
    else:
        # dawn over a crystalline planet; traveller remembered by the last
        dawn = vgrad((30, 12, 52), (120, 52, 90)).convert("RGBA")
        img = Image.blend(img, dawn, 0.35 + 0.3 * st)
        d = ImageDraw.Draw(img, "RGBA")
        img.alpha_composite(GLOW_GOLD, (W // 2 - 260, 620))
        # planet horizon arc
        d.ellipse([-260, 980, 980, 1680], fill=(24, 10, 44, 255))
        for k in range(9):  # crystal facets
            x0 = 40 + k * 78
            hgt = 60 + ((k * 37) % 90)
            d.polygon([(x0, 1120), (x0 + 39, 1120 - hgt), (x0 + 78, 1120)],
                      fill=(52 + k * 4, 28, 84, 255),
                      outline=(255, 209, 102, 90))
        d.ellipse([W // 2 - 150, 830, W // 2 + 150, 1010],
                  fill=(255, 226, 160, 235))
        draw_stars(img, gt * DUR)
        img.alpha_composite(TRAVELLER_BIG, (W // 2 - TRAVELLER_BIG.width // 2, 560))
    return img.convert("RGB")


# ---------------------------------------------------------------- audio
def make_audio(path):
    sr = 44100
    t = np.arange(int(sr * DUR), dtype=np.float32) / sr
    # chord progression, one chord per 9 s scene: Am9 Fmaj7 Cmaj7 Gadd9 Am9
    chords = [
        [110.0, 164.81, 196.0, 246.94, 293.66],
        [87.31, 130.81, 174.61, 220.0, 261.63],
        [130.81, 164.81, 196.0, 246.94, 293.66],
        [98.0, 146.83, 196.0, 246.94, 293.66],
        [110.0, 164.81, 196.0, 246.94, 293.66],
    ]
    sig = np.zeros_like(t)
    for s_idx, freqs in enumerate(chords):
        seg = (t >= s_idx * 9) & (t < (s_idx + 1) * 9)
        tt = t - s_idx * 9
        env = np.clip(np.minimum(tt / 2.0, ((s_idx + 1) * 9 - t) / 2.0), 0, 1)
        for j, f in enumerate(freqs):
            amp = 0.05 if j < 3 else 0.028
            sig += np.where(seg, amp * env * np.sin(2 * np.pi * f * t), 0)
            sig += np.where(seg, 0.012 * env * np.sin(2 * np.pi * f * 2 * t), 0)
    # low drone
    sig += 0.035 * np.sin(2 * np.pi * 55.0 * t)
    # chime arpeggio (seeded pentatonic)
    penta = [440.0, 523.25, 587.33, 659.25, 783.99, 880.0, 1046.5]
    crng = np.random.default_rng(7)
    note_t = 0.0
    while note_t < DUR - 1:
        f = penta[crng.integers(len(penta))]
        start = int(note_t * sr)
        ln = int(1.6 * sr)
        tt = np.arange(ln, dtype=np.float32) / sr
        decay = np.exp(-3.0 * tt)
        chime = 0.06 * decay * np.sin(2 * np.pi * f * tt)
        chime += 0.02 * decay * np.sin(2 * np.pi * f * 2.01 * tt)
        end = min(start + ln, len(sig))
        sig[start:end] += chime[:end - start]
        note_t += 0.55 + crng.random() * 0.75
    # gentle fade in/out + normalize
    fade = np.clip(np.minimum(t / 1.5, (DUR - t) / 2.0), 0, 1)
    sig *= fade
    sig /= np.max(np.abs(sig)) * 1.15
    stereo = np.column_stack([sig, sig * 0.97])
    pcm = (np.clip(stereo, -1, 1) * 32767).astype(np.int16)
    with wave.open(path, "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())


# ---------------------------------------------------------------- main
def main():
    os.makedirs(FRAMES_DIR, exist_ok=True)
    scene_len = 9  # seconds per scene
    for f in range(NFRAMES):
        gt = f / (NFRAMES - 1)
        sec = f / FPS
        scene = min(4, int(sec // scene_len))
        st = (sec - scene * scene_len) / scene_len
        img = scene_frame(scene, st, gt)
        # fade through dusk at scene boundaries (0.6 s each side, dip to 35%)
        edge = min((sec - scene * scene_len), ((scene + 1) * scene_len - sec))
        if scene < 4 and edge < 0.6:
            img = img.point(lambda v: int(v * (0.35 + 0.65 * edge / 0.6)))
        img.save(os.path.join(FRAMES_DIR, "frame-%04d.jpg" % f), quality=88)
        if f % 240 == 0:
            print("frame %d/%d" % (f, NFRAMES), flush=True)
    print("frames done", flush=True)
    make_audio(os.path.join(HERE, "audio.wav"))
    print("audio done", flush=True)
    subprocess.run([
        "ffmpeg", "-y", "-v", "error",
        "-framerate", str(FPS), "-i", os.path.join(FRAMES_DIR, "frame-%04d.jpg"),
        "-i", os.path.join(HERE, "audio.wav"),
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "20", "-preset", "medium",
        "-c:a", "aac", "-b:a", "160k", "-shortest", "-movflags", "+faststart",
        os.path.join(HERE, "video.mp4"),
    ], check=True)
    print("video done", flush=True)


if __name__ == "__main__":
    main()
