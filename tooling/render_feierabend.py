"""Two-photo short with slow zoom, crossfade, captions and house music."""
import subprocess, sys
from PIL import Image, ImageOps, ImageDraw, ImageFont
a, b, out = sys.argv[1:4]
F = '/usr/share/fonts/opentype/inter/InterDisplay-'
W, H, FPS, DUR = 1080, 1920, 30, 10.0
def load(p): return ImageOps.exif_transpose(Image.open(p)).convert('RGB')
A, B = load(a), load(b)
# LinkedIn stills (4:5), re-encoded without metadata
A.crop((0, 0, 1932, 2415)).resize((1080, 1350), 1).save(out + '/01-buero.jpg', quality=93)
B.crop((0, 0, 1824, 2280)).resize((1080, 1350), 1).save(out + '/02-schloss.jpg', quality=93)
# 9:16 bases, oversampled for smooth zoom
A9 = A.crop((300, 0, 1749, 2576)).resize((1620, 2880), 1)
B9 = B.crop((140, 0, 1422, 2280)).resize((1620, 2880), 1)
def zoom(im, t):
    s = 1 - 0.09 * t; w, h = 1620 * s, 2880 * s; x, y = (1620 - w) / 2, (2880 - h) / 2
    return im.transform((W, H), Image.AFFINE, (w / W, 0, x, 0, h / H, y), Image.BICUBIC)
def cap(lines, y):
    im = Image.new('RGBA', (W, H)); d = ImageDraw.Draw(im)
    for txt, size, wt in lines:
        f = ImageFont.truetype(F + wt + '.otf', size); w = d.textlength(txt, font=f)
        d.text(((W - w) / 2, y), txt, font=f, fill='white', stroke_width=0)
        y += int(size * 1.22)
    sh = Image.new('RGBA', (W, H), (18, 16, 34, 0))
    from PIL import ImageFilter
    sh.putalpha(im.getchannel('A').filter(ImageFilter.GaussianBlur(16)).point(lambda v: min(255, int(v * 1.9))))
    return Image.alpha_composite(sh, im)
C1 = cap([('Mein letzter', 104, 'Bold'), ('Arbeitstag im Büro', 104, 'Bold'), ('für dieses Jahr', 60, 'Medium')], 300)
C2 = cap([('Schönen', 136, 'Bold'), ('Feierabend!', 136, 'Bold')], 330)
def put(fr, c, k):
    k = max(0, min(1, k))
    if k: fr.paste(c, (0, 0), c.getchannel('A').point(lambda v: int(v * k)))
p = subprocess.Popen(['ffmpeg', '-y', '-v', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
    '-i', 'tooling/assets/sound-no-whoosh.wav', '-t', str(DUR), '-af', f'afade=t=in:d=0.3,afade=t=out:st={DUR-1.5}:d=1.5,loudnorm=I=-15:TP=-1.5',
    '-c:v', 'libx264', '-crf', '18', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '192k', '-ar', '48000', '-movflags', '+faststart', out + '/short.mp4'], stdin=subprocess.PIPE)
for i in range(int(DUR * FPS)):
    t = i / FPS; k = max(0, min(1, (t - 4.5) / .7))
    fr = zoom(A9, t / 5.2) if k < 1 else zoom(B9, (t - 4.5) / 5.5)
    if 0 < k < 1: fr = Image.blend(fr, zoom(B9, (t - 4.5) / 5.5), k)
    put(fr, C1, 1 if t < 4.2 else 1 - (t - 4.2) / .4); put(fr, C2, (t - 5.1) / .5)
    p.stdin.write(fr.tobytes())
p.stdin.close(); sys.exit(p.wait())
