"""mirror_fit.py - 'quick symmetry' for a fitted clip WITH bone offsets: mirror cirith_anim_<src>.txt (+ _off.txt) left<->right into cirith_anim_<dst>.txt (+ _off.txt).
Same math as mirror_clips.py (world delta against rest reflected across the mid plane and applied to the counterpart bone) plus bone positions: P' = M P, offsets re-derived in the counterpart's parent frame.
usage: python mirror_fit.py --src idle_fit --dst idle_fit_m"""
import sys, os, argparse
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import numpy as np
from glbio import Glb
from pose import Rig
ap = argparse.ArgumentParser(); ap.add_argument('--src', default='idle_fit'); ap.add_argument('--dst', default='idle_fit_m'); a = ap.parse_args()
MD = os.path.join(HERE, '..', 'enginesim', 'CirithSim', 'module', 'ModuleData')
gb = Glb(os.path.join(HERE, 'out_rig', 'cirith_armor_rigged.glb')); rb = Rig(gb); bn = [gb.j['nodes'][i]['name'] for i in rb.joints]; nb = len(bn)
jidx = {n: k for k, n in enumerate(rb.joints)}; par = [jidx.get(rb.parent[j], -1) for j in rb.joints]; L = {n: i for i, n in enumerate(bn)}
def rot(W): R = W[:3, :3].copy(); R /= np.linalg.norm(R, axis=0, keepdims=True); return R
Wr = rb.world(None); Rr = [rot(Wr[j]) for j in rb.joints]; Rroot = rot(Wr[0]); Proot = Wr[0][:3, 3]; T0 = [rb.t0[j] for j in rb.joints]
SW = list(range(nb))
for x in [n for n in bn if n.startswith('l_')]:
    y = 'r_' + x[2:]
    if y in L: SW[L[x]] = L[y]; SW[L[y]] = L[x]
M = np.diag([-1.0, 1.0, 1.0])
Ls = open(os.path.join(MD, 'cirith_anim_%s.txt' % a.src)).read().split('\n'); head = Ls[0]; n = int(head.split()[1])
rows = np.array([[float(x) for x in l.split()] for l in Ls[1:1 + n]]); tr = rows[:, :3].copy(); D = rows[:, 3:].reshape(n, nb, 3, 3)
offp = os.path.join(MD, 'cirith_anim_%s_off.txt' % a.src); OFF = np.array([[float(x) for x in l.split()] for l in open(offp).read().split('\n') if l.strip()]).reshape(n, nb, 3) if os.path.exists(offp) else np.zeros((n, nb, 3))
Dn = np.zeros_like(D); On = np.zeros_like(OFF)
spare = {L[x] for x in ('l_finger0', 'r_finger0', 'l_toe0', 'r_toe0')}
for i in range(n):
    W = [None] * nb; P = [None] * nb
    for b in range(nb):
        pw = W[par[b]] if par[b] >= 0 else Rroot; pp = P[par[b]] if par[b] >= 0 else Proot; W[b] = pw @ D[i, b]; P[b] = pp + pw @ (T0[b] + OFF[i, b])
    Wn = [None] * nb; Pn = [None] * nb
    for b in range(nb): Wn[SW[b]] = (M @ (W[b] @ Rr[b].T) @ M) @ Rr[SW[b]]; Pn[SW[b]] = M @ P[b]
    for b in range(nb):
        pw = Wn[par[b]] if par[b] >= 0 else Rroot; pp = Pn[par[b]] if par[b] >= 0 else Proot
        Dn[i, b] = pw.T @ Wn[b]
        if b not in spare: On[i, b] = pw.T @ (Pn[b] - pp) - T0[b]
tr[:, 2] *= -1
with open(os.path.join(MD, 'cirith_anim_%s.txt' % a.dst), 'w') as fh:
    fh.write(head + chr(10))
    for i in range(n): fh.write(f'{tr[i,0]:.5f} {tr[i,1]:.5f} {tr[i,2]:.5f} ' + ' '.join(f'{x:.6f}' for x in Dn[i].ravel()) + chr(10))
with open(os.path.join(MD, 'cirith_anim_%s_off.txt' % a.dst), 'w') as fh:
    for i in range(n): fh.write(' '.join(f'{x:.6f}' for x in On[i].ravel()) + chr(10))
print('mirrored', a.src, '->', a.dst, n, 'frames; max |offset| %.1f cm' % (np.abs(On).max() * 100))
