#!/usr/bin/env python3
"""Two pictures of Matthew 8-9, side by side, and a movie that moves one into
the other:

  left:  the BibleProject-style 3-3-3 grid (with the two "Follow me!" figures),
         each circle's background tinted with the color of its 4 = 4 row and
         numbered 1-9;
  right: the "4 = 4" pairs (Single | Double) on row bands colored mostly like
         "The Genesis Melody" (rose pink, calling yellow, testing green,
         advent purple), with little people for the counts and words
         (2 Men / Pigs, Forgiven / Healed, Woman / Daughter).

The picture is built from layers (tints, badges, bands, headings, circles,
words); the still shows them all, the movie fades them in story by story
(1-9): tint and number the circle on the left, fade in what the right side
needs, fly the circle over, show its words.

Needs Pillow, numpy, scipy (and ffmpeg for the movie).  Usage:
    python3 tools/nine_miracles_pairs.py still public/images/nine-miracle-stories-grid.png \
        public/images/nine-miracle-stories-structures.png
    python3 tools/nine_miracles_pairs.py movie public/images/nine-miracle-stories-grid.png \
        out.mp4 [--size 0.3] [--fps 15]
Writes <out>.png (both panels), <out>-grid.png, <out>-pairs.png for a still.
"""
import argparse
import subprocess
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy import ndimage as nd

SCALE = 2  # source art is small; draw at 2x
DARK = "#1b212c"
SLIDE = "#1b212c"  # movie background (the slide's)
HAND = "/System/Library/Fonts/Supplemental/ChalkboardSE.ttc"  # index 2 = bold

# Each side of a row: (stories, people before the circles, people after, words).
# People: "man", "woman", "girl" (smaller woman).
ROWS = [  # label, band color, text color, single, double
    ("Unclean", "#f07ab4", DARK,  # rose (the pink candle), was creation pink #e273f3
     ([1], [], ["man"], []), ([5], ["man", "man"], [], ["2 Men", "Pigs"])),
    ("Powerless", "#f1c232", DARK,
     ([2], [], ["man"], []), ([6], ["man", "man"], [], ["Forgiven", "Healed"])),
    ("Life Givers", "#38761d", "#ffffff",
     ([3], [], ["woman"], []), ([7], ["woman", "girl"], [], ["Woman", "Daughter"])),
    ("Genesis", "#6a2c9e", "#ffffff",  # advent purple, was collapse purple #9900ff
     ([4], [], [], ["0"]), ([8, 9], ["man", "man", "man"], [], [])),
]
TINT_STRENGTH = 0.38  # circle backgrounds: this much band color over white


def tint_of(color):
    c = hex_rgb(color)
    return 255 * (1 - TINT_STRENGTH) + c * TINT_STRENGTH


TINT = {}  # filled in after hex_rgb is defined

# White areas inside each circle that are its background (the paralyzed man's
# is cut into pieces by the ropes), as indexes into the labels of
# white-inside-the-circle areas, found with a debug render.
BACKGROUND = {1: [1], 2: [1], 3: [1], 4: [1], 5: [1], 6: [1, 2, 3, 4, 5, 7],
              7: [1], 8: [1], 9: [1]}

# Movie timing (seconds).  Each story: tint + number, fade in band/heading,
# fly, words.  9 stories x STEP + holds = about 18 s.
HOLD_START, HOLD_END = 0.8, 1.5
STEP = 1.8
PHASES = {"tint": (0.0, 0.35), "band": (0.35, 0.7), "fly": (0.7, 1.4), "words": (1.4, 1.75)}


def hex_rgb(h):
    return np.array([int(h[i:i + 2], 16) for i in (1, 3, 5)], float)


for _r in ROWS:
    for _n in _r[3][0] + _r[4][0]:
        TINT[_n] = tint_of(_r[1])


