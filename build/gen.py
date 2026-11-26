"""Generate the animated SVG assets of the GitHub profile README.

Text is converted to paths with the portfolio's own fonts (Fraunces, Inter,
JetBrains Mono), so it renders identically everywhere GitHub shows an <img>.
Animations are SMIL/CSS only (GitHub strips scripts).

    python3 gen.py            # writes ../assets/*.svg
"""
import base64, html, json, math, os, re
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "assets")
os.makedirs(OUT, exist_ok=True)

# ── palette (portfolio, inverted for dark) ─────────────────────────────
BG, CARD, CARD2, LINE = "#0a0a0b", "#111113", "#18181b", "#26262b"
INK, INK2, INK3 = "#f4f4f2", "#a1a1a6", "#5d5d63"
ACC = "#f0612a"          # portfolio accent #c2410c, lifted for dark backgrounds


def ntos(v):
    s = f"{v:.1f}"
    return s[:-2] if s.endswith(".0") else s


class Font:
    def __init__(self, file, **axes):
        t = TTFont(os.path.join(HERE, "fonts", file))
        if axes:
            t = instantiateVariableFont(t, axes)
        self.gs, self.cmap = t.getGlyphSet(), t.getBestCmap()
        self.upm, self.hmtx = t["head"].unitsPerEm, t["hmtx"]
        self.kern = {}
        try:  # pair kerning from GPOS (format 1 only — enough for display text)
            for lk in t["GPOS"].table.LookupList.Lookup:
                for st in lk.SubTable:
                    st = getattr(st, "ExtSubTable", st)
                    if st.LookupType == 2 and st.Format == 1:
                        for i, first in enumerate(st.Coverage.glyphs):
                            for pvr in st.PairSet[i].PairValueRecord:
                                v = pvr.Value1
                                if v and getattr(v, "XAdvance", 0):
                                    self.kern.setdefault((first, pvr.SecondGlyph), v.XAdvance)
        except KeyError:
            pass

    def glyph(self, ch):
        g = self.cmap.get(ord(ch))
        if g is None:
            raise SystemExit(f"missing glyph {ch!r}")
        return g

    def width(self, text, size, ls=0.0):
        sc, w, prev = size / self.upm, 0.0, None
        for ch in text:
            g = self.glyph(ch)
            if prev:
                w += self.kern.get((prev, g), 0) * sc
            w += self.hmtx[g][0] * sc + ls * size
            prev = g
        return w - (ls * size if text else 0)

    def d(self, text, size, x=0.0, y=0.0, ls=0.0, anchor="start"):
        if anchor != "start":
            w = self.width(text, size, ls)
            x -= w if anchor == "end" else w / 2
        sc, cx, prev = size / self.upm, 0.0, None
        pen = SVGPathPen(self.gs, ntos=ntos)
        for ch in text:
            g = self.glyph(ch)
            if prev:
                cx += self.kern.get((prev, g), 0) * sc
            self.gs[g].draw(TransformPen(pen, (sc, 0, 0, -sc, x + cx, y)))
            cx += self.hmtx[g][0] * sc + ls * size
            prev = g
        return pen.getCommands()

    def wrap(self, text, size, maxw):
        lines, cur = [], ""
        for word in text.split():
            t = (cur + " " + word).strip()
            if self.width(t, size) > maxw and cur:
                lines.append(cur)
                cur = word
            else:
                cur = t
        return lines + [cur]


SERIF = Font("Fraunces-latin-6NU78FyLNQ.woff2", wght=380, opsz=144)
SERIF_S = Font("Fraunces-latin-6NU78FyLNQ.woff2", wght=420, opsz=48)
SANS = Font("Inter-latin-UcC73FwrK3.woff2", wght=400)
SANS_L = Font("Inter-latin-UcC73FwrK3.woff2", wght=300)
MONO = Font("JetBrainsMono-latin-tDbv2o-flE.woff2", wght=500)
MONO_B = Font("JetBrainsMono-latin-tDbv2o-flE.woff2", wght=700)


def P(font, text, size, x, y, fill=INK, ls=0.0, anchor="start", extra=""):
    return f'<path d="{font.d(text, size, x, y, ls, anchor)}" fill="{fill}" {extra}/>'


def svg(w, h, body, title):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" '
            f'role="img" aria-label="{html.escape(title)}"><title>{html.escape(title)}</title>{body}</svg>')


def save(name, w, h, body, title):
    with open(os.path.join(OUT, name), "w") as f:
        f.write(svg(w, h, body, title))
    print(f"{name:28s} {os.path.getsize(os.path.join(OUT, name))/1024:6.1f} KB")


def logo_uri(file, recolor=None):
    p = os.path.join(HERE, "logos", file)
    raw = open(p, "rb").read()
    if file.endswith(".webp"):
        return "data:image/webp;base64," + base64.b64encode(raw).decode()
    s = raw.decode()
    if recolor:
        s = re.sub(r"#0E0E0E|#000000|#111111", recolor, s, flags=re.I)
        s = s.replace("<svg ", f'<svg fill="{recolor}" ', 1)
    return "data:image/svg+xml;base64," + base64.b64encode(s.encode()).decode()


def frame(w, h, r=22, fill=CARD, stroke=LINE):
    return f'<rect x=".5" y=".5" width="{w-1}" height="{h-1}" rx="{r}" fill="{fill}" stroke="{stroke}"/>'


def comet(w, h, color, r=22, dur=7, begin=0):
    """A short bright segment running round the card border, forever."""
    return (f'<rect x="1" y="1" width="{w-2}" height="{h-2}" rx="{r}" fill="none" stroke="{color}" '
            f'stroke-width="2" pathLength="100" stroke-dasharray="9 91" stroke-linecap="round" opacity=".9">'
            f'<animate attributeName="stroke-dashoffset" from="100" to="0" dur="{dur}s" begin="{begin}s" repeatCount="indefinite"/></rect>')


