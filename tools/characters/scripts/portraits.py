"""Vitruvian head presets. Coordinates are metres in unposed Z-up space."""
import numpy as np
from pathlib import Path

def _ramp(x, lo, hi):
    u = np.clip((x-lo)/(hi-lo), 0, 1)
    return u*u*(3-2*u)

def sculpt(v, F, mi, fem):
    """Neutral-mesh alternative to the L2 presets. Do not stack with W7 or M."""
    result = np.array(v, dtype=float, copy=True)
    head = (v[:,2] > 1.505) & (np.abs(v[:,0]) < .1) & (v[:,1] < .045)
    # Keep teeth, tongue and gums rigid as the lips change shape.
    oral = np.unique(F[mi==1])
    head[np.setdiff1d(oral,np.unique(F[mi==4]))] = False
    x,y,z = (v[head].astype(float)*1000).T
    X = abs(x)
    fall = _ramp(z,1505,1524) * _ramp(y,45,4)
    def region(a,b,c,d):
        return np.exp(-((X-a)/c)**2-((z-b)/d)**2)
    # Broad jaw planes meet a softer chin, with a subtle hollow under each cheek.
    jaw = region(48,1550,30,26)
    chin = region(0,1533,28,18)
    cheek = region(44,1607,23,15)
    hollow = region(48,1576,18,18)
    bridge = region(0,1616,10,24)
    ala = region(14,1595,11,10)
    tip = region(0,1600,13,14)
    lips = region(0,1564,24,10)
    orbit = region(33,1634,18,12)
    ridge = region(27,1652,29,9)
    dx = np.tanh(x/7)*((-2.5 if fem else 4.1)*jaw + (1.5 if fem else 3.6)*cheek
                     - (1.8 if fem else 4.6)*hollow - (2.3 if fem else 1.2)*ala)
    dx += x*((.055 if fem else .071)*lips + (-.045 if fem else .14)*chin)
    dy = ((-2.5 if fem else -4)*chin - 2.2*cheek + (1 if fem else 2.4)*hollow
          + (3.6 if fem else -.7)*tip + (2.1 if fem else -.9)*bridge
          - (1.8 if fem else -.55)*lips - (.25 if fem else 3.2)*ridge)
    # Warp eye components together to keep the cornea and lid sealed.
    dz = (z-1564)*lips*(.18 if fem else -.12) + (.4 if fem else -1.6)*tip
    dz += orbit*((X-33)*(.128 if fem else .068) - (z-1634)*(.04 if fem else .2))
    dz += (3.0 if fem else -.7)*chin - (.1 if fem else 1.5)*ridge
    dz += (1.9 if fem else .7)*region(0,1565,31,16) - (1.6 if fem else 2.8)*ala
    dy -= (1.1 if fem else 2.6)*region(29,1537,24,16)
    result[head] += np.column_stack([dx,dy,dz]) * fall[:,None] / 1000
    return result

def iris_color(rgb, fem):
    """Keep scan fibres and dark limbal ring. Values are scene-linear RGB."""
    y = rgb[...,:3] @ np.array([.213,.715,.072], dtype='f4')
    tint = np.array([.93,1.27,1.18] if fem else [1.05,.73,.56], dtype='f4')
    return np.clip(rgb[...,:3]*.18 + y[...,None]*tint*(1.64 if fem else .81),0,1)

def _brows(v, skin, center, fem, rng):
    # Intersect each point of each brow with the forehead in the XZ plane.
    # Surface following prevents the tails from sticking straight out at the temples.
    import mathutils.bvhtree
    tree = mathutils.bvhtree.BVHTree.FromPolygons(v.tolist(),skin.tolist())
    paths = []
    for sign in (-1,1):
        cx,cy,cz = center[sign]*1000
        n = 940 if fem else 900
        u = rng.uniform(0,1,n)
        width = np.interp(u,[0,.11,.49,.74,1],[.55,1,.91,.64,.07])
        lift = np.interp(u,[0,.18,.48,.68,.84,1],[0,.75,2.5,2.95,1.45,-2.7])
        offset = np.clip(rng.normal(0,.61,n),-1.35,1.35)*width*(4.35 if fem else 4.75)
        height = cz+(16 if fem else 13.9)+lift+offset+.32*sign
        x = abs(cx)-22+u*45 + rng.normal(0,1.35,n)
        # Upright near the nose, crossing towards the arch, brushing down at the tail.
        angle = np.interp(u,[0,.12,.42,.71,1],[1.42,.85,.3,.01,-.68])
        angle += rng.normal(0,.18,n)-offset*.105
        span = rng.uniform(3,6.4,n)*(1-.38*u**4)
        t = np.linspace(0,1,6)
        for i in range(n):
            path=[]
            for a in t:
                sx = sign*(x[i] + span[i]*a*np.cos(angle[i]-.21*a))
                sz = height[i] + span[i]*a*np.sin(angle[i]-.26*a)
                p,_,_,_ = tree.ray_cast((sx*.001,-.24,sz*.001),(0,1,0))
                if p is None or p[1] > cy*.001+.024:
                    break
                path.append([sx*.001,p[1]-.00012-.00059*a*(2-a),sz*.001])
            if len(path)==len(t):
                paths.append(np.array(path))
    return paths

