"""geoscan.py - direct 3D geometry scan: ours (clip, in-game mirrored idle) vs mirrored original, nearest-surface-vertex distance both ways, per region along the arm (shoulder->wrist)."""
import sys, os
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
FR = int(os.environ.get('FR', '40')); CL = os.environ.get('CLIP', 'idle_m'); MIR = os.environ.get('MIR', '1') == '1'
sys.argv = ['x', '--clip', CL, '--frame', str(FR)] + (['--mirror'] if MIR else [])
src = open(os.path.join(HERE, 'silcompare2.py')).read().split("W_, H_ = 520")[0]
exec(src)
from scipy.spatial import cKDTree
def pts(ps):
    out = []
    for v, idx in ps:
        t = v[idx]; out.append(np.concatenate([v, t.mean(1), (t[:,0]+t[:,1])/2, (t[:,1]+t[:,2])/2]))   # verts + tri centroids + edge mids = denser surface sample
    return np.concatenate(out)
O = pts(orig); B = pts(ours)
to, tb = cKDTree(O), cKDTree(B)
# arm axis for the sword (+x or -x) side: bone positions
for side in ('r', 'l'):
    s = bn.index(side + '_upperarm_twist1') if (side + '_upperarm_twist1') in bn else bn.index(side + '_upperarm'); e = bn.index(side + '_hand')
    ps_, pe = P[s], P[e]; ax = pe - ps_; L = np.linalg.norm(ax); ax /= L
    print(side, 'arm length %.1f cm, hand at' % (L * 100), np.round(pe, 3))
    for (a0, a1, nm) in ((0, .25, 'upper arm'), (.25, .5, 'elbow'), (.5, .75, 'forearm'), (.75, 1.0, 'wrist')):
        for tag, A_, T_ in (('ours', B, to), ('orig', O, tb)):
            u = (A_ - ps_) @ ax / L; rad = np.linalg.norm((A_ - ps_) - np.outer((A_ - ps_) @ ax, ax), axis=1)
            m = (u >= a0) & (u < a1) & (rad < 0.12)
            if m.sum() < 5: continue
            d, _ = T_.query(A_[m]); print('  %-9s %-4s n=%5d  mean radius %.2f cm   dist to other %.2f cm mean, %.2f cm p95, %.2f cm max' % (nm, tag, m.sum(), rad[m].mean() * 100, d.mean() * 100, np.percentile(d, 95) * 100, d.max() * 100))
