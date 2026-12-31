from pathlib import Path
import numpy as np
def load(label):
    fn=next(Path(__file__).parent.glob("clothes/*"+label+"*/*.obj"))
    v=[];uv=[];faces=[];tex=[]
    for line in fn.read_text().splitlines():
        a=line.split()
        if not a:continue
        if a[0]=='v':v.append([float(x) for x in a[1:4]])
        if a[0]=='vt':uv.append([float(x) for x in a[1:3]])
        if a[0]=='f':
            ind=[tuple(int(i)-1 for i in w.split('/')[:2]) for w in a[1:]]
            for i in range(1,len(ind)-1):
                f,t=zip(ind[0],ind[i],ind[i+1]);faces.append(f);tex.append(t)
    p=np.array(v)[:,[0,2,1]]*[.1,-.1,.1]
    return p,np.array(faces),np.array(uv)[tex]
if __name__=='__main__':
 import sys
 p,f,uv=load(sys.argv[1])
 print(p.shape,f.shape,uv.shape,p.min(0),p.max(0))
 for z in np.linspace(p[:,2].min(),p[:,2].max(),10):
    a=p[abs(p[:,2]-z)<.008]
    if len(a):print(round(z,3),len(a),np.round([abs(a[:,0]).min(),abs(a[:,0]).max(),a[:,1].min(),a[:,1].max()],3))

def briefs(v,t):
    # Retarget Wolgade's topology and garment UVs to Vitruvian.
    from garments import _section,_smooth,_rim
    p,f,uv=load('panties')
    x,y,z=p.T.copy()
    # Centerline of original hip cylinder, decimeters converted at load.
    front=1-_smooth((y+.056)/.062)
    h=.919+z*.99+.014*front*_smooth((z+.018)/.062)
    h+=.016*(1-_smooth((h-.834)/.064))
    x=x*(1+1.05*_smooth((y-.005)/.048)*(1-_smooth((h-.92)/.07)))
    angle=np.arctan2(x/.153,(-y-.022)/.111)
    rays=np.stack((np.sin(angle),-np.cos(angle)),axis=1)
    levels=np.arange(.84,1.031,.003)
    a=np.arange(144)*np.pi/72
    normals=np.stack([np.sin(a),-np.cos(a)],1)
    org=np.array([0.,.074])
    t=t[(v[t,2].max(1)>.825)&(v[t,2].min(1)<1.05)]
    supports=[]
    for level in levels:
        sec=_section(v,t,2,level)
        sec=sec[abs(sec[:,0])<.235,:2]
        supports.append(((sec-org)@normals.T).max(0))
    supports=np.array(supports)
    den=np.maximum(rays@normals.T,1e-6)
    rho=np.array([((np.array([np.interp(z0,levels,c) for c in supports.T])+.0034)/d).min() for z0,d in zip(h,den)])
    target=org+rho[:,None]*rays
    # Curve the underside between the thighs instead of projecting it onto the hip.
    k=_smooth((h-.851)/.052)
    tx=x*1.29*(1-.35*_smooth((.873-h)/.04))
    ty=np.interp(y,[-.132,-.098,-.057,-.031,-.007,.028,.069,.092],[-.045,-.015,.018,.045,.078,.108,.151,.178])
    q=np.c_[tx,ty]*(1-k[:,None])+target*k[:,None]
    p=np.c_[q,h]
    from garments import _relax,_edges
    _relax(p,np.unique(_edges(f),axis=0),2,.15)
    # Reproject the relaxed boundary so the elastic rests above both hips.
    r=p[:,:2]-org
    d=np.linalg.norm(r,axis=1)
    n=r/np.maximum(1e-8,d[:,None])
    dot=np.maximum(n@normals.T,1e-6)
    offset=np.interp(p[:,2],levels,np.arange(len(levels)))
    i=np.minimum(offset.astype(int),len(levels)-2)
    a=(offset-i)[:,None]
    dist=(((1-a)*supports[i]+a*supports[i+1]+.0056+.0025*_smooth((p[:,2:3]-.972)/.038))/dot).min(1)
    p[:,:2]+=n*(_smooth((p[:,2]-.875)/.033)*np.maximum(dist-d,0))[:,None]

    return p,f,uv




