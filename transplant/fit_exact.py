"""fit_exact.py - exact whole-geometry fit of Cirith's rigged armor to the ORIGINAL C_DS_NZ model at a KUF animation.
Her armor mesh IS the original mesh: ours = 0.01066 * R_y180 * original + t, vertex for vertex (UV + position, 0.0 mm). So per frame the target position of every armor vertex is known exactly
(the original's skinned vertex). Each bone's WORLD rigid transform (rotation + position) is solved by weighted Kabsch against residual-corrected targets (sweeps, full skinning each time), then
written as a local rotation (cirith_anim_<out>.txt, same format as before) plus a local OFFSET from the rest bone offset (cirith_anim_<out>_off.txt: per frame 28*3 floats, metres, parent-local).
Spare jiggle bones (l/r_finger0, l/r_toe0) are not fitted (they stay at rest on their reference bone, jiggle displaces them).
usage: python fit_exact.py --anim 0 --tmpl idle --out idle_fit [--sweeps 5] [--frames N]"""
import sys, os, argparse, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import numpy as np
from collections import defaultdict
from glbio import Glb
from pose import Rig, qmat
ap = argparse.ArgumentParser(); ap.add_argument('--anim', type=int, default=0); ap.add_argument('--out', default='idle_fit'); ap.add_argument('--sweeps', type=int, default=5); ap.add_argument('--frames', type=int, default=0); ap.add_argument('--tmpl', default='idle'); ap.add_argument('--rest', action='store_true'); ap.add_argument('--helpers', action='store_true', help='constrain twist helpers halfway between their neighbours (worse fit, tried and rejected)'); a = ap.parse_args()
MD = os.path.join(HERE, '..', 'enginesim', 'CirithSim', 'module', 'ModuleData')
gb = Glb(os.path.join(HERE, 'out_rig', 'cirith_armor_rigged.glb')); rb = Rig(gb); bn = [gb.j['nodes'][i]['name'] for i in rb.joints]; nb = len(bn)
jidx = {n: k for k, n in enumerate(rb.joints)}; par = [jidx.get(rb.parent[j], -1) for j in rb.joints]
go = Glb(r'C:\Users\Trey\Downloads\DFG\bare\C_DS_NZ.glb'); ro = Rig(go)
def rot(W): R = W[:3, :3].copy(); R /= np.linalg.norm(R, axis=0, keepdims=True); return R
Wroot = rb.world(None)[0]; Rroot = rot(Wroot); T0 = [rb.t0[j] for j in rb.joints]
pos, jn, wg, uvs = [], [], [], []
for nm, pi, d in gb.primitives():
    if nm.startswith('cirith_') and 'jnt' in d: pos.append(d['pos'].astype(float)); jn.append(d['jnt']); wg.append(d['wgt'].astype(float)); uvs.append(d['uv'].astype(float))
pos = np.concatenate(pos); jn = np.concatenate(jn); wg = np.concatenate(wg); uvs = np.concatenate(uvs); NV = len(pos)
pos_unangled = pos.copy()      # vertex <-> original correspondence is found on the UN-angled mesh (it IS the original); the fit itself uses the mesh the ENGINE draws (dump_slots rotates the arms ~19 deg: armangle.py)
if os.environ.get('FIT_ANGLE', '1') == '1':
    import armangle; armangle.install(gb, rb)
    pos = np.concatenate([d['pos'].astype(float) for nm, pi, d in gb.primitives() if nm.startswith('cirith_') and 'jnt' in d]); print('fit uses the arm-angled (engine) mesh; max vertex move %.1f cm' % (np.linalg.norm(pos - pos_unangled, axis=1).max() * 100))
d0 = [d for n, i, d in go.primitives() if i == 0][0]; op, oj, ow, ou = d0['pos'].astype(float), d0['jnt'], d0['wgt'].astype(float), d0['uv'].astype(float)
SC = 0.0106567004; A = np.diag([-1, 1, -1.]); TT = np.array([-0.00018372, -0.09442586, 0.00995448])   # exact similarity original -> ours (max error 0.0006 mm over all vertices)
Mo_rest = ro.skin_matrices(None); orest = Rig.skin(op, oj, ow, Mo_rest) @ A.T * SC + TT
Mb_rest = rb.skin_matrices(None); brest = Rig.skin(pos_unangled, jn, wg, Mb_rest)
key = lambda u: (round(u[0], 5), round(u[1], 5)); buck = defaultdict(list)
for i, u in enumerate(ou): buck[key(u)].append(i)
corr = np.zeros(NV, int); cd = np.zeros(NV)
for j in range(NV):
    c = buck.get(key(uvs[j]))
    if not c: c = list(range(len(op)))
    dd = np.linalg.norm(orest[c] - brest[j], axis=1); k = int(np.argmin(dd)); corr[j] = c[k]; cd[j] = dd[k]
