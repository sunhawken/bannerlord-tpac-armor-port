import sys, os
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
FR = int(os.environ.get('FR', '0')); CL = os.environ.get('CLIP', 'idle_m')
sys.argv = ['x', '--clip', CL, '--frame', str(FR), '--mirror']
src = open(os.path.join(HERE, 'silcompare2.py')).read().split("W_, H_ = 520")[0]
exec(src)
def dense(ps):
    out = []
    for v, idx in ps:
        t = v[idx]; out += [v, t.mean(1), (t[:,0]+t[:,1])/2, (t[:,1]+t[:,2])/2, (t[:,0]+t[:,2])/2]
    return np.concatenate(out)
O = dense(orig); B = dense(ours)
def area(pts, c, ax, lo, hi):
    u = (pts - c) @ ax; rr = np.linalg.norm((pts - c) - np.outer(u, ax), axis=1); m = (u >= lo) & (u < hi) & (rr < 0.11)
    if m.sum() < 8: return None
    q = (pts[m] - c) - np.outer(u[m], ax); e1 = np.cross(ax, [0, 0, 1.]); e1 /= np.linalg.norm(e1); e2 = np.cross(ax, e1)
    th = np.arctan2(q @ e2, q @ e1); r = np.linalg.norm(q, axis=1); bins = np.digitize(th, np.linspace(-np.pi, np.pi, 17)); rm = []
    for k in range(1, 17):
        s = bins == k; rm.append(r[s].max() if s.any() else 0)
    rm = np.array(rm); return (rm ** 2).sum() * np.pi / 16, rm.min(), rm.max()
for side in ('r', 'l'):
    el = bn.index(side + '_foretwist') ; wr = bn.index(side + '_hand'); c = P[el]; ax = P[wr] - P[el]; L = np.linalg.norm(ax); ax /= L
    print(side, 'elbow->wrist %.1f cm' % (L * 100), '(sword arm)' if side == 'r' else '(raised arm)')
    for a0 in np.linspace(-0.15, 0.95, 9):
        ro, rb_ = area(O, c, ax, a0 * L, (a0 + .12) * L) or (None,), area(B, c, ax, a0 * L, (a0 + .12) * L) or (None,)
        if ro[0] is None or rb_[0] is None: continue
        print('  at %+.2f  area ours/orig %.2f   (ours %.1f cm2 orig %.1f cm2)  rmin/rmax ours %.1f/%.1f orig %.1f/%.1f cm' % (a0, rb_[0] / ro[0], rb_[0] * 1e4, ro[0] * 1e4, rb_[1] * 100, rb_[2] * 100, ro[1] * 100, ro[2] * 100))