def _stubble(v,skin,eye_z,rng):
    # The handoff's BeardShadowMask is essentially zero. Use the authored lip
    # mask and sample triangles by area to avoid concentrations at dense loops.
    with np.load(Path(__file__).with_name('rig.npz')) as rig:
        lip = rig['lip']
    mouth = v[lip>.2]
    lip_z = np.mean(mouth[:,2])
    lip_w = abs(mouth[:,0]).max()
    lip_top = mouth[:,2].max()
    faces = skin[lip[skin].max(axis=1)<.025]
    T = np.vstack((faces[:,[0,1,2]],faces[:,[0,2,3]]))
    a,b,c = v[T].transpose(1,0,2)
    normal = np.cross(b-a,c-a)
    area = np.linalg.norm(normal,axis=1)
    normal /= np.maximum(1e-14,area[:,None])
    x,y,z = ((a+b+c)/3).T
    X = abs(x)
    cutoff = lip_z + .007 + .060*_ramp(X,.027,.071)
    jaw = _ramp(cutoff-z,-.005,.010)*_ramp(z-lip_z,-.060,-.030)
    jaw *= _ramp(y,.020,-.012)*_ramp(X,.079,.063)
    jaw *= 1-.78*_ramp(z-lip_z,-.024,.002)*_ramp(X,.032,.018)
    moustache = _ramp(z-lip_top,-.002,.003)*_ramp(z-lip_top,.012,.007)
    moustache *= _ramp(X,lip_w+.002,lip_w-.009)*_ramp(y,-.055,-.071)
    moustache *= 1-.58*np.exp(-(x/.004)**2)
    weight = (jaw + 1.7*moustache)*area*(z<eye_z-.004)*(normal[:,1]<.4)
    if weight.sum()<=0:
        return []
    idx = rng.choice(len(weight),9000,p=weight/weight.sum())
    p = np.einsum('ij,ijk->ik',rng.dirichlet([1,1,1],len(idx)),v[T[idx]])
    n = normal[idx]
    d = rng.normal(0,.23,p.shape)
    d[:,2] -= 1
    d[:,0] += np.sign(p[:,0])*.38
    d -= (d*n).sum(1)[:,None]*n
    d /= np.maximum(1e-8,np.linalg.norm(d,axis=1)[:,None])
    t = np.linspace(0,1,4)[None,:,None]
    length = rng.uniform(.00042,.00152,(len(idx),1,1))
    return p[:,None,:] + length*(t*d[:,None,:]+(.88*t-.39*t*t)*n[:,None,:])

def groom(v0,F,mi,fem,curves):
    """Emit tapered brow and beard fibres through rend5's head-space callback."""
    rng = np.random.default_rng(2703)
    skin = F[mi==4]
    iris = v0[F[mi==0]].mean(axis=1)
    center = {s:iris[iris[:,0]*s>0].mean(axis=0) for s in (-1,1)}
    brow = _brows(v0,skin,center,fem,rng)
    if len(brow):
        curves('brow',brow,.000043 if fem else .000040)
    if not fem:
        beard = _stubble(v0,skin,center[1][2],rng)
        if len(beard):
            curves('stub',beard,.000037)



def iris_map(fem, size=512):
    """Linear RGB for Vitruvian's original 1007 UDIM, in Blender pixel order."""
    grid = (np.arange(size,dtype='f4')+.5)/size - .5
    x,y = np.meshgrid(grid,grid)
    # Measured UV radii of the pupil boundary and outer iris are .117 and .351.
    r = np.hypot(x,y)
    a = np.arctan2(y,x)
    rng = np.random.default_rng(106 if fem else 107)
    def band(n,drift):
        values = rng.normal(size=n)
        pos = (a+drift)*n/(2*np.pi)
        low = np.floor(pos).astype(int)
        u = pos-low
        return values[low%n]*(1-u)+values[(low+1)%n]*u
    curl = .015*np.sin(a*13+r*26)+.011*np.sin(a*31-r*44)
    spokes = band(165,curl)+.59*band(500,curl*.65)+.62*band(70,curl)
    ridge = .193 + .012*band(65,curl*.13)
    rings = np.cos(254*r + 1.2*np.sin(a*9)+.1*spokes)
    fibres = np.clip(1+.185*spokes+.087*rings,.25,1.85)
    outer = np.array([.118,.179,.16] if fem else [.085,.047,.030])
    inner = np.array([.206,.143,.068] if fem else [.137,.064,.027])
    tint = _ramp(r-ridge,-.044,.037)[...,None]
    base = (inner*(1-tint)+outer*tint)*fibres[...,None]
    rim = _ramp(r,.116,.148)*_ramp(r,.374,.306)
    return (base*rim[...,None]+.009).astype('f4')



