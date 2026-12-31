"""Separate, opaque foundation layers for Vitruvian. Metres, +Z up, -Y front."""
from pathlib import Path
import numpy as np

def _unit(p):
    return p / np.maximum(np.linalg.norm(p,axis=-1,keepdims=True),1.e-10)

def _smooth(x):
    x=np.clip(x,0.,1.)
    return x*x*(3.-2.*x)

def _normal(p,t):
    n=np.zeros_like(p)
    a,b,c=p[t].transpose(1,0,2)
    for j in t.T: np.add.at(n,j,np.cross(b-a,c-a))
    return _unit(n)

def _grid(p,loop=True):
    m,n=p.shape[:2]
    ix=np.arange(m*n).reshape(m,n)
    if loop: ix=np.c_[ix,ix[:,0]]
    a=ix[:-1,:-1].ravel()
    b=ix[:-1,1:].ravel()
    return p.reshape(-1,3), np.vstack((np.c_[a,b,a+n],np.c_[a+n,b,b+n]))

def _edges(t):
    return np.sort(np.concatenate((t[:,[0,1]],t[:,[1,2]],t[:,[2,0]])),axis=1)

def _relax(p,edges,steps,strength):
    i,j=np.concatenate((edges,edges[:,::-1])).T
    cnt=np.maximum(np.bincount(i,minlength=len(p)),1)
    for _ in range(steps):
        avg=np.array([np.bincount(i,a[j],minlength=len(p))/cnt for a in p.T]).T
        p+=strength*(avg-p)
    return p

def _rim(p,t,size=.0014,relax=True):
    """Rolled cloth binding along the actual open edges, with a shallow turn-under."""
    e,c=np.unique(_edges(t),axis=0,return_counts=True)
    be=e[c==1]
    ids=np.unique(be.ravel())
    k=np.zeros((len(p),1))
    k[ids]=.42
    if relax:_relax(p,be,5,k)
    # Order loops consistently using the oriented triangle edges.
    edges=np.concatenate((t[:,[0,1]],t[:,[1,2]],t[:,[2,0]]))
    edges=edges[np.isin(edges.min(1)*len(p)+edges.max(1),be[:,0]*len(p)+be[:,1])]
    a,b=edges.T
    n=_normal(p,t)[ids]
    tangent=np.zeros_like(p)
    d=_unit(p[b]-p[a])
    for ii in (a,b): np.add.at(tangent,ii,d)
    out=_unit(np.cross(tangent[ids],n))
    r=np.arange(len(ids))
    ix=np.zeros(len(p),int)
    ix[ids]=r
    m=len(r)
    q=np.arange(8)*np.pi/4
    verts=np.vstack([p[ids]+size*(np.cos(s)*out+np.sin(s)*n) for s in q])
    i=(np.arange(8)[:,None]*m+ix[a]).ravel()
    j=(np.arange(8)[:,None]*m+ix[b]).ravel()
    h=(i+m)%len(verts)
    l=(j+m)%len(verts)
    return verts,np.vstack((np.c_[i,j,h],np.c_[h,j,l]))

def _section(p,t,axis,h):
    e=np.concatenate((t[:,[0,1]],t[:,[1,2]],t[:,[2,0]]))
    i,j=e[(p[e[:,0],axis]<=h)&(p[e[:,1],axis]>h)].T
    return p[i]+(p[j]-p[i])*((h-p[i,axis])/(p[j,axis]-p[i,axis]))[:,None]

def _shell(v,t):
    """Sample taut fabric via convex support planes of the torso cross-sections."""
    t=t[(v[t,2].max(1)>1.18)&(v[t,2].min(1)<1.37)]
    levels=np.linspace(1.18,1.365,75)
    a=np.linspace(0,2*np.pi,180,endpoint=False)
    directions=np.stack([np.sin(a),-np.cos(a)],1)
    origin=np.array([0.,.045])
    planes=[]
    for h in levels:
        p=_section(v,t,2,h)
        # Omit the arms. Above the axilla the pattern tapers to the straps.
        p=p[abs(p[:,0])<.165,:2]
        planes.append(((p-origin)@directions.T).max(0))
    planes=np.array(planes)
    # Keep the fabric under vertical tension as well as across the bust.
    raw=planes.copy()
    for _ in range(108):
        planes[1:-1]=np.maximum(raw[1:-1]-.001, (planes[2:]+planes[:-2])*.5)
    def sample(th,z):
        rays=np.stack([np.sin(th),-np.cos(th)],1)
        den=np.maximum(rays@directions.T,1.e-6)
        radius=np.min((planes[:,None,:]+.0034)/den,axis=-1)
        rr=np.stack([np.interp(z[:,j],levels,radius[:,j]) for j in range(len(th))],1)
        return np.concatenate((origin+rr[:,:,None]*rays,z[:,:,None]),axis=2)
    return sample

