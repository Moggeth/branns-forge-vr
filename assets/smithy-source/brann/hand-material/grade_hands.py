# Deterministic grading of the CC0 Miodrag Sejic hand atlas into Brann's smith-hand material.
# usage: python grade_hands.py <baseColor.png> <normal.png> <occlusionRoughnessMetallic.png> <out_dir>
# Needs numpy + Pillow only. No randomness: same inputs -> identical outputs.
import gzip
import json
import os
from pathlib import Path
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

base_p, nrm_p, orm_p, out = sys.argv[1:5]
os.makedirs(out, exist_ok=True)
src = np.asarray(Image.open(base_p).convert('RGB'), np.float32) / 255
orm = np.asarray(Image.open(orm_p).convert('RGB'), np.float32) / 255
H, W = src.shape[:2]

def blur(a, r):
    im = Image.fromarray(np.clip(a * 255, 0, 255).astype(np.uint8)); return np.asarray(im.filter(ImageFilter.GaussianBlur(r)), np.float32) / 255

# Project distance from the wrist onto the artist's UV islands. At the
# forearm join both sides have the same low-contrast skin finish.
hand = json.loads(gzip.decompress(Path(__file__).resolve().parents[1].joinpath("hand-source.json.gz").read_bytes()))
positions = hand["open"]["vertices"]
mask = Image.new("L", (W, H), 255)
draw = ImageDraw.Draw(mask)
for face, uvs in zip(hand["faces"], hand["uv"]):
    distance = sum(positions[index][1] for index in face) / len(face)
    t = np.clip((distance-0.004)/0.040, 0, 1)
    xy = [(round(u*(W-1)), round((1-v)*(H-1))) for u,v in uvs]
    draw.polygon(xy, fill=round(255*t*t*(3-2*t)))
relief = np.asarray(mask.filter(ImageFilter.GaussianBlur(6)), np.float32) / 255

lum = src @ np.array([0.2126, 0.7152, 0.0722], np.float32)
# 1. Keep the atlas' anatomy shading as a luminance ratio, drop its peach hue.
detail = (lum + 0.02) / (blur(lum, 24) + 0.02)
redness = np.clip((src[..., 0] - src[..., 1]) - blur(src[..., 0] - src[..., 1], 24), -0.2, 0.2)
BRANN = np.array((0.74, 0.47, 0.35), np.float32)          # textures_brann.skin() mean, sRGB-encoded
col = BRANN * (0.97 + 0.0 * lum[..., None]) * detail[..., None] ** 1.15
col += redness[..., None] * np.array((0.35, -0.05, -0.08))  # flush in knuckles/creases, stays warm
# Worked-hand weathering: slightly ruddier, less saturated back of hand variation (low-frequency).
yy, xx = np.mgrid[0:H, 0:W] / np.float32(H)
lowf = blur(lum, 60) - lum.mean()
col *= (1 + 0.25 * lowf)[..., None]

# 2. Soot only in creases/cavities: dark relative to neighbourhood AND occluded. Capped, never a wash.
cav = np.clip((blur(lum, 4) - lum) * 9, 0, 1)
occ = np.clip((0.95 - orm[..., 0]) * 3, 0, 1)
soot = np.clip(blur(np.maximum(cav, 0.6 * cav + 0.4 * occ * cav) , 1.2) * 1.4, 0, 1) ** 1.3 * 0.42
col = col * (1 - soot[..., None]) + np.array((0.21, 0.18, 0.16)) * soot[..., None]

# 3. Nails: top-right atlas strip (nail shells). Short trimmed nails: warm pink-beige bed, faint paler free edge.
nail = np.zeros((H, W), np.float32)
nail[: int(0.118 * H), int(0.484 * W):] = 1
nail[: int(0.249 * H), int(0.826 * W):] = 1
nail = blur(nail, 3)
cell_v = np.where(yy < 0.118, yy / 0.118, (yy - 0.118) / 0.131)  # 0..1 along each nail row
tip = np.clip((0.25 - cell_v) / 0.15, 0, 1) + np.clip((cell_v - 0.80) / 0.15, 0, 1)
nail_col = np.array((0.70, 0.50, 0.42)) * detail[..., None] ** 0.8
nail_col = nail_col * (1 - 0.35 * tip[..., None]) + np.array((0.80, 0.68, 0.58)) * 0.35 * tip[..., None]
nail_col = nail_col * (1 - 0.6 * soot[..., None]) + np.array((0.25, 0.21, 0.18)) * 0.6 * soot[..., None]  # grime under edges
col = col * (1 - nail[..., None]) + nail_col * nail[..., None]
# Preserve the larger creases and the nail beds. The photographic pore
# contrast is subdued to match the rest of the native character at close range.
amount = relief * (0.56 + 0.44*nail)
forearm = np.array((183,119,89), np.float32)/255
col = np.clip(forearm + (col-forearm)*amount[...,None], 0.03, 0.92)
Image.fromarray((col * 255 + 0.5).astype(np.uint8)).save(os.path.join(out, 'brann_hands_albedo.jpg'), quality=90, subsampling=0, optimize=True)

# 4. Roughness (glTF ORM packing: R=AO, G=rough, B=metal). Skin ~0.62 like Brann, soot drier, nails glossier.
rough = 0.62 + 0.35 * (orm[..., 1] - orm[..., 1].mean()) + 0.18 * soot
rough = rough * (1 - nail) + (0.36 + 0.10 * tip + 0.15 * soot) * nail
rough = np.clip(0.69 + relief*(rough-0.69), 0.3, 0.92)
ao = np.clip(orm[..., 0], 0, 1)
packed = np.dstack((ao, rough, np.zeros_like(rough)))
Image.fromarray((packed * 255 + 0.5).astype(np.uint8)).save(os.path.join(out, 'brann_hands_orm.png'), optimize=True)
# Tangent-space relief eases in from the wrist, with gentler detail on broad skin.
normal = np.asarray(Image.open(nrm_p).convert("RGB"),np.float32)/127.5-1
normal[...,:2] *= (0.50*relief)[...,None]
normal /= np.maximum(np.linalg.norm(normal,axis=2,keepdims=True),1e-6)
Image.fromarray(np.rint(127.5*(normal+1)).clip(0,255).astype(np.uint8)).save(
    os.path.join(out, 'brann_hands_normal.png'), optimize=True)
print('GRADED_HANDS', out)
