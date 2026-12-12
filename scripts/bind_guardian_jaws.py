"""Bind an anatomical Jaw joint into the three guardian skeleton GLBs.

Usage: python bind_guardian_jaws.py <directory>

Stdlib only. Edits <dir>/{cinderkeep,mossward,prismwatch}_rig.glb in place.
Adds a 'Jaw' node (child of Head, identity rotation, local +X opens mouth),
appends it as the LAST skin joint with a new inverse-bind accessor (old
matrices copied unchanged), and reweights only the jaw vertex range rigidly
to Jaw. Appearance at rest is unchanged. Already-rigged files are skipped.
"""
import hashlib, json, os, struct, sys

# file -> (jaw vertex range [start, end), expected source sha256, mesh name)
TARGETS = {
    "cinderkeep_rig.glb": (736, 996, "77dad7a2f305e9042091f339cbf68cd96fb35053b0b22b216fcd27ac861f23f1", "Cinderkeep_Head"),
    "mossward_rig.glb":   (736, 996, "75fbc1e4dfb00e2ccdb2a4570ce9f7990a9b1dcc58f8869ab3dc2472e23f9275", "Head"),
    "prismwatch_rig.glb": (722, 994, "2dbfb279fb8f335420cc17cf4f111a529701f35b3da65d3a03dc65ffb1cf03de", "Prismwatch_Head"),
}
STRUT_VERTS = 28          # two struts x 14 verts, last 28 of the range
RING = 7                  # each strut: 7 lower-ring verts then 7 upper-ring verts
OLD_JOINTS = 13
TOL = 1e-4


class RigError(Exception):
    pass


def check(cond, msg):
    if not cond:
        raise RigError(msg)


def read_glb(data):
    check(len(data) >= 20, "too short")
    magic, ver, length = struct.unpack_from("<4sII", data, 0)
    check(magic == b"glTF" and ver == 2 and length == len(data), "not a glTF 2.0 GLB")
    jlen, jtype = struct.unpack_from("<I4s", data, 12)
    check(jtype == b"JSON", "first chunk not JSON")
    gltf = json.loads(data[20:20 + jlen].decode("utf-8"))
    off = 20 + jlen
    check(off + 8 <= len(data), "missing BIN chunk")
    blen, btype = struct.unpack_from("<I4s", data, off)
    check(btype == b"BIN\x00", "second chunk not BIN")
    binary = bytearray(data[off + 8:off + 8 + blen])
    check(off + 8 + blen == len(data), "unexpected trailing chunks")
    return gltf, binary


def write_glb(gltf, binary):
    j = json.dumps(gltf, separators=(",", ":")).encode("utf-8")
    j += b" " * (-len(j) % 4)
    binary = bytes(binary) + b"\x00" * (-len(binary) % 4)
    total = 12 + 8 + len(j) + 8 + len(binary)
    return (struct.pack("<4sII", b"glTF", 2, total)
            + struct.pack("<I4s", len(j), b"JSON") + j
            + struct.pack("<I4s", len(binary), b"BIN\x00") + binary)


def accessor_layout(gltf, idx, comp, typ, size):
    """Return (byte offset of element 0, stride, count) for a plain accessor."""
    acc = gltf["accessors"][idx]
    check(acc.get("componentType") == comp and acc.get("type") == typ, f"accessor {idx} format")
    check("sparse" not in acc, f"accessor {idx} is sparse")
    bv = gltf["bufferViews"][acc["bufferView"]]
    check(bv.get("buffer", 0) == 0, "multiple buffers unsupported")
    stride = bv.get("byteStride", size)
    start = bv.get("byteOffset", 0) + acc.get("byteOffset", 0)
    check(start + stride * (acc["count"] - 1) + size <= bv.get("byteOffset", 0) + bv["byteLength"],
          f"accessor {idx} overruns view")
    return start, stride, acc["count"]


def find_parts(gltf, mesh_name):
    nodes = gltf["nodes"]
    heads = [i for i, n in enumerate(nodes) if n.get("name") == "Head" and "mesh" not in n]
    check(len(heads) == 1, "expected exactly one Head node")
    check(len(gltf.get("skins", [])) == 1, "expected exactly one skin")
    mesh = gltf["meshes"][0]
    check(mesh.get("name") == mesh_name, f"mesh 0 is {mesh.get('name')!r}, expected {mesh_name!r}")
    prim = mesh["primitives"][0]
    check(prim.get("material") == 0 and {"POSITION", "JOINTS_0", "WEIGHTS_0"} <= set(prim["attributes"]),
          "unexpected head primitive")
    return heads[0], gltf["skins"][0], prim


def mat_ok(a, b):
    return all(abs(x - y) <= TOL for x, y in zip(a, b))


def already_rigged(gltf, head, skin):
    jaws = [i for i, n in enumerate(gltf["nodes"]) if n.get("name") == "Jaw"]
    if not jaws:
        return False
    check(len(jaws) == 1 and skin["joints"][-1] == jaws[0] and len(skin["joints"]) == OLD_JOINTS + 1
          and jaws[0] in gltf["nodes"][head].get("children", []),
          "partial/foreign Jaw present; restore originals before rerunning")
    return True


