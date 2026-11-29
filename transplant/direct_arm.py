"""direct_arm.py - DIRECT GEOMETRY SCAN weight solve for the in-game (mirrored) sword arm.
Target = the mirrored ORIGINAL C_DS_NZ surface, posed by KUF anim 0 (what the mirrored idle is supposed to show).  For each right-arm vertex of our rigged armor, the skin weights (over the right arm chain)
are solved by ICP + NNLS so that, over many idle_m frames, the skinned vertex lands on that target surface.  Output: out_rig/arm_override.npz (rest positions + 4 joints/weights) which rigfit.py applies.
usage: python direct_arm.py [--frames 14] [--cap 0.03] [--iters 4] [--mu 0.05]"""
import sys, os, argparse
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
ap = argparse.ArgumentParser(); ap.add_argument('--frames', type=int, default=14); ap.add_argument('--cap', type=float, default=0.03); ap.add_argument('--iters', type=int, default=4); ap.add_argument('--mu', type=float, default=0.05); ap.add_argument('--clip', default='idle_m'); ap.add_argument('--eval', action='store_true'); A_ = ap.parse_args()
import numpy as np
from scipy.optimize import nnls
from scipy.spatial import cKDTree
sys.argv = ['x', '--clip', A_.clip, '--frame', '0', '--mirror']
src = open(os.path.join(HERE, 'silcompare2.py')).read().split("W_, H_ = 520")[0]
exec(src)                       # go, ro, gb, rb, bn, par, W/P of frame 0, Msk, prims(), ours, orig (mirrored, frame 0) ...
CHAIN = [bn.index(x) for x in ('r_clavicle', 'r_upperarm_twist', 'r_upperarm_twist1', 'r_foretwist', 'r_foretwist1', 'r_hand')]; SPARE = [bn.index(x) for x in ('l_finger0', 'r_finger0', 'l_toe0', 'r_toe0')]
HAND = bn.index('r_hand'); ARMB = CHAIN[1:5]
def frame_state(fr):
    D = rows[fr, 3:].reshape(nb, 3, 3)
    OFFf = np.array([float(x) for x in offl[fr].split()]).reshape(nb, 3) if offl else np.zeros((nb, 3))
    W = [None] * nb; P = [None] * nb
    for b in range(nb):
        pw = W[par[b]] if par[b] >= 0 else Rroot; pp = P[par[b]] if par[b] >= 0 else Wroot[:3, 3]; W[b] = pw @ D[b]; P[b] = pp + pw @ (T0[b] + OFFf[b])
    for f, r in (('l_finger0', 'spine2'), ('r_finger0', 'head'), ('l_toe0', 'pelvis'), ('r_toe0', 'pelvis')):
        fi, ri = bn.index(f), bn.index(r); Rr = W[ri] @ rot(WR[ri]).T; W[fi] = Rr @ rot(WR[fi]); P[fi] = P[ri] + Rr @ (WR[fi][:3, 3] - WR[ri][:3, 3])
    return np.stack([np.block([[W[k], P[k][:, None]], [np.zeros((1, 3)), np.ones((1, 1))]]) @ rb.ibm[k] for k in range(nb)])
Ls = open(os.path.join(MD, 'cirith_anim_%s.txt' % A_.clip)).read().split('\n'); rows = np.array([[float(x) for x in l.split()] for l in Ls[1:1 + n]])
offl = open(os.path.join(MD, 'cirith_anim_%s_off.txt' % A_.clip)).read().split('\n')
def orig_points(fr):
    Mo = ro.skin_matrices(0, (fr / fps) % dur)
    ps = prims(go, Mo, lambda nm, i: i == 0, {k for k, j in enumerate(ro.joints) if 'Ponytail' in go.j['nodes'][j]['name']})
    out = []
    for v, idx in ps:
        v = ((v @ A.T) * SC + TT) @ Mx.T; t = v[idx]; out += [v, t.mean(1), (t[:, 0] + t[:, 1]) / 2, (t[:, 1] + t[:, 2]) / 2, (t[:, 0] + t[:, 2]) / 2]
    return np.concatenate(out)
# ---- arm vertices of our armor (all cirith_ prims)
V = []; Jn = []; Wn = []; ref = []
for nm, pi, d in gb.primitives():
    if 'jnt' not in d or not nm.startswith('cirith_'): continue
    for i in range(len(d['pos'])): ref.append((nm, pi, i))
    V.append(d['pos'].astype(float)); Jn.append(d['jnt']); Wn.append(d['wgt'].astype(float))
