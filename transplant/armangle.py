"""armangle.py - the 19-degree arm rotation dump_slots applies to the tpac mesh, as an importable helper (so offline fits see the SAME arm geometry the engine does).
usage:  import armangle; armangle.install(gb, rb)   -> patches gb.primitives() so cirith_ prims come back arm-angled exactly like slots.bin"""
import numpy as np
ARM_D = {}
ARM = {'r': ['r_upperarm_twist', 'r_upperarm_twist1', 'r_foretwist', 'r_foretwist1', 'r_hand', 'r_finger0'], 'l': ['l_upperarm_twist', 'l_upperarm_twist1', 'l_foretwist', 'l_foretwist1', 'l_hand', 'l_finger0']}
def angle_arms(pos, nrm, jnt, wgt, log=False):
    """Her arms are modelled horizontal (T-pose); Bannerlord's skeleton rest has them angled ~27 deg down from the chest to the hands. Rotate every arm vertex about the
    shoulder (pivot = upperarm bone) by the angle that lines her arm chain up with the bones; amount = the vertex's arm-bone weight, so the chest stays put and the
    shoulder blends smoothly. Hands then sit on the hand bones, so weapons grip correctly."""
    pos = pos.astype(np.float64).copy(); nrm = nrm.astype(np.float64).copy()
    for side in ('r', 'l'):
        ids = [_names.index(n) for n in ARM[side]]; pivot = _B[ARM[side][0]]
        a = np.zeros(len(pos))
        for k in range(4): a += np.where(np.isin(jnt[:, k], ids), wgt[:, k], 0)
        a += 0.5 * np.where(np.isin(jnt, [_names.index(side + '_clavicle')]), wgt, 0).sum(1)
        a = np.clip(a, 0, 1)
        # target angle: bone chain pivot->hand vs her hand mesh centre (hand-dominant verts of this side)
        dom = np.take_along_axis(jnt, np.argmax(wgt, 1)[:, None], 1)[:, 0]; hm = np.isin(dom, [_names.index(side + '_hand'), _names.index(side + '_finger0')]) & ((pos[:, 0] > 0) == (side == 'r'))
        ang = lambda v: np.arctan2(v[2], abs(v[0]))                                   # elevation in the x-z plane, outward = +
        if hm.sum() >= 5:
            her = pos[hm].mean(0) - pivot; bone = _B[side + '_hand'] - pivot
            d = ang(bone) - ang(her); ARM_D[side] = d                                  # measured once on the hand slot ...
        elif side in ARM_D: d = ARM_D[side]                                            # ... and applied identically to EVERY slot (body, armlets, trims). Skipping slots
        else: continue                                                                 # without hand verts left the upper arm + orange bracers 19 deg out of place.                                                      # negative = rotate down
        th = d * a * (1 if side == 'r' else -1)                                       # CCW angle in (x,z) for the right side is -d... handled below
        for arr in (pos, nrm):
            rel = arr - (pivot if arr is pos else 0)
            c, sn = np.cos(th), np.sin(th)
            sg = 1.0 if side == 'r' else -1.0
            x = rel[:, 0] * c - sg * rel[:, 2] * sn * 1.0 * 0 + 0                      # placeholder, replaced below
        # explicit rotation in the x-z plane that lowers the hand: right side hand has dx>0 -> rotate clockwise by |d|; left side dx<0 -> counter-clockwise
        phi = -abs(d) * a * (1 if side == 'r' else -1) * np.sign(-d if d != 0 else 1) * -1
        phi = d * a * (1 if side == 'r' else -1)
        for arr, off in ((pos, pivot), (nrm, 0.0)):
            rel = arr - off; c, sn = np.cos(phi), np.sin(phi)
            nx = rel[:, 0] * c - rel[:, 2] * sn; nz = rel[:, 0] * sn + rel[:, 2] * c
            arr[:, 0] = nx + (off[0] if arr is pos else 0); arr[:, 2] = nz + (off[2] if arr is pos else 0)
        if log:
            hm2 = hm; print(f'  arm {side}: pivot {pivot.round(3)}, rotate {np.degrees(d):.1f} deg, hand centre {(pos[hm2].mean(0)).round(3)} vs hand bone {_B[side + "_hand"].round(3)} -> offset {np.linalg.norm(pos[hm2].mean(0) - _B[side + "_hand"]) * 100:.1f} cm')
    return pos, nrm

def install(gb, rb):
    global _names, _B
    _names = [gb.j['nodes'][i]['name'] for i in rb.joints]; W = rb.world(None)
    _B = {n: (lambda p: np.array([p[0], -p[2], p[1]]))(W[rb.joints[k]][:3, 3]) for k, n in enumerate(_names)}
    orig = gb.primitives; cache = {}
    def prims():
        L = list(orig())
        P = {n: d for n, _, d in L}
        if 'cirith_hands_armor' in P:
            h = P['cirith_hands_armor']; angle_arms(h['pos'], h['nrm'], h['jnt'], h['wgt'])
        out = []
        for n, pi, d in L:
            if n.startswith('cirith_') and 'jnt' in d:
                d = dict(d); d['pos'], d['nrm'] = angle_arms(d['pos'], d['nrm'], d['jnt'], d['wgt'])
            out.append((n, pi, d))
        return out
    gb.primitives = prims
    return ARM_D
