"""bettersorted - "Echt oder Klon?" reel (9:16, ~15 s).

Segment A: real selfie clip with Mo's real voice.
Segment B: event photos (Ken Burns) with Mo's cloned ElevenLabs voice.
Segment C: end card asking "A oder B?".

Usage:
    python3 render_echt_oder_klon.py <spec.json> <out.mp4>
"""
import sys, os, json, subprocess, tempfile
import numpy as np
from PIL import Image, ImageDraw, ImageEnhance
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from render_slides import F, load_logo, motif, soft_tint, text_block, PAPER, INK, GREY, BLUE, RULE, ML, HERE

W, H, FPS = 1080, 1920, 30
CW = W - 2 * ML


def ease(x):
    x = max(0.0, min(1.0, x))
    return 1 - (1 - x) ** 3


def white_card(img, pad=(34, 22), radius=28, alpha=240):
    """Put a rendered text block on a white rounded card."""
    w, h = img.width + 2 * pad[0], img.height + 2 * pad[1]
    card = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(card).rounded_rectangle((0, 0, w - 1, h - 1), radius=radius,
                                           fill=(255, 255, 255, alpha), outline=(214, 228, 238), width=2)
    card.alpha_composite(img, pad)
    return card


def badge(letter):
    f = F("InterDisplay-Bold.otf", 120)
    s = 190
    im = Image.new("RGBA", (s, s), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, s - 1, s - 1), radius=40, fill=(255, 255, 255, 245), outline=(214, 228, 238), width=3)
    bb = d.textbbox((0, 0), letter, font=f)
    d.text(((s - (bb[2] - bb[0])) / 2 - bb[0], (s - (bb[3] - bb[1])) / 2 - bb[1]), letter, font=f, fill=BLUE)
    return im


def caption_img(text):
    tb = text_block(text, F("InterDisplay-Bold.otf", 68), CW - 80, INK, BLUE, lh=1.1)
    tb = tb.crop((0, 0, tb.getbbox()[2] + 2, tb.height))
    return white_card(tb, pad=(38, 26))


def group_words(words, max_words=4):
    """Group word timings into short caption chunks, breaking at punctuation."""
    groups, cur = [], []
    for w in words:
        cur.append(w)
        if len(cur) >= max_words or w["text"][-1:] in ".,!?":
            groups.append(cur); cur = []
    if cur: groups.append(cur)
    out = []
    for i, g in enumerate(groups):
        end = groups[i + 1][0]["start"] if i + 1 < len(groups) else g[-1]["end"] + 0.4
        out.append({"t0": g[0]["start"], "t1": end, "text": " ".join(x["text"] for x in g)})
    return out


def cover_fit(img, zoom=1.0, pan=(0.5, 0.5)):
    """Scale an image to fill 1080x1920 (with extra zoom) and crop at the pan point."""
    sc = max(W / img.width, H / img.height) * zoom
    im = img.resize((int(img.width * sc) + 1, int(img.height * sc) + 1), Image.LANCZOS)
    x = int((im.width - W) * pan[0]); y = int((im.height - H) * pan[1])
    return im.crop((x, y, x + W, y + H))


