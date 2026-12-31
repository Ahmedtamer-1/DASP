"""Pack the posed mesh and reduced strand groom for play/web."""
import numpy as np
from pathlib import Path
import bpy,hair
from geometry import norm,tri
def write(ctx):
    v,F,slot,uvl,fem,hp,rest,sca=[ctx[k] for k in ('v','F','slot','uvl','fem','hp','rest','sca')]
    dest=Path(ctx['S']).parent/'preview'/(ctx['sex']+'.bin')
    vertices=[];indices=[];offset=0
    def append(p,n,c,f,w=0):
        nonlocal offset
        xyz=np.array(p[:,[0,2,1]],float);xyz[:,0]*=-1;xyz[:,1]-=.9
        nr=n[:,[0,2,1]].copy();nr[:,0]*=-1
        color=np.empty_like(xyz);color[:]=c
        data=np.zeros((len(p),7),'<f4');data[:,:3]=xyz;data[:,3:6]=nr
        pack=data.view('u1').reshape(-1,28)
        pack[:,24:27]=np.clip(np.sqrt(np.maximum(color,0))*255,0,255)
        pack[:,27]=np.clip(np.asarray(w)*255,0,255)
        vertices.append(data);indices.append(f.ravel().astype('u4')+offset);offset+=len(p)
    col=np.tile([.47,.255,.175],(len(v),1))
    for t in range(4):
        mask=slot==t
        im=bpy.data.images['c'+str(1001+t)]
        w,h=im.size;pixels=np.empty(w*h*4,'f4');im.pixels.foreach_get(pixels)
        x,y=np.clip(uvl[mask].reshape(-1,2)*w,0,w-1).astype(int).T
        col[F[mask].ravel()]=pixels.reshape(h,w,4)[y,x,:3]
    col*=1-ctx['LP'][:,None]*[.1,.52,.51]
    col*=1-sca[:,None]*.96
    for i,c in enumerate([[.055,.085,.066],[.12,.035,.028],[.001]*3,[.69,.67,.62]],4):
        col[F[slot==i]]=c
    faces=F[(slot>=0)&(slot<8)]
    append(v,norm(v,faces),col,tri(faces))
    for p,t,c in ctx['layers']:append(p,norm(p,t),c,t)
    # Tapered lock ribbons, with perpendicular cross sections on the outer layer.
    G=hair.guides(rest,fem,n=3100)
    P=hp(G.reshape(-1,3)).reshape(G.shape)[:,[0,2,4,6,8,10,12,14,16,18,20,22,23]]
    rng=np.random.default_rng(21)
    def unit(x):return x/np.maximum(np.linalg.norm(x,axis=-1,keepdims=True),1e-8)
    def ribbon(P,width,color,moving):
        a,b,_=P.shape
        u=np.linspace(0,1,b)[None,:,None]
        d=unit(np.gradient(P,axis=1))
        n=unit(P-hp(np.array([[0,.026,rest[:,2].max()-.095]])))
        widthdir=unit(np.cross(n,d))
        side=widthdir*width*(1-.92*u**4)
        p=np.stack((P-side,P+side),axis=2).reshape(-1,3)
        i=np.arange(a*b).reshape(a,b)[:,:-1].ravel()*2
        f=np.stack([i,i+1,i+2,i+2,i+1,i+3],1)
        col=np.repeat((np.array(color)*rng.uniform(.51,1.36,(a,1))),b*2,axis=0)
        weight=np.repeat(np.broadcast_to(u.ravel()**2,(a,b)).ravel(),2) if moving else 0
        append(p,np.repeat(unit(np.cross(d,widthdir)).reshape(-1,3),2,axis=0),col,f,weight)
    ribbon(P,.0023,[.012,.009,.009],True)
    for nm in ['brow','lash']:
        ob=bpy.data.objects.get(nm)
        if ob:
            data=ob.data;arr=np.empty(len(data.points)*3,'f4')
            data.attributes['position'].data.foreach_get('vector',arr)
            ribbon(arr.reshape(len(data.curves),-1,3)[::2],.00014,[.029,.016,.012],False)
    V=np.vstack(vertices);I=np.concatenate(indices)
    assert np.isfinite(V[:,:6]).all() and I.max()<len(V)
    with dest.open('wb') as fp:
        np.array([len(V),len(I)],'<u4').tofile(fp);V.tofile(fp);I.tofile(fp)
