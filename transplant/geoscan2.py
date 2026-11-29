import sys, os
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
FR = int(os.environ.get('FR', '14')); ANG = os.environ.get('ANGLE', '1') == '1'; CL = os.environ.get('CLIP', 'idle_m'); MIR = os.environ.get('MIR', '1') == '1'
sys.argv = ['x', '--clip', CL, '--frame', str(FR)] + (['--mirror'] if MIR else [])
src = open(os.path.join(HERE, 'silcompare2.py')).read().split("W_, H_ = 520")[0]
if ANG: src = src.replace("ours = prims(", "import armangle; print('ARM_D', {k: round(float(np.degrees(v)), 2) for k, v in armangle.install(gb, rb).items()}); ours = prims(", 1)
exec(src)
from scipy.spatial import cKDTree
def dense(ps):
    o = []
    for v, idx in ps:
        t = v[idx]; o += [v, t.mean(1), (t[:,0]+t[:,1])/2, (t[:,1]+t[:,2])/2, (t[:,0]+t[:,2])/2]
    return np.concatenate(o)
O = dense(orig); B = dense(ours); to, tb = cKDTree(O), cKDTree(B)
for side in ('r', 'l'):
    s = bn.index(side + '_upperarm_twist'); e = bn.index(side + '_hand'); c = (P[s] + P[e]) / 2; rad = np.linalg.norm(P[e] - P[s]) / 2 + 0.05
    for tag, A_, T_ in (('ours->orig', B, to), ('orig->ours', O, tb)):
        m = np.linalg.norm(A_ - c, axis=1) < rad; d, _ = T_.query(A_[m]); print('%s arm  %-10s n=%5d  mean %.2f cm  p95 %.2f  p99 %.2f  max %.2f' % (side, tag, m.sum(), d.mean() * 100, np.percentile(d, 95) * 100, np.percentile(d, 99) * 100, d.max() * 100))
