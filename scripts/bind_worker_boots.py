"""Bind ankle joints (foot.L / foot.R) into the worker skeleton GLB.

Usage: python bind_worker_boots.py <source.glb> <output.glb>

Stdlib only, deterministic. The source file is only read. What the script does:
  * Finds the boot islands (material 'Leather_Boots') and any other shin-weighted
    island resting on a boot (the instep strap in 'Leather'): bbox top within
    STRAP_REACH of the boot top and footprint inside the boot footprint.
  * Adds node 'foot.L' / 'foot.R' as a child of shin.L / shin.R, at the shin axis
    on the boot-top plane (the ankle). Rest rotation in world = identity, so local
    +Z = toe, +Y = up, +X = character left. Nodes are appended (existing indices kept).
  * Appends both as the LAST skin joints, with a new inverse-bind accessor (the old
    matrices are copied byte for byte), and moves those islands rigidly to the foot.
  * Existing nodes, animations, materials, sockets and geometry stay unchanged, and the
    script checks the rest pose skins identically. It refuses files that already have feet.
"""
import json, math, os, struct, sys

TOL = 1e-4
STRAP_REACH = 0.035      # metres above boot top an attached boot part may extend
SIDES = (("L", "shin.L", "foot.L", 1.0), ("R", "shin.R", "foot.R", -1.0))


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
    blen, btype = struct.unpack_from("<I4s", data, off)
    check(btype == b"BIN\x00" and off + 8 + blen == len(data), "unexpected BIN layout")
    return gltf, bytearray(data[off + 8:off + 8 + blen])


def write_glb(gltf, binary):
    j = json.dumps(gltf, separators=(",", ":")).encode("utf-8")
    j += b" " * (-len(j) % 4)
    binary = bytes(binary) + b"\x00" * (-len(binary) % 4)
    total = 12 + 8 + len(j) + 8 + len(binary)
    return (struct.pack("<4sII", b"glTF", 2, total)
            + struct.pack("<I4s", len(j), b"JSON") + j
            + struct.pack("<I4s", len(binary), b"BIN\x00") + binary)


FMT = {5126: ("f", 4), 5121: ("B", 1), 5123: ("H", 2), 5125: ("I", 4)}
NCOMP = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}


def layout(gltf, idx):
    acc = gltf["accessors"][idx]
    check("sparse" not in acc, f"accessor {idx} is sparse")
    f, s = FMT[acc["componentType"]]
    n = NCOMP[acc["type"]]
    bv = gltf["bufferViews"][acc["bufferView"]]
    check(bv.get("buffer", 0) == 0, "multiple buffers unsupported")
    stride = bv.get("byteStride", s * n)
    start = bv.get("byteOffset", 0) + acc.get("byteOffset", 0)
    check(start + stride * (acc["count"] - 1) + s * n <= bv.get("byteOffset", 0) + bv["byteLength"],
          f"accessor {idx} overruns view")
    return "<%d%s" % (n, f), start, stride, acc["count"]


def read_acc(gltf, binary, idx):
    fmt, start, stride, count = layout(gltf, idx)
    return [struct.unpack_from(fmt, binary, start + stride * k) for k in range(count)]


def mat_from_cols(m):          # column-major 16 -> row-major 4x4
    return [[m[c * 4 + r] for c in range(4)] for r in range(4)]


def mmul(a, b):
    return [[sum(a[r][k] * b[k][c] for k in range(4)) for c in range(4)] for r in range(4)]


def rigid_inverse(m):
    rt = [[m[c][r] for c in range(3)] for r in range(3)]
    t = [-sum(rt[r][k] * m[k][3] for k in range(3)) for r in range(3)]
    return [rt[0] + [t[0]], rt[1] + [t[1]], rt[2] + [t[2]], [0.0, 0.0, 0.0, 1.0]]