def grid(w, h, step=32, color="#ffffff", op=0.035, pid="g"):
    return (f'<defs><pattern id="{pid}" width="{step}" height="{step}" patternUnits="userSpaceOnUse">'
            f'<path d="M{step} 0H0V{step}" fill="none" stroke="{color}" stroke-opacity="{op}"/></pattern></defs>'
            f'<rect width="{w}" height="{h}" fill="url(#{pid})"/>')


def fade_up(begin, dur=0.7, dy=14):
    return (f'<animate attributeName="opacity" from="0" to="1" begin="{begin}s" dur="{dur}s" fill="freeze"/>'
            f'<animateTransform attributeName="transform" type="translate" from="0 {dy}" to="0 0" begin="{begin}s" '
            f'dur="{dur}s" fill="freeze" calcMode="spline" keyTimes="0;1" keySplines=".2 .8 .2 1"/>')


def arrow(x, y, color, s=1.0):
    return (f'<path d="M{x} {y}h{14*s}M{x+8*s} {y-6*s}l{6*s} {6*s}-{6*s} {6*s}" fill="none" stroke="{color}" '
            f'stroke-width="{1.8*s}" stroke-linecap="round" stroke-linejoin="round"/>')


# ═══ HERO ══════════════════════════════════════════════════════════════
def hero():
    W, H = 1280, 640
    b = [f'<rect width="{W}" height="{H}" rx="26" fill="{BG}"/>', grid(W, H, pid="hg"),
         '<defs><radialGradient id="glow" cx="18%" cy="22%" r="60%"><stop offset="0" stop-color="#f0612a" stop-opacity=".22"/>'
         '<stop offset="1" stop-color="#f0612a" stop-opacity="0"/></radialGradient>'
         '<linearGradient id="asc" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#ffb08a"/>'
         '<stop offset=".55" stop-color="#f0612a"/><stop offset="1" stop-color="#7a2a10"/></linearGradient>'
         '<clipPath id="pclip"><rect x="790" y="58" width="430" height="0" rx="18">'
         '<animate attributeName="height" from="0" to="500" begin=".2s" dur="2.2s" fill="freeze" calcMode="spline" keyTimes="0;1" keySplines=".3 .7 .2 1"/></rect></clipPath>'
         f'<clipPath id="hclip"><rect width="{W}" height="{H}" rx="26"/></clipPath></defs>',
         f'<rect width="{W}" height="{H}" fill="url(#glow)"><animate attributeName="opacity" values=".7;1;.7" dur="6s" repeatCount="indefinite"/></rect>']

    # kicker with live dot
    b.append(f'<g opacity="0">{fade_up(.1)}<circle cx="72" cy="88" r="5" fill="{ACC}">'
             '<animate attributeName="opacity" values="1;.25;1" dur="1.6s" repeatCount="indefinite"/></circle>'
             f'{P(MONO, "AI R&D  /  FOUNDER  /  CLERMONT-FERRAND, FR", 14, 88, 93, INK2, .14)}</g>')

    # name: capitals in Unbounded; every cycle the letters scramble into TDAH, then back
    import random
    rnd = random.Random(33)
    NAME = Font("Unbounded-caps.ttf", wght=760)
    size, ls = 96, -0.02
    GL = "ABCDEFGHJKLNPRSTUVXYZ0123456789#$"
    T = 9.0                                   # one full cycle
    S1, N1, S2, D1 = 0.0, 0.9, 5.2, 6.0       # scramble-in, name, scramble-out, TDAH ... back to 0
    def seg(s0, e0, d, color, extra=""):
        k0, k1 = s0 / T, e0 / T
        if k0 <= 0:
            vals, kt = "1;0;0", f"0;{k1:.4f};1"
        elif k1 >= 1:
            vals, kt = "0;1;1", f"0;{k0:.4f};1"
        else:
            vals, kt = "0;1;0;0", f"0;{k0:.4f};{k1:.4f};1"
        return (f'<path d="{d}" fill="{color}" opacity="{1 if k0 <= 0 else 0}" {extra}>'
                f'<animate attributeName="opacity" values="{vals}" keyTimes="{kt}" calcMode="discrete" dur="{T}s" repeatCount="indefinite"/></path>')
    def scramble(slot_x, slot_w, y, t0, t1, n):
        out, step = [], (t1 - t0) / n
        for j in range(n):
            ch = rnd.choice(GL)
            w = NAME.width(ch, size)
            out.append(seg(t0 + j * step, t0 + (j + 1) * step, NAME.d(ch, size, slot_x + (slot_w - w) / 2, y), ACC if j % 2 else INK2))
        return out
    lines = [("HADRIEN", 212), ("LONJARET", 322)]
    tdah_x = 60
    tdah = "TDAH"
    for li, (word, y) in enumerate(lines):
        x = 60.0
        for ci, ch in enumerate(word):
            w = NAME.width(ch, size)
            st = ci * 0.05 + li * 0.12        # ripple left to right
            b.extend(scramble(x, w, y, S1, N1 + st, 4))
            b.append(seg(N1 + st, S2 + st, NAME.d(ch, size, x, y), INK))
            b.extend(scramble(x, w, y, S2 + st, D1 + st, 4))
            if li == 0 and ci < len(tdah):
                tc = tdah[ci]
                b.append(seg(D1 + st, T, NAME.d(tc, size, tdah_x, y), ACC))
                tdah_x += NAME.width(tc, size) + ls * size
            x += w + ls * size
    # under TDAH, a small mono caption so the joke lands
    b.append(seg(D1 + .4, T, MONO_B.d("MODE: HYPERFOCUS  /  7,036 CONTRIBUTIONS IN 2026", 14, 64, 262, .14), INK2))

    # rotating roles (the portfolio's list)
    roles = ["AI R&D engineer", "founder, six times over", "footwear designer", "industrial CAD",
             "math researcher", "electronics engineer", "digital florist", "storyteller"]
    n, step = len(roles), 2.4
    T = n * step
    b.append(P(MONO, ">", 26, 62, 438, ACC))
    for i, r in enumerate(roles):
        t0, t1 = i * step / T, (i + 1) * step / T
        e = 0.25 / T
        kt = f"0;{max(t0,0):.4f};{t0+e:.4f};{t1-e:.4f};{t1:.4f};1"
        if i == 0:
            kt = f"0;0.0001;{e:.4f};{t1-e:.4f};{t1:.4f};1"
        w = SANS_L.width(r, 34)
        b.append(f'<g opacity="0"><animate attributeName="opacity" values="0;0;1;1;0;0" keyTimes="{kt}" dur="{T}s" begin="2.6s" repeatCount="indefinite"/>'
                 f'{P(SANS_L, r, 34, 96, 440, INK)}'
                 f'<rect x="{96+w+8:.1f}" y="412" width="3" height="34" fill="{ACC}">'
                 f'<animate attributeName="opacity" values="1;0;1" dur="1s" repeatCount="indefinite"/></rect></g>')

    tag = ["Ex-footwear designer for big brands, self-taught in AI since 2020.",
           "I build the tools my research needs, and measure them until they stop lying."]
    for i, line in enumerate(tag):
        b.append(f'<g opacity="0">{fade_up(2.4 + i*.15)}{P(SANS, line, 19, 62, 500 + i*30, INK2)}</g>')

    # ASCII portrait, cycling the portfolio's three frames (rasterised: exact on every machine)
    import base64 as _b64
    from ascii_raster import white as _white
    imgs = [_white(f, 600)[0] for f in ["portrait-ascii.txt", "portrait-ascii-2.txt", "portrait-ascii-3.txt"]]
    b.append('<g clip-path="url(#pclip)">')
    F, fd = len(imgs), 5.0
    iw = 500 * 600 / 728
    for k, im in enumerate(imgs):
        a, z = k / F, (k + 1) / F
        if k == 0:
            anim = f'values="1;1;0;0;1;1" keyTimes="0;{z-.04:.3f};{z:.3f};{1-.04:.3f};{1-.0001:.4f};1"'
        else:
            anim = f'values="0;0;1;1;0;0" keyTimes="0;{a-.04:.3f};{a:.3f};{z-.04:.3f};{z:.3f};1"'
        b.append(f'<image href="data:image/webp;base64,{_b64.b64encode(im).decode()}" x="{790 + (430 - iw) / 2:.1f}" y="58" width="{iw:.1f}" height="500" '
                 f'opacity="{1 if k == 0 else 0}"><animate attributeName="opacity" {anim} dur="{F*fd}s" repeatCount="indefinite"/></image>')
    b.append('</g>')
    b.append(P(MONO, "FIG. 01 — THE FOUNDER, ASCII", 10, 1214, 578, INK3, .12, "end"))

    # marquee ticker
    items = ["7,036 CONTRIBUTIONS IN 2026", "298 IN A SINGLE DAY", "NEURIPS 2026 REALPDE: 1ST, TRACK 1",
             "KAGGLE SILVER: TOP 2.4%", "24 NEW OEIS TERMS, MACHINE-PROVED", "6 VENTURES IN FLIGHT", "49 REPOSITORIES"]
    segs, x = [], 0.0
    for it in items:
        segs.append(P(MONO_B, it, 13, x, 0, INK, .1))
        x += MONO_B.width(it, 13, .1) + 26
        segs.append(f'<rect x="{x-4:.1f}" y="-9" width="7" height="7" transform="rotate(45 {x-0.5:.1f} -5.5)" fill="{ACC}"/>')
        x += 26
    L = x
    strip = "".join(segs)
    b.append(f'<g clip-path="url(#hclip)"><rect y="{H-44}" width="{W}" height="44" fill="#141416"/><line x1="0" x2="{W}" y1="{H-44}" y2="{H-44}" stroke="{LINE}"/>'
             f'<g transform="translate(0 {H-17})"><g>{strip}<g transform="translate({L:.1f} 0)">{strip}</g>'
             f'<animateTransform attributeName="transform" type="translate" from="0 0" to="{-L:.1f} 0" dur="{L/45:.1f}s" repeatCount="indefinite"/></g></g></g>')
    save("hero.svg", W, H, "".join(b), "Hadrien Lonjaret — founder, AI R&D")


