#!/usr/bin/env python3
"""Fits Meta's Momentum Human Rig (MHR, Apache License 2.0) to the packed woman's body, and writes how her seat, hips, and
thighs differ from it, and how they grow, as `app/src/form.blood`.

Usage: bake_form.py MHR_DIR PACK_DIR OUT.blood      (needs NumPy and SciPy)

MHR_DIR holds rig.npz and lod1.npz from mhr-assets-v1-common.zip and mhr-assets-v1-lod1.zip, release v1.2.2 of
https://github.com/facebookresearch/MHR. Nothing of the model itself is kept, only the movements on a coarse grid.
In here lengths are centimetres in MHR's axes: y up from the floor, z to the front.
"""
import gzip, json, struct, sys
import numpy as np
from scipy.spatial import cKDTree
from scipy.spatial.transform import Rotation as Ro

MHR, PACK, OUT = sys.argv[1:4]; RIG = MHR + '/rig.npz'
def pack():
    """Her skin for collisions, coarse, and the one that is drawn, fine: points, triangles, and bones."""
    r = gzip.open(f'{PACK}/body_f.bin.gz').read(); k = struct.unpack('<I', r[:4])[0]; h = json.loads(r[4:4 + k]); b = r[4 + k:]
    def ints(v):
        at, n, t, c = v; s = int(t[1]); a = np.frombuffer(b[at:at + n * c * s], 'u1').reshape(s, c, n).astype(np.int64)
        z = sum(a[i] << (8 * i) for i in range(s)); return (np.cumsum((z >> 1) ^ -(z & 1), 1) & ((1 << 8 * s) - 1)).T
    def points(v): return (ints(v['q']) / 65535 * np.array(v['span']) + np.array(v['lo']))[:, :3]
    return (points(h['skin']), ints(h['skinTris']).reshape(-1, 3)), (points(h['at']), ints(h['tris']).reshape(-1, 3), ints(h['bones']))
SKIN, FINE = pack()
_z = np.load(MHR + '/lod1.npz', allow_pickle=False); base, V, F, si, sw = _z['base_shape'], _z['shape_vectors'][:20], _z['faces'], _z['skin_indices'], _z['skin_weights']
r=np.load(RIG,allow_pickle=False); ib=r['inverse_bind_pose'].astype(float); par=r['joint_parents']
q=ib[:,3:7]/np.linalg.norm(ib[:,3:7],axis=1,keepdims=True); 
def rot(q,v): a=q[:,:3];w=q[:,3:];c=np.cross(a,v); return v+2*(w*c+np.cross(a,c))
qi=q*np.array([-1,-1,-1,1]); J=rot(qi,-ib[:,:3])/ib[:,7:]
def body(c): return base+np.tensordot(np.asarray(c,float),V[:len(c)],1)
from scipy.spatial.transform import Rotation as Ro
W=np.zeros((len(base),127)); np.add.at(W,(np.arange(len(base))[:,None],si),sw)
# control joints: (joint, mirrored joint, axes)
def nrm(p,F):
    f=np.cross(p[F[:,1]]-p[F[:,0]],p[F[:,2]]-p[F[:,0]]); n=np.stack([np.bincount(F.ravel(),np.repeat(f[:,i],3),len(p)) for i in range(3)],1); return n/np.linalg.norm(n,axis=1,keepdims=True).clip(1e-9)
NP=17
def unpack(x): return dict(ty=x[0],tz=x[1],pitch=x[2],leg=x[3],trunk=x[4],hx=x[5],hy=x[6],hz=x[7],kx=x[8],s0=x[9],s1=x[10],s2=x[11],s3=x[12],az=x[13],ax=x[14],sc=x[15],hw=x[16])
def xf(x):
    """World transform (R,t) of every joint for a mirrored pose."""
    u=unpack(x); R=np.zeros((127,3,3)); T=np.zeros((127,3)); I=np.eye(3)
    rot={1:(u['pitch'],0,0),34:(u['s0'],0,0),35:(u['s1'],0,0),36:(u['s2'],0,0),37:(u['s3'],0,0),2:(u['hx'],u['hy'],u['hz']),18:(u['hx'],-u['hy'],-u['hz']),3:(u['kx'],0,0),19:(u['kx'],0,0),75:(u['ax'],0,u['az']),39:(u['ax'],0,-u['az'])}
    L={}
    for k,v in rot.items(): L[k]=Ro.from_rotvec(v).as_matrix()
    for i in range(127):
        p=par[i]
        if p<0: R[i]=I; T[i]=0; continue
        o=J[i]-J[p]
        if p in(2,3,18,19): o=o*(1+u['leg'])
        elif p in(34,35,36): o=o*(1+u['trunk'])
        if i==1: o=o+np.array([0,u['ty'],u['tz']])
        if i in(2,18): o=o+np.array([np.sign(o[0])*u['hw'],0,0])
        T[i]=T[p]+R[p]@o; R[i]=R[p]@L.get(i,I)
    return R,T,1+u['sc']
