#!/usr/bin/env python3
"""
One-off helper: turns a photo into
  assets/avatar_halftone.png   cut-out bust drawn as a fine halftone screen (orange -> bone), with a hairline outline
  assets/avatar_ascii.png      the same photo as ASCII art (face bone, hoodie orange) = back of the flipping bust
Needs: pip install pillow numpy scipy      Usage: python scripts/prepare_avatar.py path/to/photo.png
"""
import os, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy import ndimage

SRC = sys.argv[1] if len(sys.argv) > 1 else "avatar.png"
OUTDIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets")
CX, TOP, CWID = 1012, 110, 1300          # crop (centre-x, top, width) in source pixels; 4:5 portrait
OW, OH, SS = 480, 600, 2                 # output size and supersampling for smooth dots
PERIOD = 5.1                             # halftone cell size in output pixels

src = Image.open(SRC).convert("RGB")
crop = src.crop((CX - CWID // 2, TOP, CX + CWID // 2, TOP + int(CWID * 1.25)))
big = crop.resize((OW * SS, OH * SS), Image.LANCZOS)
small = crop.resize((OW, OH), Image.LANCZOS)

# background = near-white region connected to the border
a = np.asarray(small).astype(np.int16)
lab, _ = ndimage.label(a.min(axis=2) >= 228)
border = np.unique(np.concatenate([lab[0], lab[-1], lab[:, 0], lab[:, -1]]))
bg = np.isin(lab, border[border > 0])
mask = ndimage.grey_erosion((~bg).astype(np.float32), size=(3, 3)) > .5
mask = ndimage.binary_fill_holes(mask)
mask_big = np.asarray(Image.fromarray((mask * 255).astype(np.uint8)).resize((OW * SS, OH * SS), Image.BILINEAR)).astype(np.float32) / 255

rgb = np.asarray(big).astype(np.float32) / 255
lum = .299 * rgb[..., 0] + .587 * rgb[..., 1] + .114 * rgb[..., 2]
sub = lum[mask_big > .6]
lo, hi = np.percentile(sub, 2), np.percentile(sub, 99.5)
t = np.clip((lum - lo) / (hi - lo), 0, 1) ** .62        # lift shadows so hair keeps some dots
yy, xx = np.mgrid[0:OH * SS, 0:OW * SS].astype(np.float32)
p = PERIOD * SS
u, v = (xx + yy) / np.sqrt(2) / p, (xx - yy) / np.sqrt(2) / p
h = .5 + .25 * (np.cos(2 * np.pi * u) + np.cos(2 * np.pi * v))
on = ((h > (1 - t * 1.04)) & (mask_big > .5)).astype(np.float32)

orange, bone = np.array([255, 91, 15], np.float32), np.array([240, 232, 220], np.float32)
w = np.clip((t - .72) / .26, 0, 1)[..., None]
col = orange * (1 - w) + bone * w

# hairline outline of the cut-out (1-2 px just outside the silhouette)
ring = ndimage.binary_dilation(mask, iterations=2) & ~mask
ring_big = np.asarray(Image.fromarray((ring * 255).astype(np.uint8)).resize((OW * SS, OH * SS), Image.BILINEAR)).astype(np.float32) / 255
alpha = np.clip(on + ring_big * .55, 0, 1)
rgba = np.dstack([np.where(on[..., None] > 0, col, orange[None, None, :]), alpha * 255]).astype(np.uint8)
ht = Image.fromarray(rgba, "RGBA").resize((OW, OH), Image.LANCZOS)
ht.quantize(colors=32, method=Image.FASTOCTREE, dither=Image.NONE).save(os.path.join(OUTDIR, "avatar_halftone.png"), "PNG", optimize=True)

# ASCII back face
CW, CH = 60, 50
sm = np.asarray(crop.resize((CW, CH), Image.BOX)).astype(np.float32)
am = np.asarray(Image.fromarray((mask * 255).astype(np.uint8)).resize((CW, CH), Image.BOX)).astype(np.float32) / 255
L = (.299 * sm[..., 0] + .587 * sm[..., 1] + .114 * sm[..., 2]) / 255
msk = am > .5
l0, l1 = np.percentile(L[msk], 4), np.percentile(L[msk], 99)
tt = np.clip((L - l0) / (l1 - l0), 0, 1) ** .75
ramp = " .:-=+*#%@"
fadeS = np.ones(CH); f1 = int(CH * .86); fadeS[f1:] = np.linspace(1, .35, CH - f1)
chars, tone = [], []
for r in range(CH):
    rc, rt = "", ""
    for c in range(CW):
        if not msk[r, c]:
            rc += " "; rt += "b"; continue
        k = max(int(tt[r, c] * .999 * (len(ramp) - 1) * fadeS[r]), 2)
        rc += ramp[k]
        R, G, B = sm[r, c]
        rt += "o" if (G > R * 1.12 and G >= B * .8) else "b"
    chars.append(rc); tone.append(rt)
# render the ASCII map to a transparent PNG (cheap to animate, no text layout at view time)
FONTS = ["/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
         "/Library/Fonts/Menlo.ttc", "C:/Windows/Fonts/consola.ttf"]
font = None
for f in FONTS:
    if os.path.exists(f):
        font = ImageFont.truetype(f, 13); break
font = font or ImageFont.load_default()
CELLW, CELLH = OW // CW, OH // CH
img = Image.new("RGBA", (OW, OH), (0, 0, 0, 0))
dr = ImageDraw.Draw(img)
for r in range(CH):
    for c in range(CW):
        ch = chars[r][c]
        if ch != " ":
            dr.text((c * CELLW + 1, r * CELLH - 1), ch, font=font, fill=(255, 91, 15, 255) if tone[r][c] == "o" else (237, 233, 226, 255))
img.quantize(colors=16, method=Image.FASTOCTREE, dither=Image.NONE).save(os.path.join(OUTDIR, "avatar_ascii.png"), "PNG", optimize=True)
print("ok", os.path.getsize(os.path.join(OUTDIR, "avatar_halftone.png")), "bytes halftone,", os.path.getsize(os.path.join(OUTDIR, "avatar_ascii.png")), "bytes ascii")
