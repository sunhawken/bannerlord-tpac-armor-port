"""mk_normal.py - fake-3D normal map for her NON-skin parts, derived from the diffuse atlas (tex/cirith_atlas_hd.png, written by mk_atlas_hd.py) -> tex/cirith_main_n.bc5 (BC5, full mips, same container as the diffuse dxt5).
Sheet 1 (rows 0..H/4): gold filigree / gems / hair get relief (bright = raised), grey skin stays flat. Sheet 2 (orange leather + straps): dark straps/grooves are raised-relative-to-leather (inverted height).
usage: python mk_normal.py [--k1 2.0] [--k2 1.5] [--flipy] [--flipx] [--out tex/cirith_main_n.bc5] [--preview]  ; pack with CIRITH_NORM=<abs path> next to CIRITH_TEX
"""
import struct, argparse, numpy as np, colorsys
from PIL import Image
from scipy import ndimage
ap = argparse.ArgumentParser(); ap.add_argument('--k1', type=float, default=2.0); ap.add_argument('--k2', type=float, default=1.5); ap.add_argument('--flipy', action='store_true'); ap.add_argument('--flipx', action='store_true'); ap.add_argument('--out', default='tex/cirith_main_n.bc5'); ap.add_argument('--src', default='tex/cirith_atlas_hd.png'); ap.add_argument('--preview', action='store_true'); a = ap.parse_args()
im = Image.open(a.src).convert('RGB'); rgb = np.asarray(im, np.float32); H, W, _ = rgb.shape; S = W // 512
lum = rgb @ np.array([0.299, 0.587, 0.114], np.float32); mx = rgb.max(2); mn = rgb.min(2); sat = (mx - mn) / np.maximum(mx, 1)
y1 = 272 * S; y0e = 256 * S                               # sheet1 = rows [0,y0e), sheet2 = rows [y1, y1+512*S)
sheet1 = np.zeros((H, W), bool); sheet1[:y0e] = True; sheet2 = np.zeros((H, W), bool); sheet2[y1:y1 + 512 * S] = True
skin = (sat < 0.30) & (lum < 175) & (lum > 18) & sheet1   # grey skin / face: flat
skin = ndimage.binary_opening(skin, iterations=1); skin = ndimage.gaussian_filter(skin.astype(np.float32), 1.5 * S)   # soft mask
h = ndimage.gaussian_filter(lum, 0.6 * S) / 255.0
h = np.where(sheet2, -h, h)
black = lum < 6                                            # UV padding: fill with the nearest island height so the island borders do not bevel
idx = ndimage.distance_transform_edt(black, return_distances=False, return_indices=True); h = h[idx[0], idx[1]]
gx = ndimage.sobel(h, axis=1) / 8.0; gy = ndimage.sobel(h, axis=0) / 8.0
k = np.where(sheet2, a.k2, a.k1).astype(np.float32) * S / 2 * (1 - skin)
nx = -gx * k * (-1 if a.flipx else 1); ny = -gy * k * (-1 if a.flipy else 1); nz = np.ones_like(nx)
ln = np.sqrt(nx * nx + ny * ny + nz * nz); nx /= ln; ny /= ln
print('mean |slope| non-skin %.3f' % float(np.sqrt(nx * nx + ny * ny)[skin < 0.5].mean()))
def enc_alpha(al):
    a0 = al.max(1); a1 = al.min(1); a0i = np.round(a0).astype(np.int32); a1i = np.round(a1).astype(np.int32); flat = a0i == a1i
    pal = np.stack([a0i, a1i] + [((7 - k_) * a0i + k_ * a1i) / 7.0 for k_ in range(1, 7)], 1)
    idx_ = np.abs(al[:, :, None] - pal[:, None]).argmin(2).astype(np.uint64); idx_[flat] = 0
    bits = np.zeros(len(al), np.uint64)
    for k_ in range(16): bits |= idx_[:, k_] << np.uint64(3 * k_)
    out = np.zeros((len(al), 8), np.uint8); out[:, 0] = a0i; out[:, 1] = a1i
    for b in range(6): out[:, 2 + b] = ((bits >> np.uint64(8 * b)) & np.uint64(255)).astype(np.uint8)
    return out
def enc_bc5(rr, gg):
    h_, w_ = rr.shape; ph, pw = (h_ + 3) // 4 * 4, (w_ + 3) // 4 * 4
    def blk(c):
        c = np.pad(c, ((0, ph - h_), (0, pw - w_)), mode='edge'); return c.reshape(ph // 4, 4, pw // 4, 4).transpose(0, 2, 1, 3).reshape(-1, 16)
    return np.concatenate([enc_alpha(blk(rr)), enc_alpha(blk(gg))], 1).tobytes()
mips = []; X = nx.copy(); Y = ny.copy()
while True:
    mips.append(enc_bc5(np.clip((X * 0.5 + 0.5) * 255, 0, 255), np.clip((Y * 0.5 + 0.5) * 255, 0, 255)))
    if X.shape == (1, 1): break
    hh, ww = max(X.shape[0] // 2, 1), max(X.shape[1] // 2, 1)
    X = X[:hh * 2, :ww * 2].reshape(hh, 2, ww, 2).mean((1, 3)) if X.shape[0] > 1 and X.shape[1] > 1 else X[:hh, :ww]; Y = Y[:hh * 2, :ww * 2].reshape(hh, 2, ww, 2).mean((1, 3)) if Y.shape[0] > 1 and Y.shape[1] > 1 else Y[:hh, :ww]
    l = np.sqrt(X * X + Y * Y); sc = np.where(l > 0.999, 0.999 / np.maximum(l, 1e-6), 1.0); X *= sc; Y *= sc
with open(a.out, 'wb') as f:
    f.write(struct.pack('<III', W, H, len(mips)))
    for m in mips: f.write(struct.pack('<I', len(m)) + m)
print('normal map %dx%d' % (W, H), len(mips), 'mips ->', a.out)
if a.preview:
    Image.fromarray(np.dstack([(nx * 0.5 + 0.5) * 255, (ny * 0.5 + 0.5) * 255, np.sqrt(np.maximum(1 - nx * nx - ny * ny, 0)) * 255]).astype(np.uint8)).save('tex/cirith_main_n_preview.png')
