"""slotsio.py - read / write transplant/out_rig/slots.bin (see dump_slots.py): returns (jointnames, [(name, dict(pos,nrm,uv,jnt,wgt,al,idx))])."""
import struct, numpy as np
def read(path):
    f = open(path, 'rb'); rd = f.read
    ns, = struct.unpack('<i', rd(4)); nj, = struct.unpack('<i', rd(4)); jn = []
    for _ in range(nj): l, = struct.unpack('<i', rd(4)); jn.append(rd(l).decode())
    slots = []
    for _ in range(ns):
        l, = struct.unpack('<i', rd(4)); nm = rd(l).decode(); N, F = struct.unpack('<ii', rd(8))
        d = dict(pos=np.frombuffer(rd(N * 12), '<f4').reshape(N, 3).copy(), nrm=np.frombuffer(rd(N * 12), '<f4').reshape(N, 3).copy(), uv=np.frombuffer(rd(N * 8), '<f4').reshape(N, 2).copy(),
                 jnt=np.frombuffer(rd(N * 4), np.uint8).reshape(N, 4).copy(), wgt=np.frombuffer(rd(N * 4), np.uint8).reshape(N, 4).copy(), al=np.frombuffer(rd(N), np.uint8).copy(), idx=np.frombuffer(rd(F * 12), '<i4').reshape(F, 3).copy())
        slots.append((nm, d))
    assert not rd(1), 'trailing bytes'
    return jn, slots
def write(path, jn, slots):
    with open(path, 'wb') as f:
        f.write(struct.pack('<i', len(slots))); f.write(struct.pack('<i', len(jn)))
        for x in jn: b = x.encode(); f.write(struct.pack('<i', len(b)) + b)
        for n, d in slots:
            nb = n.encode(); f.write(struct.pack('<i', len(nb)) + nb); N = len(d['pos']); F = len(d['idx']); f.write(struct.pack('<ii', N, F))
            f.write(d['pos'].astype('<f4').tobytes()); f.write(d['nrm'].astype('<f4').tobytes()); f.write(d['uv'].astype('<f4').tobytes())
            f.write(d['jnt'].astype(np.uint8).tobytes()); f.write(d['wgt'].astype(np.uint8).tobytes()); f.write(d['al'].astype(np.uint8).tobytes()); f.write(d['idx'].astype('<i4').tobytes())
