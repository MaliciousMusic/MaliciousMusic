"""Generate the animated SVG assets of the GitHub profile README.

Same charter as the portfolio (lonjarethadrien.com): white paper, near-black
ink, burnt-orange accent, one colour per project; Fraunces for titles and
figures, Inter for text, JetBrains Mono for labels. Text is converted to paths
with those fonts, so it renders identically everywhere GitHub shows an <img>.
Data: calendar.json (GitHub GraphQL contributionCalendar, refreshed before a
build) and the project sheets of the portfolio (data/projets.mjs).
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

# ── palette : the portfolio's (lonjarethadrien.com, css/style.css), turned for GitHub's dark theme ──
# panels in GitHub's own dark greys and border, the portfolio's paper as ink, its burnt-orange accent lifted to
# stay readable on dark, one colour per project (dark ones lifted the same way, see lift)
PAPER, PAPER2, LINE = "#0d1117", "#151b23", "#262c36"
INK, INK2, INK3 = "#f2efe9", "#9ea3a9", "#656c76"
ACC = "#ef6a2e"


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


def fade_up(begin, dur=0.7, dy=14):
    return (f'<animate attributeName="opacity" from="0" to="1" begin="{begin}s" dur="{dur}s" fill="freeze"/>'
            f'<animateTransform attributeName="transform" type="translate" from="0 {dy}" to="0 0" begin="{begin}s" '
            f'dur="{dur}s" fill="freeze" calcMode="spline" keyTimes="0;1" keySplines=".2 .8 .2 1"/>')


def arrow(x, y, color, s=1.0):
    return (f'<path d="M{x} {y}h{14*s}M{x+8*s} {y-6*s}l{6*s} {6*s}-{6*s} {6*s}" fill="none" stroke="{color}" '
            f'stroke-width="{1.8*s}" stroke-linecap="round" stroke-linejoin="round"/>')


def mix(c, t, base=None):
    """c over base at opacity t (CSS color-mix in srgb)."""
    base = base or PAPER
    a = [int(c[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(base[i:i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{round(bb + (aa - bb) * t):02x}" for aa, bb in zip(a, b))


def lift(c):
    """A project colour readable on GitHub's dark panels: dark ones are mixed towards white."""
    r, g, b = (int(c[i:i + 2], 16) / 255 for i in (1, 3, 5))
    lum = .2126 * r + .7152 * g + .0722 * b
    return c if lum >= .5 else mix("#ffffff", min(.75, .5 - lum + .25), c)


def sheet(w, h, r=18, fill=PAPER):
    return f'<rect x=".5" y=".5" width="{w-1}" height="{h-1}" rx="{r}" fill="{fill}" stroke="{LINE}"/>'


def draw(x1, y1, x2, y2, color, begin=.3, dur=1.2, sw=1.5):
    """A line that draws itself in, like the portfolio's outlines."""
    return (f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="{color}" stroke-width="{sw}" pathLength="1" '
            f'stroke-dasharray="1" stroke-dashoffset="1"><animate attributeName="stroke-dashoffset" from="1" to="0" begin="{begin:.2f}s" '
            f'dur="{dur}s" fill="freeze" calcMode="spline" keyTimes="0;1" keySplines=".4 0 .2 1"/></line>')


def pulse_dot(cx, cy, color, r=4):
    return (f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{r}" fill="{color}"/>'
            f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{r}" fill="none" stroke="{color}" stroke-width="1.5">'
            f'<animate attributeName="r" values="{r};{r+6}" dur="2.4s" repeatCount="indefinite"/>'
            f'<animate attributeName="opacity" values=".55;0" dur="2.4s" repeatCount="indefinite"/></circle>')


def pill(x, y, text, color, bg=PAPER):
    """Status pill: white capsule, coloured dot, mono caps (portfolio .status)."""
    w = MONO_B.width(text, 10.5, .1) + 36
    return (f'<rect x="{x:.1f}" y="{y}" width="{w:.1f}" height="26" rx="13" fill="{bg}"/>' + pulse_dot(x + 14, y + 13, color, 3.5)
            + P(MONO_B, text, 10.5, x + 26, y + 17, INK, .1)), w