# ═══ LINK BUTTONS ══════════════════════════════════════════════════════
ICONS = {
    "linkedin": '<rect x="0" y="0" width="22" height="22" rx="4" fill="#0A66C2"/><rect x="4.5" y="8.5" width="3" height="9" fill="#fff"/><circle cx="6" cy="5.6" r="1.8" fill="#fff"/><path d="M10 8.5h2.9v1.3c.5-.9 1.6-1.5 3-1.5 2.4 0 3.1 1.5 3.1 3.8v5.4h-3v-4.8c0-1.1-.2-2-1.4-2s-1.6.9-1.6 2v4.8H10z" fill="#fff"/>',
    "kaggle": '<rect x="0" y="0" width="22" height="22" rx="4" fill="#20BEFF"/><path d="M6.5 4v14M7 12.5 14.5 5M8.6 10.8 15 18" stroke="#fff" stroke-width="2.6" stroke-linecap="round" fill="none"/>',
    "mail": '<rect x="0" y="0" width="22" height="22" rx="4" fill="#6D4AFF"/><rect x="4" y="6.5" width="14" height="10" rx="1.6" fill="none" stroke="#fff" stroke-width="1.7"/><path d="m4.6 7.4 6.4 5 6.4-5" fill="none" stroke="#fff" stroke-width="1.7" stroke-linejoin="round"/>',
    "github": f'<rect x="0" y="0" width="22" height="22" rx="4" fill="{ACC}"/><path d="M6 15.5 11 6l5 9.5M7.8 12.2h6.4" stroke="#fff" stroke-width="2" fill="none" stroke-linecap="round" stroke-linejoin="round"/>',
}