def overlay(frame, t_local, seg_letter, caps, hook, cap_y=1380):
    """Draw the hook banner, A/B badge and captions on a video frame."""
    fr = frame.convert("RGBA")
    # dark gradient at top for readability
    grad = np.zeros((H, W, 4), dtype=np.uint8)
    a = np.clip(1 - np.arange(H) / 620, 0, 1) * 150
    grad[..., 3] = a[:, None].astype(np.uint8)
    fr.alpha_composite(Image.fromarray(grad, "RGBA"))
    # hook text
    hk = text_block(hook, F("InterDisplay-Bold.otf", 92), CW - 230, (255, 255, 255), (108, 207, 246), lh=1.06)
    fr.alpha_composite(hk, (ML, 150))
    # badge pops in
    b = badge(seg_letter)
    k = ease(t_local / 0.35)
    bs = max(1, int(b.width * (0.6 + 0.4 * k)))
    bb = b.resize((bs, bs), Image.LANCZOS)
    if k < 1:
        arr = np.array(bb); arr[..., 3] = (arr[..., 3] * k).astype(np.uint8); bb = Image.fromarray(arr)
    fr.alpha_composite(bb, (W - ML - 190 + (190 - bs) // 2, 140 + (190 - bs) // 2))
    # caption
    for c in caps:
        if c["t0"] <= t_local < c["t1"]:
            ci = c["img"]
            fr.alpha_composite(ci, ((W - ci.width) // 2, cap_y))
            break
    return fr.convert("RGB")


def end_card(t_local, spec, base):
    fr = base.copy()
    k1, k2, k3 = ease(t_local / 0.4), ease((t_local - 0.35) / 0.4), ease((t_local - 0.7) / 0.4)
    title = text_block(spec["end_title"], F("InterDisplay-Bold.otf", 170), CW, INK, BLUE, lh=1.0)
    sub = text_block(spec["end_sub"], F("InterDisplay-Bold.otf", 62), 760, INK, BLUE, lh=1.12)
    note = text_block(spec["end_note"], F("Inter-Regular.otf", 40), 760, GREY, BLUE, lh=1.3)
    y = 560
    for img, k in ((title, k1), (sub, k2), (note, k3)):
        if k > 0:
            arr = np.array(img); arr[..., 3] = (arr[..., 3] * k).astype(np.uint8)
            fr.alpha_composite(Image.fromarray(arr), (ML, int(y + 40 * (1 - k))))
        y += img.height + 60
    return fr.convert("RGB")


def end_base(spec):
    bg = Image.new("RGBA", (W, H), PAPER + (255,))
    bg.alpha_composite(soft_tint(W, H)); bg.alpha_composite(motif(W, H, False, strong=True))
    bg.alpha_composite(load_logo(44), (ML, 110))
    d = ImageDraw.Draw(bg)
    d.line((ML, H - 150, W - ML, H - 150), fill=RULE, width=2)
    d.text((ML, H - 118), "bettersorted.de", font=F("Inter-Medium.otf", 32), fill=GREY)
    disc = spec["disclosure"]
    fd = F("Inter-Regular.otf", 30)
    d.text((W - ML - fd.getlength(disc), H - 116), disc, font=fd, fill=GREY)
    return bg


def main(spec_path, out):
    spec = json.load(open(spec_path, encoding="utf-8"))
    base_dir = os.path.dirname(os.path.abspath(spec_path))
    rp = lambda p: p if os.path.isabs(p) else os.path.join(base_dir, p)
    a, b = spec["a"], spec["b"]
    durA = a["end"] - a["start"]
    clone = rp(b["voice"]) if b.get("voice") and os.path.exists(rp(b["voice"])) else None
    durB = b.get("duration", 6.0)
    if clone:
        vd = float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", clone]).decode())
        durB = vd + 0.5
    durC = spec.get("end_duration", 3.5)
    nA, nB, nC = int(durA * FPS), int(durB * FPS), int(durC * FPS)

    capsA = group_words([w for w in a["words"] if a["start"] <= w["start"] < a["end"]])
    for c in capsA: c["t0"] -= a["start"]; c["t1"] = min(c["t1"] - a["start"], durA)
    capsB = group_words(b["words"])
    for c in capsA + capsB: c["img"] = caption_img(c["text"])

    tmp = tempfile.mkdtemp()
    vid = os.path.join(tmp, "v.mp4")
    enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
                            "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", vid],
                           stdin=subprocess.PIPE)

    # segment A: decode the real clip
    dec = subprocess.Popen(["ffmpeg", "-v", "error", "-ss", str(a["start"]), "-t", str(durA), "-i", rp(a["video"]),
                            "-vf", f"fps={FPS},scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},eq=brightness=0.06:gamma=1.25",
                            "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
    last = None
    for i in range(nA):
        raw = dec.stdout.read(W * H * 3)
        if len(raw) == W * H * 3: last = Image.frombytes("RGB", (W, H), raw)
        enc.stdin.write(overlay(last, i / FPS, "A", capsA, spec["hook"], cap_y=1480).tobytes())
    dec.stdout.close(); dec.kill(); dec.wait()

    # segment B: Ken Burns over the event photos
    photos = [Image.open(rp(p["file"])).convert("RGB") for p in b["photos"]]
    per = durB / len(photos)
    for i in range(nB):
        t = i / FPS
        idx = min(int(t / per), len(photos) - 1)
        lt = (t - idx * per) / per
        p = b["photos"][idx]
        fr = cover_fit(photos[idx], zoom=1.04 + 0.08 * lt, pan=tuple(p.get("pan", (0.5, 0.5))))
        # short crossfade between photos
        if idx > 0 and t - idx * per < 0.2:
            prev = cover_fit(photos[idx - 1], zoom=1.12, pan=tuple(b["photos"][idx - 1].get("pan", (0.5, 0.5))))
            fr = Image.blend(prev, fr, (t - idx * per) / 0.2)
        enc.stdin.write(overlay(fr, t, "B", capsB, spec["hook"], cap_y=980).tobytes())

    # segment C: end card
    base = end_base(spec)
    for i in range(nC):
        enc.stdin.write(end_card(i / FPS, spec, base).tobytes())
    enc.stdin.close(); enc.wait()

    # audio: real voice, cloned voice with light room tone, house sound under the end card
    aud = os.path.join(tmp, "a.wav")
    srcB = ["-i", clone] if clone else ["-f", "lavfi", "-t", str(durB), "-i", "anullsrc=r=48000:cl=mono"]
    fc = (f"[0:a]atrim=0:{durA},asetpts=N/SR/TB,aformat=sample_rates=48000:channel_layouts=mono,afade=t=out:st={durA-0.08}:d=0.08,loudnorm=I=-16[a];"
          f"[1:a]aformat=sample_rates=48000:channel_layouts=mono,apad=whole_dur={durB},highpass=f=90,aecho=0.8:0.5:28:0.12,loudnorm=I=-16[b0];"
          f"anoisesrc=c=pink:r=48000:a=0.004:d={durB}[n];[b0][n]amix=inputs=2:normalize=0[b];"
          f"[2:a]atrim=0:{durC},asetpts=N/SR/TB,aformat=sample_rates=48000:channel_layouts=mono,volume=0.35,afade=t=in:d=0.3,afade=t=out:st={durC-0.6}:d=0.6[c];"
          f"[a][b][c]concat=n=3:v=0:a=1[out]")
    subprocess.check_call(["ffmpeg", "-v", "error", "-y", "-ss", str(a["start"]), "-i", rp(a["video"]), *srcB,
                           "-i", os.path.join(HERE, "assets", "sound.wav"), "-filter_complex", fc, "-map", "[out]", aud])
    subprocess.check_call(["ffmpeg", "-v", "error", "-y", "-i", vid, "-i", aud, "-c:v", "copy", "-c:a", "aac", "-b:a", "160k",
                           "-shortest", "-movflags", "+faststart", out])
    print(out, durA + durB + durC)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