def tile(x, y, s, color, logo, pad, recolor=None, r=16):
    """Logo tile: the project's colour at 8 % on white, thin tinted border (portfolio .tile-logo)."""
    color = lift(color)
    return (f'<rect x="{x}" y="{y}" width="{s}" height="{s}" rx="{r}" fill="{mix(color, .12)}" stroke="{mix(color, .3, LINE)}"/>'
            f'<image href="{logo_uri(logo, recolor)}" x="{x+pad}" y="{y+pad}" width="{s-2*pad}" height="{s-2*pad}" preserveAspectRatio="xMidYMid meet"/>')


# ═══ LINK BUTTONS ══════════════════════════════════════════════════════
ICONS = {
    "linkedin": '<rect x="0" y="0" width="22" height="22" rx="5" fill="#0A66C2"/><rect x="4.5" y="8.5" width="3" height="9" fill="#fff"/><circle cx="6" cy="5.6" r="1.8" fill="#fff"/><path d="M10 8.5h2.9v1.3c.5-.9 1.6-1.5 3-1.5 2.4 0 3.1 1.5 3.1 3.8v5.4h-3v-4.8c0-1.1-.2-2-1.4-2s-1.6.9-1.6 2v4.8H10z" fill="#fff"/>',
    "kaggle": '<rect x="0" y="0" width="22" height="22" rx="5" fill="#20BEFF"/><path d="M6.5 4v14M7 12.5 14.5 5M8.6 10.8 15 18" stroke="#fff" stroke-width="2.6" stroke-linecap="round" fill="none"/>',
    "mail": '<rect x="0" y="0" width="22" height="22" rx="5" fill="#6D4AFF"/><rect x="4" y="6.5" width="14" height="10" rx="1.6" fill="none" stroke="#fff" stroke-width="1.7"/><path d="m4.6 7.4 6.4 5 6.4-5" fill="none" stroke="#fff" stroke-width="1.7" stroke-linejoin="round"/>',
}


def button(name, icon, label, sub, w=410):
    H = 72
    b = [sheet(w, H, 14), f'<g transform="translate(24 25)">{ICONS[icon]}</g>',
         P(SANS, label, 17, 62, 33, INK), P(MONO, sub, 11, 62, 52, INK2, .08)]
    # arrow slides right, like the portfolio's "more →"
    b.append(f'<g>{arrow(w - 48, 36, ACC)}<animateTransform attributeName="transform" type="translate" values="0 0;5 0;0 0" dur="2.2s" '
             f'begin="{(sum(map(ord, name)) % 7) * .3:.1f}s" repeatCount="indefinite"/></g>')
    save(f"btn-{name}.svg", w, H, "".join(b), label)


# ═══ METRICS (portfolio .hero-stats) ═══════════════════════════════════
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


def metrics(data):
    W, H = 1280, 196
    tw = W / len(data)
    b = [sheet(W, H, 18)]
    for i, (num, l1, l2) in enumerate(data):
        x = i * tw + 32
        if i:
            b.append(f'<line x1="{i*tw:.0f}" x2="{i*tw:.0f}" y1="36" y2="{H-36}" stroke="{LINE}"/>')
        b.append(draw(x, 42, x + 12, 42, ACC, .2 + i * .1, .5, 2))
        b.append(odometer(num, SERIF, 52, x, 108, INK, .3 + i * .12, f"od{i}"))
        b.append(f'<g opacity="0">{fade_up(.9 + i*.1, .6, 8)}{P(SANS, l1, 15, x, 138, INK2)}{P(MONO, l2.upper(), 10.5, x, 158, INK3, .1)}</g>')
    save("metrics.svg", W, H, "".join(b), ", ".join(f"{n} {a} {c}" for n, a, c in data))


