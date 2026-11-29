"""restore_sword_arm.py - put the SWORD arm (clavicle, upper arm, forearm, twist helpers, hand) of an idle clip back exactly where it was in the previous (hand-tuned) clip, in WORLD space,
while the rest of the body keeps the new exact fit. The restored bones are re-expressed relative to the NEW torso (local rotation + bone offset), so the arm/hand/sword stay put even though the torso changed.
usage: python restore_sword_arm.py --clip idle_m --side r --old idle_m.txt.pre_exactfit     (idle_m: sword in the RIGHT hand;  idle: --side l)"""
import sys, os, argparse
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import numpy as np
from glbio import Glb
from pose import Rig
ap = argparse.ArgumentParser(); ap.add_argument('--clip', default='idle_m'); ap.add_argument('--side', default='r'); ap.add_argument('--old', default=None); ap.add_argument('--only', default=None, help='restore only bones whose name contains this (e.g. hand): world ORIENTATION from the old clip, position kept on the new chain (zero offset)'); a = ap.parse_args()
MD = os.path.join(HERE, '..', 'enginesim', 'CirithSim', 'module', 'ModuleData')
gb = Glb(os.path.join(HERE, 'out_rig', 'cirith_armor_rigged.glb')); rb = Rig(gb); bn = [gb.j['nodes'][i]['name'] for i in rb.joints]; nb = len(bn)
jidx = {n: k for k, n in enumerate(rb.joints)}; par = [jidx.get(rb.parent[j], -1) for j in rb.joints]
def rot(W): R = W[:3, :3].copy(); R /= np.linalg.norm(R, axis=0, keepdims=True); return R
Wroot = rb.world(None)[0]; Rroot = rot(Wroot); T0 = [rb.t0[j] for j in rb.joints]
def load(path):
    Ls = open(path).read().split('\n'); head = Ls[0]; n = int(head.split()[1]); rows = np.array([[float(x) for x in l.split()] for l in Ls[1:1 + n]]); return head, n, rows[:, :3], rows[:, 3:].reshape(n, nb, 3, 3).copy()
def loadoff(path, n):
    return np.array([[float(x) for x in l.split()] for l in open(path).read().split('\n') if l.strip()]).reshape(n, nb, 3) if os.path.exists(path) else np.zeros((n, nb, 3))
newp = os.path.join(MD, 'cirith_anim_%s.txt' % a.clip); oldp = a.old or newp + '.pre_exactfit'
head, n, tr, D = load(newp); OFF = loadoff(newp.replace('.txt', '_off.txt'), n)
_, n2, _, Dold = load(oldp); Ooff = loadoff(oldp.replace('.txt', '_off.txt'), n2)
assert n == n2
chain = [b for b in range(nb) if bn[b].startswith(a.side + '_') and any(k in bn[b] for k in ('clavicle', 'upperarm', 'foretwist', 'hand')) and (a.only is None or a.only in bn[b])]
def fk(Dm, Om):
    W = [None] * nb; P = [None] * nb
    for b in range(nb):
        pw = W[par[b]] if par[b] >= 0 else Rroot; pp = P[par[b]] if par[b] >= 0 else Wroot[:3, 3]; W[b] = pw @ Dm[b]; P[b] = pp + pw @ (T0[b] + Om[b])
    return W, P
moved = []
for i in range(n):
    Wo, Po = fk(Dold[i], Ooff[i]); Wn, Pn = fk(D[i], OFF[i])
    for b in chain:   # parent first (joint order is parent-first)
        pw = Wn[par[b]] if par[b] >= 0 else Rroot; pp = Pn[par[b]] if par[b] >= 0 else Wroot[:3, 3]
        if a.only:   # orientation only: the bone stays where the new chain puts it (no offset), it just points the way the old clip did
            D[i, b] = pw.T @ Wo[b]; OFF[i, b] = 0; Wn[b] = Wo[b]; Pn[b] = pp + pw @ T0[b]
        else:
            D[i, b] = pw.T @ Wo[b]; OFF[i, b] = pw.T @ (Po[b] - pp) - T0[b]; Wn[b] = Wo[b]; Pn[b] = Po[b]
    # bones that hang below the restored chain (spare finger0) keep their rest relation: nothing to do, the DLL/jiggle re-seats them
    moved.append(max(np.abs(OFF[i, b]).max() for b in chain))
print('restored', [bn[b] for b in chain], 'in', newp, '; max |offset| among them %.1f cm' % (max(moved) * 100))
with open(newp, 'w') as fh:
    fh.write(head + chr(10))
    for i in range(n): fh.write(f'{tr[i,0]:.5f} {tr[i,1]:.5f} {tr[i,2]:.5f} ' + ' '.join(f'{x:.6f}' for x in D[i].ravel()) + chr(10))
with open(newp.replace('.txt', '_off.txt'), 'w') as fh:
    for i in range(n): fh.write(' '.join(f'{x:.6f}' for x in OFF[i].ravel()) + chr(10))
