"""arm_diag.py - where does the fitted pose still miss the original? per-bone vertex error (cm) at one frame, and the worst vertices (dominant bone, weights, error)."""
import sys, os
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
sys.argv = ['x', '--frames', '0']
src = open(os.path.join(HERE, 'fit_exact.py')).read().split("t0 = time.time(); N = a.frames or n")[0]
exec(src)
FR = int(os.environ.get('FR', '40')); clip = os.environ.get('CLIP', 'idle_fit')
Ls2 = open(os.path.join(MD, 'cirith_anim_%s.txt' % clip)).read().split('\n'); rows2 = np.array([[float(x) for x in l.split()] for l in Ls2[1:1 + n]]); D2 = rows2[:, 3:].reshape(n, nb, 3, 3)
O2 = np.array([[float(x) for x in l.split()] for l in open(os.path.join(MD, 'cirith_anim_%s_off.txt' % clip)).read().split('\n') if l.strip()]).reshape(n, nb, 3)
t = (FR / fps) % dur; Mo = ro.skin_matrices(0, t); Y = Rig.skin(op, oj, ow, Mo)[corr] @ A.T * SC + TT
W, P = tf_from_D(D2[FR], O2[FR]); fix_spare(W, P); V = skin_world(W, P); E = V - Y; e = np.linalg.norm(E, axis=1)
print('frame', FR, 'rms %.2f cm' % (np.sqrt((e[fitv] ** 2).mean()) * 100))
for b in range(nb):
    m = (dom == b) & fitv
    if m.sum() > 5: print('%-20s n=%4d rms %.2f cm  p95 %.2f cm  max %.2f cm' % (bn[b], m.sum(), np.sqrt((e[m] ** 2).mean()) * 100, np.percentile(e[m], 95) * 100, e[m].max() * 100))
# arm vertices: is ours INSIDE (thinner) than the target? mean displacement of target relative to ours along the outward direction from the bone axis
for nm in ('l_upperarm_twist', 'l_upperarm_twist1', 'l_foretwist', 'l_foretwist1', 'l_hand', 'r_upperarm_twist', 'r_upperarm_twist1', 'r_foretwist', 'r_foretwist1', 'r_hand'):
    b = bn.index(nm); m = (dom == b) & fitv
    if m.sum() < 5: continue
    c = V[m].mean(0); out = V[m] - c; sc = np.linalg.norm(out, axis=1) + 1e-9; sc_t = np.linalg.norm(Y[m] - c, axis=1)
    print('%-20s mean radius ours %.1f cm, original %.1f cm (ratio %.2f)' % (nm, sc.mean() * 100, sc_t.mean() * 100, sc.mean() / sc_t.mean()))
