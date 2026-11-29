"""mk_pbr.py - PBR specular map for her NON-skin parts, derived from the HD diffuse atlas -> tex/cirith_main_s.dxt1 (DXT1 + mips, same container as the other .dxt5).
Bannerlord pbr_shading specular map (learned from the vanilla imperial_lamellar_a_s + default_specular = (0,0,255)):  R = specular / metalness, G = gloss, B = ambient occlusion (255 = open).
Classes (from the diffuse): grey skin (sheet 1) -> R0 G~40 B255 (plain skin, as before);  gold (yellow, saturated) -> metal R~215 G~185;  gems (teal/cyan) -> R~70 G~245 (glassy);  hair/white -> R~25 G~110;  dark enamel/black trim -> R~120 G~150;
sheet 2 leather (orange) -> R~28 G~105; dark straps/rivets -> R~90 G~150; bright rivets -> R~190.  B = cavity AO from the same height field as the normal map.
usage: python mk_pbr.py [--metal 1.0] [--gloss 1.0] [--ao 1.0] [--preview]"""
import struct, argparse, numpy as np
from PIL import Image
from scipy import ndimage
ap = argparse.ArgumentParser(); ap.add_argument('--metal', type=float, default=1.0); ap.add_argument('--gloss', type=float, default=1.0); ap.add_argument('--ao', type=float, default=1.0); ap.add_argument('--src', default='tex/cirith_atlas_hd.png'); ap.add_argument('--out', default='tex/cirith_main_s.dxt1'); ap.add_argument('--preview', action='store_true'); a = ap.parse_args()
rgb = np.asarray(Image.open(a.src).convert('RGB'), np.float32); H, W, _ = rgb.shape; S = W // 512
lum = rgb @ np.array([0.299, 0.587, 0.114], np.float32); mx = rgb.max(2); mn = rgb.min(2); sat = (mx - mn) / np.maximum(mx, 1)
r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
y1 = 272 * S; y0e = 256 * S
sheet1 = np.zeros((H, W), bool); sheet1[:y0e] = True; sheet2 = np.zeros((H, W), bool); sheet2[y1:y1 + 512 * S] = True
skin = ndimage.gaussian_filter((ndimage.binary_opening((sat < 0.30) & (lum < 175) & (lum > 18) & sheet1, iterations=1)).astype(np.float32), 1.5 * S)
yellow = (r > b * 1.6) & (g > b * 1.3) & (sat > 0.35) & (lum > 70)                 # gold
teal = (b > r * 1.25) & (g > r * 1.25) & (sat > 0.25) & (lum > 50)               # gems
white = (lum > 175) & (sat < 0.25)                                               # hair / highlights
dark = lum < 45
smooth = lambda m, s=0.8: ndimage.gaussian_filter(m.astype(np.float32), s * S / 2)
cls = {k: smooth(v) for k, v in dict(gold=yellow & ~teal, gem=teal, white=white & sheet1, dark=dark).items()}
R = np.zeros((H, W), np.float32); G = np.zeros((H, W), np.float32)
# base: sheet 1 default (painted cloth/enamel), sheet 2 leather
R[:] = np.where(sheet2, 28, 45); G[:] = np.where(sheet2, 105, 90)
def mixin(w, rv, gv):
    global R, G
    R = R * (1 - w) + rv * w; G = G * (1 - w) + gv * w
mixin(cls['dark'] * sheet1, 120, 150); mixin(cls['dark'] * sheet2, 90, 150)
mixin(cls['white'], 25, 110); mixin(cls['gem'], 70, 245); mixin(cls['gold'], 215, 185)
# wear/variation: brighter paint = a bit more gloss
G = np.clip(G + (lum - lum.mean()) * 0.10, 0, 255)
R = R * a.metal; G = np.clip(G * a.gloss, 0, 255)
sk = skin; R = R * (1 - sk) + 0 * sk; G = G * (1 - sk) + 40 * sk
# AO from cavity of the same height field as the normal map
h = ndimage.gaussian_filter(lum, 0.6 * S) / 255.0; h = np.where(sheet2, -h, h); black = lum < 6
idx = ndimage.distance_transform_edt(black, return_distances=False, return_indices=True); h = h[idx[0], idx[1]]
cav = np.clip(ndimage.gaussian_filter(h, 3 * S) - h, 0, None); cav = cav / max(np.percentile(cav, 99), 1e-6)
B = 255 - np.clip(cav, 0, 1) * 85 * a.ao * (1 - sk)
out = np.dstack([np.clip(R, 0, 255), np.clip(G, 0, 255), np.clip(B, 0, 255)]).astype(np.uint8)
out[black] = (0, 0, 255)                                                          # UV padding: neutral
img = Image.fromarray(out, 'RGB'); img.save('tex/cirith_main_s_preview.png')
def enc_color(rgb_):
    n = len(rgb_); mean = rgb_.mean(1, keepdims=True); c = rgb_ - mean; cov = np.einsum('nki,nkj->nij', c, c)
    ev, evec = np.linalg.eigh(cov); axis = evec[:, :, -1]; t = np.einsum('nki,ni->nk', c, axis); lo = mean[:, 0] + axis * t.min(1)[:, None]; hi = mean[:, 0] + axis * t.max(1)[:, None]
    def q(col): return (np.clip(np.round(col[:, 0] / 255 * 31), 0, 31).astype(np.uint32) << 11) | (np.clip(np.round(col[:, 1] / 255 * 63), 0, 63).astype(np.uint32) << 5) | np.clip(np.round(col[:, 2] / 255 * 31), 0, 31).astype(np.uint32)
    dq = lambda v: np.stack([((v >> 11) & 31) * 255 / 31, ((v >> 5) & 63) * 255 / 63, (v & 31) * 255 / 31], 1)
    c0 = q(hi); c1 = q(lo); sw = c0 < c1; c0, c1 = np.where(sw, c1, c0), np.where(sw, c0, c1)
    p0, p1 = dq(c0), dq(c1); pal = np.stack([p0, p1, (2 * p0 + p1) / 3, (p0 + 2 * p1) / 3], 1)
    idx_ = (((rgb_[:, :, None, :] - pal[:, None]) ** 2).sum(-1)).argmin(2).astype(np.uint32); idx_[c0 == c1] = 0
    bits = np.zeros(n, np.uint32)
    for k in range(16): bits |= idx_[:, k] << (2 * k)
    return np.stack([c0 | (c1 << 16), bits], 1).astype('<u4')
def enc_dxt1(im):
    arr = np.asarray(im.convert('RGB'), np.float32); h_, w_, _ = arr.shape; ph, pw = (h_ + 3) // 4 * 4, (w_ + 3) // 4 * 4
    if (ph, pw) != (h_, w_): arr = np.pad(arr, ((0, ph - h_), (0, pw - w_), (0, 0)), mode='edge')
    bl = arr.reshape(ph // 4, 4, pw // 4, 4, 3).transpose(0, 2, 1, 3, 4).reshape(-1, 16, 3)
    return enc_color(bl).view(np.uint8).tobytes()
mips = []; cur = img
while True:
    mips.append(enc_dxt1(cur))
    if cur.size == (1, 1): break
    cur = cur.resize((max(cur.size[0] // 2, 1), max(cur.size[1] // 2, 1)), Image.BOX)
with open(a.out, 'wb') as f:
    f.write(struct.pack('<III', W, H, len(mips)))
    for m in mips: f.write(struct.pack('<I', len(m)) + m)
print('PBR spec %dx%d' % (W, H), len(mips), 'mips ->', a.out)
