"""rigfit - take Cirith's (C_DS_NZ) mesh as a full-body armor for Bannerlord WITHOUT changing its shape.

Her geometry, normals, UVs and atlas are untouched. Only:
  - a uniform scale + translation (cm, Y-up -> metres, Z-up, Bannerlord space; no warping, no per-vertex change),
  - the RIG: her own skin weights are remapped bone-by-bone onto Bannerlord's 28-bone human_skeleton
    (twist bones get the weight split along the limb),
  - split into Bannerlord armor slots (head / hands / legs / body).
"""
import os
import numpy as np
from fit import Source, Target, SRC_SKIN_MESHES
from glbio import Glb, Builder
from lookfit import from_cirith

SLOTS = {'head': (5, 6, 7, 8, 9, 10, 11, 12), 'hands': (16, 20), 'legs': (22, 23, 25, 26)}

# Cirith joint -> Bannerlord joint(s).  Cirith 'L' (-x) is Bannerlord right once both face the same way.
MAP = {0: [0], 1: [0], 2: [9], 3: [10], 4: [11], 5: [12], 6: [13], 7: [13], 8: [13], 9: [13], 10: [13], 11: [13], 12: [13],
       13: [21], 14: [22, 23], 15: [24, 25, 26], 16: [26],
       17: [14], 18: [15, 16], 19: [17, 18, 19], 20: [19],
       21: [5], 22: [6], 23: [7], 24: [1], 25: [2], 26: [3]}
if os.environ.get('RIG_NOTWIST') == '1':      # experiment: ignore Bannerlord's twist helper bones (16, 18 / 23, 25)
    MAP.update({14: [22, 24], 15: [24, 26], 18: [15, 17], 19: [17, 19]})
# limb segments (cirith joint -> next cirith joint) for splitting weight between a bone and its twist helper
SEG = {14: 15, 15: 16, 18: 19, 19: 20}


GEO_LAMBDA = float(os.environ.get('RIG_LAMBDA', '0.5'))   # share of the Bannerlord-skeleton (distance based) weights
GEO_SIGMA = float(os.environ.get('RIG_SIGMA', '0.04'))      # metres: width of the bone influence
GEO_ITERS = int(os.environ.get('RIG_ITERS', '8'))
ARM_SHARP = os.environ.get('RIG_ARM_SHARP', '1') == '1'
WRIST_ZONE = float(os.environ.get('RIG_WRIST', '0.08'))      # metres from the wrist boundary that are smoothed


