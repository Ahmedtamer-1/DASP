"""DASP scalp grooms, in metres, +Z up, face towards -Y.
Guide arrays are head-local. Use the same seed across frames.
"""
from pathlib import Path
import numpy as np


def _smooth(a,b,x):
    q=np.clip((x-a)/(b-a),0,1)
    return q*q*(3-2*q)


def _norm(v):
    return np.linalg.norm(v,axis=-1,keepdims=True)


def head_fit(v,eye_z=None):
    top=v[:,2].max()
    eye=top-.112 if eye_z is None else eye_z
    band=v[(v[:,2]>eye+.019)&(v[:,2]<eye+.046)]
    mn,mx=band.min(0),band.max(0)
    c=(mn+mx)/2
    c[2]=eye+.016
    r=(mx-mn)/2
    r[2]=top-c[2]
    return c,r


def _roots(v,c,r,n,rng):
    """Surface-area weighted follicles on skin triangles only, excluding ears."""
    with np.load(Path(__file__).with_name("vit.npz")) as mesh:
        f=mesh['F'][np.isin(mesh['mi'],(4,5))]
    f=f[v[f,2].max(1)>c[2]-.095]
    tri=v[np.vstack((f[:,[0,1,2]],f[:,[0,2,3]]))]
    a,b,d=tri.transpose(1,0,2)
    area=_norm(np.cross(b-a,d-a)).ravel()
    pool=[]
    size=0
    for _ in range(12):
        k=max(512,4*(n-size))
        p=np.einsum('ki,kij->kj',rng.dirichlet(np.ones(3),k),
                    tri[rng.choice(len(area),k,p=area/area.sum())])
        x,y,z=((p-c)/r).T
        phi=abs(np.arctan2(x,-y))
        # Low widow's peak, temporal recesses, arc over each ear and nape.
        line=np.interp(phi,[0,.19,.50,.78,1.10,1.18,1.29,1.57,1.92,2.20,2.65,3.15],
                            [.48,.515,.48,.36,.13,-.12,.025,.015,-.11,-.54,-.72,-.76])
        keep=(z>line+.012*np.sin(39*x+4*y)+rng.normal(0,.012,k))&(abs(x)<1.04)
        pool.append(p[keep])
        size+=keep.sum()
        if size>=n:break
    if size<n:raise ValueError("No scalp surface found on Vitruvian mesh")
    return np.vstack(pool)[:n]


