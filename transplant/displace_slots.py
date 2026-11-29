"""displace_slots.py - turn the NON-skin parts of her mesh into real geometry: adaptively subdivide the triangles that lie on non-skin texture areas (gold filigree/bands, gems, leather straps, enamel) to ~EDGE mm,
then push the vertices along their normals by a height taken from the HD diffuse atlas (gold raised GOLD mm, gems GEM mm, dark leather straps STRAP mm).  Seam duplicates (same position, different UV) are welded for the
displacement so no cracks open.  out_rig/slots.bin -> out_rig/slots_3d.bin  (original untouched).
usage: python displace_slots.py [--edge 6] [--gold 3] [--gem 4] [--strap 2.5] [--max-verts 60000]"""
import sys, argparse, numpy as np
from PIL import Image
from scipy import ndimage
import slotsio
ap = argparse.ArgumentParser(); ap.add_argument('--edge', type=float, default=6.0); ap.add_argument('--gold', type=float, default=3.0); ap.add_argument('--gem', type=float, default=4.0); ap.add_argument('--strap', type=float, default=2.5)
ap.add_argument('--slots', default='all', help='comma list of slot names to displace (others pass through)'); ap.add_argument('--max-verts', type=int, default=60000); ap.add_argument('--src', default='out_rig/slots.bin'); ap.add_argument('--out', default='out_rig/slots_3d.bin'); ap.add_argument('--atlas', default='../enginesim/tex/cirith_atlas_hd.png'); a = ap.parse_args()
L = a.edge / 1000.0
im = np.asarray(Image.open(a.atlas).convert('RGB'), np.float32); H, W, _ = im.shape; S = W // 512
lum = im @ np.array([.299, .587, .114], np.float32); mx = im.max(2); mn = im.min(2); sat = (mx - mn) / np.maximum(mx, 1); r, g, b = im[..., 0], im[..., 1], im[..., 2]
rows = np.arange(H)[:, None]; sheet1 = rows < 256 * S; sheet2 = (rows >= 272 * S) & (rows < (272 + 512) * S)
black = lum < 6
skin = ndimage.binary_opening((sat < 0.30) & (lum < 175) & (lum > 18) & sheet1, iterations=1)
gold = (r > b * 1.6) & (g > b * 1.3) & (sat > 0.35) & (lum > 70); teal = (b > r * 1.25) & (g > r * 1.25) & (sat > 0.25) & (lum > 50); strap = sheet2 & (lum < 70) & ~black
sm = lambda m, s=1.2: ndimage.gaussian_filter(m.astype(np.float32), s * S / 2)
height = (a.gold * sm(gold & ~teal) + a.gem * sm(teal) + a.strap * sm(strap)) / 1000.0          # metres
region = ndimage.binary_dilation(~skin & ~black, iterations=2 * S)                              # triangles touching these get subdivided


def samp(img, uv): return img[np.clip((uv[:, 1] * H).astype(int), 0, H - 1), np.clip((uv[:, 0] * W).astype(int), 0, W - 1)]


Q = 1e-5


def pkey(p): return tuple(np.round(p / Q).astype(np.int64))


def ureg(p): return region[min(max(int(p[1] * H), 0), H - 1), min(max(int(p[0] * W), 0), W - 1)]