def _top(v,t):
    sample=_shell(v,t)
    angle=np.arange(144)*np.pi/72
    theta=np.minimum(angle,2*np.pi-angle)
    base=1.211+.005*_smooth((theta-.6)/1.4)
    # Locate strap centres on the curved neckline.
    x=sample(angle,np.full((1,len(angle)),1.352))[0,:,0]
    stop=np.interp(.084,x[:36],angle[:36])
    neck=1.260+.097*np.minimum(1,theta/stop)**1.27
    neck-=.096*_smooth((theta-stop)/(.5*np.pi-stop+.2))
    neck-=.012*_smooth((theta-1.7)/.9)
    z=base+np.linspace(0,1,31)[:,None]*(neck-base)
    grid=sample(angle,z)
    gx,gy,gz=grid.transpose(2,0,1)
    gy+=.012*np.exp(-(gx/.048)**2-((gz-1.277)/.047)**2)*_smooth((-.05-gy)/.05)
    p,f=_grid(grid)
    rim=_rim(p,f,.00128,False)
    yield 'Scoop top',p,f,'#f2efe8'
    yield 'Scoop binding',*rim,'#e5dfd6'
    band=sample(angle,base+np.linspace(0,.012,5)[:,None])
    band[:,:,:2]+=np.stack((np.sin(angle),-np.cos(angle)),1)*.001
    yield 'Underband',*_grid(band),'#e9e5de'
    for s in (1,-1):
        # A sagittal shoulder section carries the strap over the crest.
        xs=s*np.linspace(.080,.087,6)
        strips=[]
        for xx in xs:
            q=_section(v,t,0,xx)
            q=q[(q[:,2]>1.212)&(q[:,2]<1.51),1:]
            c=np.array([.05,1.24])
            q=q-c
            a=np.arctan2(q[:,0],q[:,1])
            i=np.argsort(a)
            ts=np.linspace(-.91,1.53,72)
            r=np.interp(ts,a[i],np.linalg.norm(q[i],axis=1))+.004
            for _ in range(3): r[1:-1]=(r[:-2]+2*r[1:-1]+r[2:])*.25
            strips.append(np.c_[np.full(len(ts),xx),c+r[:,None]*np.stack((np.sin(ts),np.cos(ts)),1)])
        p,f=_grid(np.stack(strips,1),False)
        if s<0: f=f[:,::-1]
        yield 'Shoulder strap '+('L' if s>0 else 'R'),p,f,'#f4f1ea'

def _clip(p,t,d):
    keep=d<0
    flags=keep[t]
    count=flags.sum(1)
    out=t[count==3].tolist()
    verts=list(p)
    cache={}
    def cut(a,b):
        e=(min(a,b),max(a,b))
        if e not in cache:
            cache[e]=len(verts)
            verts.append(p[a]+(p[b]-p[a])*(d[a]/(d[a]-d[b])))
        return cache[e]
    for face in t[(count==1)|(count==2)]:
        a,b,c=face
        if keep[a]==keep[b]: a,b,c=c,a,b
        elif keep[a]==keep[c]: a,b,c=b,c,a
        x,y=cut(a,b),cut(a,c)
        if keep[a]: out.append([a,x,y])
        else: out.extend([[x,b,c],[x,c,y]])
    ids,index=np.unique(np.array(out),return_inverse=True)
    return np.array(verts)[ids],index.reshape(-1,3)