def put(v,x,w=W):
    R,T,s=xf(x); q=np.einsum('vj,jab->vab',w,R); t=w@(T-np.einsum('jab,jb->ja',R,J)); return s*(np.einsum('vab,vb->va',q,v)+t)
def put_dir(d,x,w=W):
    R,T,s=xf(x); return s*np.einsum('vj,jab,vb->va',w,R,d,optimize=True)
P=SKIN[0]*np.array([-100,100,-100])+np.array([0,89.8,0]); DT=SKIN[1]

# --- Fitting the pose and the build ---
DN=nrm(P,DT)
# arms of DASP: far from the trunk sideways above the hips
armside=(np.abs(P[:,0])>17.5)&(P[:,1]>88+0)&(P[:,1]<150)
keep=(P[:,1]>48)&(P[:,1]<143)&~armside
I=np.where(keep)[0]; rng=np.random.default_rng(0); I=rng.choice(I,min(1400,len(I)),False)
if np.sign((DN[:,0]*P[:,0]).mean())<0: DN=-DN
K=12
x=np.zeros(NP+K); x[NP:NP+2]=[-1.1,1.8]; prior=np.zeros(K); prior[:2]=[-1,1.5]
lam=np.r_[.03,.03,2,6,6,2,2,2,2,4,4,4,4,2,2,20,.3]*1.0
def verts(x): return put(base+np.tensordot(x[NP:],V[:K],1),x)
MA=(W[:,38:110].sum(1)<.3)
for it in range(14):
    m=verts(x); n=nrm(m,F); ok=np.where(MA)[0]; tr=cKDTree(m[ok])
    dd,ii=tr.query(P[I],k=6); cand=ok[ii]; al=(n[cand]*DN[I][:,None]).sum(2); cost=dd+6*(1-al); b=cand[np.arange(len(I)),cost.argmin(1)]
    w=1/(1+(cost.min(1)/3)**2)
    wb=W[b]; 
    def res(x):
        v=put(base[b]+np.tensordot(x[NP:],V[:K,b],1),x,wb); e=((v-P[I])*DN[I]).sum(1); tang=(v-P[I])*.12
        return np.r_[w*e,(w[:,None]*tang).ravel(),3*lam*x[:NP],5*(x[NP:]-prior)]
    r0=res(x); Jm=np.stack([(res(x+h)-r0)/1e-3 for h in np.eye(len(x))*1e-3],1); dx=np.linalg.lstsq(np.r_[Jm,np.eye(len(x))*1.],np.r_[-r0,np.zeros(len(x))],rcond=None)[0]; x=x+dx
    print(it,'rms plane cm',np.sqrt(np.average(r0[:len(I)]**2)).round(3))

x0=x; K=len(x0)-NP; cf=np.zeros(20); cf[:K]=x0[NP:]
M0=put(base+np.tensordot(cf,V,1),x0); DV=np.stack([put_dir(V[k],x0) for k in range(20)])   # cm, linear in identity
ARM=W[:,38:110].sum(1)>.3; HEADS=W[:,110:127].sum(1)>.5
ok=np.where(~ARM&~HEADS&(M0[:,1]>35)&(M0[:,1]<160))[0]; MN=nrm(M0,F)
# make the identity changes symmetric
mir=cKDTree(M0).query(M0*[-1,1,1])[1]; DV=.5*(DV+DV[:,mir]*[-1,1,1])
def sm(a,b,t): t=np.clip((t-a)/(b-a),0,1); return t*t*(3-2*t)
H=FINE[0]*[-100,100,-100]+[0,89.8,0]; HT=FINE[1]
_,fi,inv=np.unique(np.round(H*500).astype(int),axis=0,return_index=True,return_inverse=True); inv=inv.ravel(); Q=H[fi]; QT=inv[HT]; QT=QT[(QT[:,0]!=QT[:,1])&(QT[:,1]!=QT[:,2])&(QT[:,0]!=QT[:,2])]
QN=nrm(Q,QT)
if (QN[:,0]*Q[:,0]).mean()<0: QN=-QN; QT=QT[:,::-1]
bn=FINE[2][fi]; armw=np.zeros(len(Q)); 
for k in range(4): armw+=np.isin(bn[:,k],[6,7,8,9,10,11,12,13])*bn[:,4+k]/255
def blur(v,w,sig=2.0,at=None):
    """Gaussian average over the character's own surface, ignoring surfaces that face elsewhere."""
    at=Q if at is None else at; tr=cKDTree(Q); d,i=tr.query(at,k=120,distance_upper_bound=3*sig); m=np.isfinite(d); i=np.where(m,i,0)
    g=np.exp(-np.where(m,d,0)**2/(2*sig**2))*m*w[i]; return (g[...,None]*v[i]).sum(1)/np.maximum(g.sum(1),1e-9)[:,None]