print('correspondence: %.1f%% within 1 mm, max %.1f mm' % ((cd < 0.001).mean() * 100, cd.max() * 1000))
spare = {bn.index(x) for x in ('l_finger0', 'r_finger0', 'l_toe0', 'r_toe0')}
ref_of = {bn.index('l_finger0'): bn.index('spine2'), bn.index('r_finger0'): bn.index('head'), bn.index('l_toe0'): bn.index('pelvis'), bn.index('r_toe0'): bn.index('pelvis')}
Wrest = rb.world(None); WR = {b: Wrest[rb.joints[b]] for b in range(nb)}
dom = jn[np.arange(NV), np.argmax(wg, 1)]; fitv = ~np.isin(dom, list(spare)) & (cd < 0.003)
odom = oj[np.arange(len(ow)), np.argmax(ow, 1)]; ohair = {k for k, j in enumerate(ro.joints) if 'Ponytail' in go.j['nodes'][j]['name']}
fitv &= ~np.isin(odom[corr], list(ohair))           # hair: it has its own bones/jiggle in the game
Pq = np.zeros((NV, 4, 3))
for k in range(4):
    Qk = rb.ibm[jn[:, k]]; Pq[:, k] = np.einsum('vij,vj->vi', Qk[:, :3, :3], pos) + Qk[:, :3, 3]
tmpl = os.path.join(MD, 'cirith_anim_%s.txt' % a.tmpl); Ls = open(tmpl).read().split('\n'); head = Ls[0]; n = int(head.split()[1]); fps = float(head.split()[0])
rows = np.array([[float(x) for x in l.split()] for l in Ls[1:1 + n]]); tr = rows[:, :3]; D = rows[:, 3:].reshape(n, nb, 3, 3).copy(); OFF = np.zeros((n, nb, 3))
dur = ro.anims[a.anim]['dur']
def tf_from_D(Dm, Om):
    W = [None] * nb; P = [None] * nb
    for b in range(nb):
        pw = W[par[b]] if par[b] >= 0 else Rroot; pp = P[par[b]] if par[b] >= 0 else Wroot[:3, 3]
        W[b] = pw @ Dm[b]; P[b] = pp + pw @ (T0[b] + Om[b])
    return W, P
def fix_spare(W, P):
    for f, r in ref_of.items():
        Rr = W[r] @ rot(WR[r]).T; W[f] = Rr @ rot(WR[f]); P[f] = P[r] + Rr @ (WR[f][:3, 3] - WR[r][:3, 3])
HELP = {}
for sd in 'lr':
    HELP[bn.index(sd + '_upperarm_twist1')] = (bn.index(sd + '_upperarm_twist'), bn.index(sd + '_foretwist'))
    HELP[bn.index(sd + '_foretwist1')] = (bn.index(sd + '_foretwist'), bn.index(sd + '_hand'))
def logR(R):
    c = np.clip((np.trace(R) - 1) / 2, -1, 1); th = np.arccos(c)
    if th < 1e-8: return np.zeros(3)
    return th / (2 * np.sin(th)) * np.array([R[2, 1] - R[1, 2], R[0, 2] - R[2, 0], R[1, 0] - R[0, 1]])
def expR(v):
    th = np.linalg.norm(v)
    if th < 1e-9: return np.eye(3)
    k = v / th; K = np.array([[0, -k[2], k[1]], [k[2], 0, -k[0]], [-k[1], k[0], 0]]); return np.eye(3) + np.sin(th) * K + (1 - np.cos(th)) * K @ K
def derive_helpers(W, P):
    if not a.helpers: return
    # twist helpers sit halfway between the bones they sit between (rotation slerp, position midpoint): no differential twist => no candy-wrapper pinch
    for h, (x, y) in HELP.items():
        W[h] = W[x] @ expR(0.5 * logR(W[x].T @ W[y])); P[h] = 0.5 * (P[x] + P[y])
def skin_world(W, P):
    Ws = np.stack(W); Ps = np.stack(P); out = np.zeros((NV, 3))
    for k in range(4): out += wg[:, k:k + 1] * (np.einsum('vij,vj->vi', Ws[jn[:, k]], Pq[:, k]) + Ps[jn[:, k]])
    return out
def kabsch(X, Y, w):
    ws = w.sum(); xm = (X * w[:, None]).sum(0) / ws; ym = (Y * w[:, None]).sum(0) / ws; H = ((X - xm) * w[:, None]).T @ (Y - ym)
    U, S, Vt = np.linalg.svd(H); d = np.sign(np.linalg.det(Vt.T @ U.T)); R = Vt.T @ np.diag([1, 1, d]) @ U.T; return R, ym - R @ xm
