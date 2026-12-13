#!/usr/bin/env python3
"""Split each rigid Boot_L/R into an ankle-bound foot and a shin-bound cuff.

Usage: python split_boot_cuffs.py SOURCE.glb OUTPUT.glb

Deterministic, standard library only.
- Boot_L/R nodes are untouched (same index, transform, parent, animation
  channels). Their mesh keeps the original vertex streams; only the index
  stream is replaced so it draws the sole, toe, vamp, instep strap and buckle.
- The upper shaft and its rim trims (existing islands) are drawn by new meshes
  Cuff_L/R that reuse the SAME vertex accessors with their own index stream.
  Cuff nodes are children of Shin_L/R with the Boot rest translation/rotation,
  so at rest they are pixel-identical to the old boot and pivot at the ankle.
- A short 3-ring leather gusset (second primitive on the Boot mesh, same
  material) sits just inside the shaft mouth so no gap opens when the ankle
  flexes in walk or deep crouch.
New nodes/meshes are appended, so every existing node index, animation
channel and skin/scene reference is preserved.
"""
import json
import math
import struct
import sys

CUFF_MIN_Y = -0.035      # shaft islands start just below the ankle pivot
CUFF_TALL_Y = 0.15       # shaft body and rim trims reach above this
CUFF_LOW_MAX_Y = 0.0     # shaft mouth ring sits entirely below the pivot
GUSSET_SEGMENTS = 10
# (y, radius scale relative to shaft inner footprint) bottom -> top
GUSSET_RINGS = ((-0.026, 0.95), (0.012, 0.93), (0.048, 0.885))


def read_glb(path):
	data = open(path, 'rb').read()
	magic, version, _ = struct.unpack_from('<III', data, 0)
	if magic != 0x46546C67 or version != 2:
		raise SystemExit('not a glTF 2.0 binary')
	off = 12
	gltf = None
	binary = b''
	while off < len(data):
		length, ctype = struct.unpack_from('<II', data, off)
		chunk = data[off + 8:off + 8 + length]
		if ctype == 0x4E4F534A:
			gltf = json.loads(chunk.decode('utf-8'))
		elif ctype == 0x004E4942:
			binary = bytes(chunk)
		off += 8 + length
	return gltf, bytearray(binary)


def write_glb(path, gltf, binary):
	js = json.dumps(gltf, separators=(',', ':'), sort_keys=False).encode('utf-8')
	js += b' ' * ((4 - len(js) % 4) % 4)
	binary = bytes(binary) + b'\0' * ((4 - len(binary) % 4) % 4)
	total = 12 + 8 + len(js) + 8 + len(binary)
	with open(path, 'wb') as f:
		f.write(struct.pack('<III', 0x46546C67, 2, total))
		f.write(struct.pack('<II', len(js), 0x4E4F534A))
		f.write(js)
		f.write(struct.pack('<II', len(binary), 0x004E4942))
		f.write(binary)


FMT = {5126: 'f', 5125: 'I', 5123: 'H', 5121: 'B'}
NCOMP = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4}


def read_accessor(gltf, binary, index):
	a = gltf['accessors'][index]
	v = gltf['bufferViews'][a['bufferView']]
	n = NCOMP[a['type']]
	fmt = '<' + FMT[a['componentType']] * n
	size = struct.calcsize(fmt)
	stride = v.get('byteStride', size)
	base = v.get('byteOffset', 0) + a.get('byteOffset', 0)
	out = [struct.unpack_from(fmt, binary, base + k * stride) for k in range(a['count'])]
	return [x[0] for x in out] if n == 1 else out


def append_view(gltf, binary, payload, target):
	binary.extend(b'\0' * ((4 - len(binary) % 4) % 4))
	view = {'buffer': 0, 'byteOffset': len(binary), 'byteLength': len(payload)}
	if target is not None:
		view['target'] = target
	binary.extend(payload)
	gltf['bufferViews'].append(view)
	gltf['buffers'][0]['byteLength'] = len(binary)
	return len(gltf['bufferViews']) - 1


def append_indices(gltf, binary, indices, vertex_count):
	ctype = 5123 if vertex_count < 65535 else 5125
	payload = struct.pack('<' + FMT[ctype] * len(indices), *indices)
	view = append_view(gltf, binary, payload, 34963)
	gltf['accessors'].append({'bufferView': view, 'componentType': ctype,
		'count': len(indices), 'type': 'SCALAR'})
	return len(gltf['accessors']) - 1


