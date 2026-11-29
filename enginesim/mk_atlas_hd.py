"""mk_atlas_hd.py - HD version of mk_atlas.py: 2x super-resolution of her two source sheets (iterative back-projection + edge-limited unsharp on luminance) and a much better DXT5 colour encoder
(PCA endpoints + least-squares refinement) -> tex/cirith_main_hd.dxt5 (1024x2048, full mip chain). Same layout fractions as mk_atlas.py (UVs stay valid).
usage: python mk_atlas_hd.py [--scale 2] [--sharp 0.8] [--preview]   then pack with  CIRITH_TEX=enginesim/tex/cirith_main_hd.dxt5 tool armorpack ...
"""
import struct, sys, argparse, numpy as np
from PIL import Image, ImageFilter
from scipy import ndimage
ap = argparse.ArgumentParser(); ap.add_argument('--scale', type=int, default=2); ap.add_argument('--sharp', type=float, default=0.8); ap.add_argument('--ibp', type=int, default=4); ap.add_argument('--a2', default='tex/atlas2.png', help='sheet 2 source; if it is already scale*512 wide it is NOT upscaled'); ap.add_argument('--out', default='tex/cirith_main_hd.dxt5'); a = ap.parse_args()
S = a.scale

def upscale(img):
    """img: PIL RGBA (w,h) -> PIL RGBA (S*w, S*h): Lanczos + iterative back-projection (re-downsampling the result must reproduce the source) + unsharp on luminance only."""
    src = np.asarray(img.convert('RGB'), np.float32); h, w, _ = src.shape
    up = np.asarray(img.convert('RGB').resize((w * S, h * S), Image.LANCZOS), np.float32)
    for _ in range(a.ibp):
        down = np.asarray(Image.fromarray(np.clip(up, 0, 255).astype(np.uint8)).resize((w, h), Image.BOX), np.float32)
        res = src - down
        up += np.asarray(Image.fromarray(np.clip(res + 128, 0, 255).astype(np.uint8)).resize((w * S, h * S), Image.BICUBIC), np.float32) - 128
    lum = up @ np.array([0.299, 0.587, 0.114], np.float32)
    blur = ndimage.gaussian_filter(lum, 1.2 * S / 2); d = lum - blur
    d = np.clip(d, -40, 40)                                   # limit the halo on high-contrast edges (gold on black)
    up += (a.sharp * d)[..., None]
    alpha = np.asarray(img.convert('RGBA').getchannel('A').resize((w * S, h * S), Image.BICUBIC), np.float32)   # texture alpha is real (cut-outs): keep it
    out = np.dstack([np.clip(up, 0, 255), alpha]).astype(np.uint8)
    return Image.fromarray(out, 'RGBA')

a0 = upscale(Image.open('tex/atlas1.png')); _a1 = Image.open(a.a2).convert('RGBA'); a1 = _a1 if _a1.size == (512 * S, 512 * S) else upscale(_a1)
W = 512 * S; H = 1024 * S; g0 = 256 * S; gut = 16 * S
atlas = Image.new('RGBA', (W, H), (0, 0, 0, 255)); atlas.paste(a0, (0, 0))
last0 = a0.crop((0, a0.size[1] - 1, W, a0.size[1])); [atlas.paste(last0, (0, g0 + k)) for k in range(gut)]
y1 = 272 * S; atlas.paste(a1, (0, y1)); last1 = a1.crop((0, a1.size[1] - 1, W, a1.size[1])); [atlas.paste(last1, (0, y1 + a1.size[1] + k)) for k in range(H - y1 - a1.size[1])]
atlas.save('tex/cirith_atlas_hd.png')