def button(name, icon, label, sub, w=300):
    H = 64
    b = [frame(w, H, 16, CARD), comet(w, H, ACC, 16, 9, -(sum(map(ord, name)) % 9)),
         f'<g transform="translate(20 21)">{ICONS[icon]}</g>',
         P(SANS, label, 16, 56, 30, INK), P(MONO, sub, 11, 56, 48, INK2, .08), arrow(w - 40, 32, ACC)]
    save(f"btn-{name}.svg", w, H, "".join(b), label)


# ═══ METRICS ═══════════════════════════════════════════════════════════
def odometer(text, font, size, x, y, color, begin, cid):
    """Digits spin into place; other characters stay put."""
    lh = size * 1.15
    out, cx = [], x
    widest = max(font.width(c, size) for c in "0123456789")
    out.append(f'<clipPath id="{cid}"><rect x="{x-4}" y="{y - size*0.98:.1f}" width="600" height="{size*1.24:.1f}"/></clipPath><g clip-path="url(#{cid})">')
    k = 0
    for ch in text:
        if ch.isdigit():
            t = int(ch)
            seq = list(range(10)) + list(range(t + 1))
            col = "".join(P(font, str(dg), size, cx + (widest - font.width(str(dg), size)) / 2, y + i * lh, color) for i, dg in enumerate(seq))
            end = -(len(seq) - 1) * lh
            out.append(f'<g transform="translate(0 {end:.1f})"><animateTransform attributeName="transform" type="translate" '
                       f'from="0 0" to="0 {end:.1f}" begin="{begin + k*0.12:.2f}s" dur="{2.0 + k*0.25:.2f}s" fill="freeze" calcMode="spline" keyTimes="0;1" keySplines=".15 .7 .2 1"/>{col}</g>')
            cx += widest
            k += 1
        else:
            out.append(P(font, ch, size, cx, y, color))
            cx += font.width(ch, size)
    out.append("</g>")
    return "".join(out)


def metrics():
    W, H = 1280, 190
    data = [("7,036", "CONTRIBUTIONS", "IN 2026"), ("298", "IN A SINGLE DAY", "SEP 21, 2026"),
            ("49", "REPOSITORIES", "PUBLIC + PRIVATE"), ("6", "VENTURES", "IN FLIGHT"),
            ("#1", "NEURIPS 2026", "REALPDE, TRACK 1"), ("24", "OEIS TERMS", "MACHINE-PROVED")]
    tw = W / len(data)
    b = [frame(W, H, 22, CARD), grid(W, H, 24, op=.03, pid="mg"), comet(W, H, ACC, 22, 12)]
    for i, (num, l1, l2) in enumerate(data):
        x = i * tw + 30
        if i:
            b.append(f'<line x1="{i*tw:.0f}" x2="{i*tw:.0f}" y1="34" y2="{H-34}" stroke="{LINE}"/>')
        b.append(f'<rect x="{x}" y="38" width="0" height="3" fill="{ACC}"><animate attributeName="width" from="0" to="28" begin="{.2+i*.1}s" dur=".6s" fill="freeze"/></rect>')
        b.append(odometer(num, SERIF, 58, x, 112, INK, .3 + i * .12, f"od{i}"))
        b.append(f'<g opacity="0">{fade_up(.9 + i*.1, .6, 8)}{P(MONO_B, l1, 11.5, x, 142, INK, .1)}{P(MONO, l2, 11, x, 160, INK2, .1)}</g>')
    save("metrics.svg", W, H, "".join(b), "7,036 contributions in 2026, 298 in a single day, 49 repositories, 6 ventures, 1st NeurIPS 2026 RealPDE Track 1, 24 OEIS terms")


# ═══ SECTION HEADERS ═══════════════════════════════════════════════════
def header(num, title, right, name):
    W, H = 1280, 96
    tw = SERIF_S.width(title, 40)
    x0 = 70 + tw + 26
    rw = MONO.width(right, 12, .12)
    b = [P(MONO_B, num, 14, 0, 58, ACC, .1),
         f'<g opacity="0">{fade_up(.1, .7, 10)}{P(SERIF_S, title, 40, 44, 64, INK)}</g>',
         f'<line x1="{x0:.0f}" x2="{W - rw - 24:.0f}" y1="52" y2="52" stroke="{LINE}" stroke-width="1.5" pathLength="1" stroke-dasharray="1" stroke-dashoffset="1">'
         f'<animate attributeName="stroke-dashoffset" from="1" to="0" begin=".4s" dur="1.4s" fill="freeze" calcMode="spline" keyTimes="0;1" keySplines=".3 .7 .2 1"/></line>',
         f'<circle cy="52" r="3.5" fill="{ACC}"><animate attributeName="cx" values="{x0:.0f};{W - rw - 24:.0f}" begin=".4s" dur="1.4s" fill="freeze" calcMode="spline" keyTimes="0;1" keySplines=".3 .7 .2 1"/></circle>',
         P(MONO, right, 12, W, 57, INK2, .12, "end")]
    save(f"h-{name}.svg", W, H, "".join(b), title)