class Rig:
    def __init__(self, src: Source, tgt: Target, log=print):
        self.src, self.tgt, self.log = src, tgt, log
        self.parts = [dict(v=d['pos'].astype(np.float64), n=d['nrm'].astype(np.float64), f=d['idx'], uv=d['uv'], jnt=d['jnt'], wgt=d['wgt'], mat=d['mat'], k=k)
                      for k, d in enumerate(tgt.all)]
        self.align()
        self.build_extras()
        self.weights()

    def align(self):
        """uniform scale + translation only (fit on torso/legs/head joints; arms are posed differently so they are left out)"""
        tj = np.array([1, 2, 3, 4, 5, 6, 21, 22, 23, 24, 25, 26]); sj = np.array([0, 9, 10, 11, 12, 13, 5, 6, 7, 1, 2, 3])
        A = from_cirith(self.tgt.jpos[tj]); B = self.src.jpos[sj]
        ca, cb = A.mean(0), B.mean(0)
        s = float(((A - ca) * (B - cb)).sum() / ((A - ca) ** 2).sum())
        t = cb - s * ca
        self.s, self.t = s, t
        res = np.linalg.norm(s * A + t - B, axis=1) * 100
        self.log(f'  alignment: scale {s:.4f} (x100 -> {s * 100:.4f}), joint residual mean {res.mean():.1f}cm max {res.max():.1f}cm (no warping applied)')
        for p in self.parts:
            p['g'] = s * from_cirith(p['v']) + t
            p['gn'] = np.stack([-p['n'][:, 0], p['n'][:, 2], p['n'][:, 1]], 1)

    # Bannerlord cloth simulation (see cloth_materials.xml / clo_* meshes): a mesh with the flag `uses_cloth_simulation` and a cloth material is
    # simulated in game; its vertex colour ALPHA is the per-vertex "free" weight: 0 = pinned to the skinned pose, 255 = fully simulated
    # (measured on vlandian_woman_dress: bodice alpha 0, hem alpha 255). Breast/glute jiggle = partly free vertices held by anchor springs;
    # ponytail = pinned at the root, free at the tip.
    CLOTH = {
        'body': dict(material='cirith_body_jiggle', flags=['uses_cloth_simulation'],
                     sim=dict(stretching_stiffness=0.6, anchor_stiffness=0.30, bending_stiffness=0.35, shearing_stiffness_=0.5, damping=0.10,
                              gravity=3.0, linear_inertia=1.0, max_linear_velocity=-1.0, linear_velocity_multiplier=1.0, wind=0.0, air_drag_multiplier=0.5)),
        'head': dict(material='cirith_ponytail', flags=['uses_cloth_simulation'],
                     # real hair hangs: no anchor pull toward the animated (upright) pose, full gravity, stiff rope, lightly bendy
                     sim=dict(stretching_stiffness=1.0, anchor_stiffness=0.0, bending_stiffness=0.15, shearing_stiffness_=0.60, damping=0.30,
                              gravity=9.81, linear_inertia=1.0, max_linear_velocity=-1.0, linear_velocity_multiplier=1.0, wind=0.3, air_drag_multiplier=0.5),
                     viewer=dict(rope=True, collide=True, full=True, collisionScale=0.7, maxOffset=3.5)),
    }

    def build_extras(self):
        """where the jiggle zones are, from HER mesh surface (cirith frame): breast = front-most chest verts per side, glute = back-most pelvis verts"""
        tgt = self.tgt; p0 = self.parts[0]; V = p0['v']
        dom = np.take_along_axis(p0['jnt'], np.argmax(p0['wgt'], 1)[:, None], 1)[:, 0]
        self.extra = []; self.nj = 28
        self.zones = []      # (centre, radius cm, max free weight, front sign, label)
        def centre(mask, sign):
            idx = np.where(mask)[0]; top = idx[np.argsort(-sign * V[idx, 2])[:70]]
            return V[top].mean(0)
        for side in (1, -1):
            sel = np.isin(dom, (2, 3, 4)) & (V[:, 1] > 100) & (V[:, 1] < 145) & (V[:, 2] > 0) & (side * V[:, 0] > 3)
            self.zones.append((centre(sel, +1), 9.5, 0.40, +1, 'breast'))
        for side in (1, -1):
            sel = np.isin(dom, (1, 21, 24, 2)) & (V[:, 1] > 80) & (V[:, 1] < 112) & (V[:, 2] < 0) & (side * V[:, 0] > 2)
            self.zones.append((centre(sel, -1), 12.0, 0.34, -1, 'glute'))
        for z in self.zones: self.log(f'  cloth zone {z[4]}: centre (cirith cm) {np.round(z[0], 1)}, radius {z[1]}cm, max free {z[2]}')

    def paint_cloth(self, p):
        """per-vertex free weight 0..1 for her mesh: smooth falloff around breast/glute centres, root->tip ramp along the ponytail"""
        V = p['v']; free = np.zeros(len(V))
        for c, R, mw, sign, label in self.zones:
            d = np.linalg.norm((V - c) * np.array([1.0, 0.9, 1.0]), axis=1)
            u = np.clip(1 - d / R, 0, 1); f = u * u * (3 - 2 * u)
            f = np.where(sign * (V[:, 2] - c[2]) > -4.0, f, 0.0) * mw
            free = np.maximum(free, f)
        jp = self.tgt.jpos
        root, tip = jp[7], jp[11]; ax = tip - root; L = np.linalg.norm(ax); ax /= L
        dom = np.take_along_axis(p['jnt'], np.argmax(p['wgt'], 1)[:, None], 1)[:, 0]
        ph = np.isin(dom, (7, 8, 9, 10, 11, 12))
        s_ = np.clip(((V - root) @ ax) / (L * 1.25), 0, 1)
        free = np.where(ph, np.maximum(free, 0.92 * s_ ** 1.3), free)
        # welded duplicates (UV seams) must get the same value or the cloth tears at the seam
        key = np.round(V / 1e-3).astype(np.int64); _, inv = np.unique(key, axis=0, return_inverse=True)
        mx = np.zeros(inv.max() + 1); np.maximum.at(mx, inv, free); free = mx[inv]
        return free

    def cloth_xml(self):
        """cloth_materials.xml entries (Native/ModuleData/cloth_materials.xml format) for the two cloth meshes"""
        out = ['<?xml version="1.0" encoding="utf-8"?>', '<base>', '\t<materials>']
        for slot, c in self.CLOTH.items():
            out.append(f'\t\t<material name="{c["material"]}">'); out.append('\t\t\t<simulation')
            items = list(c['sim'].items())
            for i, (k, v) in enumerate(items): out.append(f'\t\t\t\t{k}="{v:.3f}"' + (' />' if i == len(items) - 1 else ''))
            out.append('\t\t</material>')
        out += ['\t</materials>', '</base>']
        return '\n'.join(out)

    def weights(self):
        tgt = self.tgt; jp = tgt.jpos
        for p in self.parts:
            J = np.zeros((len(p['v']), 4), np.int64); W = np.zeros((len(p['v']), 4), np.float32)
            for i in range(len(p['v'])):
                acc = {}
                for cj, w in zip(p['jnt'][i], p['wgt'][i]):
                    if w <= 0: continue
                    bj = MAP[int(cj)]
                    if len(bj) >= 2 and int(cj) in SEG:
                        a, b = jp[int(cj)], jp[SEG[int(cj)]]
                        t_ = float(np.clip(np.dot(p['v'][i] - a, b - a) / np.dot(b - a, b - a), 0, 1))
                        if len(bj) == 3:      # forearm: elbow -> mid-forearm twist -> wrist, so the wrist twist is spread over half the forearm (no candy-wrapper)
                            k = 0 if t_ < 0.5 else 1; s_ = t_ * 2 - k
                            acc[bj[k]] = acc.get(bj[k], 0) + w * (1 - s_); acc[bj[k + 1]] = acc.get(bj[k + 1], 0) + w * s_
                        else:
                            acc[bj[0]] = acc.get(bj[0], 0) + w * (1 - t_); acc[bj[1]] = acc.get(bj[1], 0) + w * t_
                    else:
                        acc[bj[0]] = acc.get(bj[0], 0) + w
                top = sorted(acc.items(), key=lambda x: -x[1])[:4]; sm = sum(w for _, w in top) or 1
                for k, (b, w) in enumerate(top): J[i, k] = b; W[i, k] = w / sm
            p['J0'], p['W0'] = J, W
            p['free'] = self.paint_cloth(p)
            p['dom'] = np.take_along_axis(p['jnt'], np.argmax(p['wgt'], 1)[:, None], 1)[:, 0]
        self.global_weights()
        self.build_hand_morphs()
        self.log('  skin weights remapped from her skeleton to Bannerlord human_skeleton')

    def geometric_weights(self, P, dom, nj=28):
        """weights from distance to the BANNERLORD bone segments, restricted to the bones that belong to the vertex's body region
        (her dominant bone mapped to Bannerlord bones + their parents/children), so joints bend where Bannerlord's joints are"""
        src = self.src; j = src.g.j; jn = src.joints; node_of = {n: i for i, n in enumerate(jn)}
        parent = [-1] * nj
        for ni, nd in enumerate(j['nodes']):
            for c in nd.get('children', []):
                if ni in node_of and c in node_of: parent[node_of[c]] = node_of[ni]
        kids = {i: [k for k in range(nj) if parent[k] == i] for i in range(nj)}
        pos = src.jpos
        segs = []                                           # (bone, a, b)
        for i in range(nj):
            ends = [pos[k] for k in kids[i]] or [pos[i] + (pos[i] - pos[parent[i]]) * 0.5 if parent[i] >= 0 else pos[i] + np.array([0, 0, 0.05])]
            for e in ends: segs.append((i, pos[i], e))
        dist = np.full((len(P), nj), 9.0)
        for i, a, b in segs:
            ab = b - a; t = np.clip(((P - a) @ ab) / max(ab @ ab, 1e-9), 0, 1)
            d = np.linalg.norm(P - (a + t[:, None] * ab), axis=1); dist[:, i] = np.minimum(dist[:, i], d)
        allowed = np.zeros((len(P), nj), bool)
        grp = {c: set(MAP[c]) for c in MAP}
        for c, bs in grp.items():
            m = dom == c
            if not m.any(): continue
            cand = set(bs)
            for b in bs:
                if parent[b] >= 0: cand.add(parent[b])
                cand.update(kids[b])
            for b in cand: allowed[m, b] = True
        w = np.exp(-(dist ** 2) / (2 * GEO_SIGMA ** 2)) * allowed
        w[w.sum(1) < 1e-12] = allowed[w.sum(1) < 1e-12] * 1.0
        return (w / np.maximum(w.sum(1, keepdims=True), 1e-12)).astype(np.float32)

    def global_weights(self, iters=GEO_ITERS, lam=0.6, nj=28):
        """smooth + weld weights over ALL parts at once: every vertex that sits at the same rest position (UV-seam copies, other slot, trim layer)
        gets exactly the same weights, so nothing can separate in an animation"""
        from scipy import sparse
        import geom
        P = np.concatenate([p['g'] for p in self.parts]); off = 0; Fs = []
        for p in self.parts: Fs.append(p['f'] + off); off += len(p['g'])
        F = np.concatenate(Fs); nv = len(P)
        D = np.zeros((nv, nj), np.float32); o = 0
        for p in self.parts:
            n = len(p['g'])
            for k in range(4): np.add.at(D, (o + np.arange(n), p['J0'][:, k]), p['W0'][:, k])
            o += n
        key = np.round(P / 1e-3).astype(np.int64); _, inv = np.unique(key, axis=0, return_inverse=True)
        weld = sparse.coo_matrix((np.ones(nv), (inv, np.arange(nv))), shape=(inv.max() + 1, nv)).tocsr()
        cnt = np.asarray(weld.sum(1)).ravel()[:, None]
        A = geom.adjacency(nv, F); deg = np.asarray(A.sum(1)).ravel(); deg[deg == 0] = 1
        dom = np.concatenate([np.take_along_axis(p['jnt'], np.argmax(p['wgt'], 1)[:, None], 1)[:, 0] for p in self.parts])
        hand = np.isin(dom, (16, 20))
        # only the hand proper stays rigid; hand vertices close to the wrist join the smoothing so the wrist twist is spread over the forearm
        from scipy.spatial import cKDTree
        if hand.any() and (~hand).any():
            dn, _ = cKDTree(P[~hand]).query(P[hand]); wrist = np.zeros(nv, bool); wrist[np.where(hand)[0][dn < WRIST_ZONE]] = True
            hand = hand & ~wrist
        D0 = D.copy()
        # arms: keep HER remapped weights (sharp elbow/shoulder, no geometric blend, no smoothing) except near the wrist, where the smoothing spreads the wrist twist over the forearm.
        # (the blur made the bent elbow collapse and lose ~20% of its volume)
        arm = np.zeros(nv, bool)
        if ARM_SHARP:
            armv = np.isin(dom, (14, 15, 18, 19)); handall = np.isin(dom, (16, 20))
            if handall.any() and armv.any():
                dh, _ = cKDTree(P[handall]).query(P); arm = armv & (dh > WRIST_ZONE * 1.5)
        if GEO_LAMBDA > 0:
            Gm = self.geometric_weights(P, dom)
            D = np.where((hand | arm)[:, None], D, (1 - GEO_LAMBDA) * D + GEO_LAMBDA * Gm)
        D = ((weld @ D) / cnt)[inv]
        for _ in range(iters):
            D = D * (1 - lam) + ((A @ D) / deg[:, None]) * lam
            D = ((weld @ D) / cnt)[inv]
            D[hand] = ((weld @ D0) / cnt)[inv][hand]                   # her hands/fingers keep the remapped weights
            D[arm] = ((weld @ D0) / cnt)[inv][arm]                     # sharp arms
        J2 = np.argsort(-D, 1)[:, :4]; W2 = np.take_along_axis(D, J2, 1); W2 = W2 / np.maximum(W2.sum(1, keepdims=True), 1e-9)
        o = 0
        for p in self.parts:
            n = len(p['g']); p['J'] = J2[o:o + n].astype(np.int64); p['Wt'] = W2[o:o + n].astype(np.float32); o += n

    def smooth_weights(self, p, J, W, iters=6, lam=0.6, nj=28):
        """soften weight transitions (her joints are not where Bannerlord's are): average weights over neighbours; seam duplicates are welded"""
        from scipy import sparse
        import geom
        nv = len(J); D = np.zeros((nv, nj), np.float32)
        for k in range(4): np.add.at(D, (np.arange(nv), J[:, k]), W[:, k])
        key = np.round(p['v'] / 1e-3).astype(np.int64)
        _, inv = np.unique(key, axis=0, return_inverse=True)
        A = geom.adjacency(nv, p['f'])
        weld = sparse.coo_matrix((np.ones(nv), (inv, np.arange(nv))), shape=(inv.max() + 1, nv)).tocsr()      # group -> verts
        deg = np.asarray(A.sum(1)).ravel(); deg[deg == 0] = 1
        for _ in range(iters):
            avg = (A @ D) / deg[:, None]
            D = D * (1 - lam) + avg * lam
            cnt = np.asarray(weld.sum(1)).ravel()[:, None]
            G = (weld @ D) / cnt; D = G[inv]                                   # identical weights on welded duplicates
        J2 = np.argsort(-D, 1)[:, :4]; W2 = np.take_along_axis(D, J2, 1)
        W2 = W2 / np.maximum(W2.sum(1, keepdims=True), 1e-9)
        dom = np.take_along_axis(p['jnt'], np.argmax(p['wgt'], 1)[:, None], 1)[:, 0]
        hand = np.isin(dom, (16, 20))                                  # her hands/fingers: keep the remapped weights, do not blur them
        J2[hand] = J[hand]; W2[hand] = W[hand]
        return J2.astype(np.int64), W2.astype(np.float32)

    HAND_BIN = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'src', 'morph', 'hands_female_a.bin')

    def build_hand_morphs(self):
        """Bannerlord grip morphs (25 frames: 1 + 5*left + right closure) transferred onto her hands, Bannerlord's hand mesh as the reference"""
        import handmorph
        if not os.path.exists(self.HAND_BIN): self.grip = None; return
        hw = []
        for p in self.parts:
            w = np.zeros(len(p['g']))
            for k in range(4): w += np.where(np.isin(p['J'][:, k], (19, 20, 26, 27)), p['Wt'][:, k], 0)
            hw.append(w)
        mt, aligns = handmorph.transfer(self.HAND_BIN, self.parts, hw, log=self.log)
        for p, m in zip(self.parts, mt): p['morph'] = m
        names = [self.src.g.j['nodes'][n].get('name') for n in self.src.joints]
        self.grip = handmorph.grip_presets(self.HAND_BIN, self.src.world, names, self.parts, hw, mt, aligns)
        self.log(f'  grip morphs: {mt[0].shape[0]} frames on {sum(int((np.abs(m).max(0).max(1) > 1e-5).sum()) for m in mt)} vertices; fist presets for {list(self.grip)}')

    def slices(self):
        out = []
        for p in self.parts:
            dom = p['dom'][p['f']]
            slot = np.full(len(p['f']), 'body', object)
            for name, js in SLOTS.items():
                m = np.isin(dom, js).sum(1) >= 2
                slot[m & (slot == 'body')] = name
            for name in ('head', 'hands', 'legs', 'body'):
                m = slot == name
                if m.any(): out.append((name + ('_trim' if p['k'] == 1 else ''), p, p['f'][m]))
        return out

    def write_glb(self, path, name, with_body=False):
        g = Glb(self.src.g.path); b = Builder(g); j = g.j
        mats = {}
        for p in self.parts:
            if p['mat'] is None: continue
            ti = b.image(self.tgt.g.material_image(p['mat']), f'C_DS_NZ_atlas{p["k"]}')
            m = {'name': 'C_DS_NZ' if p['k'] == 0 else 'C_DS_NZ_trim', 'pbrMetallicRoughness': {'baseColorTexture': {'index': ti}, 'metallicFactor': 0.0, 'roughnessFactor': 0.78}, 'doubleSided': True}
            if p['k'] == 1: m['alphaMode'] = 'MASK'; m['alphaCutoff'] = 0.5
            j['materials'].append(m); mats[p['k']] = len(j['materials']) - 1
        keepb = {'body_female_a', 'hands_female_a', 'feet_female_a'} if with_body else set()
        drop = {i for i, n in enumerate(j['nodes']) if 'mesh' in n and j['meshes'][n['mesh']]['name'] not in keepb}
        for sc in j['scenes']: sc['nodes'] = [n for n in sc['nodes'] if n not in drop]
        for n in j['nodes']:
            if 'children' in n: n['children'] = [c for c in n['children'] if c not in drop]
        names = []
        for slot, p, F in self.slices():
            used = np.unique(F.ravel()); loc = -np.ones(len(p['g']), np.int64); loc[used] = np.arange(len(used))
            at = {'POSITION': b.acc(p['g'][used].astype(np.float32), 5126, 'VEC3', 34962, True), 'NORMAL': b.acc(p['gn'][used].astype(np.float32), 5126, 'VEC3', 34962),
                  'TEXCOORD_0': b.acc(p['uv'][used].astype(np.float32), 5126, 'VEC2', 34962),
                  'JOINTS_0': b.acc(p['J'][used].astype(np.uint16), 5123, 'VEC4', 34962), 'WEIGHTS_0': b.acc(p['Wt'][used].astype(np.float32), 5126, 'VEC4', 34962)}
            mn = f'cirith_{slot}_armor'
            cloth = self.CLOTH.get(slot) if p['k'] == 0 else None
            if cloth is not None:
                col = np.zeros((len(used), 4), np.uint8); col[:, :3] = 255; col[:, 3] = np.round(p['free'][used] * 255).astype(np.uint8)
                at['COLOR_0'] = b.acc(col.reshape(-1), 5121, 'VEC4', 34962); j['accessors'][at['COLOR_0']]['normalized'] = True
            prim = {'attributes': at, 'indices': b.acc(loc[F].astype(np.uint32).reshape(-1), 5125, 'SCALAR', 34963), 'material': mats[p['k']]}
            mdef = {'name': mn, 'primitives': [prim]}
            mt = p.get('morph')
            if mt is not None and np.abs(mt[:, used]).max() > 1e-5:
                prim['targets'] = [{'POSITION': b.acc(mt[k][used].astype(np.float32), 5126, 'VEC3', None, True)} for k in range(mt.shape[0])]
                mdef['weights'] = [0.0] * mt.shape[0]; mdef['extras'] = {'targetNames': [f'grip_{k + 1}' for k in range(mt.shape[0])]}
            j['meshes'].append(mdef)
            node = {'name': mn, 'mesh': len(j['meshes']) - 1, 'skin': 0}
            if cloth is not None: node['extras'] = {'cloth': {'material': cloth['material'], 'flags': cloth['flags'], 'sim': cloth['sim'], 'viewer': cloth.get('viewer', {}), 'alpha': 'vertex colour alpha = free weight (0 pinned, 255 free)'}}
            j['nodes'].append(node)
            j['scenes'][0]['nodes'].append(len(j['nodes']) - 1); names.append(mn)
        b.save(path)
        return names
