"""silcompare.py - silhouette + volume comparison of Cirith's ORIGINAL model (C_DS_NZ.glb, KUF anim 0 = idle) against the Bannerlord-rigged armor
(out_rig/cirith_armor_rigged.glb) posed with the baked idle clip.  --mirror compares our right-hand version (cirith_anim_idle_m) with the X-mirrored original ('quick symmetry').
usage: python silcompare.py [--mirror] [--frame 0] [--t 0.0]    -> out_sil/*.png + out_sil/metrics.json"""
import sys, os, json, argparse
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import numpy as np
from PIL import Image, ImageDraw
from glbio import Glb
from pose import Rig
ap = argparse.ArgumentParser(); ap.add_argument('--mirror', action='store_true'); ap.add_argument('--frame', type=int, default=0); ap.add_argument('--t', type=float, default=0.0); ap.add_argument('--rig', default=os.path.join(HERE, 'out_rig', 'cirith_armor_rigged.glb')); ap.add_argument('--clip'); a = ap.parse_args()
OUT = os.path.join(HERE, 'out_sil'); os.makedirs(OUT, exist_ok=True)
MD = os.path.join(HERE, '..', 'enginesim', 'CirithSim', 'module', 'ModuleData')
# ---------- original, posed with KUF anim 0
go = Glb(r'C:\Users\Trey\Downloads\DFG\bare\C_DS_NZ.glb'); ro = Rig(go); Mo = ro.skin_matrices(0, a.t)
def skin_prims(g, M, keep=lambda n, i: True):
    out = []
    for name, pi, d in g.primitives():
        if 'jnt' not in d or not keep(name, pi): continue
        v = Rig.skin(d['pos'].astype(np.float64), d['jnt'], d['wgt'].astype(np.float64), M); out.append((name, pi, v, d['idx']))
    return out
def drop_hair(ps, jnt_hair):
    out = []
    for n_, i_, v, idx, d in ps:
        w = d['wgt']; dom = d['jnt'][np.arange(len(w)), np.argmax(w, 1)]; hair = np.isin(dom, list(jnt_hair)); keep = ~hair[idx].any(1); out.append((n_, i_, v, idx[keep]))
    return out
def skin_prims_d(g, M, keep=lambda n, i: True):
    out = []
    for name, pi, d in g.primitives():
        if 'jnt' not in d or not keep(name, pi): continue
        out.append((name, pi, Rig.skin(d['pos'].astype(np.float64), d['jnt'], d['wgt'].astype(np.float64), M), d['idx'], d))
    return out
hair_o = {k for k, j in enumerate(ro.joints) if 'Ponytail' in go.j['nodes'][j]['name']}
orig = drop_hair(skin_prims_d(go, Mo, keep=lambda nm, i: i == 0), hair_o)
# ---------- rigged armor posed with the baked clip
gb = Glb(a.rig); rb = Rig(gb); bn = [gb.j['nodes'][i]['name'] for i in rb.joints]; jidx = {n: k for k, n in enumerate(rb.joints)}; par = [jidx.get(rb.parent[j], -1) for j in rb.joints]
clipf = a.clip or os.path.join(MD, 'cirith_anim_idle_m.txt' if a.mirror else 'cirith_anim_idle.txt')
Ls = open(clipf).read().split('\n'); n = int(Ls[0].split()[1]); nb = int(Ls[0].split()[2])
rows = np.array([[float(x) for x in l.split()] for l in Ls[1:1 + n]]); D = rows[a.frame, 3:].reshape(nb, 3, 3)
Wroot = rb.world(None)[0]; Mb = [None] * len(bn)
for b in range(len(bn)):
    loc = np.eye(4); loc[:3, :3] = D[b]; loc[:3, 3] = rb.t0[rb.joints[b]]
    Mb[b] = (Mb[par[b]] if par[b] >= 0 else Wroot) @ loc