def _lower(v,t,female):
    p=v.copy()
    n=_normal(p,t)
    # Smooth the inner layers with a unilateral constraint. Tension bridges
    # concave regions instead of fitting every fold of the underlying body.
    t=t[(v[t,2].max(1)>.707)&(v[t,2].min(1)<1.056)&(abs(v[t,0]).max(1)<.26)]
    ids,t=np.unique(t,return_inverse=True)
    t=t.reshape(-1,3)
    p=p[ids]; n=n[ids]
    x,y,z=p.T.copy()
    center=np.abs(x)<.08
    rear=(y>.077)&(z>.835)&(z<1.02)&center
    # Keep the fabric over the seat, spanning the valley.
    for h in np.arange(.835,1.02,.0025):
        j=rear&(abs(z-h)<=.00126)
        if not j.any(): continue
        cap=y[(abs(z-h)<.009)&(abs(x)<.10)].max()
        p[j,1]+=np.maximum(0,cap-y[j])*_smooth((.078-abs(x[j]))/.05)*_smooth((z[j]-.835)/.044)*_smooth((1.02-z[j])/.047)
    e=np.unique(_edges(t),axis=0)
    for _ in range(22):
        _relax(p,e,1,.52)
        p+=np.maximum(0.,np.sum((v[ids]-p)*n,axis=1))[:,None]*n
    p+=_normal(p,t)*(.0046 if female else .0055)
    # Smooth posterior panel: a gently tensioned span over the two support points.
    h=np.arange(.82,1.04,.005)
    cap=np.array([y[(abs(z-a)<.009)&(abs(x)<.105)].max() for a in h])
    for _ in range(5): cap[1:-1]=(cap[:-2]+2*cap[1:-1]+cap[2:])*.25
    X,Y,Z=p.T
    pull=_smooth((Y-.070)/.045)*_smooth((Z-.835)/.040)*_smooth((.096-abs(X))/.050)
    p[:,1]+=pull*np.maximum(0.,np.interp(Z,h,cap)+.003-Y)
    if not female:
        # The scanned inner thighs overlap. Span the two legs, keeping
        # the gusset below the folded surface of the base mesh.
        X,Y,Z=p.T
        blend=_smooth((.087-abs(x))/.043)*_smooth((.94-z)/.060)*_smooth((z-.755)/.036)
        relaxed=p.copy()
        _relax(relaxed,e,45,.65)
        p+=blend[:,None]*(relaxed-p)*_smooth((.036-abs(x))/.028)[:,None]
        R=np.sqrt(((Y-.043)/.145)**2+((Z-.870)/.087)**2)
        scale=1+blend*np.maximum(1/np.maximum(R,.01)-1,0)
        Z[:]=.870+(Z-.870)*np.where(Z<.87,scale,1)
        Y[:]=.043+(Y-.043)*scale
        X[:]*=1-.96*_smooth((.076-abs(X))/.043)*_smooth((.123-abs(Y-.043))/.04)*_smooth((.86-Z)/.045)
        bridge=_smooth((.115-abs(X))/.052)*_smooth((.022-Y)/.06)*_smooth((Z-.792)/.048)*_smooth((.984-Z)/.046)
        sheet=-.109+.043*(X/.110)**2+.017*((Z-.884)/.097)**2
        Y[:]+=bridge*np.minimum(sheet-Y,0)
    # Subdivide once to keep curved openings smooth.
    e,index=np.unique(_edges(t),axis=0,return_inverse=True)
    a,b,c=t.T
    i,j,k=index.reshape(3,-1)+len(p)
    t=np.vstack((np.c_[a,i,k],np.c_[b,j,i],np.c_[c,k,j],np.c_[i,j,k]))
    p=np.vstack((p,p[e].mean(1)))
    def waist(p):
        x,y,z=p.T
        return (.936+.056*_smooth(abs(x)/.176)+.081*_smooth((y-.02)/.116)*(1-_smooth(abs(x)/.176)) if female else .997+.025*_smooth((y+.05)/.203))
    p,t=_clip(p,t,p[:,2]-waist(p))
    x,y,z=p.T
    if female:
        w=_smooth((y+.012)/.119)
        front=.842+1.11*np.maximum(abs(x)-.029,0.)
        rear=.840+.70*np.maximum(abs(x)-.026,0.)
        low=np.minimum((1-w)*front+w*rear,.954)
    else:
        low=.751+.005*_smooth((y+.01)/.12)
    p,t=_clip(p,t,low-z)
    rim=_rim(p,t,.00115)
    yield ('High leg briefs' if female else 'Boxer briefs'),p,t,('#f2efe8' if female else '#22242a')
    yield 'Leg and waist binding',*rim,('#e5dfd6' if female else '#16171b')
    b,g=_clip(p,t,waist(p)-(.008 if female else .032)-p[:,2])
    b+=_normal(b,g)*.001
    yield 'Elastic waistband',b,g,('#ede9e2' if female else '#373941')

def garments(v,female):
    """Return independently renderable (name, positions, triangles, sRGB) layers."""
    v=np.asarray(v,dtype=float)
    with np.load(Path(__file__).with_name('vit.npz')) as d:
        f=d['F'][np.isin(d['mi'],[4,5])].astype(np.int64)
    t=np.vstack((f[:,[0,1,2]],f[:,[0,2,3]]))
    layers=list(_top(v,t)) if female else []
    return layers+list(_lower(v,t,female))








