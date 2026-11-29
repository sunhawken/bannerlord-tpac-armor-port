"""hand_diag.py - per-frame vertex error of a hand (distal = fingers/palm beyond 5 cm from the wrist) against the original, over ALL frames of a clip."""
import sys, os
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
sys.argv = ['x', '--frames', '0']
exec(open(os.path.join(HERE, 'fit_exact.py')).read().split("t0 = time.time(); N = a.frames or n")[0])
clip = os.environ.get('CLIP', 'idle_fit_rigid'); side = os.environ.get('SIDE', 'r')
Ls2 = open(os.path.join(MD, 'cirith_anim_%s.txt' % clip)).read().split('\n'); rows2 = np.array([[float(x) for x in l.split()] for l in Ls2[1:1 + n]]); D2 = rows2[:, 3:].reshape(n, nb, 3, 3)
O2 = np.array([[float(x) for x in l.split()] for l in open(os.path.join(MD, 'cirith_anim_%s_off.txt' % clip)).read().split('\n') if l.strip()]).reshape(n, nb, 3)
hb = bn.index(side + '_hand'); sel = np.zeros(NV, bool)
for k in range(4): sel |= (jn[:, k] == hb) & (wg[:, k] > 0.99999)       # vertices that are 100% on the hand bone
dist = np.linalg.norm(Pq[np.arange(NV), np.argmax(jn == hb, 1)], axis=1); sel &= dist > 0.05; sel &= fitv
print(side, 'hand: %d rigid distal vertices (fingers + palm)' % sel.sum())
E = []
for i in range(n):
    t = (i / fps) % dur; Mo = ro.skin_matrices(0, t); Y = Rig.skin(op, oj, ow, Mo)[corr] @ A.T * SC + TT
    W, P = tf_from_D(D2[i], O2[i]); fix_spare(W, P); V = skin_world(W, P); E.append(np.linalg.norm(V - Y, axis=1)[sel])
E = np.array(E); print('over %d frames: rms %.5f mm  p95 %.5f mm  MAX %.5f mm (= %.6f cm); worst frame %d' % (n, np.sqrt((E ** 2).mean()) * 1000, np.percentile(E, 95) * 1000, E.max() * 1000, E.max() * 100, int(np.argmax(np.sqrt((E ** 2).mean(1))))))
