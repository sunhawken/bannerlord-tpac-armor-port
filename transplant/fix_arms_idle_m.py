"""fix_arms_idle_m.py - re-aim Cirith's arm chains (clavicle, upper arm, forearm) in the baked right-hand idle clip (cirith_anim_idle_m.txt) at the ORIGINAL C_DS_NZ pose (KUF anim 0).
The old retarget moved each arm bone by the original's world rotation DELTA from rest; her rest arms differ from Bannerlord's bind arms, so the absolute arm directions came out wrong
(raised arm sticking out sideways, other arm too wide). Here each bone is rotated by the minimal swing that makes its bone direction equal the original's direction (elbow-shoulder etc.),
keeping the clip's own roll; twist helper bones keep only their twist; the hand keeps its current rotation relative to the forearm. Idempotent (re-aims from the current clip).
usage: python fix_arms_idle_m.py [--check]      writes ModuleData/cirith_anim_idle_m.txt (backup *.pre_arm_fix once)"""
import sys, os, shutil, argparse
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import numpy as np
from glbio import Glb
from pose import Rig
ap = argparse.ArgumentParser(); ap.add_argument('--check', action='store_true'); ap.add_argument('--clip', default='idle_m'); a = ap.parse_args()
MD = os.path.join(HERE, '..', 'enginesim', 'CirithSim', 'module', 'ModuleData'); path = os.path.join(MD, 'cirith_anim_%s.txt' % a.clip)
if not os.path.exists(path + '.pre_arm_fix') and not a.check: shutil.copy(path, path + '.pre_arm_fix')
src = path + '.pre_arm_fix' if os.path.exists(path + '.pre_arm_fix') else path          # always start from the un-fixed clip
gb = Glb(os.path.join(HERE, 'out_rig', 'cirith_armor_rigged.glb')); rb = Rig(gb); bn = [gb.j['nodes'][i]['name'] for i in rb.joints]
jidx = {n: k for k, n in enumerate(rb.joints)}; par = [jidx.get(rb.parent[j], -1) for j in rb.joints]; L = {n: i for i, n in enumerate(bn)}
go = Glb(r'C:\Users\Trey\Downloads\DFG\bare\C_DS_NZ.glb'); ro = Rig(go); onode = {go.j['nodes'][j]['name']: j for j in ro.joints}
def rot(W): R = W[:3, :3].copy(); R /= np.linalg.norm(R, axis=0, keepdims=True); return R
Rroot = rot(rb.world(None)[0]); EX = np.array([1.0, 0, 0])
Ls = open(src).read().split('\n'); head = Ls[0]; n = int(head.split()[1]); nb = int(head.split()[2]); fps = float(head.split()[0])
rows = np.array([[float(x) for x in l.split()] for l in Ls[1:1 + n]]); tr = rows[:, :3]; D = rows[:, 3:].reshape(n, nb, 3, 3).copy()
def aim(cur, tgt):   # minimal rotation taking unit vector cur to tgt
    cur = cur / np.linalg.norm(cur); tgt = tgt / np.linalg.norm(tgt); v = np.cross(cur, tgt); c = float(np.dot(cur, tgt)); s = np.linalg.norm(v)
    if s < 1e-9: return np.eye(3) if c > 0 else -np.eye(3)
    K = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]]); return np.eye(3) + K + K @ K * ((1 - c) / (s * s))
def twist_only(R):   # keep only the rotation about local x
    ang = np.arctan2(R[2, 1] - R[1, 2], R[1, 1] + R[2, 2]); c, s_ = np.cos(ang), np.sin(ang); return np.array([[1, 0, 0], [0, c, -s_], [0, s_, c]])
dur = ro.anims[0]['dur']; err = []
for i in range(n):
    t = (i / fps) % dur; Wo = ro.world(0, t); P = lambda nm: Wo[onode[nm]][:3, 3]
    W = [None] * nb
    def fk(b, Dm): W[b] = (W[par[b]] if par[b] >= 0 else Rroot) @ Dm
    for b in range(nb):
        side = bn[b][:1]   # 'l' / 'r'
        fk(b, D[i, b])
        if bn[b] in ('l_clavicle', 'r_clavicle', 'l_upperarm_twist', 'r_upperarm_twist', 'l_foretwist', 'r_foretwist'):
            S = bn[b][0].upper(); kind = bn[b][2:]
            tgt = {'clavicle': P('Bip01 %s UpperArm' % S) - P('Bip01 %s Clavicle' % S), 'upperarm_twist': P('Bip01 %s Forearm' % S) - P('Bip01 %s UpperArm' % S), 'foretwist': P('Bip01 %s Hand' % S) - P('Bip01 %s Forearm' % S)}[kind]
            Wn = aim(W[b] @ EX, tgt) @ W[b]; Pw = W[par[b]] if par[b] >= 0 else Rroot; D[i, b] = Pw.T @ Wn; W[b] = Wn
        elif bn[b] in ('l_upperarm_twist1', 'r_upperarm_twist1', 'l_foretwist1', 'r_foretwist1'):
            R0 = rot(np.pad(np.eye(3), ((0, 1), (0, 1))) if False else np.eye(4)); D[i, b] = twist_only(D[i, b]); fk(b, D[i, b])
        elif bn[b] in ('l_hand', 'r_hand'):
            # keep the hand's current rotation relative to its (old) forearm-helper parent: parent changed, so re-derive from the old world rotation of the helper
            pass
    rows[i, 3:] = D[i].ravel()
# hands: keep the old local rotation relative to the parent (wrist flex is the clip's own); done implicitly because D[i,hand] was not touched
if a.check: print('check only'); sys.exit()
with open(path, 'w') as fh:
    fh.write(head + chr(10))
    for i in range(n): fh.write(f'{tr[i,0]:.5f} {tr[i,1]:.5f} {tr[i,2]:.5f} ' + ' '.join(f'{x:.6f}' for x in D[i].ravel()) + chr(10))
print('re-aimed arms in', path, n, 'frames')
