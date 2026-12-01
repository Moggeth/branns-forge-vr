# Right-hand power grip for Brann: measured grip ellipse + sculpted hand wrapped around it. See HANDOFF.md.
# Everything is built in world bind space from the HandR bone frame (W, d, l, n) and the hammer grip frame.
import math
from mathutils import Vector as V

THETA = math.radians(65)   # shaft vs hand distal axis: oblique power grip (hypothenar -> thumb/index web)

def measure_grip(verts, grip_z=0.15, slab=0.035):
    """Half extents of the leather grip in hammer-local XY (x = face axis, y = side axis) and butt z."""
    sl = [v for v in verts if abs(v.z - grip_z) < slab]
    cx = sum(v.x for v in sl)/len(sl); cy = sum(v.y for v in sl)/len(sl)
    a = max(abs(v.x - cx) for v in sl); b = max(abs(v.y - cy) for v in sl)
    return a, b, min(v.z for v in verts), max(v.z for v in verts)

def grip_frame(W, d, l, n, b):
    """Shaft direction s (toward head), face direction f, grip centre C for the hand bone frame."""
    s = (d*math.cos(THETA) + l*math.sin(THETA)).normalized()
    eu = (d - s*d.dot(s)).normalized()          # face axis; s x eu == n (palm normal)
    C = W + d*0.056 + n*(b + 0.0225)          # shaft rests on the palm, just proximal of the MCP line
    return s, eu, C

FINGERS = [  # name, t along shaft, phalanx lengths, base radius, tip radius
    ('Index',  0.0285, (0.046, 0.028, 0.022), 0.0098, 0.0080),
    ('Middle', 0.0095, (0.050, 0.031, 0.023), 0.0102, 0.0082),
    ('Ring',  -0.0095, (0.047, 0.029, 0.022), 0.0097, 0.0078),
    ('Pinky', -0.0275, (0.038, 0.022, 0.019), 0.0086, 0.0070),
]

class Ring:
    def __init__(self, C, s, eu, n, a, b): self.C, self.s, self.eu, self.n, self.a, self.b = C, s, eu, n, a, b
    def P(self, phi, extra, t):
        p = math.radians(phi)
        return self.C + self.s*t + self.eu*((self.a+extra)*math.cos(p)) + self.n*((self.b+extra)*math.sin(p))
    def surf(self, phi, t): return self.P(phi, 0.0, t)
    def outward(self, phi, t):
        q = self.surf(phi, t) - (self.C + self.s*t); return q.normalized()

def finger_chain(R, t, lens, r0, phi0=-40.0):
    """Joint points (MCP, PIP, DIP, tip) walking around the offset ellipse; chords sized to phalanx lengths."""
    lift = r0 + 0.0035
    pts = [R.P(phi0, lift, t)]; phis = [phi0]; phi = phi0
    for L in lens:
        while (R.P(phi, lift, t) - pts[-1]).length < L and phi < 260: phi += 0.5
        pts.append(R.P(phi, lift, t)); phis.append(phi)
    return pts, phis

def build(H, W, d, l, n, a, b):
    """H: helper namespace (mball, ball, ell, cap, bake_mb). Returns (mesh objects, landmarks dict, info)."""
    s, eu, C = grip_frame(W, d, l, n, b)
    R = Ring(C, s, eu, n, a, b)
    objs, marks, info = [], {}, {'grip_half_extents': (a, b)}
    # ---- palm / back of hand / wrist / thenar / web: one blended family
    pm = H.mball('HandRPalmMB', 0.0038)
    H.cap(pm, W - d*0.04, W, 0.034); H.ball(pm, W + d*0.004, 0.033)                       # wrist, sleeved into forearm
    knuck = {}
    for name, t, lens, r0, r1 in FINGERS:
        K = R.P(-40.0, r0 + 0.0035, t); knuck[name] = K
        base = W + d*0.012 + (l*0.012 if t > 0 else -l*0.012)*abs(t)/0.028 - n*0.002
        H.cap(pm, base, K - R.outward(-40, t)*0.002, 0.0145)                                # metacarpal
        H.ball(pm, K + R.outward(-40, t)*0.0035, r0*1.18)                                    # MCP knuckle bump
    H.ell(pm, W + d*0.035 - l*0.018 + n*0.004, (0.024, 0.016, 0.034),
          V((0, 0, 1)).rotation_difference(d))                                              # hypothenar
    palmc = (W + d*0.03 + n*0.002)
    H.cap(pm, palmc - l*0.02, palmc + l*0.016, 0.019)                                        # palm pad body
    # thumb: CMC -> MCP -> IP -> tip, opposing the fingers from the proximal side of the shaft
    CMC = W + d*0.012 + l*0.026 + n*0.004
    tMCP = R.P(212.0, 0.019, 0.050); tIP = R.P(165.0, 0.023, 0.044); tTip = R.P(128.0, 0.027, 0.030)
    H.cap(pm, CMC, tMCP, 0.0165); H.ball(pm, (CMC*0.55 + tMCP*0.45) + n*0.004, 0.019)          # thenar eminence
    H.cap(pm, tMCP, (tMCP + knuck['Index'])*0.5, 0.0105)                                     # thumb-index web
    objs.append(H.bake_mb(pm, 'HandRPalm'))
    th = H.mball('HandRThumbMB', 0.0032)
    H.cap(th, tMCP, tIP, 0.0118); H.ball(th, tIP, 0.0112); H.cap(th, tIP, tTip, 0.0100)
    H.ball(th, tTip - (tTip - tIP).normalized()*0.002, 0.0098)
    objs.append(H.bake_mb(th, 'HandRThumb'))
    marks['GripR_ThumbPad'] = (R.P(128.0, 0.027 - 0.0100, 0.030), R.outward(128, 0.030))
    info['thumb'] = {'mcp_phi': 212, 'ip_phi': 165, 'tip_phi': 128, 'tip_t': 0.030}
    # ---- fingers: separate metaball families so neighbours stay distinct (no mitten merge)
    for name, t, lens, r0, r1 in FINGERS:
        fm = H.mball('HandRF%sMB' % name, 0.0030)
        pts, phis = finger_chain(R, t, lens, r0)
        rs = [r0, r0*0.94 + r1*0.06, (r0 + r1)/2, r1]
        for i in range(3):
            H.cap(fm, pts[i], pts[i+1], rs[i]*0.98, s=6.0)                                   # phalanx (tapered)
            H.ball(fm, pts[i] + R.outward(phis[i], t)*0.0015, rs[i]*1.07, s=6.0)               # joint knuckle
        H.ball(fm, pts[3] - (pts[3] - pts[2]).normalized()*0.003, r1*1.0, s=6.0)             # pad / nail end
        objs.append(H.bake_mb(fm, 'HandRF' + name))
        mid = (phis[1] + phis[2])/2
        marks['GripR_%sPad' % name] = (R.P(mid, 0.0035, t), R.outward(mid, t))
        info[name] = {'t': t, 'joint_phi': [round(p, 1) for p in phis], 'wrap_deg': round(phis[3] - phis[0], 1)}
    marks['GripR_Palm'] = (R.surf(-90.0, 0.0), R.outward(-90, 0.0))
    marks['GripR_Web'] = (R.surf(230.0, 0.046), R.outward(230, 0.046))
    info['s'], info['eu'], info['C'] = s, eu, C
    return objs, marks, info