NOOFF = {bn.index(x) for x in os.environ.get('FIT_NOOFF', '').split(',') if x in bn}
t0 = time.time(); N = a.frames or n; errs = []
for i in range(N):
    t = (i / fps) % dur; Mo = ro.skin_matrices(a.anim, t); Y = (orest[corr] if a.rest else Rig.skin(op, oj, ow, Mo)[corr] @ A.T * SC + TT)
    W, P = tf_from_D(D[i], OFF[i]); fix_spare(W, P); derive_helpers(W, P)
    for sw in range(a.sweeps):
        for b in range(nb):
            if b in spare or (a.helpers and b in HELP): continue
            vsel, ksel = np.where(jn == b); wsel = wg[vsel, ksel]; ok = (wsel > 0.15) & fitv[vsel]; vsel, ksel, wsel = vsel[ok], ksel[ok], wsel[ok]
            if len(vsel) < 12: continue
            cur = skin_world(W, P); contrib = wsel[:, None] * (np.einsum('ij,vj->vi', W[b], Pq[vsel, ksel]) + P[b])
            yadj = (Y[vsel] - (cur[vsel] - contrib)) / wsel[:, None]
            if b in NOOFF:   # rotation-only about the FK position (no bone offset): the bone keeps the human skeleton's length, so the shin cannot stretch
                pw_ = W[par[b]] if par[b] >= 0 else Rroot; pp_ = P[par[b]] if par[b] >= 0 else Wroot[:3, 3]; pfix = pp_ + pw_ @ T0[b]
                Hm = (Pq[vsel, ksel] * (wsel ** 2)[:, None]).T @ (yadj - pfix); U_, S_, Vt_ = np.linalg.svd(Hm); d_ = np.sign(np.linalg.det(Vt_.T @ U_.T)); R = Vt_.T @ np.diag([1, 1, d_]) @ U_.T; W[b], P[b] = R, pfix; fix_spare(W, P); derive_helpers(W, P)
            else:
                R, p = kabsch(Pq[vsel, ksel], yadj, wsel ** 2); W[b], P[b] = R, p; fix_spare(W, P); derive_helpers(W, P)
        if i == 0: Vq = skin_world(W, P); eq = np.linalg.norm(Vq - Y, axis=1)[fitv]; print('   sweep', sw, 'rms %.2f cm p95 %.2f cm' % (np.sqrt((eq ** 2).mean()) * 100, np.percentile(eq, 95) * 100))
    # hands: the original's hand is one rigid piece, and the palm + fingers (100% on the hand bone, >5 cm from the wrist) have an exact target -> solve those bones exactly from just those vertices
    for hn in ('l_hand', 'r_hand'):
        hb = bn.index(hn); vs, ks = np.where((jn == hb) & (wg > 0.99999)); ok = fitv[vs] & (np.linalg.norm(Pq[vs, ks], axis=1) > 0.05); vs, ks = vs[ok], ks[ok]
        if len(vs) >= 20: R, p = kabsch(Pq[vs, ks], Y[vs], np.ones(len(vs))); W[hb], P[hb] = R, p
    for b in range(nb):
        pw = W[par[b]] if par[b] >= 0 else Rroot; pp = P[par[b]] if par[b] >= 0 else Wroot[:3, 3]
        D[i, b] = pw.T @ W[b]
        if b not in spare: OFF[i, b] = pw.T @ (P[b] - pp) - T0[b]
    W2, P2 = tf_from_D(D[i], OFF[i]); fix_spare(W2, P2); V = skin_world(W2, P2); e = np.linalg.norm(V - Y, axis=1)[fitv]
    errs.append((float(np.sqrt((e ** 2).mean())), float(np.percentile(e, 95))))
    if i == 0:
        for b in range(nb):
            m = (dom == b) & fitv
            if m.sum() > 5: print('   ', bn[b], int(m.sum()), 'rms %.1f cm' % (np.sqrt((np.linalg.norm(V - Y, axis=1)[m] ** 2).mean()) * 100))
    if i % 10 == 0 or i == N - 1: print('frame %d  vertex error to original: rms %.2f cm  p95 %.2f cm  (%.0fs)' % (i, errs[-1][0] * 100, errs[-1][1] * 100, time.time() - t0), flush=True)
print('mean rms %.2f cm, p95 %.2f cm; max offset %.1f cm' % (np.mean([e[0] for e in errs]) * 100, np.mean([e[1] for e in errs]) * 100, np.abs(OFF[:N]).max() * 100))
op_ = os.path.join(MD, 'cirith_anim_%s.txt' % a.out)
with open(op_, 'w') as fh:
    fh.write(head + chr(10))
    for i in range(n): fh.write(f'{tr[i,0]:.5f} {tr[i,1]:.5f} {tr[i,2]:.5f} ' + ' '.join(f'{x:.6f}' for x in D[i].ravel()) + chr(10))
with open(os.path.join(MD, 'cirith_anim_%s_off.txt' % a.out), 'w') as fh:
    for i in range(n): fh.write(' '.join(f'{x:.6f}' for x in OFF[i].ravel()) + chr(10))
print('written', op_)