# ═══ SECTION HEADERS (portfolio .block-head) ═══════════════════════════
def header(num, title, right, name):
    W, H = 1280, 112
    tw = SERIF_S.width(title, 44)
    x0 = 32 + MONO.width(num, 13) + 14 + tw + 28
    rw = MONO.width(right, 11.5, .1)
    x1 = W - 32 - rw - 24
    b = [sheet(W, H, 18), P(MONO, num, 13, 32, 46, INK2),
         f'<g opacity="0">{fade_up(.1, .7, 10)}{P(SERIF_S, title, 44, 32 + MONO.width(num, 13) + 14, 72, INK)}</g>',
         draw(x0, 58, x1, 58, LINE, .4, 1.4),
         f'<circle cy="58" r="3.5" fill="{ACC}"><animate attributeName="cx" values="{x0:.0f};{x1:.0f}" begin=".4s" dur="1.4s" fill="freeze" calcMode="spline" keyTimes="0;1" keySplines=".4 0 .2 1"/></circle>',
         P(MONO, right, 11.5, W - 32, 62, INK2, .1, "end")]
    save(f"h-{name}.svg", W, H, "".join(b), f"{num} — {title}")


# ═══ VENTURE CARDS (portfolio .card : tinted visual, then the body) ════
STATUT = {"en-cours": "IN PROGRESS", "pause": "PAUSED", "projet": "PROJECT", "termine": "DONE"}


def venture(slug, name, logo, color, statut, role, line, stats, link_label, recolor=None, pad=0, logo_h=104):
    W, H, V = 630, 420, 176
    color = lift(color)
    b = [f'<defs><clipPath id="vc-{slug}"><rect width="{W}" height="{H}" rx="18"/></clipPath>'
         f'<radialGradient id="vg-{slug}" cx="70%" cy="30%" r="60%"><stop offset="0" stop-color="{color}" stop-opacity=".26"/>'
         f'<stop offset="1" stop-color="{color}" stop-opacity="0"/></radialGradient></defs>',
         sheet(W, H, 18, PAPER2),
         f'<g clip-path="url(#vc-{slug})"><rect width="{W}" height="{V}" fill="{mix(color, .1, PAPER2)}"/><rect width="{W}" height="{V}" fill="url(#vg-{slug})"/></g>',
         f'<line x1="0" x2="{W}" y1="{V}" y2="{V}" stroke="{mix(color, .3, LINE)}"/>']
    lw = logo_h
    b.append(f'<g opacity="0">{fade_up(.1, .8, 12)}<image href="{logo_uri(logo, recolor)}" x="{(W-lw)/2+pad:.1f}" y="{(V-lw)/2:.1f}" width="{lw}" height="{lw}" preserveAspectRatio="xMidYMid meet"/></g>')
    pl, pw = pill(32, V + 26, STATUT[statut], color)
    b.append(pl + P(MONO, role, 11, 32 + pw + 12, V + 43, INK2, .04))
    b.append(f'<g opacity="0">{fade_up(.2, .7, 10)}{P(SERIF_S, name, 36, 32, V + 92, INK)}</g>')
    for i, ln in enumerate(SANS.wrap(line, 16.5, W - 64)[:2]):
        b.append(f'<g opacity="0">{fade_up(.3 + i*.08, .7, 8)}{P(SANS, ln, 16.5, 32, V + 122 + i*24, INK2)}</g>')
    cw = (W - 64) / len(stats)
    for i, (v, lab) in enumerate(stats):
        x = 32 + i * cw
        b.append(f'<g opacity="0">{fade_up(.5 + i*.12, .7, 8)}{P(SERIF_S, v, 26, x, H - 52, color if i == 0 else INK)}')
        for j, ll in enumerate(MONO.wrap(lab.upper(), 9.5, cw - 18)[:2]):
            b.append(P(MONO, ll, 9.5, x, H - 32 + j * 13, INK2, .06))
        b.append("</g>")
    lw2 = SANS.width(link_label, 13)
    b.append(f'{P(SANS, link_label, 13, W - 60 - lw2, V + 43, color)}<g>{arrow(W - 52, V + 38, color, .8)}'
             f'<animateTransform attributeName="transform" type="translate" values="0 0;5 0;0 0" dur="2.4s" repeatCount="indefinite"/></g>')
    save(f"v-{slug}.svg", W, H, "".join(b), f"{name} — {line}")