Wrest = rb.world(None); Wr = [Wrest[j] for j in rb.joints]
for f, ref in (('l_finger0', 'spine2'), ('r_finger0', 'head'), ('l_toe0', 'pelvis'), ('r_toe0', 'pelvis')):   # spare jiggle bones sit at rest on their body bone (jiggle displacement = 0), as in the game
    fi, ri = bn.index(f), bn.index(ref); Mb[fi] = Mb[ri] @ np.linalg.inv(Wr[ri]) @ Wr[fi]
Msk = np.stack([Mb[k] @ rb.ibm[k] for k in range(len(bn))])
ours = drop_hair(skin_prims_d(gb, Msk, keep=lambda nm, i: nm.startswith('cirith_')), {bn.index('r_finger0')})
# ---------- normalise: same height, feet on the ground, centred in x/z
def allv(ps): return np.concatenate([p[2] for p in ps])
def mirrorx(ps): return [(n_, i_, v * np.array([-1, 1, 1]), idx[:, ::-1]) for n_, i_, v, idx in ps]
if a.mirror: orig = mirrorx(orig)
Wo = ro.world(0, a.t); jo = {go.j['nodes'][j]['name']: Wo[j][:3, 3] for j in ro.joints}
ho = jo['Bip01 Head'][1] - min(jo['Bip01 L Foot'][1], jo['Bip01 R Foot'][1]); jb = {bn[b]: Mb[b][:3, 3] for b in range(len(bn))}
hb = jb['head'][1] - min(jb['l_foot'][1], jb['r_foot'][1]); s = ho / hb
if a.mirror: jo = {k: v * np.array([-1, 1, 1]) for k, v in jo.items()}
orig = [(n_, i_, v - np.array([jo['Bip01 Pelvis'][0], min(jo['Bip01 L Foot'][1], jo['Bip01 R Foot'][1]) - 0.0, jo['Bip01 Pelvis'][2]]), idx) for n_, i_, v, idx in orig]
ours = [(n_, i_, v * s - np.array([jb['pelvis'][0] * s, min(jb['l_foot'][1], jb['r_foot'][1]) * s, jb['pelvis'][2] * s]), idx) for n_, i_, v, idx in ours]
ho = jo['Bip01 Head'][1] - min(jo['Bip01 L Foot'][1], jo['Bip01 R Foot'][1]) + 35   # drawing height: head joint + a head's worth
H = ho; W_, H_ = 560, 900; ppm = (H_ - 40) / H
def raster(ps, ax):   # ax: (hor, ver, hsign)  ortho projection to a mask
    im = Image.new('L', (W_, H_), 0); dr = ImageDraw.Draw(im)
    for _, _, v, idx in ps:
        h = ax[2] * v[:, ax[0]] * ppm + W_ / 2; vv = H_ - 20 - v[:, ax[1]] * ppm
        P = np.stack([h, vv], 1)
        for t in idx: dr.polygon([tuple(P[t[0]]), tuple(P[t[1]]), tuple(P[t[2]])], fill=255)
    return np.array(im) > 0
views = {'front': (0, 1, 1), 'side': (2, 1, 1), 'back': (0, 1, -1)}
res = {}; sheet = []
for vn, ax in views.items():
    mo, mb = raster(orig, ax), raster(ours, ax); inter = (mo & mb).sum(); uni = (mo | mb).sum()
    res[vn] = dict(iou=round(float(inter / uni), 3), area_orig=int(mo.sum()), area_ours=int(mb.sum()), area_ratio=round(float(mb.sum() / mo.sum()), 3))
    img = np.zeros((H_, W_, 3), np.uint8); img[mo & ~mb] = (230, 70, 70); img[mb & ~mo] = (70, 200, 230); img[mo & mb] = (200, 200, 200)
    sheet.append(img)
    # width-by-height profile: where do they differ
    rows_o, rows_b = mo.sum(1), mb.sum(1); d = (rows_b - rows_o) / ppm * 100
    res[vn]['max_width_excess_cm_ours'] = round(float(d.max()), 1); res[vn]['at_height_pct'] = round(float((H_ - 20 - int(np.argmax(d))) / (H_ - 40) * 100), 1)
    res[vn]['max_width_deficit_cm_ours'] = round(float(d.min()), 1); res[vn]['def_at_height_pct'] = round(float((H_ - 20 - int(np.argmin(d))) / (H_ - 40) * 100), 1)