# ═══ VENTURE CARDS ═════════════════════════════════════════════════════
def venture(slug, name, logo, color, status, role, line, stats, link_label, recolor=None, logo_bg="#1b1b1f", pad=14):
    W, H = 630, 360
    b = [frame(W, H, 22, CARD),
         f'<defs><radialGradient id="cg-{slug}" cx="100%" cy="0%" r="80%"><stop offset="0" stop-color="{color}" stop-opacity=".22"/>'
         f'<stop offset="1" stop-color="{color}" stop-opacity="0"/></radialGradient></defs>',
         f'<rect x="1" y="1" width="{W-2}" height="{H-2}" rx="22" fill="url(#cg-{slug})"/>',
         comet(W, H, color, 22, 8, -(sum(map(ord, slug)) % 8))]
    # logo tile
    b.append(f'<g opacity="0">{fade_up(.1, .6, 10)}<rect x="32" y="32" width="84" height="84" rx="20" fill="{logo_bg}" stroke="{LINE}"/>'
             f'<image href="{logo_uri(logo, recolor)}" x="{32+pad}" y="{32+pad}" width="{84-2*pad}" height="{84-2*pad}" preserveAspectRatio="xMidYMid meet"/></g>')
    # status pill
    sw = MONO_B.width(status, 10.5, .12) + 40
    b.append(f'<rect x="{W-32-sw:.1f}" y="40" width="{sw:.1f}" height="28" rx="14" fill="{CARD2}" stroke="{LINE}"/>'
             f'<circle cx="{W-32-sw+16:.1f}" cy="54" r="4" fill="{color}"><animate attributeName="r" values="4;6;4" dur="1.8s" repeatCount="indefinite"/>'
             f'<animate attributeName="opacity" values="1;.4;1" dur="1.8s" repeatCount="indefinite"/></circle>'
             + P(MONO_B, status, 10.5, W - 32 - sw + 28, 58, INK, .12))
    b.append(f'<g opacity="0">{fade_up(.2, .7, 10)}{P(SERIF_S, name, 40, 136, 80, INK)}{P(MONO, role.upper(), 11, 137, 106, INK2, .1)}</g>')
    for i, ln in enumerate(SANS.wrap(line, 19, W - 64)[:2]):
        b.append(f'<g opacity="0">{fade_up(.35 + i*.08, .7, 8)}{P(SANS, ln, 19, 32, 168 + i*28, INK)}</g>')
    # stats
    cw = (W - 64) / len(stats)
    for i, (v, lab) in enumerate(stats):
        x = 32 + i * cw
        b.append(f'<line x1="{x:.1f}" x2="{x + cw - 18:.1f}" y1="238" y2="238" stroke="{LINE}"/>'
                 f'<line x1="{x:.1f}" x2="{x + cw - 18:.1f}" y1="238" y2="238" stroke="{color}" stroke-width="2" pathLength="1" stroke-dasharray="1" stroke-dashoffset="1">'
                 f'<animate attributeName="stroke-dashoffset" from="1" to="0" begin="{.5+i*.15}s" dur="1.1s" fill="freeze"/></line>')
        b.append(f'<g opacity="0">{fade_up(.6 + i*.15, .7, 8)}{P(SERIF_S, v, 30, x, 280, color if i == 0 else INK)}')
        for j, ll in enumerate(MONO.wrap(lab.upper(), 10.5, cw - 22)[:2]):
            b.append(P(MONO, ll, 10.5, x, 302 + j * 15, INK2, .06))
        b.append("</g>")
    b.append(P(MONO, link_label, 11, W - 58, H - 22, INK2, .1, "end") + arrow(W - 50, H - 26, color, .8))
    save(f"v-{slug}.svg", W, H, "".join(b), f"{name} — {line}")


def next_up():
    W, H = 1280, 150
    items = [("tenerium.svg", "Tenerium", "CAD for footwear design", "DEC 2026", "#5E5CE6", None, 10),
             ("sillylittlerobots.webp", "Silly Little Robots", "Funny gadget robots, build-your-own", "CONCEPT", "#B98BEF", None, 4),
             ("strawbelai.webp", "Strawbelai", "Breeding a black, sweet & tart strawberry", "BREEDING", "#d23a4e", None, 4)]
    b = [frame(W, H, 22, CARD), P(MONO_B, "NEXT UP", 11, 32, 34, ACC, .16)]
    cw = (W - 64) / 3
    for i, (lg, n, d, st, c, rc, pad) in enumerate(items):
        x = 32 + i * cw
        b.append(f'<g opacity="0">{fade_up(.2 + i*.15, .7, 10)}<rect x="{x}" y="52" width="70" height="70" rx="16" fill="#f4f1ea"/>'
                 f'<image href="{logo_uri(lg, rc)}" x="{x+pad}" y="{52+pad}" width="{70-2*pad}" height="{70-2*pad}" preserveAspectRatio="xMidYMid meet"/>'
                 f'{P(SERIF_S, n, 24, x+88, 80, INK)}{P(SANS, d, 14, x+88, 102, INK2)}'
                 f'<circle cx="{x+92}" cy="117" r="3" fill="{c}"/>{P(MONO_B, st, 10, x+101, 121, INK, .12)}</g>')
    save("next-up.svg", W, H, "".join(b), "Next up: Tenerium, Silly Little Robots, Strawbelai")


# ═══ SCOREBOARD ════════════════════════════════════════════════════════
def medal(cx, cy, tone, label):
    c = {"gold": ("#f5c451", "#a87412"), "silver": ("#d9dde3", "#7b818a"), "bronze": ("#d08a4f", "#7a4419"), "proof": ("#7f9cf5", "#33449a")}[tone]
    return (f'<g><path d="M{cx-14} {cy-44}l8 22h12l8-22z" fill="{c[1]}"/>'
            f'<circle cx="{cx}" cy="{cy}" r="27" fill="{c[0]}"/><circle cx="{cx}" cy="{cy}" r="21" fill="none" stroke="{c[1]}" stroke-width="2" stroke-dasharray="2 3"/>'
            f'{P(SERIF_S, label, 22, cx, cy + 8, c[1], 0, "middle")}'
            f'<circle cx="{cx}" cy="{cy}" r="27" fill="#fff" opacity="0"><animate attributeName="opacity" values="0;.35;0" dur="3.5s" begin="1s" repeatCount="indefinite"/></circle></g>')