def person(kind, h):
    """A little pictogram person, white with a dark outline, h pixels tall."""
    from PIL import ImageFilter
    U = 4  # drawing units -> pixels at 4x the 100-unit figure
    k = 0.74 if kind == "girl" else 1.0
    m = Image.new("L", (80 * U, 112 * U), 0)
    d = ImageDraw.Draw(m)

    def P(x, y):  # unit coords (figure 100 tall, feet at y=104) -> pixels
        return ((40 + (x - 30) * k) * U, (104 - (104 - y) * k) * U)

    def line(a, b, w):
        (x0, y0), (x1, y1) = P(*a), P(*b)
        r = w * k * U / 2
        d.line((x0, y0, x1, y1), fill=255, width=int(2 * r))
        for x, y in ((x0, y0), (x1, y1)):
            d.ellipse((x - r, y - r, x + r, y + r), fill=255)

    hx, hy = P(30, 14)
    hr = 10.5 * k * U
    d.ellipse((hx - hr, hy - hr, hx + hr, hy + hr), fill=255)
    line((21, 32), (12, 58), 8)  # arms
    line((39, 32), (48, 58), 8)
    if kind == "man":
        d.rounded_rectangle((*P(19, 28), *P(41, 64)), radius=7 * k * U, fill=255)
        line((25, 60), (24, 101), 9)  # legs
        line((35, 60), (36, 101), 9)
    else:  # dress
        d.polygon([P(22, 28), P(38, 28), P(49, 82), P(11, 82)], fill=255)
        d.rounded_rectangle((*P(19, 28), *P(41, 40)), radius=7 * k * U, fill=255)
        line((26, 80), (26, 101), 7)
        line((34, 80), (34, 101), 7)
    out = m.filter(ImageFilter.MaxFilter(4 * U - 1))  # outline 1.5 units thick
    im = Image.new("RGBA", m.size, (0, 0, 0, 0))
    im.paste(Image.new("RGBA", m.size, DARK), (0, 0), out)
    inner = m.filter(ImageFilter.MinFilter(3))
    im.paste(Image.new("RGBA", m.size, "#ffffff"), (0, 0), inner)
    bb = im.getbbox()
    im = im.crop((bb[0], 0, bb[2], im.height))
    w = max(1, round(im.width * h / im.height))
    return im.resize((w, h), Image.LANCZOS)


def font(size):
    return ImageFont.truetype(HAND, size * SCALE, index=2)


def card(w, h):
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(im).rounded_rectangle((0, 0, w - 1, h - 1), radius=22 * SCALE, fill="#ffffff")
    return im