def enc_color(rgb):
    n = len(rgb); mean = rgb.mean(1, keepdims=True); c = rgb - mean; cov = np.einsum('nki,nkj->nij', c, c)
    ev, evec = np.linalg.eigh(cov); axis = evec[:, :, -1]
    t = np.einsum('nki,ni->nk', c, axis); lo = mean[:, 0] + axis * t.min(1)[:, None]; hi = mean[:, 0] + axis * t.max(1)[:, None]
    def q(col):
        r = np.clip(np.round(col[:, 0] / 255 * 31), 0, 31).astype(np.uint32); g = np.clip(np.round(col[:, 1] / 255 * 63), 0, 63).astype(np.uint32); b = np.clip(np.round(col[:, 2] / 255 * 31), 0, 31).astype(np.uint32)
        return (r << 11) | (g << 5) | b
    dq = lambda v: np.stack([((v >> 11) & 31) * 255 / 31, ((v >> 5) & 63) * 255 / 63, (v & 31) * 255 / 31], 1)
    def assign(c0, c1):
        sw = c0 < c1; c0, c1 = np.where(sw, c1, c0), np.where(sw, c0, c1)
        p0, p1 = dq(c0), dq(c1); pal = np.stack([p0, p1, (2 * p0 + p1) / 3, (p0 + 2 * p1) / 3], 1)
        idx = (((rgb[:, :, None, :] - pal[:, None]) ** 2).sum(-1)).argmin(2).astype(np.uint32); idx[(c0 == c1)] = 0
        err = (((rgb - np.take_along_axis(pal, idx[:, :, None].astype(np.int64).repeat(3, 2), 1)) ** 2).sum((1, 2)))
        return c0, c1, idx, err
    best = assign(q(hi), q(lo))
    for _ in range(3):                                            # least-squares refinement of the endpoints given the current indices
        c0, c1, idx, err = best
        wt = np.array([1.0, 0.0, 2 / 3, 1 / 3])[idx]               # weight of endpoint 0 per texel (idx 0 -> c0, 1 -> c1, 2 -> 2/3 c0 + 1/3 c1, 3 -> 1/3 c0 + 2/3 c1)
        w1 = 1 - wt; aa = (wt * wt).sum(1); bb = (wt * w1).sum(1); cc = (w1 * w1).sum(1); det = aa * cc - bb * bb; ok = det > 1e-6
        r0 = np.einsum('nk,nkc->nc', wt, rgb); r1 = np.einsum('nk,nkc->nc', w1, rgb)
        e0 = (cc[:, None] * r0 - bb[:, None] * r1) / np.where(ok, det, 1)[:, None]; e1 = (aa[:, None] * r1 - bb[:, None] * r0) / np.where(ok, det, 1)[:, None]
        n0, n1, nidx, nerr = assign(q(np.where(ok[:, None], e0, dq(c0))), q(np.where(ok[:, None], e1, dq(c1))))
        better = nerr < err
        best = (np.where(better, n0, c0), np.where(better, n1, c1), np.where(better[:, None], nidx, idx), np.where(better, nerr, err))
    c0, c1, idx, _ = best
    bits = np.zeros(n, np.uint32)
    for k in range(16): bits |= idx[:, k] << (2 * k)
    return np.stack([c0 | (c1 << 16), bits], 1).astype('<u4')

def enc_alpha(al):                                         # al (n,16) float -> (n,8) uint8 BC4-style alpha block
    a0 = al.max(1); a1 = al.min(1); a0i = np.round(a0).astype(np.int32); a1i = np.round(a1).astype(np.int32)
    flat = a0i == a1i
    # mode with a0 > a1: 8 interpolated values
    pal = np.stack([a0i + (a1i - a0i) * k / 7.0 for k in range(8)], 1); pal[:, 0] = a0i; pal[:, 1] = a1i
    pal = np.stack([a0i, a1i] + [((7 - k) * a0i + k * a1i) / 7.0 for k in range(1, 7)], 1)
    idx = np.abs(al[:, :, None] - pal[:, None]).argmin(2).astype(np.uint64); idx[flat] = 0
    bits = np.zeros(len(al), np.uint64)
    for k in range(16): bits |= idx[:, k] << np.uint64(3 * k)
    out = np.zeros((len(al), 8), np.uint8); out[:, 0] = a0i; out[:, 1] = a1i
    for b in range(6): out[:, 2 + b] = ((bits >> np.uint64(8 * b)) & np.uint64(255)).astype(np.uint8)
    return out

def enc_dxt5(img):
    arr = np.asarray(img.convert('RGBA'), np.float32); h, w, _ = arr.shape; ph, pw = (h + 3) // 4 * 4, (w + 3) // 4 * 4
    if (ph, pw) != (h, w): arr = np.pad(arr, ((0, ph - h), (0, pw - w), (0, 0)), mode='edge')
    b = arr.reshape(ph // 4, 4, pw // 4, 4, 4).transpose(0, 2, 1, 3, 4).reshape(-1, 16, 4)
    col = enc_color(b[:, :, :3]); al = enc_alpha(b[:, :, 3])
    return np.concatenate([al, col.view(np.uint8).reshape(len(b), 8)], 1).tobytes()

mips = []; cur = atlas
while True:
    mips.append(enc_dxt5(cur))
    if cur.size == (1, 1): break
    cur = cur.resize((max(cur.size[0] // 2, 1), max(cur.size[1] // 2, 1)), Image.BOX)
with open(a.out, 'wb') as f:
    f.write(struct.pack('<III', W, H, len(mips)))
    for m in mips: f.write(struct.pack('<I', len(m)) + m)
print('HD atlas %dx%d' % (W, H), len(mips), 'mips', sum(len(m) for m in mips), 'bytes ->', a.out)