def append_floats(gltf, binary, rows, kind, bounds):
	flat = [c for r in rows for c in r]
	view = append_view(gltf, binary, struct.pack('<%df' % len(flat), *flat), 34962)
	acc = {'bufferView': view, 'componentType': 5126, 'count': len(rows), 'type': kind}
	if bounds:
		n = len(rows[0])
		acc['min'] = [min(r[i] for r in rows) for i in range(n)]
		acc['max'] = [max(r[i] for r in rows) for i in range(n)]
	gltf['accessors'].append(acc)
	return len(gltf['accessors']) - 1


def islands(indices):
	parent = {}

	def find(x):
		parent.setdefault(x, x)
		while parent[x] != x:
			parent[x] = parent[parent[x]]
			x = parent[x]
		return x

	for t in range(0, len(indices), 3):
		a, b, c = indices[t:t + 3]
		ra = find(a)
		parent[find(b)] = ra
		parent[find(c)] = ra
	groups = {}
	for t in range(0, len(indices), 3):
		groups.setdefault(find(indices[t]), []).append(t)
	return [groups[k] for k in sorted(groups, key=lambda k: groups[k][0])]


def tri_facing(pos, nrm, tri):
	"""+1 if CCW about the stored normals (glTF front), -1 if CW."""
	a, b, c = (pos[i] for i in tri)
	e1 = [b[k] - a[k] for k in range(3)]
	e2 = [c[k] - a[k] for k in range(3)]
	cr = (e1[1] * e2[2] - e1[2] * e2[1], e1[2] * e2[0] - e1[0] * e2[2], e1[0] * e2[1] - e1[1] * e2[0])
	n = [sum(nrm[i][k] for i in tri) for k in range(3)]
	d = sum(cr[k] * n[k] for k in range(3))
	return 0 if abs(d) < 1e-12 else (1 if d > 0 else -1)


def classify(pos, indices):
	cuff, boot = [], []
	for group in islands(indices):
		ys = [pos[indices[t + q]][1] for t in group for q in range(3)]
		lo, hi = min(ys), max(ys)
		tris = [indices[t:t + 3] for t in group]
		is_cuff = lo >= CUFF_MIN_Y and (hi >= CUFF_TALL_Y or hi < CUFF_LOW_MAX_Y)
		(cuff if is_cuff else boot).extend(tris)
	return cuff, boot


def build_gusset(pos, nrm, uv, cuff_tris, winding):
	cv = sorted({i for t in cuff_tris for i in t})
	body = [i for i in cv if pos[i][1] < 0.15]  # shaft mouth ring
	rx = min(max(abs(pos[i][0]) for i in body), 0.075)
	rz_f = max(pos[i][2] for i in body)
	rz_b = -min(pos[i][2] for i in body)
	cx = 0.0
	cz = (rz_f - rz_b) * 0.5
	rz = (rz_f + rz_b) * 0.5
	# Leather colour: UV of the shaft vertex nearest the back of the calf.
	probe = (0.0, 0.09, -rz_b)
	best = min(body, key=lambda i: (sum((pos[i][k] - probe[k]) ** 2 for k in range(3)), i))
	leather_uv = tuple(uv[best])
	P, N, T, I = [], [], [], []
	for r, (y, s) in enumerate(GUSSET_RINGS):
		for k in range(GUSSET_SEGMENTS):
			# Slight back-heavy asymmetry: leather bunches behind the ankle.
			a = 2.0 * math.pi * k / GUSSET_SEGMENTS
			sx, cz_a = math.sin(a), math.cos(a)
			bunch = 1.0 + (0.025 if cz_a < -0.3 and r == 1 else 0.0)
			x = cx + rx * s * sx * bunch
			z = cz + rz * s * cz_a * bunch
			P.append((round(x, 6), round(y, 6), round(z, 6)))
			ln = math.hypot(sx / rx, cz_a / rz)
			N.append((round(sx / rx / ln, 6), 0.0, round(cz_a / rz / ln, 6)))
			T.append(leather_uv)
	for r in range(len(GUSSET_RINGS) - 1):
		for k in range(GUSSET_SEGMENTS):
			a0 = r * GUSSET_SEGMENTS + k
			a1 = r * GUSSET_SEGMENTS + (k + 1) % GUSSET_SEGMENTS
			b0, b1 = a0 + GUSSET_SEGMENTS, a1 + GUSSET_SEGMENTS
			for tri in ((a0, a1, b1), (a0, b1, b0)):
				if tri_facing(P, N, tri) != winding:
					tri = (tri[0], tri[2], tri[1])
				I.extend(tri)
	return P, N, T, I, (rx, rz, cz)