def rig(path, start, end, sha, mesh_name):
    with open(path, "rb") as source:
        data = source.read()
    gltf, binary = read_glb(data)
    head, skin, prim = find_parts(gltf, mesh_name)
    if already_rigged(gltf, head, skin):
        return "already rigged, skipped"
    got = hashlib.sha256(data).hexdigest()
    check(got == sha, f"sha256 mismatch ({got}); not the expected source")

    joints = skin["joints"]
    check(len(joints) == OLD_JOINTS and head in joints, "unexpected joint list")
    head_slot = joints.index(head)

    # Old inverse bind matrices (copied verbatim) and Head's bind.
    ibm_off, ibm_stride, ibm_count = accessor_layout(gltf, skin["inverseBindMatrices"], 5126, "MAT4", 64)
    check(ibm_count == OLD_JOINTS and ibm_stride == 64, "unexpected IBM accessor")
    old_ibm = bytes(binary[ibm_off:ibm_off + 64 * OLD_JOINTS])
    head_ibm = struct.unpack_from("<16f", old_ibm, 64 * head_slot)
    check(mat_ok(head_ibm[:12], (1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0)) and abs(head_ibm[15] - 1) <= TOL,
          "Head bind is not translation-only")

    # Positions (bind/mesh space) and the jaw range.
    p_off, p_stride, n = accessor_layout(gltf, prim["attributes"]["POSITION"], 5126, "VEC3", 12)
    check(n == end, f"vertex count {n}, expected {end}")
    pos = [struct.unpack_from("<3f", binary, p_off + p_stride * i) for i in range(n)]

    # Hinge: midpoint of the two strut upper-ring centroids (last 28 verts).
    s0 = end - STRUT_VERTS
    uppers = []
    for k in range(2):
        ring = pos[s0 + 14 * k + RING: s0 + 14 * k + 14]
        lower = pos[s0 + 14 * k: s0 + 14 * k + RING]
        c = [sum(v[a] for v in ring) / RING for a in range(3)]
        check(c[1] > max(v[1] for v in lower), "strut upper ring is not above lower ring")
        uppers.append(c)
    check(uppers[0][0] < 0 < uppers[1][0], "struts are not on opposite sides")
    hinge = [(uppers[0][a] + uppers[1][a]) / 2 for a in range(3)]

    # Validate and reweight jaw range: must currently be rigid on Head.
    j_off, j_stride, jn = accessor_layout(gltf, prim["attributes"]["JOINTS_0"], 5121, "VEC4", 4)
    w_off, w_stride, wn = accessor_layout(gltf, prim["attributes"]["WEIGHTS_0"], 5126, "VEC4", 16)
    check(jn == n and wn == n, "skin attribute count mismatch")
    for i in range(start, end):
        js = struct.unpack_from("<4B", binary, j_off + j_stride * i)
        ws = struct.unpack_from("<4f", binary, w_off + w_stride * i)
        head_w = sum(w for j, w in zip(js, ws) if j == head_slot)
        check(abs(head_w - 1) <= 1e-3, f"vertex {i} not rigid on Head")
    jaw_slot = OLD_JOINTS
    for i in range(start, end):
        struct.pack_into("<4B", binary, j_off + j_stride * i, jaw_slot, 0, 0, 0)
        struct.pack_into("<4f", binary, w_off + w_stride * i, 1.0, 0.0, 0.0, 0.0)

    # Jaw node: child of Head. Head bind world = translation(-head_ibm[12:15]);
    # with identity rest rotation relative to Head (whose rest rotation is ~identity).
    head_world = [-head_ibm[12], -head_ibm[13], -head_ibm[14]]
    local = [hinge[a] - head_world[a] for a in range(3)]
    jaw = len(gltf["nodes"])
    gltf["nodes"].append({"name": "Jaw", "translation": local})
    gltf["nodes"][head].setdefault("children", []).append(jaw)
    joints.append(jaw)

    # New IBM accessor = old 13 matrices + Jaw inverse bind (column-major).
    jaw_ibm = struct.pack("<16f", 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0,
                          -hinge[0], -hinge[1], -hinge[2], 1)
    binary += b"\x00" * (-len(binary) % 16)
    gltf["bufferViews"].append({"buffer": 0, "byteOffset": len(binary), "byteLength": 64 * (OLD_JOINTS + 1)})
    binary += old_ibm + jaw_ibm
    gltf["accessors"].append({"bufferView": len(gltf["bufferViews"]) - 1, "componentType": 5126,
                              "count": OLD_JOINTS + 1, "type": "MAT4"})
    skin["inverseBindMatrices"] = len(gltf["accessors"]) - 1
    gltf["buffers"][0]["byteLength"] = len(binary)

    tmp = path + ".jaw.tmp"
    with open(tmp, "xb") as f:
        f.write(write_glb(gltf, binary))
    os.replace(tmp, path)
    return "rigged hinge=(%.4f, %.4f, %.4f) verts [%d,%d)" % (*hinge, start, end)


def main():
    if len(sys.argv) != 2 or not os.path.isdir(sys.argv[1]):
        sys.exit("usage: python bind_guardian_jaws.py <directory>")
    failed = False
    for name, (start, end, sha, mesh_name) in TARGETS.items():
        path = os.path.join(sys.argv[1], name)
        try:
            check(os.path.isfile(path), "missing")
            print(f"{name}: {rig(path, start, end, sha, mesh_name)}")
        except (RigError, KeyError, IndexError, ValueError, struct.error) as e:
            failed = True
            print(f"{name}: FAILED ({e}); file left untouched", file=sys.stderr)
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