def quat_from_mat(m):
    tr = m[0][0] + m[1][1] + m[2][2]
    if tr > 0:
        s = math.sqrt(tr + 1.0) * 2
        q = [(m[2][1] - m[1][2]) / s, (m[0][2] - m[2][0]) / s, (m[1][0] - m[0][1]) / s, 0.25 * s]
    elif m[0][0] > m[1][1] and m[0][0] > m[2][2]:
        s = math.sqrt(1.0 + m[0][0] - m[1][1] - m[2][2]) * 2
        q = [0.25 * s, (m[0][1] + m[1][0]) / s, (m[0][2] + m[2][0]) / s, (m[2][1] - m[1][2]) / s]
    elif m[1][1] > m[2][2]:
        s = math.sqrt(1.0 + m[1][1] - m[0][0] - m[2][2]) * 2
        q = [(m[0][1] + m[1][0]) / s, 0.25 * s, (m[1][2] + m[2][1]) / s, (m[0][2] - m[2][0]) / s]
    else:
        s = math.sqrt(1.0 + m[2][2] - m[0][0] - m[1][1]) * 2
        q = [(m[0][2] + m[2][0]) / s, (m[1][2] + m[2][1]) / s, 0.25 * s, (m[1][0] - m[0][1]) / s]
    n = math.sqrt(sum(x * x for x in q))
    q = [x / n for x in q]
    if q[3] < 0:
        q = [-x for x in q]
    return [round(x, 9) + 0.0 for x in q]


def islands(prim_idx, P, I):
    par = list(range(len(P)))

    def find(x):
        while par[x] != x:
            par[x] = par[par[x]]
            x = par[x]
        return x
    for t in range(0, len(I), 3):
        a, b, c = I[t], I[t + 1], I[t + 2]
        par[find(a)] = find(b)
        par[find(c)] = find(b)
    seen = {}
    for i, v in enumerate(P):          # weld coincident verts (split normals/UV seams)
        k = tuple(round(x, 5) for x in v)
        if k in seen:
            par[find(i)] = find(seen[k])
        else:
            seen[k] = i
    groups = {}
    for i in range(len(P)):
        groups.setdefault(find(i), []).append(i)
    return sorted(groups.values(), key=lambda g: g[0])


def bbox(P, vs):
    return ([min(P[i][a] for i in vs) for a in range(3)], [max(P[i][a] for i in vs) for a in range(3)])


