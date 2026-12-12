"""Re-finish the existing smithy kit's stone. Run with Python, numpy and Pillow.

Usage: python stonework.py path/to/godot/assets/smithy
Rebuilds repeatable seamless maps from a tiny set of mineral colour profiles.
The original tile already models 8 separate flagstones. Keep one joint per stone
by embedding continuous stone textures in that GLB instead of painted seams.
"""
import argparse
from io import BytesIO
import json
from pathlib import Path
import struct

import numpy as np
from PIL import Image

def ramp(x, lo, hi):
    t = np.clip((x - lo) / (hi - lo), 0, 1)
    return t * t * (3 - 2 * t)


class Stone:
    def __init__(self, n, seed):
        self.n = n
        self.rng = np.random.default_rng(seed)
        self.v, self.u = np.mgrid[:n, :n].astype(np.float32) / n

    def field(self, cols, rows=None, skew=0):
        # Periodic cubic noise. An integer shear keeps mineral strata seamless.
        rows = rows or cols
        u = ((self.u + skew * self.v) % 1) * cols
        v = self.v * rows
        x = u.astype(np.int32) % cols
        y = v.astype(np.int32) % rows
        a = ramp(u - x, 0, 1)
        b = ramp(v - y, 0, 1)
        g = self.rng.uniform(-1, 1, (rows, cols)).astype(np.float32)
        xn, yn = (x + 1) % cols, (y + 1) % rows
        return ((1-a) * g[y,x] + a * g[y,xn]) * (1-b) + ((1-a) * g[yn,x] + a * g[yn,xn]) * b

    def maps(self, interior):
        n, r = self.n, self.rng
        beds = self.field(4, 9, -1) + .6*self.field(16, 30, -1)
        flake = self.field(56, 126, -1)
        pores = self.field(240, 256)
        dust = self.field(15) + self.field(27)*.6 + self.field(74)*.4
        grain = r.standard_normal((n, n), dtype=np.float32)
        chips = ramp(-pores - .20*dust, .82, 1.25)
        veins = 1 - ramp(abs(beds + .13*flake + .09*dust + .05*pores), .0, .06)
        grain_value = grain * 2.2 + beds*8 + dust*7 + flake*5 + pores*5 + veins*12 - chips*15
        height = beds*.12 + flake*.045 + dust*.07 + pores*.055 - chips*.16 + veins*.016
        rough = 192 + 15*dust + chips*27 + grain*3
        if interior:
            # Irregular broken-bond courses, a worn arris, fine sand and soot in
            # the rebate. Distance to the edges is measured in texture pixels.
            y = self.v + (.85*self.field(8) + .5*dust + .6*pores) / n
            x = self.u + (.95*self.field(9) + .68*flake + .75*pores) / n
            row = np.floor(y*6).astype(np.int32) % 6
            rx = x*4 + np.array([0, .42, -.1, .52, .18, .67], np.float32)[row]
            col = np.floor(rx).astype(np.int32) % 4
            dx = (.5 - np.abs(rx % 1 - .5))*n/4
            dy = (.5 - np.abs((y*6) % 1 - .5))*n/6
            radius = 8 + 2.5*dust
            edge = radius - np.hypot(np.maximum(radius - dx,0), np.maximum(radius - dy,0))
            d = np.minimum(np.minimum(dx,dy), edge)
            d += np.minimum(0, .5 + dust + .7*flake)*3
            shoulder = ramp(d, 2, 9)
            height += 2.25 * shoulder - .18*(1-ramp(d, 2, 15))
            rough += 24*(1-shoulder) - 30*(ramp(d,5,13)-ramp(d,13,32))
            # Rich umber/blue-grey courses sit back behind the copper and flame.
            palette = np.array([[132,118,105],[137,126,117],[123,119,112],[143,130,117],
                                [129,121,112],[137,124,109],[126,119,113],[150,135,117]],np.float32)
            field = palette[r.integers(0,len(palette),(6,4))[row,col]]
            stain = 11*(ramp(d,2,9) - ramp(d,9,16)) - 22*(1-ramp(d,0,11))
            rgb = (field + (grain_value + stain)[...,None])
            opacity = ramp(d,2,5)[...,None]
            rgb = rgb * opacity + (1-opacity) * (np.array([77,69,63]) + (grain*6 + dust*8 + pores*14)[...,None])
        else:
            rgb = np.array([148,143,132]) + grain_value[...,None] * np.array([1.08,1,.91])
        derivative = lambda axis: (np.roll(height,-1,axis) - np.roll(height,1,axis)) * .6
        normals = np.stack([-derivative(1), derivative(0), np.ones_like(height)], -1)
        normals /= np.linalg.norm(normals, axis=-1, keepdims=True)
        return [Image.fromarray(np.clip(np.rint(a),0,255).astype(np.uint8))
                for a in (rgb, 127.5 + 127.5*normals, rough)]


def embed(tile, maps):
    raw = tile.read_bytes()
    size, = struct.unpack_from('<I', raw, 12)
    doc = json.loads(raw[20:20+size])
    data = raw[28+size:]
    surface = next(m for m in doc["materials"] if m["name"] == "M_Flagstone")
    slots = [surface['pbrMetallicRoughness']['baseColorTexture'], surface['normalTexture']]
    replace = {}
    for slot, image in zip(slots, maps):
        src = doc["images"][doc["textures"][slot["index"]]["source"]]
        image.save(buf := BytesIO(), 'PNG')
        src["mimeType"] = "image/png"
        replace[src["bufferView"]] = buf.getvalue()
    result = bytearray()
    for index, view in enumerate(doc["bufferViews"]):
        result += bytes(-len(result) % 4)
        start = view.get("byteOffset", 0)
        chunk = replace.get(index, data[start:start+view["byteLength"]])
        view.update(byteOffset=len(result), byteLength=len(chunk))
        result += chunk
    result += bytes(-len(result) % 4)
    doc['buffers'][0]['byteLength'] = len(result)
    header = json.dumps(doc, separators=(',',':')).encode()
    header += b' '*(-len(header)%4)
    tile.write_bytes(struct.pack('<4sIII4s', b'glTF', 2, 28+len(header)+len(result), len(header), b'JSON')
                     + header + struct.pack('<I4s',len(result),b'BIN\x00') + result)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("smithy", type=Path)
    root = parser.parse_args().smithy
    for name, im in zip(("color", "normal", "roughness"), Stone(1024,423).maps(True)):
        im.save(root / 'fixtures' / f'ground_path_{name}.png')
    embed(root / 'smithy/court_tile.glb', Stone(512,881).maps(False))