def next_up():
    W, H = 1280, 164
    items = [("tenerium.svg", "Tenerium", "CAD software for footwear industrial design", "FROM DEC. 2026", "#5E5CE6", 12),
             ("sillylittlerobots.webp", "Silly Little Robots", "Funny little gadget robots, to build yourself", "PROJECT", "#B98BEF", 6),
             ("strawbelai.webp", "Strawbelai", "Breeding a black, sweet and tart strawberry", "BREEDING", "#111111", 6)]
    b = [sheet(W, H, 18), pulse_dot(38, 36, ACC, 3.5), P(MONO_B, "NEXT UP", 11, 50, 40, INK2, .14)]
    cw = (W - 64) / 3
    for i, (lg, n, d, st, c, pad) in enumerate(items):
        x = 32 + i * cw
        b.append(f'<g opacity="0">{fade_up(.2 + i*.15, .7, 10)}{tile(x, 62, 72, c, lg, pad)}'
                 f'{P(SERIF_S, n, 24, x+90, 88, INK)}{P(SANS, d, 13.5, x+90, 110, INK2)}'
                 f'<circle cx="{x+94}" cy="127" r="3" fill="{lift(c)}"/>{P(MONO_B, st, 10, x+103, 131, INK, .1)}</g>')
    save("next-up.svg", W, H, "".join(b), "Next up: Tenerium, Silly Little Robots, Strawbelai")


# ═══ SCOREBOARD ════════════════════════════════════════════════════════
def score(slug, color, logo, pad, rank, of, title, detail, frac, bar_label, link, recolor=None):
    W, H = 1280, 128
    color = lift(color)
    b = [sheet(W, H, 18), f'<g opacity="0">{fade_up(.05)}{tile(28, 24, 80, color, logo, pad, recolor, 18)}</g>',
         f'<g opacity="0">{fade_up(.1)}{P(SERIF, rank, 50, 134, 82, color)}{P(MONO, of, 11.5, 136 + SERIF.width(rank, 50) + 10, 82, INK2, .08)}</g>',
         f'<g opacity="0">{fade_up(.25)}{P(SANS, title, 19, 440, 58, INK)}{P(MONO, detail, 11, 440, 84, INK2, .06)}</g>']
    bx, bw = 966, 282
    b.append(f'<rect x="{bx}" y="56" width="{bw}" height="4" rx="2" fill="{LINE}"/>'
             f'<rect x="{bx}" y="56" width="0" height="4" rx="2" fill="{color}"><animate attributeName="width" from="0" to="{bw*frac:.1f}" begin=".4s" dur="1.6s" fill="freeze" calcMode="spline" keyTimes="0;1" keySplines=".2 .8 .2 1"/></rect>'
             + P(MONO_B, bar_label, 10.5, bx, 86, INK, .1) + P(MONO, link, 10.5, bx + bw, 86, INK2, .1, "end"))
    save(f"s-{slug}.svg", W, H, "".join(b), f"{title}: {rank} {of}")


# ═══ OPERATING SYSTEM (portfolio .p-points) ════════════════════════════
def opsys():
    W = 1280
    rules = [("Ship in parallel, measure in series.", "Many bets at once. Every number traces back to an artifact."),
             ("Proposer is not judge.", "Models propose; Lean 4, SAT/DRAT or interval arithmetic decide."),
             ("Refutations are first-class.", "Killed ideas get logged, so nobody walks a dead end twice."),
             ("Design is the moat.", "Six years as a footwear designer: I draw the brand, the product and the code."),
             ("Offline and private by design.", "Local, air-gapped inference when the data deserves it.")]
    RH = 82
    H = 28 + len(rules) * RH + 20
    b = [sheet(W, H, 18)]
    for i, (t, d) in enumerate(rules):
        y = 28 + i * RH
        bg = .2 + i * .25
        if i:
            b.append(draw(32, y, W - 32, y, LINE, bg, .9, 1))
        b.append(f'<g opacity="0">{fade_up(bg, .6, 6)}<rect x="36" y="{y+30}" width="10" height="2" fill="{ACC}"/>'
                 f'{P(MONO, f"0{i+1}", 12, W - 32, y + 36, INK3, .1, "end")}'
                 f'{P(SERIF_S, t, 26, 64, y + 40, INK)}{P(SANS, d, 15.5, 64, y + 64, INK2)}</g>')
    save("os.svg", W, H, "".join(b), "Operating system: " + "; ".join(r[0] for r in rules))