def guides(v,female,eye_z=None,n=2400,seed=372):
    """Return n styled rest guides, each with 24 control points."""
    rng=np.random.default_rng(seed)
    c,r=head_fit(v,eye_z)
    roots=_roots(v,c,r,n,rng)[:,None,:]
    if female:
        # Reserve fine roots along the exposed seam. Each child cluster
        # crosses only a millimetre or two of the part as it lifts.
        seam=np.flatnonzero((abs(roots[:,0,0]-c[0])<.0035)&(roots[:,0,1]<c[1]+.016))
        if len(seam)>0:
            k=n//11
            strip=roots[seam,0]
            strip=strip[np.argsort(strip[:,1])]
            roots[:k,0,1]=rng.uniform(strip[0,1],strip[-1,1],k)
            roots[:k,0,2]=np.interp(roots[:k,0,1],strip[:,1],strip[:,2])
            roots[:k,0,0]=c[0]+rng.normal(0,.0016,k)
    x,y,z=np.moveaxis((roots-c)/r,2,0)
    theta=np.arctan2(np.hypot(x,y),z)
    phi=np.arctan2(x,-y)
    side=np.where(x<.008*np.sin(21*y),-1.,1.)
    a=abs(phi)
    t=np.linspace(0,1,24)[None,:]
    def rand():return rng.normal(size=(n,1))
    phase=10*x+7*y+.36*rand()
    lift=np.clip(rand(),-2,2)
    if female:
        # Sweep away from the part, then hang nearly vertical and turn under at the cut.
        finish=.155+.002*np.cos(a)+.0015*np.sin(17*a)+.0018*rand()
        arc=np.maximum(np.pi/2-theta,0)
        fall=finish+np.minimum(0,roots[:,:,2]-c[2])
        length=(arc*.095+fall)*t
        turn=np.minimum(arc,length/.095)
        down=np.maximum(0,length-arc*.095)
        # Move the locks closest to the part sideways before moving them downward.
        tendril=(a<.42)*(rand()>1.12)
        sweep=(.97+.053*np.sin(phase)+.04*rand()-.21*tendril)*(1-a/np.pi)**1.4
        ang=phi+side*(sweep*(1-np.exp(-length/.042))+.029*np.sin(8*t+phase)*t)
        th=theta+turn
        ease=1-np.exp(-length/.027)
        volume=(.012+.0022*lift+.003*np.sin(phase+5*t))*ease
        volume+=.006*_smooth(.009,.083,down)-.006*_smooth(.78,1,t)
        volume+=.0029*np.sin(19*a+6*t)*ease+.007*tendril*ease
        rr=np.sin(th)+volume/.09
        h=np.cos(th)*(r[2]+volume)-down
    else:
        # Short sides with longer swept waves on top and a few free forehead curls.
        top=_smooth(.06,.66,z)
        front=_smooth(1.32,.32,a)*_smooth(.38,.6,z)
        fringe=front*(rand()>1.10)
        length=(.018+.061*top+.010*front+.011*fringe)*np.clip(1+.09*rand(),.77,1.22)*t
        ease=1-np.exp(-length/.016)
        ang=phi+side*(.45+.65*top-.84*fringe)*(1-np.exp(-length/.060))
        ang+=.14*np.sin(7*t+phase)*ease*top+.11*ease
        # Irregular counter-swept locks keep the centre seam from opening.
        ang-=side*(1.15+.15*rand())*(rand()>1.10)*ease*top
        th=theta+length/.098*(.82-.57*top+.40*fringe)
        wave=.005*np.sin(8*t+phase)+.003*np.sin(14*t+phase)
        volume=ease*(.008+top*(.015+.78*wave)+.0025*lift+.018*front*(1-t))
        volume*=1-.48*_smooth(.78,1,t)
        rr=np.sin(th)+volume/.09
        h=np.cos(th)*(r[2]+volume)
    pts=c+np.stack((rr*np.sin(ang)*r[0],-rr*np.cos(ang)*r[1],h),axis=2)
    # Ease out the measured difference between skin and the fitted ellipsoid.
    pts+=(roots-pts[:,:1])*np.exp(-length/.055)[:,:,None]
    # New growth and short perimeter fibres soften the hairline.
    short=np.flatnonzero(rand().ravel()>1.48)
    if len(short):
        u=rng.uniform(.10,.55,(len(short),1))*t*23
        i=u.astype(int)
        k=short[:,None]
        pts[short]=pts[k,i]+(pts[k,i+1]-pts[k,i])*(u-i)[:,:,None]
    return pts


class GuideMotion:
    """Verlet guide simulation. Rest shape includes gravity in the standing pose.

    Pass wind and head acceleration as local m/s². For a tilt, supply the
    difference between local gravity and (0,0,-9.81) as part of wind.
    """
    def __init__(self,rest,head):
        self.c,self.r=head
        self.rest=np.asarray(rest,float).copy()
        self.p=self.rest.copy()
        self.prev=self.p.copy()
        self.seg=_norm(np.diff(self.rest,axis=1))
        self.flex=(np.linspace(0,1,self.p.shape[1])[None,:,None]**1.7*
                   np.clip(self.seg.sum(1,keepdims=True)/.16,.025,1)**1.4)
        self.clearance=np.minimum(1.025,_norm((self.rest-self.c)/self.r))

    def step(self,dt,wind=(0,0,0),acceleration=(0,0,0)):
        if dt<=0:return self.p
        dt=min(dt,.1)
        count=int(np.ceil(dt*120))
        h=dt/count
        force=np.array(wind)-np.array(acceleration)
        for _ in range(count):
            p=self.p
            vel=(p-self.prev)*np.exp(-7*h)
            self.prev=p.copy()
            p+=vel+(force*self.flex+(self.rest-p)*(145+700*(1-self.flex)))*h*h
            # Lock roots and first tangent. Project lengths from root to tip.
            for _ in range(3):
                p[:,:2]=self.rest[:,:2]
                for i in range(2,p.shape[1]):
                    d=p[:,i]-p[:,i-1]
                    p[:,i]=p[:,i-1]+d*(self.seg[:,i-1]/np.maximum(_norm(d),1e-10))
                q=p[:,2:]-self.c
                p[:,2:]=self.c+q*np.maximum(1,self.clearance[:,2:]/np.maximum(_norm(q/self.r),1e-8))
        return self.p