jn, slots = slotsio.read(a.src); out = []
for nm, d in slots:
    if a.slots != 'all' and nm not in a.slots.split(','): out.append((nm, d)); print('%-24s passed through' % nm); continue
    pos = d['pos'].astype(np.float64); nrm = d['nrm'].astype(np.float64); uv = d['uv'].astype(np.float64); jnt = d['jnt'].astype(np.int64); wgt = d['wgt'].astype(np.float64) / 255.0; al = d['al'].astype(np.float64); idx = d['idx'].astype(np.int64)
    P = [pos[i] for i in range(len(pos))]; Nn = [nrm[i] for i in range(len(pos))]; UV = [uv[i] for i in range(len(pos))]; J = [(jnt[i].copy(), wgt[i].copy()) for i in range(len(pos))]; AL = [al[i] for i in range(len(pos))]
    pk = [pkey(p) for p in P]
    faces = [tuple(f) for f in idx]

    def fmark(f):
        u = [UV[i] for i in f]; pts = list(u) + [(u[0] + u[1] + u[2]) / 3, (u[0] + u[1]) / 2, (u[1] + u[2]) / 2, (u[2] + u[0]) / 2]
        return any(ureg(p) for p in pts)
    mk = [fmark(f) for f in faces]
    mid_cache = {}

    def midpoint(i, j):
        k = (i, j) if i < j else (j, i)
        if k in mid_cache: return mid_cache[k]
        n = len(P); P.append((P[i] + P[j]) / 2); v = Nn[i] + Nn[j]; Nn.append(v / max(np.linalg.norm(v), 1e-9)); UV.append((UV[i] + UV[j]) / 2); AL.append((AL[i] + AL[j]) / 2)
        ji, wi = J[i]; jj_, wj = J[j]; acc = {}
        for bb, ww in zip(ji, wi): acc[int(bb)] = acc.get(int(bb), 0) + ww / 2
        for bb, ww in zip(jj_, wj): acc[int(bb)] = acc.get(int(bb), 0) + ww / 2
        top = sorted(acc.items(), key=lambda t: -t[1])[:4]; tj = np.zeros(4, np.int64); tw = np.zeros(4)
        for q, (bb, ww) in enumerate(top): tj[q] = bb; tw[q] = ww
        tw /= max(tw.sum(), 1e-9); J.append((tj, tw)); pk.append(pkey(P[n])); mid_cache[k] = n; return n
    for it in range(8):
        split = set()
        for f, m in zip(faces, mk):
            if not m: continue
            for x, y in ((f[0], f[1]), (f[1], f[2]), (f[2], f[0])):
                if np.linalg.norm(P[x] - P[y]) > L: split.add((pk[x], pk[y]) if pk[x] < pk[y] else (pk[y], pk[x]))
        if not split: break
        nf = []; nm_ = []
        for f, m in zip(faces, mk):
            es = []
            for q in range(3):
                x, y = f[q], f[(q + 1) % 3]; kk = (pk[x], pk[y]) if pk[x] < pk[y] else (pk[y], pk[x]); es.append(kk in split)
            c = sum(es)
            if c == 0: nf.append(f); nm_.append(m); continue
            if c == 3:
                m01, m12, m20 = midpoint(f[0], f[1]), midpoint(f[1], f[2]), midpoint(f[2], f[0]); new = [(f[0], m01, m20), (m01, f[1], m12), (m20, m12, f[2]), (m01, m12, m20)]
            elif c == 1:
                q = es.index(True); v0, v1, v2 = f[q], f[(q + 1) % 3], f[(q + 2) % 3]; mm = midpoint(v0, v1); new = [(v0, mm, v2), (mm, v1, v2)]
            else:
                q = es.index(False); v2, v0, v1 = f[q], f[(q + 1) % 3], f[(q + 2) % 3]            # unsplit edge is (v2,v0); split edges (v0,v1) and (v1,v2)
                m01, m12 = midpoint(v0, v1), midpoint(v1, v2); new = [(m01, v1, m12)]
                if np.linalg.norm(P[v0] - P[m12]) < np.linalg.norm(P[m01] - P[v2]): new += [(v0, m01, m12), (v0, m12, v2)]
                else: new += [(v0, m01, v2), (m01, m12, v2)]
            nf += new; nm_ += [m] * len(new)
        faces, mk = nf, nm_
        if len(P) > a.max_verts: print('  vertex cap reached at iteration', it); break
    P = np.array(P); Nn = np.array(Nn); UV = np.array(UV); AL = np.array(AL); faces = np.array(faces, np.int64)
    # displacement, welded per position
    hv = samp(height, UV); groups = {}
    for i, k in enumerate(pk): groups.setdefault(k, []).append(i)
    hw = np.zeros(len(P)); nw = np.zeros((len(P), 3))
    for k, g_ in groups.items():
        hw[g_] = hv[g_].mean(); v = Nn[g_].sum(0); nw[g_] = v / max(np.linalg.norm(v), 1e-9)
    newP = P + nw * hw[:, None]
    # normals: smooth face normals per welded position for every vertex touched by a displaced face
    fn = np.cross(newP[faces[:, 1]] - newP[faces[:, 0]], newP[faces[:, 2]] - newP[faces[:, 0]]); acc = {}
    for f_, n_ in zip(faces, fn):
        for v in f_: acc[pk[v]] = acc.get(pk[v], 0) + n_
    NewN = Nn.copy(); touched = hw > 1e-6
    for k, g_ in groups.items():
        if touched[g_].any():
            v = acc.get(k, 0)
            if np.linalg.norm(v) > 1e-12:
                v = v / np.linalg.norm(v)
                for i in g_: NewN[i] = v if np.dot(v, Nn[i]) > 0 else -v
    jj = np.array([x[0] for x in J]); ww = np.array([x[1] for x in J]); q = np.floor(ww * 255 + 0.5).astype(np.int32); q[np.arange(len(q)), q.argmax(1)] += 255 - q.sum(1)
    out.append((nm, dict(pos=newP.astype('<f4'), nrm=NewN.astype('<f4'), uv=UV.astype('<f4'), jnt=jj.astype(np.uint8), wgt=q.astype(np.uint8), al=np.clip(np.round(AL), 0, 255).astype(np.uint8), idx=faces.astype('<i4'))))
    print('%-24s verts %5d -> %6d  faces %5d -> %6d  max displacement %.1f mm' % (nm, len(d['pos']), len(P), len(d['idx']), len(faces), hw.max() * 1000))
slotsio.write(a.out, jn, out); print('wrote', a.out)
