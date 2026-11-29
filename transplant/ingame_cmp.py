import sys, os
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
FR = int(open(os.path.join(HERE,"out_sil","bones_ingame.txt")).readline().split()[1]); sys.argv = ['x', '--clip', 'idle_m', '--frame', str(FR)]
src = open(os.path.join(HERE, 'silcompare2.py')).read().split("Msk = np.stack")[0]
exec(src)
E = np.array([[float(x) for x in l.split()] for l in open(os.path.join(HERE, 'out_sil', 'bones_ingame.txt')).read().split('\n')[1:] if l.strip()])
Pe = E[:, 1:4]; Pm = np.array(P)
De = np.linalg.norm(Pe[:, None] - Pe[None], axis=2); Dm = np.linalg.norm(Pm[:, None] - Pm[None], axis=2)
print('max |pairwise dist diff| %.2f cm' % (np.abs(De - Dm).max() * 100))
for b in range(nb):
    if par[b] >= 0:
        de, dm = np.linalg.norm(Pe[b] - Pe[par[b]]), np.linalg.norm(Pm[b] - Pm[par[b]])
        if abs(de - dm) > 0.003: print('%-18s parent %-16s bone len engine %.1f cm  offline %.1f cm' % (bn[b], bn[par[b]], de * 100, dm * 100))
# rotation check: engine frame -> relative rotation between parent/child vs offline D
keep = [b for b in range(nb) if bn[b] not in ('l_finger0','r_finger0','l_toe0','r_toe0')]
d = np.abs(De - Dm)[np.ix_(keep, keep)]; print('non-spare max pairwise diff %.2f cm' % (d.max() * 100))
# rigid alignment engine->offline (Kabsch) then per-bone residual
A = Pe[keep]; B = Pm[keep]; ca, cb = A.mean(0), B.mean(0); U, S, Vt = np.linalg.svd((A - ca).T @ (B - cb)); R = Vt.T @ U.T
if np.linalg.det(R) < 0: Vt[-1] *= -1; R = Vt.T @ U.T
res = (A - ca) @ R.T + cb - B
for k, b in enumerate(keep):
    if np.linalg.norm(res[k]) > 0.01: print('%-18s residual %.1f cm' % (bn[b], np.linalg.norm(res[k]) * 100))
