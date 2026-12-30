"""Build img/sailboat-wide-*.webp: the painting with extra sky and sea on both sides.

The extensions reuse the open water to the right of the boat, lined up on the horizon.
Each piece overlaps its neighbor and cross-fades into it, so only the outer 9% of the
painting (well clear of the boat) is blended. Run from the repo root:
    python3 tools/extend_painting.py [preview.jpg]
"""
import sys
from PIL import Image, ImageOps

src = Image.open("img/sailboat-3200.webp").convert("RGB")
W, H = src.size
px = lambda f: round(W * f)
EXT, LAP = px(.60), px(.09)               # added per side (total 2.2 paintings), overlap
HORIZON, LEFT_H, RIGHT_H = 665 / 918, 678 / 918, 661 / 918


def piece(a, b, target):
    """Painting from a to b (fractions of its width), horizon moved to `target`; a > b flips it."""
    c = src.crop((px(min(a, b)), 0, px(max(a, b)), H))
    h0, h1 = round(H * HORIZON), round(H * target)
    out = Image.new("RGB", c.size)
    out.paste(c.crop((0, 0, c.width, h0)).resize((c.width, h1), Image.LANCZOS), (0, 0))
    out.paste(c.crop((0, h0, c.width, H)).resize((c.width, H - h1), Image.LANCZOS), (0, h1))
    return ImageOps.mirror(out) if a > b else out


def lay(canvas, img, x):
    """Paste img at x, cross-fading its first LAP pixels over what is already there."""
    ramp = Image.new("L", (img.width, 1), 255)
    for i in range(LAP):
        t = i / (LAP - 1)
        ramp.putpixel((i, 0), round(255 * t * t * (3 - 2 * t)))
    canvas.paste(img, (x, 0), ramp.resize(img.size))


wide = Image.new("RGB", (W + 2 * EXT, H))
wide.paste(src, (EXT, 0))
lay(wide, piece(.52, .96, RIGHT_H), EXT + W - LAP)
lay(wide, piece(.87, .52, RIGHT_H), EXT + W + px(.35) - LAP)
# The left side is built the same way on a flipped canvas
wide = ImageOps.mirror(wide)
lay(wide, piece(.96, .52, LEFT_H), EXT + W - LAP)
lay(wide, piece(.60, .95, LEFT_H), EXT + W + px(.35) - LAP)
wide = ImageOps.mirror(wide)

for w in (1980, 3960):
    wide.resize((w, round(w * H / wide.width)), Image.LANCZOS).save(f"img/sailboat-wide-{w}.webp", quality=80, method=6)
if len(sys.argv) > 1:
    wide.resize((1500, round(1500 * H / wide.width)), Image.LANCZOS).save(sys.argv[1])