# ═══ REPO CARDS ════════════════════════════════════════════════════════
def repo(name, desc, lang, lc, tag):
    W, H = 410, 196
    b = [sheet(W, H, 18), f'<path d="M28 30h12v15H28z" fill="none" stroke="{INK2}" stroke-width="1.6"/><path d="M31 34h6M31 38h6" stroke="{INK2}" stroke-width="1.4"/>',
         P(MONO_B, name, 14.5, 52, 43, INK)]
    for i, ln in enumerate(SANS.wrap(desc, 15, W - 56)[:3]):
        b.append(P(SANS, ln, 15, 28, 84 + i * 22, INK2))
    tw = MONO.width(tag, 10, .08) + 18
    b.append(f'<circle cx="34" cy="{H-32}" r="5.5" fill="{lc}"/>' + P(MONO, lang, 11, 48, H - 28, INK, .06)
             + f'<rect x="{W-28-tw:.1f}" y="{H-45}" width="{tw:.1f}" height="24" rx="6" fill="none" stroke="{LINE}"/>'
             + P(MONO, tag, 10, W - 28 - tw / 2, H - 29, INK2, .08, "middle"))
    save(f"r-{name}.svg", W, H, "".join(b), f"{name}: {desc}")


# ═══ CONTRIBUTION SKYLINE ══════════════════════════════════════════════
MOIS = ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"]
fdate = lambda d: f"{MOIS[int(d[5:7]) - 1]} {int(d[8:10])}, {d[:4]}"


def calendar():
    cal = json.load(open(os.path.join(HERE, "calendar.json")))["data"]["viewer"]["contributionsCollection"]["contributionCalendar"]
    today = __import__("datetime").date.today().isoformat()
    days = sorted((d for w in cal["weeks"] for d in w["contributionDays"]), key=lambda d: d["date"])
    past = [d for d in days if d["date"] <= today]
    peak = max(past, key=lambda d: d["contributionCount"])
    best = cur = 0
    for d in past:
        cur = cur + 1 if d["contributionCount"] else 0
        best = max(best, cur)
    return cal, today, peak, best, sum(1 for d in past if d["contributionCount"])