def score(slug, tone, mlabel, rank, of, title, detail, frac, bar_label, link):
    W, H = 1280, 132
    b = [frame(W, H, 20, CARD), medal(72, 74, tone, mlabel),
         f'<g opacity="0">{fade_up(.1)}{P(SERIF, rank, 54, 130, 86, INK)}{P(MONO, of, 12, 132 + SERIF.width(rank, 54) + 10, 86, INK2, .08)}</g>',
         f'<g opacity="0">{fade_up(.25)}{P(SANS, title, 20, 440, 60, INK)}{P(MONO, detail, 11.5, 440, 86, INK2, .06)}</g>']
    bx, bw = 960, 260
    b.append(f'<rect x="{bx}" y="56" width="{bw}" height="8" rx="4" fill="{CARD2}" stroke="{LINE}"/>'
             f'<rect x="{bx}" y="56" width="0" height="8" rx="4" fill="{ACC}"><animate attributeName="width" from="0" to="{bw*frac:.1f}" begin=".4s" dur="1.6s" fill="freeze" calcMode="spline" keyTimes="0;1" keySplines=".2 .8 .2 1"/></rect>'
             + P(MONO_B, bar_label, 10.5, bx, 90, INK, .1) + P(MONO, link, 10.5, bx + bw, 90, INK2, .1, "end"))
    save(f"s-{slug}.svg", W, H, "".join(b), f"{title}: {rank} {of}")


# ═══ OPERATING SYSTEM (terminal) ═══════════════════════════════════════
def opsys():
    W = 1280
    rules = [("Ship in parallel, measure in series.", "Many bets at once. Every number traces back to an artifact."),
             ("Proposer is not judge.", "Models propose; Lean 4, SAT/DRAT or interval arithmetic decide."),
             ("Refutations are first-class.", "Killed ideas get logged, so nobody walks a dead end twice."),
             ("Design is the moat.", "Six years as a footwear designer: I draw the brand, the product and the code."),
             ("Offline and private by design.", "Local, air-gapped inference when the data deserves it.")]
    H = 96 + len(rules) * 76 + 30
    b = [frame(W, H, 20, "#0d0d0f"), f'<rect x="1" y="1" width="{W-2}" height="46" rx="20" fill="#151518"/><rect x="1" y="30" width="{W-2}" height="17" fill="#151518"/>',
         f'<line x1="0" x2="{W}" y1="47" y2="47" stroke="{LINE}"/>',
         '<circle cx="28" cy="24" r="6" fill="#ff5f57"/><circle cx="48" cy="24" r="6" fill="#febc2e"/><circle cx="68" cy="24" r="6" fill="#28c840"/>',
         P(MONO, "~/hadrien  —  cat operating-system.md", 12, W/2, 28, INK2, .04, "middle")]
    for i, (t, d) in enumerate(rules):
        y = 104 + i * 76
        bg = .4 + i * .45
        b.append(f'<g opacity="0">{fade_up(bg, .5, 6)}{P(MONO_B, f"0{i+1}", 14, 40, y, ACC, .1)}'
                 f'{P(SERIF_S, t, 28, 88, y + 2, INK)}{P(SANS, d, 16, 88, y + 30, INK2)}</g>')
    yc = 104 + len(rules) * 76 - 20
    b.append(f'<g opacity="0"><animate attributeName="opacity" from="0" to="1" begin="{.4+len(rules)*.45}s" dur=".1s" fill="freeze"/>'
             f'{P(MONO_B, "$", 14, 40, yc + 14, ACC)}<rect x="60" y="{yc}" width="9" height="18" fill="{INK}"><animate attributeName="opacity" values="1;0;1" dur="1s" repeatCount="indefinite"/></rect></g>')
    save("os.svg", W, H, "".join(b), "Operating system: " + "; ".join(r[0] for r in rules))


# ═══ REPO CARDS ════════════════════════════════════════════════════════
def repo(name, desc, lang, lc, tag):
    W, H = 410, 190
    b = [frame(W, H, 18, CARD), comet(W, H, lc, 18, 10, -(sum(map(ord, name)) % 10)),
         f'<path d="M28 30h12v15H28z" fill="none" stroke="{INK2}" stroke-width="1.6"/><path d="M31 34h6M31 38h6" stroke="{INK2}" stroke-width="1.4"/>',
         P(MONO_B, name, 15, 52, 43, INK)]
    for i, ln in enumerate(SANS.wrap(desc, 15, W - 56)[:3]):
        b.append(P(SANS, ln, 15, 28, 84 + i * 22, INK2))
    b.append(f'<circle cx="34" cy="{H-30}" r="6" fill="{lc}"/>' + P(MONO, lang, 11, 48, H - 26, INK, .06)
             + P(MONO, tag, 11, W - 28, H - 26, INK2, .08, "end"))
    save(f"r-{name}.svg", W, H, "".join(b), f"{name}: {desc}")


