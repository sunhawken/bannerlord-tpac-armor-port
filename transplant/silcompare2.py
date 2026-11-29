"""silcompare2.py - silhouette overlay of the ORIGINAL C_DS_NZ (KUF anim 0) against our rigged armor posed with a baked clip (+ optional bone offsets), using the EXACT similarity
that maps the original mesh onto ours (scale 0.01066, 180 deg about Y, translation): no landmark guessing.  red = original only, cyan = ours only, grey = both (white-ish when they match).
usage: python silcompare2.py --clip idle_fit [--mirror] [--frame 0]     (--mirror: compare with the original mirrored left<->right = 'quick symmetry', for the *_m clips)
writes out_sil/sil2_<clip>.png and prints IoU per view."""
import sys, os, argparse, json
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import numpy as np
from PIL import Image, ImageDraw
from glbio import Glb
from pose import Rig
ap = argparse.ArgumentParser(); ap.add_argument('--clip', default='idle_fit'); ap.add_argument('--mirror', action='store_true'); ap.add_argument('--frame', type=int, default=0); ap.add_argument('--anim', type=int, default=0); a = ap.parse_args()
MD = os.path.join(HERE, '..', 'enginesim', 'CirithSim', 'module', 'ModuleData'); OUT = os.path.join(HERE, 'out_sil'); os.makedirs(OUT, exist_ok=True)
SC = 0.0106567004; A = np.diag([-1, 1, -1.]); TT = np.array([-0.00018372, -0.09442586, 0.00995448])   # exact similarity original -> ours (max error 0.0006 mm over all vertices); Mx = np.diag([-1, 1, 1.])
Mx = np.diag([-1, 1, 1.])
go = Glb(r'C:\Users\Trey\Downloads\DFG\bare\C_DS_NZ.glb'); ro = Rig(go)
gb = Glb(os.path.join(HERE, 'out_rig', 'cirith_armor_rigged.glb')); rb = Rig(gb); bn = [gb.j['nodes'][i]['name'] for i in rb.joints]; nb = len(bn)
jidx = {n: k for k, n in enumerate(rb.joints)}; par = [jidx.get(rb.parent[j], -1) for j in rb.joints]
def rot(W): R = W[:3, :3].copy(); R /= np.linalg.norm(R, axis=0, keepdims=True); return R
Wroot = rb.world(None)[0]; Rroot = rot(Wroot); T0 = [rb.t0[j] for j in rb.joints]
Ls = open(os.path.join(MD, 'cirith_anim_%s.txt' % a.clip)).read().split('\n'); head = Ls[0]; n = int(head.split()[1]); fps = float(head.split()[0])
rows = np.array([[float(x) for x in l.split()] for l in Ls[1:1 + n]]); D = rows[a.frame, 3:].reshape(nb, 3, 3)
offf = os.path.join(MD, 'cirith_anim_%s_off.txt' % a.clip); OFF = np.array([float(x) for x in open(offf).read().split('\n')[a.frame].split()]).reshape(nb, 3) if os.path.exists(offf) else np.zeros((nb, 3))
W = [None] * nb; P = [None] * nb
for b in range(nb):
    pw = W[par[b]] if par[b] >= 0 else Rroot; pp = P[par[b]] if par[b] >= 0 else Wroot[:3, 3]; W[b] = pw @ D[b]; P[b] = pp + pw @ (T0[b] + OFF[b])
WR = {b: rb.world(None)[rb.joints[b]] for b in range(nb)}
for f, r in (('l_finger0', 'spine2'), ('r_finger0', 'head'), ('l_toe0', 'pelvis'), ('r_toe0', 'pelvis')):
    fi, ri = bn.index(f), bn.index(r); Rr = W[ri] @ rot(WR[ri]).T; W[fi] = Rr @ rot(WR[fi]); P[fi] = P[ri] + Rr @ (WR[fi][:3, 3] - WR[ri][:3, 3])
Msk = np.stack([np.block([[W[k], P[k][:, None]], [np.zeros((1, 3)), np.ones((1, 1))]]) @ rb.ibm[k] for k in range(nb)])
def prims(g, M, keep, hair):
    out = []
    for nm, pi, d in g.primitives():
        if 'jnt' not in d or not keep(nm, pi): continue
        v = Rig.skin(d['pos'].astype(float), d['jnt'], d['wgt'].astype(float), M); w = d['wgt']; dom = d['jnt'][np.arange(len(w)), np.argmax(w, 1)]
        idx = d['idx']; k = ~np.isin(dom, list(hair))[idx].any(1); out.append((v, idx[k]))
    return out
ours = prims(gb, Msk, lambda nm, i: nm.startswith('cirith_'), {bn.index(x) for x in ('r_finger0', 'l_finger0', 'l_toe0', 'r_toe0')})
dur = ro.anims[a.anim]['dur']; Mo = ro.skin_matrices(a.anim, (a.frame / fps) % dur)
orig = prims(go, Mo, lambda nm, i: i == 0, {k for k, j in enumerate(ro.joints) if 'Ponytail' in go.j['nodes'][j]['name']})
orig = [(((v @ A.T) * SC + TT) @ (Mx.T if a.mirror else np.eye(3)), idx[:, ::-1] if a.mirror else idx) for v, idx in orig]
W_, H_ = 520, 900; ppm = (H_ - 60) / 1.9
def raster(ps, ax):
    im = Image.new('L', (W_, H_), 0); dr = ImageDraw.Draw(im)
    for v, idx in ps:
        h = ax[2] * v[:, ax[0]] * ppm + W_ / 2; vv = H_ - 30 - v[:, 1] * ppm; Pp = np.stack([h, vv], 1)
        for t in idx: dr.polygon([tuple(Pp[t[0]]), tuple(Pp[t[1]]), tuple(Pp[t[2]])], fill=255)
    return np.array(im) > 0
res = {}; sheet = []
for vn, ax in (('front', (0, 1, 1)), ('side', (2, 1, 1)), ('back', (0, 1, -1))):
    mo, mb = raster(orig, ax), raster(ours, ax); res[vn] = round(float((mo & mb).sum() / (mo | mb).sum()), 3)
    img = np.zeros((H_, W_, 3), np.uint8); img[mo & ~mb] = (230, 70, 70); img[mb & ~mo] = (70, 200, 230); img[mo & mb] = (235, 235, 235); sheet.append(img)
im = Image.fromarray(np.concatenate(sheet, 1)); ImageDraw.Draw(im).text((8, 6), 'RED = original only   CYAN = ours only   WHITE = both   clip=%s frame=%d %s   IoU front/side/back %s' % (a.clip, a.frame, 'mirrored original' if a.mirror else '', res), fill=(255, 255, 255))
im.save(os.path.join(OUT, 'sil2_%s.png' % a.clip)); print(json.dumps(res))
