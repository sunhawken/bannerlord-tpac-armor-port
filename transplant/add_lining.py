"""add_lining.py - 'fill' her hollow shell: append to every slot an INWARD-facing copy of the original (coarse) surface, pushed IN by --inset mm, winding + normals flipped, same UVs / bone weights.
With back-face culling the single-layer meshes were see-through from inside (open neck / sleeve / boot / belt gaps showed the background through her); now every opening looks into a solid skin/armor-coloured shell.
usage: python add_lining.py [--src out_rig/slots_3d_all.bin] [--orig out_rig/slots.bin] [--out out_rig/slots_3d_filled.bin] [--inset 4] [--slots all]"""
import argparse, numpy as np
import slotsio
ap = argparse.ArgumentParser(); ap.add_argument('--src', default='out_rig/slots_3d_all.bin'); ap.add_argument('--orig', default='out_rig/slots.bin'); ap.add_argument('--out', default='out_rig/slots_3d_filled.bin'); ap.add_argument('--inset', type=float, default=4.0); ap.add_argument('--slots', default='all'); a = ap.parse_args()
jn, cur = slotsio.read(a.src); jn0, orig = slotsio.read(a.orig); od = dict(orig); out = []
for nm, d in cur:
    if (a.slots != 'all' and nm not in a.slots.split(',')) or nm not in od: out.append((nm, d)); continue
    o = od[nm]; n0 = len(d['pos'])
    lp = o['pos'].astype(np.float64) - o['nrm'].astype(np.float64) / np.maximum(np.linalg.norm(o['nrm'], axis=1, keepdims=True), 1e-9) * (a.inset / 1000.0)
    ln = -o['nrm'].astype(np.float64)
    nd = dict(pos=np.concatenate([d['pos'], lp.astype('<f4')]), nrm=np.concatenate([d['nrm'], ln.astype('<f4')]), uv=np.concatenate([d['uv'], o['uv']]), jnt=np.concatenate([d['jnt'], o['jnt']]), wgt=np.concatenate([d['wgt'], o['wgt']]), al=np.concatenate([d['al'], o['al']]),
              idx=np.concatenate([d['idx'], (o['idx'][:, ::-1] + n0).astype('<i4')]))
    out.append((nm, nd)); print('%-24s verts %5d -> %5d  faces %5d -> %5d  (lining %d verts / %d faces, inset %.1f mm)' % (nm, n0, len(nd['pos']), len(d['idx']), len(nd['idx']), len(o['pos']), len(o['idx']), a.inset))
slotsio.write(a.out, jn, out); print('wrote', a.out)