def window(q):
    y=q[:,1]; side=np.abs(q[:,0]); rear=sm(3,-3,q[:,2]+2)
    return sm(118,106,y)*sm(46,62,y)*(.35+.65*rear)
def straight(ct,arch,pitch):
    """The measured body with identity ct and a natural lower back, its chest and knees staying where hers are."""
    x=x0[:NP].copy(); v0=base+np.tensordot(ct,V,1)
    far=np.where(~ARM&~HEADS&(((M0[:,1]>122)&(M0[:,1]<140))|((M0[:,1]>45)&(M0[:,1]<62))))[0][::4]; fr=[0,1,3,4,5,8,11,12,16]
    x[9]*=arch; x[10]*=arch; x[2]+=pitch
    def res(y):
        z=x.copy(); z[fr]=y; return np.r_[(put(v0[far],z,W[far])-put(v0[far],x0[:NP],W[far])).ravel()*.15,(y-x0[fr])*np.array([.1,.1,2,2,1,1,1,1,.5])]
    y=x[fr]
    for _ in range(8):
        r=res(y); J_=np.stack([(res(y+h)-r)/1e-4 for h in np.eye(len(fr))*1e-4],1); y=y-np.linalg.lstsq(J_,r,rcond=None)[0]
    x[fr]=y; return put(v0,x),x
def field(ct,arch,pitch):
    Mt,x=straight(ct,arch,pitch); tr=cKDTree(M0[ok]); d,i=tr.query(Q,k=8); al=(MN[ok][i]*QN[:,None]).sum(2); j=(d+5*(1-al)).argmin(1); I=ok[i[np.arange(len(Q)),j]]
    e=M0[I]-Q; n=QN*(e*QN).sum(1)[:,None]; good=(al.max(1)>.5)&(armw<.3)&(np.linalg.norm(n,axis=1)<5)
    b=blur(n+Mt[I]-M0[I],good+1e-6,1.8)*(window(Q)*(1-armw))[:,None]
    return .5*(b+b[cKDTree(Q).query(Q*[-1,1,1])[1]]*[-1,1,1]),x
import scipy.sparse as sp
from scipy.sparse.linalg import spsolve
h=.025; NX,NY,NZ=10,32,17; Y0,Z0=-.46,-.18
ABC='ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/'
def taps(u,n):
    u=np.clip(u,0,n-1.); i=np.floor(u+.5).astype(int); f=u-i
    return np.clip(np.stack([i-1,i,i+1],1),0,n-1),np.stack([.5*(.5-f)**2,.75-f*f,.5*(.5+f)**2],1)
def matrix(p,odd):
    """Weights of the grid's points at p (metres, x>=0). Across the middle the grid is mirrored, x changing sign."""
    ux=np.clip(p[:,0]/h-.5,-.5,NX-1.); ix=np.floor(ux+.5).astype(int); f=ux-ix; wx=np.stack([.5*(.5-f)**2,.75-f*f,.5*(.5+f)**2],1); kx=np.stack([ix-1,ix,ix+1],1)
    wx=np.where(kx<0,-wx if odd else wx,wx); kx=np.where(kx<0,-1-kx,np.minimum(kx,NX-1))
    ky,wy=taps((p[:,1]-Y0)/h,NY); kz,wz=taps((p[:,2]-Z0)/h,NZ); n=len(p); r=[];c=[];v=[]
    for a in range(3):
        for b in range(3):
            for d_ in range(3): r.append(np.arange(n)); c.append((kx[:,a]*NY+ky[:,b])*NZ+kz[:,d_]); v.append(wx[:,a]*wy[:,b]*wz[:,d_])
    return sp.csr_matrix((np.concatenate(v),(np.concatenate(r),np.concatenate(c))),shape=(n,NX*NY*NZ))