# ═══ CONTRIBUTION SKYLINE ══════════════════════════════════════════════
def skyline():
    cal = json.load(open(os.path.join(HERE, "calendar.json")))["data"]["viewer"]["contributionsCollection"]["contributionCalendar"]
    weeks = cal["weeks"]
    total = cal["totalContributions"]
    W, H = 1280, 500
    cw, dx, dy = 19.0, 8.0, -7.0          # week step, depth step (oblique projection)
    ox, oy = 120, 420
    mx = max(d["contributionCount"] for w in weeks for d in w["contributionDays"])
    bars = []
    peak = None
    for wi, w in enumerate(weeks):
        for d in w["contributionDays"]:
            bars.append((wi, d["weekday"], d["contributionCount"], d["date"]))
            if d["contributionCount"] == mx:
                peak = (wi, d["weekday"], d["date"])
    bars.sort(key=lambda t: (-t[1], t[0]))
    b = [f'<rect width="{W}" height="{H}" rx="22" fill="{BG}"/>', grid(W, H, 28, op=.03, pid="sg"),
         '<defs><linearGradient id="top" x1="0" y1="1" x2="0" y2="0"><stop offset="0" stop-color="#7a2a10"/><stop offset="1" stop-color="#ffb08a"/></linearGradient></defs>',
         f'<rect x=".5" y=".5" width="{W-1}" height="{H-1}" rx="22" fill="none" stroke="{LINE}"/>',
         P(MONO_B, "FIG. 02 — 2026, ONE BAR PER DAY", 11, 40, 50, ACC, .14),
         odometer(f"{total:,}", SERIF, 64, 40, 128, INK, .2, "skod"),
         P(MONO, "CONTRIBUTIONS SINCE JAN 1", 11, 42, 154, INK2, .1)]
    fw, bw = cw * 0.78, dx * 0.82            # bar footprint
    s, bd = 0.0, 0.0
    for wi, wd, c, date in bars:
        x0 = ox + wi * cw + wd * dx
        y0 = oy + wd * dy
        if c == 0:
            b.append(f'<path d="M{x0:.1f} {y0:.1f}h{fw:.1f}l{bw:.1f} {dy*0.82:.1f}h{-fw:.1f}z" fill="#1d1d21"/>')
            continue
        h = 6 + 230 * math.sqrt(c / mx)
        t = c / mx
        front = f"rgb({int(120+120*t)},{int(40+50*t)},{int(16+20*t)})"
        side = f"rgb({int(80+90*t)},{int(26+34*t)},{int(10+14*t)})"
        topc = f"rgb({int(200+55*t)},{int(110+80*t)},{int(60+90*t)})"
        bdy = dy * 0.82
        geo = (f'<path d="M{x0:.1f} {y0:.1f}h{fw:.1f}v{-h:.1f}h{-fw:.1f}z" fill="{front}"/>'
               f'<path d="M{x0+fw:.1f} {y0:.1f}l{bw:.1f} {bdy:.1f}v{-h:.1f}l{-bw:.1f} {-bdy:.1f}z" fill="{side}"/>'
               f'<path d="M{x0:.1f} {y0-h:.1f}h{fw:.1f}l{bw:.1f} {bdy:.1f}h{-fw:.1f}z" fill="{topc}"/>')
        delay = .4 + wi * 0.035 + (6 - wd) * 0.02
        b.append(f'<g transform="translate({x0:.1f} {y0:.1f})"><g transform="scale(1 0)">'
                 f'<animateTransform attributeName="transform" type="scale" from="1 0" to="1 1" begin="{delay:.2f}s" dur="1s" fill="freeze" calcMode="spline" keyTimes="0;1" keySplines=".2 .8 .2 1"/>'
                 f'<g transform="translate({-x0:.1f} {-y0:.1f})">{geo}</g></g></g>')
    # month labels along the front edge
    seen = set()
    for wi, w in enumerate(weeks):
        m = w["contributionDays"][0]["date"][5:7]
        if m not in seen:
            seen.add(m)
            lab = ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"][int(m) - 1]
            b.append(P(MONO, lab, 10.5, ox + wi * cw, oy + 30, INK3, .1))
    # peak callout
    if peak:
        wi, wd, date = peak
        px = ox + wi * cw + wd * dx + fw / 2
        py = oy + wd * dy - (6 + 230) - 8
        lx, ly = px + 70, py - 26
        b.append(f'<g opacity="0">{fade_up(2.6, .6, 6)}<path d="M{px:.1f} {py:.1f}L{lx-10:.1f} {ly:.1f}H{lx+150:.1f}" fill="none" stroke="{INK2}" stroke-width="1"/>'
                 f'<circle cx="{px:.1f}" cy="{py:.1f}" r="3" fill="{INK}"/>'
                 f'{P(MONO_B, f"PEAK  {mx} IN ONE DAY", 11, lx, ly - 8, INK, .1)}{P(MONO, "SEP 21, 2026", 10.5, lx, ly + 16, INK2, .1)}</g>')
    # small legend
    act = sum(1 for _, _, c, _ in bars if c)
    leg = [("ACTIVE DAYS", f"{act}"), ("LONGEST STREAK", "28 DAYS"), ("REPOSITORIES", "49")]
    for i, (k, v) in enumerate(leg):
        x = 42 + i * 130
        b.append(f'<g opacity="0">{fade_up(.6 + i*.1, .6, 6)}{P(SERIF_S, v, 24, x, 204, INK)}{P(MONO, k, 10, x, 224, INK2, .1)}</g>')
    save("skyline.svg", W, H, "".join(b), f"{total} contributions in 2026, peak {mx} in one day")


# ═══ FOOTER ════════════════════════════════════════════════════════════
def footer():
    W, H = 1280, 200
    def wave(a, ph, k):
        pts = [f"{x} {100 + a*math.sin(x/ k + ph):.1f}" for x in range(0, W + 1, 16)]
        return "M" + " L".join(pts)
    b = [frame(W, H, 22, BG)]
    for i, (a, k, op) in enumerate([(26, 90, .5), (18, 60, .3), (34, 130, .2)]):
        b.append(f'<path fill="none" stroke="{ACC}" stroke-opacity="{op}" stroke-width="1.5" d="{wave(a, 0, k)}">'
                 f'<animate attributeName="d" dur="{6+i*2}s" repeatCount="indefinite" values="{wave(a,0,k)};{wave(a,math.pi,k)};{wave(a,2*math.pi,k)}"/></path>')
    b.append(f'<rect x="200" y="54" width="880" height="92" rx="16" fill="{BG}" opacity=".85"/>')
    b.append(P(SERIF_S, "Open to co-founders, investors and hard problems.", 32, W/2, 100, INK, 0, "middle"))
    b.append(P(MONO, "CLERMONT-FERRAND, FRANCE  /  BUILDING FOR THE WORLD  /  FR + EN", 11, W/2, 128, INK2, .12, "middle"))
    save("footer.svg", W, H, "".join(b), "Open to co-founders, investors and hard problems.")


