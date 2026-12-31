import numpy as np
def norm(v,F):
    a=v[F];n=np.cross(a[:,2]-a[:,0],a[:,3]-a[:,1]) if F.shape[1]==4 else np.cross(a[:,1]-a[:,0],a[:,2]-a[:,0])
    N=np.zeros_like(v);[np.add.at(N,F[:,k],n) for k in range(F.shape[1])];return N/np.maximum(np.linalg.norm(N,axis=1),1e-12)[:,None]
def tri(F):return np.r_[F[:,[0,1,2]],F[:,[0,2,3]]]
def body(r,npz,M):
    d=np.load(npz);v=np.load(r+'/morphs/L1/Default.npy').astype('f8');b=v.copy()
    for n,w in M.items():
        z=np.load(f'{r}/morphs/L2/{n}.npz');v[z['idx'].astype(int)]+=w*z['delta']
    return b,v,d['F'],d['uv'].reshape(-1,4,2),d['mi'],d['tile']
def weights(r,n):
    z=np.load(r+'/weights/mixamo.npz');names=bytes(z['names']).split(b'\0');W={};o=0
    for nm,c in zip(names,z['cnt'].astype(int)):
        w=np.zeros(n);w[z['idx'][o:o+c].astype(int)]=z['weights'][o:o+c];W[nm.decode()]=w;o+=c
    return W