def lap():
    out=[]
    for ax,n in((0,NX),(1,NY),(2,NZ)):
        D=sp.diags([1,-2,1],[0,1,2],shape=(n-2,n)); I=[sp.eye(NX),sp.eye(NY),sp.eye(NZ)]; I[ax]=D; out.append(sp.kron(sp.kron(I[0],I[1]),I[2]))
    return sp.vstack(out)
def spline(disp,most):
    """Grid that gives `disp` (cm, in Meta's axes) on her surface."""
    s=np.where(Q[:,0]>=0,1,-1); p=np.stack([np.abs(Q[:,0]),Q[:,1]-89.8,-Q[:,2]],1)/100; e=np.stack([disp[:,0]*s,disp[:,1],-disp[:,2]],1)/100
    k=(armw<.3)&(p[:,1]>-.50)&(p[:,1]<.36); L=lap(); out=np.zeros((3,NX*NY*NZ)); worst=[]
    for a in range(3):
        A=matrix(p[k],a==0); N=A.T@A+.02*L.T@L+1e-4*sp.eye(A.shape[1]); out[a]=spsolve(N.tocsc(),A.T@e[k,a]); q=(np.arange(NX)+.5)*h; out[a]=np.maximum(out[a].reshape(NX,-1),-(most*q)[:,None]).ravel() if a==0 else out[a]; fade=np.ones(NY); fade[-5:]=[.9,.6,.25,0,0]; fade[:4]=[0,0,.3,.7]; out[a]=(out[a].reshape(NX,NY,NZ)*fade[None,:,None]).ravel(); worst.append(np.abs(A@out[a]-e[k,a]).max()*1000)
    print('fit error mm',np.round(worst,2),'largest mm',np.abs(out).max().round(4)*1000); return out
def text(g):
    q=np.clip(np.round(g/.00005)+2048,0,4095).astype(int).reshape(3*NX,-1); return [''.join(ABC[v>>6]+ABC[v&63] for v in r) for r in q]

c=cf.copy(); c[0]+=.15; c[1]+=.25
b,_=field(c,.2,.06)
tr=cKDTree(M0[ok]); d,i=tr.query(Q,k=8); al=(MN[ok][i]*QN[:,None]).sum(2); I=ok[i[np.arange(len(Q)),(d+5*(1-al)).argmin(1)]]
def eased(f,k):
    """Insides move towards the middle by less than this share of the way, so both sides never meet."""
    s=np.sign(Q[:,0]); m=k*np.abs(Q[:,0])+1e-6; f=f.copy(); i=f[:,0]*s; f[:,0]=s*np.where(i<0,-m*np.tanh(-i/m),i); return f
b=eased(b,.2)
y=Q[:,1]; rear=sm(6,-4,Q[:,2]); g=(.75*DV[0]+.5*DV[1])[I]; g=blur(g,(armw<.3)+1e-6,2.)*(sm(113,100,y)*sm(56,80,y)*(.25+.75*rear)*(1-armw))[:,None]
g=.5*(g+g[cKDTree(Q).query(Q*[-1,1,1])[1]]*[-1,1,1]); g=eased(g,.12)
out=['/// Measured on bodies: how the woman\'s seat, hips, and thighs differ from the body in the packs, and how they grow. Made by',
'/// tools/bake_form.py from the Momentum Human Rig of Meta (Apache License 2.0). Do not edit.','namespace app.form','',f'pub const STEP: f32 = {h}',f'pub const LOW: [f32; 2] = [{Y0}, {Z0}]']
for n,v in(('NX',NX),('NY',NY),('NZ',NZ)): out.append(f'pub const {n}: u64 = {v}u64')
for nm,f,most in(('HERS',b,.12),('GROWTH',g,.07)):
    t=text(spline(f,most)); out.append(f'pub const {nm}: [str; {len(t)}] = ['); out+=[f'    "{r}",' for r in t]; out.append(']')
open(OUT,'w',newline='\n').write('\n'.join(out)+'\n')
