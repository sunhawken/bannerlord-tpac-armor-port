import sys, os
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
FR = int(os.environ.get('FR', '14')); sys.argv = ['x', '--clip', 'idle_m', '--frame', str(FR), '--mirror']
src = open(os.path.join(HERE, 'silcompare2.py')).read().split("W_, H_ = 520")[0]
exec(src)
from PIL import Image, ImageDraw
c = (P[bn.index('r_foretwist')] + P[bn.index('r_hand')]) / 2; S = 700; sc = S / 0.42
tiles = []
for ax in ((0, 1, 1), (2, 1, 1), (0, 2, 1)):
    for tag, ps, col in (('orig', orig, 'red'), ('ours', ours, 'cyan')):
        pass
    im = Image.new('RGB', (S, S), (0, 0, 0)); a = np.zeros((S, S, 3), np.uint8)
    for k, (ps, colr) in enumerate(((orig, (230, 70, 70)), (ours, (70, 200, 230)))):
        m = Image.new('L', (S, S), 0); dr = ImageDraw.Draw(m)
        for v, idx in ps:
            h = ax[2] * (v[:, ax[0]] - c[ax[0]]) * sc + S / 2; vv = S / 2 - (v[:, ax[1]] - c[ax[1]]) * sc; Pp = np.stack([h, vv], 1)
            for t in idx:
                pts = Pp[t]
                if np.abs(pts - S / 2).max() < S: dr.polygon([tuple(p) for p in pts], fill=255)
        mm = np.array(m) > 0
        if k == 0: mo = mm
        else: mb = mm
    img = np.zeros((S, S, 3), np.uint8); img[mo & ~mb] = (230, 70, 70); img[mb & ~mo] = (70, 200, 230); img[mo & mb] = (235, 235, 235); tiles.append(img)
Image.fromarray(np.concatenate(tiles, 1)).save(os.path.join(HERE, 'out_sil', 'armview_%d.png' % FR)); print('ok')