def skyline(repos):
    cal, today, peak, streak, active = calendar()
    weeks, total = cal["weeks"], cal["totalContributions"]
    W, H = 1280, 520
    cw, dx, dy = 19.0, 8.0, -7.0
    ox, oy = 120, 440
    mx = peak["contributionCount"]
    bars = []
    for wi, w in enumerate(weeks):
        for d in w["contributionDays"]:
            if d["date"] <= today:
                bars.append((wi, d["weekday"], d["contributionCount"], d["date"]))
    bars.sort(key=lambda t: (-t[1], t[0]))
    b = [sheet(W, H, 18), P(MONO, "FIG. 01 — 2026, ONE BAR PER DAY", 11, 40, 52, INK2, .12),
         odometer(f"{total:,}", SERIF, 64, 40, 130, INK, .2, "skod"),
         P(MONO, "CONTRIBUTIONS SINCE JAN 1", 10.5, 42, 156, INK2, .1)]
    fw, bw = cw * 0.78, dx * 0.82
    bdy = dy * 0.82
    pk = None
    for wi, wd, c, date in bars:
        x0 = ox + wi * cw + wd * dx
        y0 = oy + wd * dy
        if c == 0:
            b.append(f'<path d="M{x0:.1f} {y0:.1f}h{fw:.1f}l{bw:.1f} {bdy:.1f}h{-fw:.1f}z" fill="{LINE}"/>')
            continue
        h = 5 + 236 * math.sqrt(c / mx)
        t = math.sqrt(c / mx)
        front = mix(ACC, .3 + .7 * t, PAPER2)
        side, topc = mix("#000000", .38, front), mix("#ffc3a3", .25 + .75 * t, PAPER2)
        geo = (f'<path d="M{x0:.1f} {y0:.1f}h{fw:.1f}v{-h:.1f}h{-fw:.1f}z" fill="{front}"/>'
               f'<path d="M{x0+fw:.1f} {y0:.1f}l{bw:.1f} {bdy:.1f}v{-h:.1f}l{-bw:.1f} {-bdy:.1f}z" fill="{side}"/>'
               f'<path d="M{x0:.1f} {y0-h:.1f}h{fw:.1f}l{bw:.1f} {bdy:.1f}h{-fw:.1f}z" fill="{topc}"/>')
        delay = .4 + wi * 0.035 + (6 - wd) * 0.02
        b.append(f'<g transform="translate({x0:.1f} {y0:.1f})"><g transform="scale(1 0)">'
                 f'<animateTransform attributeName="transform" type="scale" from="1 0" to="1 1" begin="{delay:.2f}s" dur="1s" fill="freeze" calcMode="spline" keyTimes="0;1" keySplines=".2 .8 .2 1"/>'
                 f'<g transform="translate({-x0:.1f} {-y0:.1f})">{geo}</g></g></g>')
        if date == peak["date"]:
            pk = (x0 + fw / 2, y0 - h)
    seen = set()
    for wi, w in enumerate(weeks):
        m = w["contributionDays"][0]["date"][5:7]
        if m not in seen:
            seen.add(m)
            b.append(P(MONO, MOIS[int(m) - 1], 10.5, ox + wi * cw, oy + 32, INK3, .1))
    if pk:
        px, py = pk[0], pk[1] - 8
        lx, ly = px - 230, py - 30
        b.append(f'<g opacity="0">{fade_up(2.8, .6, 6)}<path d="M{px:.1f} {py:.1f}L{lx+170:.1f} {ly:.1f}H{lx:.1f}" fill="none" stroke="{INK2}" stroke-width="1"/>'
                 f'<circle cx="{px:.1f}" cy="{py:.1f}" r="3" fill="{INK}"/>'
                 f'{P(MONO_B, f"PEAK  {mx} IN ONE DAY", 11, lx, ly - 8, INK, .1)}{P(MONO, fdate(peak["date"]), 10.5, lx, ly + 16, INK2, .1)}</g>')
    leg = [("ACTIVE DAYS", f"{active}"), ("LONGEST STREAK", f"{streak} DAYS"), ("REPOSITORIES", f"{repos}")]
    for i, (k, v) in enumerate(leg):
        x = 42 + i * 140
        b.append(f'<g opacity="0">{fade_up(.6 + i*.1, .6, 6)}{P(SERIF_S, v, 24, x, 206, INK)}{P(MONO, k, 10, x, 226, INK2, .1)}</g>')
    save("contributions.svg", W, H, "".join(b), f"{total} contributions in 2026, peak {mx} in one day")


# ═══ LANGUAGE STACK (share of code, by bytes, across every repository) ═
LANG_COLORS = {"HTML": "#e34c26", "Python": "#3572A5", "JavaScript": "#f1e05a", "TypeScript": "#3178c6", "CSS": "#663399",
               "Rust": "#dea584", "PLpgSQL": "#336790", "Solidity": "#AA6746", "Lean": "#5B8DEF", "Shell": "#89e051",
               "Astro": "#ff5a03", "PHP": "#4F5D95", "Vue": "#41b883", "C": "#555555"}


