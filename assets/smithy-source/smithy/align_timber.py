"""Align an architectural timber's UV grain with its length using NumPy.

Run on the exported main_hall.glb and hall_bay.glb before game import. Only
plain timber UVs are changed. Carvings, geometry and embedded art stay intact.
"""
import argparse
import hashlib
import json
import struct
from pathlib import Path

import numpy as np


MATERIALS = {"Timber_Oak", "Timber_Pine", "M_Oak_Worn"}
VERSION = 1


def components(pairs, count):
    parent = list(range(count))

    def root(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for a, b in pairs:
        parent[root(a)] = root(b)
    groups = {}
    for i in range(count):
        groups.setdefault(root(i), []).append(i)
    return groups.values()


def orient(positions, normals, uv, triangles):
    # The smooth and hard faces of a joined export have separate vertex/UV
    # indices. Identify each physical board across those seams, and then its
    # original UV charts. Charts retain their seams and handedness.
    edges = np.concatenate([triangles[:, :2], triangles[:, 1:]])
    corners, inverse = np.unique(np.round(positions, 5), axis=0, return_inverse=True)
    pieces = components(inverse[edges], len(corners))
    membership = np.zeros(len(corners), dtype=int)
    axes = {}
    for n, ids in enumerate(pieces):
        membership[ids] = n
        centered = corners[ids] - corners[ids].mean(axis=0)
        _, spans, directions = np.linalg.svd(centered, full_matrices=False)
        if len(spans) < 2 or spans[0] < spans[1] * 1.45:
            continue
        axis = directions[0]
        if axis[np.argmax(abs(axis))] < 0:
            axis = -axis
        # Deterministic per-board origins keep neighbouring members from
        # displaying the exact same scar or ray fleck.
        key = np.round(corners[ids].mean(axis=0), 4).astype("<f4").tobytes()
        phase = np.frombuffer(hashlib.sha256(key).digest()[:4], dtype="<u2") / 65535.0
        axes[n] = axis, phase

    charts = 0
    for ids in components(edges, len(positions)):
        piece = membership[inverse[ids[0]]]
        if piece not in axes or len(ids) < 3:
            continue
        axis, phase = axes[piece]
        length = positions[ids] @ axis
        if np.ptp(length) < 0.012:  # leave the end-grain faces alone
            continue
        normal = normals[ids].mean(axis=0)
        if np.linalg.norm(normal) > 0.84:
            # Adjacent coplanar triangles may live in separate charts. World
            # coordinates keep fibres continuous across these artificial seams.
            across = np.cross(axis, normal)
            size = np.linalg.norm(across)
            if size < 0.35:
                continue
            width = positions[ids] @ (across / size)
        else:
            # Keep the old cylindrical unwrap on rounded pegs.
            chart = uv[ids].astype(float)
            centered = chart - chart.mean(axis=0)
            long_uv, _, rank, _ = np.linalg.lstsq(centered, length - length.mean(), rcond=None)
            if rank < 2 or np.linalg.norm(long_uv) < 0.0001:
                continue
            width = chart @ np.array([long_uv[1], -long_uv[0]])
        uv[ids, 0] = width / 0.55 + phase[0]
        uv[ids, 1] = length / 1.25 + phase[1]
        charts += 1
    return len(axes), charts


def align(path):
    raw = path.read_bytes()
    size, = struct.unpack_from("<I", raw, 12)
    document = json.loads(raw[20:20 + size])
    extras = document["asset"].setdefault("extras", {})
    if extras.get("brannTimberUV") == VERSION:
        return
    binary = bytearray(raw[28 + size:])

    def array(index):
        acc = document["accessors"][index]
        view = document["bufferViews"][acc["bufferView"]]
        dims = {"VEC3": 3, "VEC2": 2, "SCALAR": 1}[acc["type"]]
        dt = np.dtype({5126: "<f4", 5125: "<u4", 5123: "<u2", 5121: "u1"}[acc["componentType"]])
        offset = view.get("byteOffset", 0) + acc.get("byteOffset", 0)
        return np.ndarray((acc["count"], dims), dtype=dt, buffer=binary, offset=offset,
                          strides=(view.get("byteStride", dims * dt.itemsize), dt.itemsize))

    totals = np.zeros(2, dtype=int)
    for mesh in document["meshes"]:
        for surface in mesh["primitives"]:
            if document["materials"][surface["material"]]["name"] not in MATERIALS:
                continue
            attrs = surface["attributes"]
            assert "TANGENT" not in attrs, "Regenerate tangents when changing these UVs"
            totals += orient(array(attrs["POSITION"]), array(attrs["NORMAL"]), array(attrs["TEXCOORD_0"]),
                             array(surface["indices"]).reshape(-1, 3))
    if not all(totals):
        raise ValueError(f"No timber members found in {path}")
    extras["brannTimberUV"] = VERSION
    header = json.dumps(document, separators=(",", ":")).encode()
    header += b" " * (-len(header) % 4)
    length = 28 + len(header) + len(binary)
    path.write_bytes(struct.pack("<4sIII4s", b"glTF", 2, length, len(header), b"JSON") +
                     header + struct.pack("<I4s", len(binary), b"BIN\x00") + binary)
    print(f"{path.name}: {totals[0]} timber members, {totals[1]} longitudinal UV charts")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("glbs", type=Path, nargs="+")
    for target in parser.parse_args().glbs:
        align(target)