def badge(n):
    S, r = SCALE, 14 * SCALE
    im = Image.new("RGBA", (2 * r + 2, 2 * r + 2), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.ellipse((1, 1, 2 * r, 2 * r), fill=DARK, outline="#ffffff", width=2 * S)
    d.text((r + 1, r + 1), str(n), font=font(18), fill="#ffffff", anchor="mm")
    return im


def text_layer(lines, fnt, color, line_h, anchor="lm"):
    """RGBA image of the lines; returns (image, offset of the anchor point)."""
    d0 = ImageDraw.Draw(Image.new("RGB", (1, 1)))
    boxes = [d0.textbbox((0, i * line_h), t, font=fnt, anchor=anchor) for i, t in enumerate(lines)]
    x0, y0 = min(b[0] for b in boxes) - 4, min(b[1] for b in boxes) - 4
    x1, y1 = max(b[2] for b in boxes) + 4, max(b[3] for b in boxes) + 4
    im = Image.new("RGBA", (x1 - x0, y1 - y0), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    for i, t in enumerate(lines):
        d.text((-x0, i * line_h - y0), t, font=fnt, fill=color, anchor=anchor)
    return im, (x0, y0)


class Scene:
    """Everything as positioned layers: name -> (RGBA image, (x, y))."""

    def __init__(self, src):
        S = SCALE
        im = Image.open(src).convert("RGBA")
        white = Image.new("RGBA", im.size, "#ffffff")
        plain = np.array(Image.alpha_composite(white, im).convert("RGB")).astype(float)
        g = np.array(Image.fromarray(plain.astype(np.uint8)).convert("L")).astype(int)
        lab, _ = nd.label(g < 235)
        objs = nd.find_objects(lab)
        big = [(i + 1, s) for i, s in enumerate(objs) if (lab[s] == i + 1).sum() > 5000]
        big.sort(key=lambda t: (round(t[1][0].start / 150), t[1][1].start))
        assert len(big) == 9, len(big)
        tinted = plain.copy()
        circ = {}
        for n, (k, _) in enumerate(big, 1):
            comp = lab == k
            # the "Follow me!" bubbles touch the banner shadows of 2 and 5: cut them off
            if n == 2:
                comp[148:] = False
            if n == 5:
                comp[330:] = False
            ink = nd.binary_closing((g < 140) & comp, iterations=1)
            body = nd.binary_fill_holes(ink)
            wl, m = nd.label(body & (g >= 200))
            big_white = [j for j in range(1, m + 1) if (wl == j).sum() > 40]
            fill = np.isin(wl, [big_white[i - 1] for i in BACKGROUND[n]])
            fill = nd.binary_dilation(fill) & body  # catch the anti-aliased edge
            tinted[fill] = tinted[fill] * TINT[n] / 255  # multiply: lines stay dark
            circ[n] = (comp, body, fill)
        tinted = tinted.clip(0, 255).astype(np.uint8)

        L = {}
        # ---- left panel: the 3-3-3 grid
        pad = 20 * S
        art = Image.fromarray(plain.astype(np.uint8)).resize((g.shape[1] * S, g.shape[0] * S), Image.LANCZOS)
        left = card(art.width + 2 * pad, art.height + 2 * pad)
        left.paste(art, (pad, pad))
        self.sprites, grid_at = {}, {}
        for n, (comp, body, fill) in circ.items():
            ys, xs = np.where(comp)
            y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
            grid_at[n] = (pad + x0 * S, pad + y0 * S)
            # tint overlay
            t = np.zeros((y1 - y0, x1 - x0, 4), np.uint8)
            t[..., :3] = tinted[y0:y1, x0:x1]
            t[..., 3] = np.where(fill[y0:y1, x0:x1], 255, 0)
            t = Image.fromarray(t, "RGBA")
            L[f"tint{n}"] = [t.resize((t.width * S, t.height * S), Image.LANCZOS), grid_at[n]]
            # the circle on its own (art + soft shadow), tinted, with its number
            c, b, gray = comp[y0:y1, x0:x1], body[y0:y1, x0:x1], g[y0:y1, x0:x1]
            shadow = c & ~b
            out = np.zeros((y1 - y0, x1 - x0, 4), np.uint8)
            out[..., :3] = tinted[y0:y1, x0:x1]
            out[..., :3][shadow] = 0
            sh = np.where(shadow, (255 - gray) * 1.6, 0).clip(0, 120).astype(np.uint8)
            out[..., 3] = np.where(b, 255, sh)
            sp = Image.fromarray(out, "RGBA")
            sp = sp.resize((sp.width * S, sp.height * S), Image.LANCZOS)
            # number on the circle's upper-left rim (not the banner's corner)
            row = np.where(b[45])[0]
            cx, r = (row.min() + row.max()) / 2, (row.max() - row.min()) / 2
            bw = badge(n).width
            bx = max(int((cx - 0.72 * r) * S - bw / 2), 0)
            by = max(int((r - 0.72 * r) * S - bw / 2), 0)
            sp.alpha_composite(badge(n), (bx, by))
            self.sprites[n] = sp
            L[f"gbadge{n}"] = [badge(n), (grid_at[n][0] + bx, grid_at[n][1] + by)]

        # ---- right panel: the 4 = 4 pairs
        f_head, f_row, f_eq, f_txt = font(40), font(30), font(48), font(30)
        gap, txt_gap, line_h = 12 * S, 14 * S, 38 * S
        ppl_h, ppl_step, ppl_gap = 84 * S, 0.8, 12 * S  # people overlap a little
        d0 = ImageDraw.Draw(Image.new("RGB", (1, 1)))
        figs = {k: person(k, ppl_h) for k in ("man", "woman", "girl")}

        def people(kinds):
            """One image of the people side by side, feet on one line."""
            if not kinds:
                return None
            xs_, x = [], 0
            for k in kinds:
                xs_.append(x)
                x += int(figs[k].width * ppl_step)
            w = xs_[-1] + figs[kinds[-1]].width
            im = Image.new("RGBA", (w, ppl_h), (0, 0, 0, 0))
            for k, x in zip(kinds, xs_):
                im.alpha_composite(figs[k], (x, 0))
            return im

        def text_w(lines):
            return max(d0.textbbox((0, 0), t, font=f_txt, anchor="ls")[2] for t in lines) if lines else 0

        def circles_w(ns):
            return sum(self.sprites[n].width for n in ns) + gap * (len(ns) - 1)

        # Fixed columns, so people and words line up from row to row:
        #   Single: circle (centered) | people or "0" (left edge lined up)
        #   Double: people (left edge lined up) | circles (the first one centered
        #           on the same line in every row) | words (lined up)
        man_w = figs["man"].width
        cpad = 20 * S
        s_circ = max(circles_w(r[3][0]) for r in ROWS)
        s_after = max(max((people(r[3][2]) or Image.new("L", (0, 0))).width, text_w(r[3][3])) for r in ROWS)
        d_ppl = max(people(r[4][1]).width for r in ROWS if r[4][1])
        first_w = max(self.sprites[r[4][0][0]].width for r in ROWS)
        d_words = max(text_w(r[4][3]) for r in ROWS)
        single_w = cpad + s_circ + ppl_gap + s_after + cpad
        d_cx = cpad + d_ppl + ppl_gap + first_w / 2  # every row's first double circle centers here
        d_ends = [d_cx - self.sprites[r[4][0][0]].width / 2 + circles_w(r[4][0]) for r in ROWS]
        d_wx = max(e for e, r in zip(d_ends, ROWS) if r[4][3]) + txt_gap  # the words column
        double_w = int(max(max(d_ends), d_wx + d_words) + cpad)

        margin, head_h, row_gap = 24 * S, 90 * S, 14 * S
        label_w = 210 * S
        eq_w = 60 * S
        row_h = max(p.height for p in self.sprites.values()) + 24 * S
        W = margin * 2 + label_w + single_w + eq_w + double_w
        H = margin * 2 + head_h + len(ROWS) * row_h + (len(ROWS) - 1) * row_gap
        right = card(W, H)
        xs = margin + label_w
        xd = xs + single_w + eq_w
        pair_at = {}
        for name, text, cx in (("head_single", "Single", xs + single_w / 2),
                               ("head_double", "Double", xd + double_w / 2)):
            im, (ox, oy) = text_layer([text], f_head, DARK, 0, "mm")
            L[name] = [im, (int(cx + ox), int(margin + head_h / 2 + oy))]
        y = margin + head_h
        self.row_of = {}
        self.reveals = {}  # layer name -> story whose landing shows it
        for r, (label, color, tcolor, single, double) in enumerate(ROWS):
            band = Image.new("RGBA", (W - 2 * margin, row_h), (0, 0, 0, 0))
            d = ImageDraw.Draw(band)
            d.rounded_rectangle((0, 0, band.width - 1, row_h - 1), radius=22 * S, fill=color)
            d.text((22 * S, row_h / 2), label, font=f_row, fill=tcolor, anchor="lm")
            d.text((xs - margin + single_w + eq_w / 2, row_h / 2), "=", font=f_eq, fill=tcolor, anchor="mm")
            L[f"band{r}"] = [band, (margin, y)]
            mid = y + row_h / 2
            ppl_y = int(mid - ppl_h / 2 + 6 * S)

            def place(ns, x):
                for n in ns:
                    sp = self.sprites[n]
                    pair_at[n] = (int(x), int(y + (row_h - sp.height) / 2))
                    self.row_of[n] = r
                    x += sp.width + gap

            def add(name, im, pos, story):
                L[name] = [im, (int(pos[0]), int(pos[1]))]
                self.reveals[name] = story

            def add_people(side, kinds, x, ns):
                # one layer per person; with more people than stories, the last
                # story brings the last person (8 lands: two men; 9 lands: the third)
                for i, k in enumerate(kinds):
                    story = ns[max(0, i - (len(kinds) - len(ns)))]
                    add(f"words{r}{side}p{i}", figs[k], (x, ppl_y), story)
                    x += int(figs[k].width * ppl_step)

            def add_words(side, lines, x, story, center=False):
                if not lines:
                    return
                im, (ox, oy) = text_layer(lines, f_txt, tcolor, line_h, "mm" if center else "lm")
                add(f"words{r}{side}t", im, (x + ox, mid - line_h * (len(lines) - 1) / 2 + oy), story)

            ns, _, after, lines = single
            sx = xs + cpad + (s_circ - circles_w(ns)) / 2
            place(ns, sx)
            col = xs + cpad + s_circ + ppl_gap  # the people / "0" column
            add_people("s", after, col, ns)
            add_words("s", lines, col + man_w / 2, ns[-1], center=True)

            ns, before, _, lines = double
            add_people("d", before, xd + cpad, ns)
            place(ns, xd + d_cx - self.sprites[ns[0]].width / 2)
            add_words("d", lines, xd + d_wx, ns[-1])
            y += row_h + row_gap

        # ---- the two panels side by side
        cpad, between = 30 * S, 60 * S
        self.W = cpad * 2 + left.width + between + right.width
        self.H = cpad * 2 + max(left.height, right.height)
        lx, ly = cpad, cpad + (self.H - 2 * cpad - left.height) // 2
        rx, ry = cpad + left.width + between, cpad
        self.left, self.right, self.left_at, self.right_at = left, right, (lx, ly), (rx, ry)
        for name in L:
            img, (x, y) = L[name]
            off = (lx, ly) if name.startswith(("tint", "gbadge")) else (rx, ry)
            L[name] = (img, (x + off[0], y + off[1]))
        for n in self.sprites:
            L[f"piece{n}"] = (self.sprites[n], (pair_at[n][0] + rx, pair_at[n][1] + ry))
        self.layers = L
        self.grid_at = {n: (grid_at[n][0] + lx, grid_at[n][1] + ly) for n in grid_at}

    # ---- drawing
    def base(self, bg):
        im = Image.new("RGBA", (self.W, self.H), bg)
        im.alpha_composite(self.left, self.left_at)
        im.alpha_composite(self.right, self.right_at)
        return im

    ORDER = ["tint", "gbadge", "head", "band", "piece", "words"]

    def draw(self, im, alpha, flying=()):
        """alpha: layer name -> 0..1 (missing = hidden); flying: [(n, x, y)]."""
        names = sorted(alpha, key=lambda k: next(i for i, p in enumerate(self.ORDER) if k.startswith(p)))
        for name in names:
            a = alpha[name]
            if a <= 0:
                continue
            img, pos = self.layers[name]
            if a < 1:
                img = img.copy()
                img.putalpha(img.getchannel("A").point(lambda v: int(v * a)))
            im.alpha_composite(img, pos)
        for n, x, y in flying:
            im.alpha_composite(self.sprites[n], (int(x), int(y)))
        return im


def all_layers(scene):
    return {k: 1.0 for k in scene.layers}


def still(scene, dst):
    stem = dst[:-4] if dst.endswith(".png") else dst
    both = scene.draw(scene.base((0, 0, 0, 0)), all_layers(scene))  # transparent: sits on the slide
    lx, ly = scene.left_at
    rx, ry = scene.right_at
    left = both.crop((lx, ly, lx + scene.left.width, ly + scene.left.height))
    right = both.crop((rx, ry, rx + scene.right.width, ry + scene.right.height))
    for im, path in ((both, stem + ".png"), (left, stem + "-grid.png"), (right, stem + "-pairs.png")):
        im.save(path)
        print(path, im.size)


def ease(t):
    t = min(max(t, 0.0), 1.0)
    return t * t * (3 - 2 * t)


def state_at(scene, t):
    """Layer alphas and flying circles at time t (seconds)."""
    alpha, flying = {}, []
    for n in range(1, 10):
        s = t - HOLD_START - (n - 1) * STEP
        if s < 0:
            break
        p = {k: ease((s - a) / (b - a)) for k, (a, b) in PHASES.items()}
        r = scene.row_of[n]
        alpha[f"tint{n}"] = alpha[f"gbadge{n}"] = p["tint"]
        if n <= 4:
            alpha[f"band{r}"] = p["band"]
        if n == 1:
            alpha["head_single"] = p["band"]
        if n == 5:
            alpha["head_double"] = p["band"]
        if p["fly"] >= 1:
            alpha[f"piece{n}"] = 1.0
        elif p["fly"] > 0:
            (x0, y0), (x1, y1) = scene.grid_at[n], scene.layers[f"piece{n}"][1]
            f = p["fly"]
            lift = np.sin(np.pi * f) * 60 * SCALE  # a little arc
            flying.append((n, x0 + (x1 - x0) * f, y0 + (y1 - y0) * f - lift))
        for name, story in scene.reveals.items():
            if story == n:
                alpha[name] = p["words"]
    return alpha, flying


def movie(scene, dst, size, fps):
    total = HOLD_START + 9 * STEP + HOLD_END
    w = int(scene.W * size) // 2 * 2  # even sizes for the video encoder
    h = int(scene.H * size) // 2 * 2
    base = scene.base(SLIDE)
    ff = subprocess.Popen(
        ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
         "-s", f"{w}x{h}", "-r", str(fps), "-i", "-",
         "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "20", "-movflags", "+faststart", dst],
        stdin=subprocess.PIPE)
    frames = int(round(total * fps))
    for i in range(frames):
        alpha, flying = state_at(scene, i / fps)
        im = scene.draw(base.copy(), alpha, flying).convert("RGB")
        if size != 1:
            im = im.resize((w, h), Image.BILINEAR)
        else:
            im = im.crop((0, 0, w, h))
        ff.stdin.write(im.tobytes())
    ff.stdin.close()
    ff.wait()
    print(dst, f"{w}x{h}", f"{frames} frames, {total:.1f} s")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("what", choices=["still", "movie"])
    ap.add_argument("src")
    ap.add_argument("dst")
    ap.add_argument("--size", type=float, default=1.0, help="movie scale, e.g. 0.3 for a quick draft")
    ap.add_argument("--fps", type=int, default=30)
    a = ap.parse_args()
    scene = Scene(a.src)
    if a.what == "still":
        still(scene, a.dst)
    else:
        movie(scene, a.dst, a.size, a.fps)