# ---- arm skeleton: joint positions after the same normalisation (orig units ~ cm), and lines on the overlay
off_o = np.array([jo['Bip01 Pelvis'][0], min(jo['Bip01 L Foot'][1], jo['Bip01 R Foot'][1]), jo['Bip01 Pelvis'][2]]); off_b = np.array([jb['pelvis'][0] * s, min(jb['l_foot'][1], jb['r_foot'][1]) * s, jb['pelvis'][2] * s])
arm_o = {k: jo['Bip01 %s %s' % (sd, nm)] - off_o for sd in 'LR' for k, nm in ((sd + '_shoulder', 'UpperArm'), (sd + '_elbow', 'Forearm'), (sd + '_hand', 'Hand'))}
arm_b = {k: jb[('%s_%s' % (sd.lower(), nm))] * s - off_b for sd in 'LR' for k, nm in ((sd + '_shoulder', 'upperarm_twist'), (sd + '_elbow', 'foretwist'), (sd + '_hand', 'hand'))}
# the side of ours that matches each original side = the one whose hand is closer (the offline convention may swap L/R)
pair = {}
for sd in 'LR':
    dists = {t: np.linalg.norm(arm_o[sd + '_hand'] - arm_b[t + '_hand']) for t in 'LR'}; pair[sd] = min(dists, key=dists.get)
res['arm_joints_cm'] = {}
for sd in 'LR':
    t = pair[sd]; res['arm_joints_cm']['orig_%s_vs_ours_%s' % (sd, t)] = {j: dict(orig=[round(float(x), 1) for x in arm_o[sd + '_' + j]], ours=[round(float(x), 1) for x in arm_b[t + '_' + j]], off_cm=round(float(np.linalg.norm(arm_o[sd + '_' + j] - arm_b[t + '_' + j])), 1)) for j in ('shoulder', 'elbow', 'hand')}
img = Image.fromarray(np.concatenate(sheet, 1)); dr = ImageDraw.Draw(img)
def pt(P, vi, off): return (off + P[0] * ppm + W_ / 2, H_ - 20 - P[1] * ppm)
for vi, vn in enumerate(views):
    ax = views[vn]
    for sd in 'LR':
        for dct, col, key in ((arm_o, (255, 255, 0), sd), (arm_b, (0, 60, 255), pair[sd])):
            pts = [(vi * W_ + ax[2] * dct[key + '_' + j][ax[0]] * ppm + W_ / 2, H_ - 20 - dct[key + '_' + j][ax[1]] * ppm) for j in ('shoulder', 'elbow', 'hand')]
            dr.line(pts, fill=col, width=4); [dr.ellipse((x - 5, y - 5, x + 5, y + 5), fill=col) for x, y in pts]
dr.text((10, 8), 'RED = original C_DS_NZ anim 0    CYAN = our rigged armor, baked idle clip    GREY = overlap    yellow/blue lines = arm bones (original / ours)', fill=(255, 255, 255))
img.save(os.path.join(OUT, 'sil_%s.png' % ('mirror' if a.mirror else 'plain')))
tag = 'mirror' if a.mirror else 'plain'
res['height_scale_ours_to_orig'] = round(float(s), 4); res['mode'] = tag; res['frame'] = a.frame; res['orig_t'] = a.t
json.dump(res, open(os.path.join(OUT, 'metrics_%s.json' % tag), 'w'), indent=1); print(json.dumps(res, indent=1))