def languages():
    data = json.load(open(os.path.join(HERE, "languages.json")))
    tot = sum(data["bytes"].values())
    top = list(data["bytes"].items())[:8]
    rest = tot - sum(v for _, v in top)
    rows = [(k, v / tot, lift(LANG_COLORS.get(k, INK3))) for k, v in top] + ([("Other", rest / tot, INK3)] if rest else [])
    W, H = 1280, 300
    x0, x1, y, bh = 40, W - 40, 96, 26
    b = [sheet(W, H, 18), P(MONO, f"FIG. 02 — SHARE OF CODE ACROSS {data['repositories']} REPOSITORIES, BY BYTES", 11, x0, 52, INK2, .12),
         f'<clipPath id="lgclip"><rect x="{x0}" y="{y}" width="{x1-x0}" height="{bh}" rx="{bh/2}"/></clipPath>',
         f'<rect x="{x0}" y="{y}" width="{x1-x0}" height="{bh}" rx="{bh/2}" fill="{PAPER2}"/><g clip-path="url(#lgclip)">']
    x = x0
    for i, (k, f, c) in enumerate(rows):
        w = (x1 - x0) * f
        b.append(f'<rect x="{x:.1f}" y="{y}" width="0" height="{bh}" fill="{c}"><animate attributeName="width" from="0" to="{max(w - 2, 1):.1f}" '
                 f'begin="{.3 + i*.12:.2f}s" dur=".8s" fill="freeze" calcMode="spline" keyTimes="0;1" keySplines=".2 .8 .2 1"/></rect>')
        x += w
    b.append('</g>')
    cols, cw = 3, (x1 - x0) / 3
    for i, (k, f, c) in enumerate(rows):
        cx, cy = x0 + (i % cols) * cw, 172 + (i // cols) * 40
        pct = f"{f*100:.1f} %" if f >= .001 else "<0.1 %"
        b.append(f'<g opacity="0">{fade_up(.9 + i*.08, .6, 6)}<circle cx="{cx+6:.1f}" cy="{cy-6:.1f}" r="6" fill="{c}"/>'
                 f'{P(SANS, k, 19, cx + 24, cy, INK)}{P(MONO, pct, 15, cx + cw - 40, cy, INK, .05, "end")}</g>')
    save("languages.svg", W, H, "".join(b), ", ".join(f"{k} {f*100:.1f}%" for k, f, _ in rows))


# ═══ FOOTER (portfolio .contact) ═══════════════════════════════════════
def footer():
    W, H = 1280, 210
    a, c = "Open to co-founders, investors and ", "hard problems."
    wa, wc = SERIF_S.width(a, 36), SERIF_S.width(c, 36)
    x = (W - wa - wc) / 2
    b = [sheet(W, H, 18), f'<g opacity="0">{fade_up(.1, .8, 10)}{P(SERIF_S, a, 36, x, 98, INK)}{P(SERIF_S, c, 36, x + wa, 98, ACC)}</g>',
         draw(x + wa, 112, x + wa + wc, 112, ACC, .9, .9, 2),
         P(MONO, "CLERMONT-FERRAND, FRANCE  /  BUILDING FOR THE WORLD  /  FR + EN", 11, W / 2, 150, INK2, .12, "middle")]
    save("footer.svg", W, H, "".join(b), "Open to co-founders, investors and hard problems.")


if __name__ == "__main__":
    REPOS = json.load(open(os.path.join(HERE, "languages.json")))["repositories"]
    cal, today, peak, streak, active = calendar()
    total = cal["totalContributions"]
    metrics([(f"{total:,}", "contributions", "in 2026"), (str(peak["contributionCount"]), "in a single day", fdate(peak["date"])),
             (str(REPOS), "repositories", "public + private"), ("6", "ventures", "in flight"),
             ("1st", "NeurIPS 2026 RealPDE", "track 1"), ("24", "new OEIS terms", "machine-proved")])
    button("linkedin", "linkedin", "LinkedIn", "HADRIEN LONJARET")
    button("kaggle", "kaggle", "Kaggle", "AGENT33")
    button("email", "mail", "Email", "PROTON MAIL")
    header("01", "Output", "ONE YEAR, EVERY DAY COUNTED", "graph")
    header("02", "Stack", "WHAT IT IS BUILT WITH", "stack")
    header("03", "Now building", "6 VENTURES IN FLIGHT", "building")
    header("04", "2026 scoreboard", "COMPETITIONS + RESEARCH", "scoreboard")
    header("05", "Operating system", "HOW THE WORK GETS DONE", "os")
    header("06", "Open research", "PUBLIC REPOSITORIES", "research")
    # ventures : the portfolio's sheets (data/projets.mjs : couleur, logo, statut, role, accroche, chiffres)
    venture("framework", "FRAMEWORK", "framework.svg", "#F48037", "en-cours", "Co-founder · development, management, CFO",
            "Design, test and build a bike frame, from first sketch to factory.",
            [("Upcoming", "beta"), ("172", "forks in the catalogue"), ("5", "app languages, upcoming")], "Preview")
    venture("tesselle", "Tesselle", "tesselle.svg", "#4E7D68", "en-cours", "Founder · design and engineering",
            "A modular living surface: the function follows the tile.",
            [("500 mm", "grid"), ("48 V", "safe low voltage"), ("4", "circuit boards designed")], "Preview", logo_h=118)
    venture("maliciousmusic", "Malicious Music", "maliciousmusic-white.svg", "#692D5D", "en-cours", "Founder · research and development",
            "Audioware: rebuild a track instead of cutting it apart.",
            [("0.91", "note F1 on unseen mixes"), ("96 %", "hits found, within 1 ms"), ("221", "automated tests")], "Preview")
    venture("otto", "Otto", "otto.svg", "#7DBE3C", "en-cours", "Solo research",
            "Artificial life from almost nothing.",
            [("100 %", "runs replayed byte for byte"), ("327", "trajectories regenerated"), ("7", "Rust crates")], "Site", logo_h=120)
    venture("belai", "Belai's Garden", "belai-oeillet.svg", "#C8102E", "en-cours", "Founder · illustration and development",
            "Living flowers on screen, from bloom to fade.",
            [("533", "species drawn"), ("3,771", "colour variants"), ("30 days", "for a bouquet to fade")], "Preview")
    venture("aegaeon", "AEGAEON", "aegaeon.svg", "#5B8DEF", "pause", "Solo research and engineering",
            "A language model may propose. Only an exact checker may admit.",
            [("24", "new OEIS terms, certified"), ("47,319", "Metamath proofs re-checked"), ("62 to 9 min", "longest proof re-check")], "Repo", recolor="#5B8DEF", logo_h=96)
    next_up()
    score("realpde", "#2F7FD1", "realpde.svg", 12, "1st", "TRACK 1, PHASE 1", "NeurIPS 2026 — RealPDE Challenge",
          "SIM2REAL WAKE FORECASTING  ·  4TH IN TRACK 2", 1.0, "1ST PLACE", "REPO")
    score("ptcg", "#E3B23C", "pokemon-tcg-pocket.webp", 10, "160th", "/ 6,807", "Kaggle — PTCG AI Battle Challenge",
          "IMITATION-TRAINED TRANSFORMER  ·  SILVER MEDAL", 1 - 160/6807, "TOP 2.4 %", "REPO")
    score("rogii", "#A0703C", "rogii.webp", 12, "858th", "/ 6,125", "Kaggle — ROGII Wellbore Geology",
          "1-D U-NET, CORRELATION VOLUME, GRU ROLLOUTS", 1 - 858/6125, "TOP 14 %", "REPO")
    score("oeis", "#4A63C9", "oeis.svg", 14, "24", "NEW TERMS", "OEIS A038372 — a(45) to a(68)",
          "DRAT PROOFS  ·  LEAN 4 KERNEL CHECKS", 1.0, "ALL PROVED", "CERTIFICATES")
    opsys()
    repo("aegaeon-showcase", "Substrate of verified laws: LLM encoders, Lean 4 kernel, DRAT certificates.", "Lean 4", "#5B8DEF", "RESEARCH")
    repo("realpde-neurips-2026", "Real turbulent wake forecasting: FNO with calibrated uncertainty bounds.", "Python", "#3572A5", "1ST · NEURIPS")
    repo("pokemon-tcg-ai-battle", "Transformer policy trained by imitation, seeded paired-arena evaluation.", "Python", "#3572A5", "SILVER · KAGGLE")
    repo("A038372-certificates", "New OEIS terms with witness sets, DRAT proofs and Lean 4 checks.", "Lean 4", "#5B8DEF", "MATH")
    repo("pam-trading-bot", "The market as a weighted council of behavioural tribes, voting every 15 s.", "Python", "#3572A5", "QUANT")
    repo("harmonies", "Online board-game adaptation: pure rules engine, bots, Supabase realtime, PWA.", "TypeScript", "#3178C6", "GAME")
    skyline(REPOS)
    languages()
    footer()