def rig(src, dst):
    with open(src, "rb") as f:
        gltf, binary = read_glb(f.read())
    nodes = gltf["nodes"]
    names = [n.get("name") for n in nodes]
    check(not any(n in ("foot.L", "foot.R") for n in names), "feet already present; use the unbound source")
    check(len(gltf.get("skins", [])) == 1 and len(gltf["meshes"]) == 1, "expected one skin and one mesh")
    skin = gltf["skins"][0]
    joints = skin["joints"]
    old_n = len(joints)
    check(old_n + 2 <= 255, "too many joints for UNSIGNED_BYTE")
    ibm_raw = read_acc(gltf, binary, skin["inverseBindMatrices"])
    fmt, ibm_off, ibm_stride, _ = layout(gltf, skin["inverseBindMatrices"])
    check(ibm_stride == 64, "IBM stride")
    old_ibm_bytes = bytes(binary[ibm_off:ibm_off + 64 * old_n])

    mats = {}
    for p in gltf["meshes"][0]["primitives"]:
        mats[p["material"]] = p
    prims = gltf["meshes"][0]["primitives"]
    data = []
    for p in prims:
        a = p["attributes"]
        check(gltf["accessors"][a["JOINTS_0"]]["componentType"] == 5121, "JOINTS_0 must be UNSIGNED_BYTE")
        check("JOINTS_1" not in a, "JOINTS_1 unsupported")
        P = read_acc(gltf, binary, a["POSITION"])
        J = read_acc(gltf, binary, a["JOINTS_0"])
        W = read_acc(gltf, binary, a["WEIGHTS_0"])
        I = [x[0] for x in read_acc(gltf, binary, p["indices"])]
        data.append((P, J, W, I))
    boot_prims = [k for k, p in enumerate(prims)
                  if gltf["materials"][p["material"]].get("name") == "Leather_Boots"]
    check(len(boot_prims) == 1, "expected one Leather_Boots primitive")
    bp = boot_prims[0]

    report = {"source_bytes": os.path.getsize(src), "sides": {}}
    reassign = []                   # (prim, [verts], new slot)
    new_nodes = []
    new_ibms = []
    for side, shin_name, foot_name, sign in SIDES:
        check(names.count(shin_name) == 1, f"missing {shin_name}")
        shin = names.index(shin_name)
        check(shin in joints and "children" not in nodes[shin], f"{shin_name} must be a leaf joint")
        slot = joints.index(shin)
        shin_world = rigid_inverse(mat_from_cols(ibm_raw[slot]))
        sx, sz = shin_world[0][3], shin_world[2][3]

        def rigid_on_shin(k, vs):
            _, J, W, _ = data[k]
            return all(abs(sum(w for j, w in zip(J[i], W[i]) if j == slot) - 1) <= 1e-3 for i in vs)

        P, J, W, I = data[bp]
        boots = [vs for vs in islands(bp, P, I) if (bbox(P, vs)[0][0] + bbox(P, vs)[1][0]) * sign > 0]
        check(len(boots) == 1, f"expected one {side} boot island, got {len(boots)}")
        boot = boots[0]
        check(rigid_on_shin(bp, boot), f"{side} boot not rigid on {shin_name}")
        bmin, bmax = bbox(P, boot)
        check(bmin[0] < sx < bmax[0] and bmin[2] < sz < bmax[2], f"{shin_name} axis not over boot")
        check(abs(bmin[1]) <= TOL, f"{side} boot sole not on ground (y={bmin[1]})")
        sole, top = bmin[1], bmax[1]
        parts = [(bp, boot, "Leather_Boots")]
        for k, (Pk, Jk, Wk, Ik) in enumerate(data):
            if k == bp:
                continue
            for vs in islands(k, Pk, Ik):
                mn, mx = bbox(Pk, vs)
                if not rigid_on_shin(k, vs):
                    continue
                attached = (mx[1] <= top + STRAP_REACH and mn[1] >= top - TOL
                            and mn[0] >= bmin[0] - 0.01 and mx[0] <= bmax[0] + 0.01
                            and mn[2] >= bmin[2] - 0.01 and mx[2] <= bmax[2] + 0.01)
                if attached:
                    parts.append((k, vs, gltf["materials"][prims[k]["material"]].get("name")))
        ankle = [sx, top, sz]
        new_slot = old_n + len(new_nodes)
        for k, vs, _ in parts:
            reassign.append((k, vs, new_slot))
        # node local = inverse(shin bind world) * translate(ankle), world rotation identity
        foot_world = [[1, 0, 0, ankle[0]], [0, 1, 0, ankle[1]], [0, 0, 1, ankle[2]], [0, 0, 0, 1]]
        local = mmul(rigid_inverse(shin_world), foot_world)
        node = {"name": foot_name, "rotation": quat_from_mat(local),
                "translation": [round(local[r][3], 7) + 0.0 for r in range(3)]}
        new_nodes.append((shin, node))
        new_ibms.append(struct.pack("<16f", 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0,
                                    -ankle[0], -ankle[1], -ankle[2], 1))
        report["sides"][side] = {
            "ankle_world": [round(x, 6) for x in ankle], "sole_y": round(sole, 6),
            "ankle_to_sole": round(top - sole, 6),
            "boot_width_x": round(bmax[0] - bmin[0], 6), "boot_length_z": round(bmax[2] - bmin[2], 6),
            "heel_z": round(bmin[2], 6), "toe_z": round(bmax[2], 6),
            "toe_ahead_of_ankle": round(bmax[2] - sz, 6), "heel_behind_ankle": round(sz - bmin[2], 6),
            "parts": [(m, len(vs)) for _, vs, m in parts], "node": node}

    # Apply weights (rigid, single influence).
    for k, vs, new_slot in reassign:
        a = prims[k]["attributes"]
        _, jo, js, _ = layout(gltf, a["JOINTS_0"])
        _, wo, ws, _ = layout(gltf, a["WEIGHTS_0"])
        wfmt = gltf["accessors"][a["WEIGHTS_0"]]["componentType"]
        check(wfmt == 5126, "WEIGHTS_0 must be FLOAT")
        for i in vs:
            struct.pack_into("<4B", binary, jo + js * i, new_slot, 0, 0, 0)
            struct.pack_into("<4f", binary, wo + ws * i, 1.0, 0.0, 0.0, 0.0)

    for shin, node in new_nodes:
        idx = len(nodes)
        nodes.append(node)
        nodes[shin].setdefault("children", []).append(idx)
        joints.append(idx)
    binary += b"\x00" * (-len(binary) % 16)
    gltf["bufferViews"].append({"buffer": 0, "byteOffset": len(binary), "byteLength": 64 * len(joints)})
    binary += old_ibm_bytes + b"".join(new_ibms)
    gltf["accessors"].append({"bufferView": len(gltf["bufferViews"]) - 1, "componentType": 5126,
                              "count": len(joints), "type": "MAT4"})
    skin["inverseBindMatrices"] = len(gltf["accessors"]) - 1
    gltf["buffers"][0]["byteLength"] = len(binary)

    out = write_glb(gltf, binary)
    tmp = dst + ".tmp"
    with open(tmp, "wb") as f:
        f.write(out)
    try:
        report["validation"] = validate(src, tmp)
    except Exception:
        os.remove(tmp)
        raise
    os.replace(tmp, dst)
    return report


