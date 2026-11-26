"""Rasterise the portfolio's ASCII portrait frames (JetBrains Mono, line-height 1, like the site)."""
import io, os
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
R0, R1, C0, C1 = 10, 166, 42, 256          # crop around the face
SIZE = 14                                   # px per row before downscale


def ttf():
    p = os.path.join(HERE, "build-mono.ttf")
    if not os.path.exists(p):
        t = instantiateVariableFont(TTFont(os.path.join(HERE, "fonts", "JetBrainsMono-latin-tDbv2o-flE.woff2")), {"wght": 500})
        t.flavor = None
        t.save(p)
    return p


def frame(txt, out_w=720):
    font = ImageFont.truetype(ttf(), SIZE)
    cw = font.getlength("M")
    rows = [r.ljust(300) for r in open(os.path.join(HERE, txt)).read().split("\n")[:166]]
    W, H = int((C1 - C0) * cw), (R1 - R0) * SIZE
    mask = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(mask)
    for i, r in enumerate(rows[R0:R1]):
        d.text((0, i * SIZE), r[C0:C1], font=font, fill=255)
    # ink: graphite at the top to the portfolio's burnt orange at the bottom
    grad = Image.new("RGB", (1, H))
    for y in range(H):
        t = y / H
        a, b = (26, 26, 26), (194, 65, 12)
        grad.putpixel((0, y), tuple(int(a[k] + (b[k] - a[k]) * t ** 1.6) for k in range(3)))
    ink = grad.resize((W, H))
    img = Image.new("RGB", (W, H), (244, 241, 234))
    img.paste(ink, (0, 0), mask)
    img = img.resize((out_w, int(H * out_w / W)), Image.LANCZOS)
    buf = io.BytesIO()
    img.save(buf, "WEBP", quality=82, method=6)
    return buf.getvalue(), img.size


if __name__ == "__main__":
    for f in ["portrait-ascii.txt", "portrait-ascii-2.txt", "portrait-ascii-3.txt"]:
        b, s = frame(f)
        open(f"/tmp/claude-1000/{f}.webp", "wb").write(b)
        print(f, s, len(b) // 1024, "KB")
