import struct, numpy as np, sys
MD=r'T:\SteamLibrary\steamapps\common\Mount & Blade II Bannerlord\Modules\CirithSim\shots\unw_bones.txt'
B={}
for l in open(MD):
    p=l.split()
    if len(p)<26: continue
    v=np.array(p[2:],float); B[p[1]]=(v[:12],v[12:])
def mat(v):
    M=np.eye(4); M[:3,0]=v[3:6]; M[:3,1]=v[6:9]; M[:3,2]=v[9:12]; M[:3,3]=v[:3]; return M
f=open('out_rig/slots.bin','rb'); rd=lambda n:f.read(n)
ns,=struct.unpack('<i',rd(4)); nj,=struct.unpack('<i',rd(4)); jn=[]
for _ in range(nj): l,=struct.unpack('<i',rd(4)); jn.append(rd(l).decode())
S={}
for _ in range(ns):
    l,=struct.unpack('<i',rd(4)); nm=rd(l).decode(); N,F=struct.unpack('<ii',rd(8))
    pos=np.frombuffer(rd(N*12),'<f4').reshape(N,3); nrm=np.frombuffer(rd(N*12),'<f4'); uv=np.frombuffer(rd(N*8),'<f4')
    jt=np.frombuffer(rd(N*4),np.uint8).reshape(N,4); w=np.frombuffer(rd(N*4),np.uint8).reshape(N,4)/255.0; al=np.frombuffer(rd(N),np.uint8)
    idx=np.frombuffer(rd(F*12),'<i4').reshape(F,3); S[nm]=(pos,jt,w,idx)
pos,jt,w,idx=S['cirith_body_armor']
SK=[mat(B[n][0])@np.linalg.inv(mat(B[n][1])) for n in jn]
P=np.zeros_like(pos,dtype=float)
for k in range(4):
    for b in np.unique(jt[:,k]):
        m=(jt[:,k]==b)&(w[:,k]>0); P[m]+=w[m,k,None]*((SK[b][:3,:3]@pos[m].T).T+SK[b][:3,3])
e=np.concatenate([idx[:,[0,1]],idx[:,[1,2]],idx[:,[2,0]]]); L0=np.linalg.norm(pos[e[:,0]]-pos[e[:,1]],axis=1); L1=np.linalg.norm(P[e[:,0]]-P[e[:,1]],axis=1)
r=L1/np.maximum(L0,1e-6); worst=np.argsort(-L1)[:12]
print('edges',len(e),'max stretch ratio',r.max(), 'max edge len cm',L1.max()*100)
bad=np.unique(e[r>2.5].ravel()); print('verts on edges stretched >2.5x:',len(bad))
from collections import Counter
c=Counter()
for v in bad:
    for k in range(4):
        if w[v,k]>0.05: c[jn[jt[v,k]]]+=1
print(c.most_common(10)); print('bind pos mean of bad verts',pos[bad].mean(0),'x range',pos[bad][:,0].min(),pos[bad][:,0].max())
for n in ('pelvis','spine','spine1','spine2','l_clavicle','l_finger0','l_upperarm_twist','r_upperarm_twist'):
    k=jn.index(n); M=SK[k]; print(n,'t',np.round(M[:3,3],3),'R-I',round(float(np.abs(M[:3,:3]-np.eye(3)).max()),3),'det',round(float(np.linalg.det(M[:3,:3])),3))
print('--- where each bone sends breast point p')
for p in (np.array([-0.1,-0.09,1.25]),np.array([0.1,-0.09,1.25])):
    print('p',p)
    for n in ('pelvis','spine','spine1','spine2','l_clavicle','r_clavicle','l_finger0'):
        k=jn.index(n); print('  %-12s'%n,np.round(SK[k][:3,:3]@p+SK[k][:3,3],3))