def main():
	if len(sys.argv) != 3:
		raise SystemExit('usage: split_boot_cuffs.py SOURCE.glb OUTPUT.glb')
	gltf, binary = read_glb(sys.argv[1])
	nodes = gltf['nodes']
	by_name = {n.get('name'): i for i, n in enumerate(nodes)}
	if 'Cuff_L' in by_name or 'Cuff_R' in by_name:
		raise SystemExit('source already split')
	report = []
	for side in ('L', 'R'):
		bi, si = by_name['Boot_' + side], by_name['Shin_' + side]
		if bi not in nodes[si].get('children', []):
			raise SystemExit('Boot_%s is not a child of Shin_%s' % (side, side))
		boot_node = nodes[bi]
		boot_mesh = gltf['meshes'][boot_node['mesh']]
		if len(boot_mesh['primitives']) != 1:
			raise SystemExit('unexpected Boot primitive layout')
		prim = boot_mesh['primitives'][0]
		attrs = prim['attributes']
		pos = read_accessor(gltf, binary, attrs['POSITION'])
		nrm = read_accessor(gltf, binary, attrs['NORMAL'])
		uv = read_accessor(gltf, binary, attrs['TEXCOORD_0'])
		idx = read_accessor(gltf, binary, prim['indices'])
		cuff, boot = classify(pos, idx)
		if not cuff or not boot:
			raise SystemExit('island classification failed on %s' % side)
		faces = [tri_facing(pos, nrm, t) for t in cuff + boot]
		winding = 1 if faces.count(1) >= faces.count(-1) else -1
		boot_flat = [i for t in boot for i in t]
		cuff_flat = [i for t in cuff for i in t]
		prim['indices'] = append_indices(gltf, binary, boot_flat, len(pos))
		gp, gn, gt, gi, fit = build_gusset(pos, nrm, uv, cuff, winding)
		gusset = {'attributes': {
			'POSITION': append_floats(gltf, binary, gp, 'VEC3', True),
			'NORMAL': append_floats(gltf, binary, gn, 'VEC3', False),
			'TEXCOORD_0': append_floats(gltf, binary, gt, 'VEC2', False)},
			'indices': append_indices(gltf, binary, gi, len(gp))}
		for key in ('material', 'mode'):
			if key in prim:
				gusset[key] = prim[key]
		boot_mesh['primitives'].append(gusset)
		cuff_prim = {'attributes': dict(attrs), 'indices': append_indices(gltf, binary, cuff_flat, len(pos))}
		for key in ('material', 'mode'):
			if key in prim:
				cuff_prim[key] = prim[key]
		gltf['meshes'].append({'name': 'Cuff_' + side, 'primitives': [cuff_prim]})
		cuff_node = {'name': 'Cuff_' + side, 'mesh': len(gltf['meshes']) - 1}
		for key in ('translation', 'rotation', 'scale', 'matrix'):
			if key in boot_node:
				cuff_node[key] = list(boot_node[key])
		nodes.append(cuff_node)
		nodes[si]['children'].append(len(nodes) - 1)
		# Validation
		orig = set(map(tuple, (idx[t:t + 3] for t in range(0, len(idx), 3))))
		split = set(map(tuple, boot)) | set(map(tuple, cuff))
		assert len(boot) + len(cuff) == len(idx) // 3 and split == orig, 'triangles lost or duplicated'
		assert not (set(map(tuple, boot)) & set(map(tuple, cuff))), 'triangle in both parts'
		bad = sum(1 for t in cuff + boot if tri_facing(pos, nrm, t) == -winding)
		gbad = sum(1 for t in range(0, len(gi), 3) if tri_facing(gp, gn, gi[t:t + 3]) != winding)
		assert gbad == 0, 'gusset winding mismatch'
		maxflex = 0.0
		for anim in gltf.get('animations', []):
			for ch in anim['channels']:
				if ch['target'].get('node') == bi and ch['target']['path'] == 'rotation':
					for q in read_accessor(gltf, binary, anim['samplers'][ch['sampler']]['output']):
						w = max(-1.0, min(1.0, abs(q[3])))
						maxflex = max(maxflex, math.degrees(2.0 * math.acos(w)))
		report.append('%s: boot %d tris, cuff %d tris, gusset %d verts/%d tris, '
			'source tris off-majority winding %d, gusset fit rx=%.3f rz=%.3f cz=%.3f, '
			'max animated ankle flex %.1f deg' % (side, len(boot), len(cuff), len(gp), len(gi) // 3,
			bad, fit[0], fit[1], fit[2], maxflex))
	write_glb(sys.argv[2], gltf, binary)
	for line in report:
		print(line)
	print('wrote', sys.argv[2])


if __name__ == '__main__':
	main()