V = np.concatenate(V); Jn = np.concatenate(Jn); Wn = np.concatenate(Wn); nv = len(V)
Dm = np.zeros((nv, nb)); 
for k in range(4): np.add.at(Dm, (np.arange(nv), Jn[:, k]), Wn[:, k])
armw = Dm[:, ARMB].sum(1); handw = Dm[:, HAND]
sel = np.where((armw > 0.5) & (handw < 0.02))[0]
print('right-arm vertices to solve: %d of %d' % (len(sel), nv))
fr_list = np.linspace(0, n - 1, A_.frames).astype(int)
Ms = {fr: frame_state(fr) for fr in fr_list}
Tg = {fr: cKDTree(orig_points(fr)) for fr in fr_list}; Tp = {fr: Tg[fr].data for fr in fr_list}
Q = {fr: np.einsum('bij,vj->vbi', Ms[fr][:, :3, :3], V[sel]) + Ms[fr][:, :3, 3][None] for fr in fr_list}    # (nsel, nb, 3): where bone b would put each vertex at frame fr
def skin_pos(Dw, fr): return np.einsum('vb,vbi->vi', Dw, Q[fr])
def report(Dw, tag):
    allf = []
    for fr in fr_list:
        x = skin_pos(Dw, fr); d, _ = Tg[fr].query(x); allf.append(d)
    d = np.concatenate(allf); print('%-8s vertex -> target surface (right arm, %d frames): mean %.2f cm  rms %.2f cm  p95 %.2f cm  p99 %.2f cm' % (tag, len(fr_list), d.mean() * 100, np.sqrt((d ** 2).mean()) * 100, np.percentile(d, 95) * 100, np.percentile(d, 99) * 100))
D0 = Dm[sel].copy(); report(D0, 'before')
if A_.eval: sys.exit()
# allowed bones per vertex
allowed = np.zeros((len(sel), nb), bool)
for k, b in enumerate(CHAIN):
    m = D0[:, b] > 0.01
    for kk in (k - 1, k, k + 1):
        if 0 <= kk < len(CHAIN): allowed[m, CHAIN[kk]] = True
allowed[D0[:, CHAIN[0]] > 0.01, bn.index('spine2')] = True
Dn = D0.copy()
for it in range(A_.iters):
    tgt = {}
    for fr in fr_list:
        x = skin_pos(Dn, fr); d, ix = Tg[fr].query(x); t = Tp[fr][ix]; tgt[fr] = (t, d < A_.cap)
    for s in range(len(sel)):
        al = np.where(allowed[s])[0]; rowsA = []; rhs = []
        for fr in fr_list:
            t, ok = tgt[fr]
            if not ok[s]: continue
            q = Q[fr][s][al]            # (na, 3)
            rowsA.append(q.T); rhs.append(t[s])
        if len(rowsA) < 4: continue
        # rest pose anchor (heavy): skinned rest = own rest
        Amat = np.concatenate(rowsA, 0); bvec = np.concatenate(rhs)
        # Tikhonov toward the previous weights + sum-to-one row
        mu = A_.mu * len(rowsA)
        Amat = np.concatenate([Amat, mu * np.eye(len(al)), 1e3 * np.ones((1, len(al)))]); bvec = np.concatenate([bvec, mu * Dn[s][al], [1e3]])
        w, _ = nnls(Amat, bvec); w = w / max(w.sum(), 1e-9); Dn[s] = 0; Dn[s][al] = w
    report(Dn, 'iter %d' % (it + 1))
# top-4 per vertex
J4 = np.argsort(-Dn, 1)[:, :4]; W4 = np.take_along_axis(Dn, J4, 1); W4 /= W4.sum(1, keepdims=True)
D4 = np.zeros_like(Dn); np.put_along_axis(D4, J4, W4, 1); report(D4, 'top4')
# rest check: skinned rest == rest?  (weights sum 1 over bones whose rest matrices are identity -> exact by construction)
# ours rest pos in source space for rigfit lookup
Psrc = (np.asarray(V[sel]) - TT) / SC @ A.T       # inverse of x -> (A x) SC + TT  (A is its own inverse)
np.savez(os.path.join(HERE, 'out_rig', 'arm_override.npz'), P=Psrc, J=J4.astype(np.int64), W=W4.astype(np.float32))
print('wrote out_rig/arm_override.npz', len(sel))