def children(G,count,seed=337):
    """Interpolate individual child fibres with correlated clump, flyaway and tip variation."""
    rng=np.random.default_rng(seed)
    t=np.linspace(0,1,G.shape[1])[None,:,None]
    P=G[np.arange(count)%len(G)]
    def rand():return rng.normal(size=(count,1,3))
    w=rand()
    loose=(rng.random((count,1,1))<.027)
    spread=.00135*(1-.56*np.sin(np.pi*t))+.005*t*loose
    P=P+spread*w+(.00052+.0023*loose)*np.sin(9*t+rand()*3)*t
    P+=.00020*np.sin(23*t+rand()*3)+.00011*rng.normal(size=P.shape)
    P+=t**3*.0014*rand()
    return np.ascontiguousarray(P,dtype=np.float32)


def hair(v,female,transform=None,eye_z=None,count=None,*,motion=None):
    """Build a Cycles curves object. Returns rest roots for the renderer scalp mask."""
    import bpy
    count=count or (78000 if female else 66000)
    G=guides(v,female,eye_z,n=min(5400,count)) if motion is None else motion.p
    P=children(G,count)
    if transform is not None:P=transform(P.reshape(-1,3)).reshape(P.shape)
    name="Ink • parted bob" if female else "Umber • swept waves"
    cu=bpy.data.hair_curves.new(name)
    cu.add_curves([P.shape[1]]*count)
    cu.attributes['position'].data.foreach_set('vector',np.ascontiguousarray(P,dtype='f4').ravel())
    attr=cu.attributes.get('radius') or cu.attributes.new('radius','FLOAT','POINT')
    rng=np.random.default_rng(910)
    taper=1-.89*_smooth(.59,1,np.linspace(0,1,P.shape[1]))
    rad=rng.uniform(.000032,.000051,(count,1))*taper
    attr.data.foreach_set('value',rad.astype('f4').ravel())
    mat=bpy.data.materials.new(name)
    mat.use_nodes=True
    nt=mat.node_tree
    nt.nodes.clear()
    shader=nt.nodes.new('ShaderNodeBsdfHairPrincipled')
    shader.parametrization='COLOR'
    info=nt.nodes.new('ShaderNodeHairInfo')
    palette=nt.nodes.new('ShaderNodeValToRGB')
    dark,light=palette.color_ramp.elements
    dark.color=(.0018,.0015,.002,1) if female else (.0024,.0014,.001,1)
    light.color=(.011,.010,.012,1) if female else (.012,.007,.004,1)
    nt.links.new(info.outputs['Random'],palette.inputs['Fac'])
    nt.links.new(palette.outputs['Color'],shader.inputs['Color'])
    for key,val in [('Roughness',.285),('Radial Roughness',.34),
                    ('Random Roughness',.19)]:
        if key in shader.inputs:shader.inputs[key].default_value=val
    out=nt.nodes.new('ShaderNodeOutputMaterial')
    nt.links.new(shader.outputs[0],out.inputs[0])
    cu.materials.append(mat)
    bpy.context.scene.collection.objects.link(bpy.data.objects.new(name,cu))
    if motion is not None:
        motion.curves=cu
        motion.count=count
        motion.transform=transform
    return G[:,0]


def advance(motion,dt,wind=(0,0,0),acceleration=(0,0,0)):
    """Advance an existing Blender groom once before rendering each frame.

    m=GuideMotion(guides(v,True,n=600),head_fit(v))
    hair(v,True,count=18000,motion=m)
    # In a sequential 24 fps render loop, after setting the scene frame:
    advance(m,1/24,wind=(1.5,0,0))
    """
    p=children(motion.step(dt,wind,acceleration),motion.count).reshape(-1,3)
    if motion.transform is not None:p=motion.transform(p)
    motion.curves.attributes['position'].data.foreach_set('vector',np.ascontiguousarray(p,dtype='f4').ravel())
    motion.curves.update_tag()