if __name__ == "__main__":
    hero(); metrics()
    button("linkedin", "linkedin", "LinkedIn", "HADRIEN LONJARET")
    button("kaggle", "kaggle", "Kaggle", "AGENT33")
    button("email", "mail", "Email", "PROTON MAIL")
    header("01", "Now building", "6 VENTURES IN FLIGHT", "building")
    header("02", "2026 scoreboard", "COMPETITIONS + RESEARCH", "scoreboard")
    header("03", "Operating system", "HOW THE WORK GETS DONE", "os")
    header("04", "Open research", "PUBLIC REPOSITORIES", "research")
    header("05", "Output", "ONE YEAR, EVERY DAY COUNTED", "output")
    header("06", "Stack", "WHAT IT IS BUILT WITH", "stack")
    venture("framework", "FRAMEWORK", "framework.svg", "#F48037", "PRE-ALPHA", "Co-founder · dev, management, CFO",
            "Design, test and build a bike frame, from first sketch to factory.",
            [("172", "forks in the catalogue"), ("ISO 4210-6", "fatigue cases + FEA"), ("4", "workspaces, one app")], "PREVIEW")
    venture("tesselle", "Tesselle", "tesselle-white.svg", "#6fb394", "IN DEVELOPMENT", "Founder · design and engineering",
            "A modular living surface: the function follows the tile.",
            [("500 mm", "grid"), ("48 V", "safe low voltage"), ("4", "circuit boards designed")], "PREVIEW", pad=16)
    venture("maliciousmusic", "Malicious Music", "maliciousmusic-white.svg", "#c46bb3", "IN DEVELOPMENT", "Founder · research and development",
            "Audioware: rebuild a track instead of cutting it apart.",
            [("0.91", "note F1 on unseen mixes"), ("96 %", "hits found, within 1 ms"), ("221", "automated tests")], "PREVIEW", pad=10)
    venture("otto", "Otto", "otto.svg", "#7DBE3C", "IN RESEARCH", "Solo research",
            "Artificial life from almost nothing.",
            [("100 %", "runs replayed byte for byte"), ("327", "trajectories regenerated"), ("7", "Rust crates")], "SITE")
    venture("belai", "Belai's Garden", "belai-oeillet.svg", "#e03a52", "IN DEVELOPMENT", "Founder · illustration and development",
            "Living flowers on screen, from bloom to fade.",
            [("533", "species drawn"), ("3,771", "colour variants"), ("30 days", "for a bouquet to fade")], "PREVIEW", logo_bg="#f4f1ea", pad=10)
    venture("aegaeon", "AEGAEON", "aegaeon.svg", "#5B8DEF", "RESEARCH · PAUSED", "Solo research and engineering",
            "A language model may propose. Only an exact checker may admit.",
            [("24", "new OEIS terms, certified"), ("47,319", "Metamath proofs re-checked"), ("62 to 9", "minutes, longest re-check")], "REPO", recolor="#f4f4f2", pad=14)
    next_up()
    score("realpde", "gold", "1", "1st", "TRACK 1, PHASE 1", "NeurIPS 2026 — RealPDE Challenge",
          "SIM2REAL WAKE FORECASTING  ·  4TH IN TRACK 2", 1.0, "1ST PLACE", "REPO")
    score("ptcg", "silver", "AG", "160th", "/ 6,807", "Kaggle — PTCG AI Battle Challenge",
          "IMITATION-TRAINED TRANSFORMER  ·  SILVER MEDAL", 1 - 160/6807, "TOP 2.4 %", "REPO")
    score("rogii", "bronze", "14", "858th", "/ 6,125", "Kaggle — ROGII Wellbore Geology",
          "1-D U-NET, CORRELATION VOLUME, GRU ROLLOUTS", 1 - 858/6125, "TOP 14 %", "REPO")
    score("oeis", "proof", "24", "24", "NEW TERMS", "OEIS A038372 — a(45) to a(68)",
          "DRAT PROOFS  ·  LEAN 4 KERNEL CHECKS", 1.0, "ALL PROVED", "CERTIFICATES")
    opsys()
    repo("aegaeon-showcase", "Substrate of verified laws: LLM encoders, Lean 4 kernel, DRAT certificates.", "Lean 4", "#5B8DEF", "RESEARCH")
    repo("realpde-neurips-2026", "Real turbulent wake forecasting: FNO with calibrated uncertainty bounds.", "Python", "#3572A5", "1ST · NEURIPS")
    repo("pokemon-tcg-ai-battle", "Transformer policy trained by imitation, seeded paired-arena evaluation.", "Python", "#3572A5", "SILVER · KAGGLE")
    repo("A038372-certificates", "New OEIS terms with witness sets, DRAT proofs and Lean 4 checks.", "Lean 4", "#5B8DEF", "MATH")
    repo("pam-trading-bot", "The market as a weighted council of behavioural tribes, voting every 15 s.", "Python", "#3572A5", "QUANT")
    repo("harmonies", "Online board-game adaptation: pure rules engine, bots, Supabase realtime, PWA.", "TypeScript", "#3178C6", "GAME")
    skyline()
    footer()