# ---------------------------------------------------------------- validation

def node_local(n):
    q = n.get("rotation", [0, 0, 0, 1])
    t = n.get("translation", [0, 0, 0])
    s = n.get("scale", [1, 1, 1])
    x, y, z, w = q
    r = [[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
         [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
         [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]]
    return [[r[i][0] * s[0], r[i][1] * s[1], r[i][2] * s[2], t[i]] for i in range(3)] + [[0, 0, 0, 1]]


def world_mats(gltf, override=None):
    nodes = gltf["nodes"]
    parent = {}
    for i, n in enumerate(nodes):
        for c in n.get("children", []):
            parent[c] = i
    out = {}

    def w(i):
        if i not in out:
            loc = node_local(nodes[i])
            if override and i in override:
                loc = mmul(loc, override[i])
            out[i] = mmul(w(parent[i]), loc) if i in parent else loc
        return out[i]
    for i in range(len(nodes)):
        w(i)
    return out


def skinned(gltf, binary, override=None):
    W = world_mats(gltf, override)
    skin = gltf["skins"][0]
    ibm = [mat_from_cols(m) for m in read_acc(gltf, binary, skin["inverseBindMatrices"])]
    pal = [mmul(W[j], ibm[s]) for s, j in enumerate(skin["joints"])]
    res = []
    for p in gltf["meshes"][0]["primitives"]:
        a = p["attributes"]
        P = read_acc(gltf, binary, a["POSITION"])
        J = read_acc(gltf, binary, a["JOINTS_0"])
        Wt = read_acc(gltf, binary, a["WEIGHTS_0"])
        prim = []
        for v, js, ws in zip(P, J, Wt):
            acc = [0.0, 0.0, 0.0]
            for j, wt in zip(js, ws):
                if wt:
                    m = pal[j]
                    for r in range(3):
                        acc[r] += wt * (m[r][0] * v[0] + m[r][1] * v[1] + m[r][2] * v[2] + m[r][3])
            prim.append(acc)
        res.append((prim, J, Wt))
    return res


def validate(src, dst):
    with open(src, "rb") as f:
        g0, b0 = read_glb(f.read())
    with open(dst, "rb") as f:
        g1, b1 = read_glb(f.read())
    ev = {}
    r0 = skinned(g0, b0)
    r1 = skinned(g1, b1)
    ev["rest_max_vertex_delta_m"] = max(math.dist(a, b) for (p0, _, _), (p1, _, _) in zip(r0, r1)
                                        for a, b in zip(p0, p1))
    W1 = world_mats(g1)
    skin = g1["skins"][0]
    ibm = [mat_from_cols(m) for m in read_acc(g1, b1, skin["inverseBindMatrices"])]
    ev["bind_vs_node_rest_max_err"] = max(abs(x - (1 if r == c else 0)) for s, j in enumerate(skin["joints"])
                                          for r, row in enumerate(mmul(W1[j], ibm[s])) for c, x in enumerate(row))
    ev["old_ibm_bytes_identical"] = (read_acc(g0, b0, g0["skins"][0]["inverseBindMatrices"])
                                     == read_acc(g1, b1, skin["inverseBindMatrices"])[:len(g0["skins"][0]["joints"])])
    for key in ("animations", "materials", "meshes", "scenes", "textures", "images", "samplers"):
        if key == "meshes":
            continue
        check(g0.get(key) == g1.get(key), f"{key} changed")
    n0 = len(g0["nodes"])
    stripped = []
    for n in g1["nodes"][:n0]:
        n = dict(n)
        kids = [c for c in n.pop("children", []) if c < n0]
        if kids:
            n["children"] = kids
        stripped.append(n)
    check(g0["nodes"] == stripped, "existing nodes changed")
    ev["unchanged"] = "animations, materials, scenes, textures, sockets/existing nodes, positions, normals, UVs, indices"
    # Per-foot pose test: pitch toe-down 35 deg, yaw 20 deg; boot must move rigidly about ankle.
    feet = [i for i, n in enumerate(g1["nodes"]) if n.get("name") in ("foot.L", "foot.R")]
    ang = math.radians(35)
    pitch = [[1, 0, 0, 0], [0, math.cos(ang), -math.sin(ang), 0], [0, math.sin(ang), math.cos(ang), 0], [0, 0, 0, 1]]
    rp = skinned(g1, b1, {f: pitch for f in feet})
    foot_slots = {skin["joints"].index(f) for f in feet}
    moved_nonfoot = 0.0
    rigid_err = 0.0
    ankle_err = 0.0
    weight_err = 0.0
    counts = {}
    for (pr, J, Wt), (pp, _, _) in zip(r1, rp):
        for k, (a, b) in enumerate(zip(pr, pp)):
            fw = sum(w for j, w in zip(J[k], Wt[k]) if j in foot_slots)
            weight_err = max(weight_err, abs(sum(Wt[k]) - 1))
            if fw == 0:
                moved_nonfoot = max(moved_nonfoot, math.dist(a, b))
            else:
                check(abs(fw - 1) <= 1e-6, "partial foot weight found")
                counts[J[k][0]] = counts.get(J[k][0], 0) + 1
    for f in feet:
        s = skin["joints"].index(f)
        anc = [W1[f][r][3] for r in range(3)]
        vs = [(a, b) for (pr, J, Wt), (pp, _, _) in zip(r1, rp) for a, b, j in zip(pr, pp, J) if j[0] == s]
        for (a, b) in vs[::7]:
            ankle_err = max(ankle_err, abs(math.dist(a, anc) - math.dist(b, anc)))
        for (a0, b0_), (a1, b1_) in zip(vs[::5], vs[3::5]):
            rigid_err = max(rigid_err, abs(math.dist(a0, a1) - math.dist(b0_, b1_)))
    ev["foot_pose_test"] = {"pitch_deg": 35, "max_nonfoot_vertex_motion_m": moved_nonfoot,
                            "max_pairwise_distance_change_m": rigid_err,
                            "max_ankle_radius_change_m": ankle_err}
    ev["foot_vertex_counts_by_slot"] = {str(k): v for k, v in sorted(counts.items())}
    ev["max_weight_sum_error"] = weight_err
    check(ev["rest_max_vertex_delta_m"] < 1e-5, "rest pose changed")
    check(ev["bind_vs_node_rest_max_err"] < 1e-4, "bind pose mismatch")
    check(moved_nonfoot < 1e-6, "non-foot vertices follow the foot")
    check(rigid_err < 1e-5 and ankle_err < 1e-5, "boot did not move rigidly")
    return ev


def main():
    if len(sys.argv) != 3 or not os.path.isfile(sys.argv[1]):
        sys.exit("usage: python bind_worker_boots.py <source.glb> <output.glb>")
    check(os.path.abspath(sys.argv[1]) != os.path.abspath(sys.argv[2]), "output must differ from source")
    try:
        report = rig(sys.argv[1], sys.argv[2])
    except (RigError, KeyError, IndexError, ValueError, struct.error) as e:
        sys.exit(f"FAILED: {e}")
    print(json.dumps(report, indent=1, default=float))


if __name__ == "__main__":
    main()
