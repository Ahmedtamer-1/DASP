import sys,os,json
from pathlib import Path
S=str(Path(__file__).resolve().parent)
sys.path.insert(0,S)
from geometry import *
import portraits,hair,garments
sex,view,W_,H_,SP=sys.argv[sys.argv.index('--')+1:][:5]
out=str(Path(S).parent/'preview'/f'{sex}_{view}.png')
Path(out).parent.mkdir(exist_ok=True)
os.environ['MO']=Path(S,'W7.json' if sex=='f' else 'M.json').read_text()
r=S+'/CharMorph-Vitruvian-main'
rng=np.random.default_rng(1);A3=np.array
import bpy,math;from mathutils import Vector;from mathutils.kdtree import KDTree;from mathutils.bvhtree import BVHTree
fem=sex=='f'
M={'Gender_Female':1,'Race_White':.45,'Race_Hispanic':.35,'BodyType_Lean':.15,'Chest_Breast_Size':.4,'Waist_GluteSize':.5,'Waist_Hips_Width':.2,'Mouth_Lips_Height':.5,'Eyes_UpperLidOpenness':-.35,'Jaw_Width':-.25,'Cheeks_BoneDefinition':.4} if fem else {'Gender_Male':1,'Race_White':.7,'BodyType_Muscular':.6,'BodyType_Lean':.4,'Jaw_Definition':.4,'Shoulders_ShoulderWidth':.3,'Eyes_UpperLidOpenness':-.3}
import json,os;M.update({k:x for k,x in json.loads(os.environ.get('MO','{}')).items() if k not in('L3','ID')});RG=np.load(S+'/rig.npz')
b,v,F,uv,mi,tile=body(r,S+'/vit.npz',M);_mo=json.loads(os.environ.get('MO','{}'))
if 'ID' in _mo and Path(S,'idb.npz').exists():
    _B=np.load(S+'/idb.npz')['B'];v=v+_B[0]+sum(x*_B[1+int(k)] for k,x in _mo['ID'].items());del _B
else:
    v+=(.28 if fem else .43)*(portraits.sculpt(v,F,mi,fem)-v)
    if fem:
        X,Y,Z=v.T.copy()
        v[:,2]-=.0035*np.exp(-(X/.019)**2-((Z-1.596)/.015)**2)*np.clip((-Y-.055)/.035,0,1)
        v[:,0]*=1-.085*np.exp(-((Z-1.48)/.06)**2-(X/.10)**4)
n=len(v)
body_f=np.isin(mi,(4,5))
cover=np.zeros(n,bool)
import glob
for nm_,q_ in(*json.loads(os.environ.get('MO','{}')).get('L3',{}).items(),):
    h_=glob.glob(f'{r}/morphs/L3/{nm_}.npz')
    if h_:z=np.load(h_[0]);v[z['idx'].astype(int)]+=q_*z['delta']
    else:print('missing',nm_)
for sg in(1,-1):   # level the gaze
    q=np.unique(F[(np.isin(mi,(0,2,3)))&(v[F].mean(1)[:,0]*sg>0)]);bl=np.unique(F[(mi==3)&(v[F].mean(1)[:,0]*sg>0)]);c_=(v[bl].min(0)+v[bl].max(0))/2;g=math.radians(13 if fem else 9);K=A3([[1,0,0],[0,math.cos(g),-math.sin(g)],[0,math.sin(g),math.cos(g)]]);v[q]=c_+(v[q]-c_)@K.T
def R(ax,a):
    ax=A3(ax,float);c,s=math.cos(a),math.sin(a);K=A3([[0,-ax[2],ax[1]],[ax[2],0,-ax[0]],[-ax[1],ax[0],0]]);return np.eye(3)+s*K+(1-c)*K@K
NM=[str(q) for q in RG['names']];PA=RG['pa'];kb0=KDTree(n);[kb0.insert(p,i) for i,p in enumerate(b)];kb0.balance()
HD=A3([h+np.mean([v[i]-b[i] for _,i,_ in kb0.find_n(h,60)],0) for h in RG['h']])
rad=math.radians
def E(x=0,y=0,z=0):return R((0,0,1),rad(z))@R((0,1,0),rad(y))@R((1,0,0),rad(x))
if Path(r,'weights/mixamo.npz').exists():
    WW=weights(r,len(v));_t=np.maximum(sum(WW.values()),1e-6);WW={k:x/_t for k,x in WW.items()};w=lambda k:WW['mixamorig:'+k];n=len(v)
    POSE={'Hips':E(0,3,0),'Spine':E(0,-2,2),'Spine1':E(-1,-2,2),'Spine2':E(-2,-1,2),'Neck':E(3,1,3),'Head':E(1,2,5),
     'LeftUpLeg':E(-4,3,-4),'LeftLeg':E(8,-1,0),'LeftFoot':E(-4,-5,-6),'RightUpLeg':E(1,-8,3),'RightLeg':E(0,0,0),'RightFoot':E(-1,5,4),
     'LeftArm':E(0,34,0),'LeftForeArm':E(-5,4,0),'RightArm':E(2,-35,0),'RightForeArm':E(-3,-4,0)}
    if os.environ.get('PO')=='bend':POSE.update({'LeftUpLeg':E(-62,3,-4),'LeftLeg':E(82,0,0),'LeftFoot':E(-18,0,-4),'RightUpLeg':E(10,-6,3),'RightLeg':E(28,0,0),'RightFoot':E(-30,0,4),'LeftArm':E(14,24,0),'LeftForeArm':R((-.7,0,-.7),rad(72)),'RightArm':E(-16,-22,0),'RightForeArm':R((-.7,0,.7),rad(82)),'Spine':E(7,0,6),'Spine1':E(6,0,6),'Spine2':E(4,0,5)})
    if view=='face':POSE={k:x for k,x in POSE.items() if 'Arm' in k}
    if view!="face" and os.environ.get("PO")!="bend":POSE={"LeftArm":E(0,27 if fem else 31,0),"RightArm":E(0,-27 if fem else -31,0),"LeftForeArm":E(-4,4,0),"RightForeArm":E(-4,-4,0)}
    G_=[None]*len(NM)
    for i,nm in enumerate(NM):
        r_=POSE.get(nm.split(':')[1],np.eye(3));l=(r_,HD[i]-r_@HD[i])
        if '1' in nm[-1:] and 'Hand' in nm and 'Thumb' not in nm:r_=E(0,(7 if 'Left' in nm else -7),0);l=(r_,HD[i]-r_@HD[i])
        G_[i]=l if PA[i]<0 else (G_[PA[i]][0]@l[0],G_[PA[i]][0]@l[1]+G_[PA[i]][1])
    WM=np.stack([WW[q] for q in NM],1)
    def pose(P,wm):
        o=np.zeros_like(P)
        for i in range(len(NM)):
            k=wm[:,i]>1e-5
            if k.any():o[k]+=wm[k,i][:,None]*(P[k]@G_[i][0].T+G_[i][1])
        return o
    HG=G_[NM.index('mixamorig:Head')]
    def hp(P):return P@HG[0].T+HG[1]
    rest=v.copy();kd=KDTree(n);[kd.insert(p,i) for i,p in enumerate(rest)];kd.balance()
    def near(P):return A3([kd.find(p)[1] for p in P])
    v0=v;v=pose(v,WM);v[:,2]-=v[:,2].min()-.002;HG=(HG[0],HG[1]+[0,0,(v[0]-pose(v0[:1],WM[:1])[0])[2]]);dz=(v[0]-pose(v0[:1],WM[:1])[0])[2]
else:
    rest=v0=v
    hp=lambda p:p
    dz=0
# ---- scene
bpy.ops.wm.read_factory_settings(use_empty=True);sc=bpy.context.scene
def img(nm,a):
    a=a.astype('f4');h=a.shape[0];im=bpy.data.images.new(nm,h,h,float_buffer=True,is_data=True);im.pixels.foreach_set(np.concatenate([a,np.ones((h,h,1),'f4')],2).ravel());return im
def mat(nm,col=(1,1,1),rough=.5,**kw):
    m=bpy.data.materials.new(nm);m.use_nodes=True;p=m.node_tree.nodes['Principled BSDF'];p.inputs['Base Color'].default_value=(*col,1);p.inputs['Roughness'].default_value=rough
    for k,x in kw.items():p.inputs[k.replace('_',' ')].default_value=x
    return m,m.node_tree,p

def tx(a):
    path=Path(S,'tx4',a+'.npy')
    if path.exists():return np.load(path).astype('f4')
    path=Path(r,'textures','4K',a+'.exr')
    if path.exists():
        im=bpy.data.images.load(str(path));im.colorspace_settings.name='Non-Color'
        w=min(im.size[0],2048 if view=='face' else 1024)
        im.scale(w,w)
        arr=np.empty(w*w*4,'f4');im.pixels.foreach_get(arr)
        bpy.data.images.remove(im)
        return np.maximum(arr.reshape(w,w,4)[:,:,:3],0)
    col=(.55,.31,.21) if 'Light' in a else (.14,.055,.032) if 'Dark' in a else (.65,.59,.55) if 'Sclera' in a else (.16,.045,.04) if 'Mouth' in a else (.4,)*3
    return np.full((1,1,3),col,'f4')
SSS=dict(Subsurface_Weight=1,Subsurface_Radius=(1,.36,.18),Subsurface_Scale=.0011)
def skin(t):
    c=tx(f'Light_Skin_Color.{t}');dk=tx(f'Dark_Skin_Color.{t}');q=.07 if fem else .11;c=c**(1-q)*np.maximum(dk,1e-4)**q
    m,nt,p=mat(f'skin{t}',**SSS);p.inputs['Specular IOR Level'].default_value=.27;L=nt.links.new;N=nt.nodes.new
    def T(nm,a):
        x=N('ShaderNodeTexImage');x.image=img(nm,a);x.extension='EXTEND';L(uvn.outputs[0],x.inputs[0]);return x
    uvn=N('ShaderNodeUVMap');uvn.uv_map='uv';ci=T(f'c{t}',c);at=N('ShaderNodeAttribute');at.attribute_name='scalp';mx=N('ShaderNodeMix');mx.data_type='RGBA'
    L(at.outputs['Fac'],mx.inputs[0]);L(ci.outputs[0],mx.inputs[6]);mx.inputs[7].default_value=(.022,.014,.011,1);lt=N('ShaderNodeAttribute');lt.attribute_name='lip';m2=N('ShaderNodeMix');m2.data_type='RGBA';m2.blend_type='MULTIPLY';L(lt.outputs['Fac'],m2.inputs[0]);L(mx.outputs[2],m2.inputs[6]);m2.inputs[7].default_value=(.90,.50,.50,1)
    le=N('ShaderNodeAttribute');le.attribute_name='lid';m3=N('ShaderNodeMix');m3.data_type='RGBA';L(le.outputs['Fac'],m3.inputs[0]);L(m2.outputs[2],m3.inputs[6]);m3.inputs[7].default_value=(.03,.016,.012,1);L(m3.outputs[2],p.inputs['Base Color'])
    ro=T(f'r{t}',tx(f'Skin_Roughness.{t}'));mm=N('ShaderNodeMath');mm.operation='MULTIPLY_ADD';mm.inputs[1].default_value=.55;mm.inputs[2].default_value=.40;L(ro.outputs[0],mm.inputs[0]);lr=N('ShaderNodeAttribute');lr.attribute_name='lip';lm=N('ShaderNodeMix');lm.data_type='FLOAT';L(lr.outputs['Fac'],lm.inputs[0]);L(mm.outputs[0],lm.inputs[2]);lm.inputs[3].default_value=.22;L(lm.outputs[0],p.inputs['Roughness'])
    bp=N('ShaderNodeBump');bp.inputs['Distance'].default_value=.0048 if view=='face' else .0034;bp.inputs['Strength'].default_value=1;oc=N('ShaderNodeTexCoord')
    def noise(sc_,det=3):
        q=N('ShaderNodeTexNoise');q.inputs['Scale'].default_value=sc_;q.inputs['Detail'].default_value=det;L(oc.outputs['Object'],q.inputs['Vector']);return q.outputs[0]
    def tint(src,fac,lo,hi,amt,colr):
        g=N('ShaderNodeMapRange');g.inputs[1].default_value=lo;g.inputs[2].default_value=hi;g.inputs[4].default_value=amt;L(fac,g.inputs[0]);q=N('ShaderNodeMix');q.data_type='RGBA';q.blend_type='MULTIPLY';L(g.outputs[0],q.inputs[0]);L(src,q.inputs[6]);q.inputs[7].default_value=(*colr,1);return q.outputs[2]
    L(T(f'h{t}',tx(f'Skin_Height.{t}')+(.12 if fem else .45)*tx(f'Skin_Age_Height.{t}')).outputs[0],bp.inputs['Height'])
    vo=N('ShaderNodeTexVoronoi');vo.inputs['Scale'].default_value=1500 if view=='face' else 900;L(oc.outputs['Object'],vo.inputs['Vector']);b2=N('ShaderNodeBump');b2.inputs['Distance'].default_value=.00024 if view=='face' else .00026;b2.inputs['Strength'].default_value=.9;L(vo.outputs['Distance'],b2.inputs['Height']);L(bp.outputs[0],b2.inputs['Normal'])
    cc=tint(m3.outputs[2],noise(22),.42,.72,.30,(1,.80,.76));cc=tint(cc,noise(9),.5,.75,.4,(.88,.90,.93));cc=tint(cc,noise(230,2),.45,.8,.45,(.93,.80,.74))
    rd=N('ShaderNodeAttribute');rd.attribute_name='red';cc=tint(cc,rd.outputs['Fac'],0,1,.6,(1,.72,.66))
    fv=N('ShaderNodeTexVoronoi');fv.inputs['Scale'].default_value=210;L(oc.outputs['Object'],fv.inputs['Vector']);fa=N('ShaderNodeAttribute');fa.attribute_name='freck';fg=N('ShaderNodeMapRange');fg.inputs[1].default_value=.34;fg.inputs[2].default_value=.12;L(fv.outputs['Distance'],fg.inputs[0]);fm=N('ShaderNodeMath');fm.operation='MULTIPLY';L(fg.outputs[0],fm.inputs[0]);L(fa.outputs['Fac'],fm.inputs[1]);cc=tint(cc,fm.outputs[0],0,1,.6,(.66,.42,.32))
    mo=N('ShaderNodeTexVoronoi');mo.inputs['Scale'].default_value=11;L(oc.outputs['Object'],mo.inputs['Vector']);cc=tint(cc,mo.outputs['Distance'],.022,.010,.8,(.34,.20,.15));L(cc,p.inputs['Base Color']);L(b2.outputs[0],p.inputs['Normal']);return m
def tex(nm,f_,rough,**kw):
    m,nt,p=mat(nm,rough=rough,**kw);x=nt.nodes.new('ShaderNodeTexImage');x.image=img(nm,f_);q=nt.nodes.new('ShaderNodeUVMap');q.uv_map='uv';nt.links.new(q.outputs[0],x.inputs[0]);nt.links.new(x.outputs[0],p.inputs['Base Color']);return m
iris=tex('iris',portraits.iris_map(fem)*float(os.environ.get('IR','1.1')),.4);scl=tex('scl',np.clip(tx('Sclera_Color.1005')**.72,0,1),.12,Subsurface_Weight=.3,Subsurface_Radius=(1,.4,.3),Subsurface_Scale=.001,Coat_Weight=1.,Coat_Roughness=.02);mouth=tex('mouth',tx('Mouth_Color.1008'),.25)
pup=mat('pup',(.001,.001,.001),.3)[0]
cor=bpy.data.materials.new('cor');cor.use_nodes=True;nt=cor.node_tree;nt.nodes.clear();a=nt.nodes.new('ShaderNodeBsdfTransparent');c=nt.nodes.new('ShaderNodeBsdfGlossy');c.inputs['Roughness'].default_value=.02;fr=nt.nodes.new('ShaderNodeFresnel');fr.inputs[0].default_value=1.38;mx=nt.nodes.new('ShaderNodeMixShader');oo=nt.nodes.new('ShaderNodeOutputMaterial')
for p,q in((fr.outputs[0],mx.inputs[0]),(a.outputs[0],mx.inputs[1]),(c.outputs[0],mx.inputs[2]),(mx.outputs[0],oo.inputs[0])):nt.links.new(p,q)
mats=[skin(t) for t in(1001,1002,1003,1004)]+[iris,mouth,pup,scl,cor]
slot=np.full(len(F),-1);sk=body_f;slot[sk]=(tile[sk]-1001).astype(int);slot[mi==0]=4;slot[mi==1]=5;slot[mi==2]=6;slot[mi==3]=7
cen=v0[F].mean(1)
for sg in(1,-1):
    i=(mi==0)&(cen[:,0]*sg>0);c0=v0[F[i]].reshape(-1,3).mean(0);j=(mi==3)&(cen[:,0]*sg>0)&(np.linalg.norm((cen-c0)[:,[0,2]],axis=1)<.0068)&(cen[:,1]<c0[1]+.003);slot[j]=8
    if sg==1:eye=c0;eye0=c0;LR={}
keep=(slot>=0)&~(sk&cover[F].all(1))
def mesh(nm,V,Fc,ms,sl_=None,uv_=None,sub=1):
    me=bpy.data.meshes.new(nm);me.from_pydata(V.tolist(),[],Fc.tolist());o=bpy.data.objects.new(nm,me);sc.collection.objects.link(o)
    for m in ms:me.materials.append(m)
    if sl_ is not None:me.polygons.foreach_set('material_index',sl_.astype('i4'))
    me.polygons.foreach_set('use_smooth',np.ones(len(Fc),bool))
    if uv_ is not None:me.uv_layers.new(name='uv').uv.foreach_set('vector',(uv_%1.0).astype('f4').ravel() if 0 else uv_.astype('f4').ravel())
    if sub:s=o.modifiers.new('s','SUBSURF');s.levels=s.render_levels=sub
    return o
uvl=uv-np.floor(uv.mean(1))[:,None,:]
# ---- hair
hs=[];mel=.985
hm=bpy.data.materials.new('h');hm.use_nodes=True;nt=hm.node_tree;nt.nodes.clear();h=nt.nodes.new('ShaderNodeBsdfHairPrincipled');h.parametrization='MELANIN';h.inputs['Melanin'].default_value=mel;h.inputs['Melanin Redness'].default_value=.55;h.inputs['Roughness'].default_value=.27;h.inputs['Radial Roughness'].default_value=.30;h.inputs['Random Color'].default_value=.25;q=nt.nodes.new('ShaderNodeOutputMaterial');nt.links.new(h.outputs[0],q.inputs[0])
bv=BVHTree.FromPolygons(v0.tolist(),F[sk].tolist());fullF=F[sk]
def curves(nm,P,rad,head=True):
    cu=bpy.data.hair_curves.new(nm);cu.add_curves([len(p) for p in P]);a=np.concatenate(P);a=hp(a) if head else a;cu.attributes['position'].data.foreach_set('vector',a.astype('f4').ravel());ra=cu.attributes.get('radius') or cu.attributes.new('radius','FLOAT','POINT')
    ra.data.foreach_set('value',np.concatenate([rad*np.linspace(1,.35,len(p)) for p in P]).astype('f4'));cu.materials.append(hm);sc.collection.objects.link(bpy.data.objects.new(nm,cu))

roots=hair.hair(rest,fem,hp,eye0[2],count=int(os.getenv('STRANDS','0')) or None)
portraits.groom(v0,F,mi,fem,curves)
kr=KDTree(len(roots));[kr.insert(p,i) for i,p in enumerate(roots)];kr.balance()
sca=np.zeros(n);up=np.where(rest[:,2]>1.55)[0];sca[up]=[min(1,max(0,1.45-kr.find(rest[i])[2]/.012)) for i in up]
# lashes from the real lid rim
from eyes import opening
P=[];OP=opening(v0,F,body_f,mi==3,eye0,.0005)
def rim(c,f):
    x=OP[:,0];x=x[0]+f*(x[-1]-x[0]);return A3([np.interp(x,OP[:,0],np.convolve(np.pad(OP[:,k],3,'edge'),np.ones(7)/7,'valid')) for k in c])
for sg in (1,-1):
    for upper,num,length in [(True,155,.0071 if fem else .0056),(False,64,.0038)]:
        for f in (np.arange(num)+rng.random(num))/num*.88+.085:
            root=rim((1,2,3) if upper else (4,5,6),f)
            root[2]+=(.00048 if upper else -.00038)+rng.normal(0,.00014)
            hit=bv.ray_cast(Vector((root[0],-.24,root[2])),Vector((0,1,0)))[0]
            if hit is not None and hit[1]<eye0[1]+.010:root=np.array(hit)
            root[1]-=.00015
            t=np.linspace(0,1,8)[:,None]
            clump=round(f*29)/29
            span=length*(.32+.67*np.sin(np.pi*f**1.75)**.65)*rng.uniform(.76,1.12)
            sx=(f-.34)*1.65+(clump-f)*13+rng.normal(0,.055)
            P.append((root+span*np.hstack([sx*t,-t+.32*t*t,
                (-.04*t+.66*t*t if upper else -.63*t+.09*t*t)+rng.normal(0,.066)*t]))*[sg,1,1])
curves('lash',P,.000052 if fem else .000038)

# ---- meshes
o=mesh('body',v,F[keep],mats,slot[keep],uvl[keep],1);
used=np.arange(n);LP=RG['lip']*(.42 if fem else .30);lid=np.zeros(n)
_r=A3([rim((1,2,3),f) for f in np.linspace(0,1,40)])
_k=KDTree(80);[_k.insert(p*[sg,1,1],i+40*(sg<0)) for sg in(1,-1) for i,p in enumerate(_r)];_k.balance()
_f=np.where((v0[:,2]>eye0[2]-.03)&(v0[:,2]<eye0[2]+.03)&(v0[:,1]<0))[0];lid[_f]=[math.exp(-(_k.find(v0[i])[2]/.00165)**2) for i in _f]
lid=np.clip(lid,0,1)*(.92 if fem else .24)
red=np.zeros(n)
for j,r_ in(('LeftLeg',.055),('RightLeg',.055),('LeftForeArm',.04),('RightForeArm',.04),('LeftHandMiddle1',.05),('RightHandMiddle1',.05),('LeftToeBase',.06),('RightToeBase',.06)):red+=np.exp(-(np.linalg.norm(v0-HD[NM.index('mixamorig:'+j)],axis=1)/r_)**4)
red+=.8*np.exp(-(np.linalg.norm(v0-[0,-.10,eye0[2]-.045],axis=1)/.022)**2)+.7*np.exp(-(np.hypot(abs(v0[:,0])-.045,v0[:,2]-eye0[2]+.04)/.022)**2)*(v0[:,1]<0);red=np.clip(red,0,1)*(1 if view=='face' else .45)
for nm_,ar_ in(('red',red),('freck',np.clip(float(os.environ.get('FR','.55'))*np.exp(-(np.hypot(v0[:,0]*.55,v0[:,2]-eye0[2]+.028)/.017)**2)*(v0[:,1]<-.03),0,1)),('lip',LP),('lid',lid)):q=o.data.attributes.new(nm_,'FLOAT','POINT');q.data.foreach_set('value',ar_.astype('f4'))
at=o.data.attributes.new('scalp','FLOAT','POINT');at.data.foreach_set('value',(sca*(.96 if fem else .85)).astype('f4'))

base=bpy.data.collections.new('01 | Base layer')
sc.collection.children.link(base)
outer=bpy.data.collections.new('02 | Outerwear')
sc.collection.children.link(outer)
layers=[]
pieces=garments.garments(rest,fem)
if fem:
    from tailored import briefs
    cut,idx,pattern=briefs(rest,tri(F[body_f]))
    binding=garments._rim(cut,idx,.00094,False)
    pieces.append(("Brief binding",*binding,"#19181a"))
for name,pts,faces,color in pieces:
    col=tuple((i/255)**2.2 for i in bytes.fromhex(color[1:]))
    uv_cloth=None
    if fem:
        if name in ('Leg and waist binding','Elastic waistband'):continue
        if name=='High leg briefs':
            from tailored import briefs
            pts,faces,uv_cloth=cut,idx,pattern
            name='Wolgade | Briefs'
        col=(.023,.022,.026) if name in ('Scoop top','Wolgade | Briefs') else (.008,.007,.009)
    m,tree,bs=mat(name,col,.64,Sheen_Weight=.22)
    nodes=tree.nodes;connect=tree.links.new
    tc=nodes.new('ShaderNodeTexCoord')
    wave=nodes.new('ShaderNodeTexWave');wave.inputs['Scale'].default_value=92 if fem else 175
    connect(tc.outputs['Object'],wave.inputs[0])
    bump=nodes.new('ShaderNodeBump');bump.inputs['Distance'].default_value=.00014;bump.inputs['Strength'].default_value=.45
    connect(wave.outputs[0],bump.inputs['Height']);connect(bump.outputs[0],bs.inputs['Normal'])
    if 'WM' in globals():
        nn=[kd.find_n(p,5) for p in pts]
        ids=np.array([[i for _,i,_ in row] for row in nn])
        inv=np.array([[1/(d*d+.000012) for _,_,d in row] for row in nn])
        gw=(WM[ids]*(inv/inv.sum(1,keepdims=True))[:,:,None]).sum(1)
        pts=pose(pts,gw)+[0,0,dz]
    if fem:
        bs.inputs['Sheen Weight'].default_value=.1
        bs.inputs['Roughness'].default_value=.71
        noise=nodes.new('ShaderNodeTexNoise');noise.inputs['Scale'].default_value=860
        connect(tc.outputs['Object'],noise.inputs[0])
        mix=nodes.new('ShaderNodeMixRGB');mix.blend_type='MULTIPLY';mix.inputs[0].default_value=.52
        connect(noise.outputs[0],mix.inputs[1]);connect(wave.outputs[0],mix.inputs[2])
        connect(mix.outputs[0],bump.inputs['Height'])
        bump.inputs['Distance'].default_value=.00055
        if uv_cloth is not None:
            img_node=nodes.new('ShaderNodeTexImage')
            img_node.image=bpy.data.images.load(str(next(Path(S).glob('clothes/*panties*/*bump.png'))))
            img_node.image.colorspace_settings.name='Non-Color';img_node.image.pack()
            b2=nodes.new('ShaderNodeBump');b2.inputs['Distance'].default_value=.00082;b2.inputs['Strength'].default_value=.68
            connect(img_node.outputs[0],b2.inputs['Height']);connect(bump.outputs[0],b2.inputs['Normal'])
            connect(b2.outputs[0],bs.inputs['Normal'])
    layers.append((pts,faces,col))
    garment=mesh(name,pts,faces,[m],uv_=uv_cloth,sub=int(uv_cloth is not None or name=="Brief binding"))
    base.objects.link(garment);sc.collection.objects.unlink(garment)
# ---- light / camera
def area(loc,e,size,col,tgt):
    l=bpy.data.lights.new('l','AREA');l.energy=e;l.size=size;l.color=col;x=bpy.data.objects.new('l',l);x.location=loc;sc.collection.objects.link(x);x.rotation_euler=(Vector(tgt)-x.location).to_track_quat('-Z','Y').to_euler()
ca=bpy.data.cameras.new('c');co=bpy.data.objects.new('c',ca);sc.collection.objects.link(co);sc.camera=co
def cam(loc,tgt,lens):co.location=loc;ca.lens=lens;co.rotation_euler=(Vector(tgt)-co.location).to_track_quat('-Z','Y').to_euler()
e=hp(eye0[None])[0][2]
yaw=dict(front=4,face=0,side=84,back=176,q=42)[view];ya=math.radians(yaw);cd=A3([math.sin(ya),-math.cos(ya),0]);rt_=A3([math.cos(ya),math.sin(ya),0]);up3=A3([0,0,1.])
if view=='face':
    c0=A3([0,.01,e-.03]);area(c0+cd*1.1-rt_*(.45 if fem else 1.)+up3*(.7 if fem else .62),24,(.6 if fem else .38),(1,.965,.93),c0);area(c0+cd*1.1+rt_*1.3,3.6,1.0,(.98,.99,1),c0);area(c0-cd*1.+rt_*.7+up3*.5,7,.8,(1,.98,.95),c0);cam(c0+cd*1.13+up3*.080,c0,102)
else:
    c0=A3([0,.03,.90]);area(c0+cd*3-rt_*3.1+up3*2.1,300,.8,(1,.97,.94),c0);area(c0+cd*2.6+rt_*2.8+up3*.5,16,1.6,(.94,.97,1),c0);area(c0-cd*2.4+rt_*1.6+up3*1.9,60,1.6,(1,1,1),c0+up3*.3);cam(c0+cd*5.6+up3*.12,c0-up3*.012,100)
    m,_,_=mat('fl',(.74,.74,.74),.9);pr=[(5,0),(-2.5,0)]+[(-2.5-1.5*math.sin(t),1.5-1.5*math.cos(t)) for t in np.linspace(0,math.pi/2,14)[1:]]+[(-4,7)]
    V=A3([cd*q+rt_*x_+up3*z_ for q,z_ in pr for x_ in(-7,7)]);mesh('floor',V,A3([[2*i,2*i+1,2*i+3,2*i+2] for i in range(len(pr)-1)]),[m],sub=0)
if os.getenv('FIT'):
    mid=A3([0,.025,1.107]);cam(mid+cd*2.10,mid,100)
wd=bpy.data.worlds.new('w');sc.world=wd;wd.use_nodes=True;bg=wd.node_tree.nodes['Background'];bg.inputs[0].default_value=(.80,.80,.80,1);bg.inputs[1].default_value=.20 if view!='face' else .17
nt=wd.node_tree;lp=nt.nodes.new('ShaderNodeLightPath');b3=nt.nodes.new('ShaderNodeBackground');b3.inputs[0].default_value=(.9,.9,.9,1);b3.inputs[1].default_value=1.1;mx=nt.nodes.new('ShaderNodeMixShader');nt.links.new(lp.outputs['Is Camera Ray'],mx.inputs[0]);nt.links.new(bg.outputs[0],mx.inputs[1]);nt.links.new(b3.outputs[0],mx.inputs[2]);nt.links.new(mx.outputs[0],nt.nodes['World Output'].inputs[0])
sc.render.engine='CYCLES';sc.cycles.samples=int(SP);sc.cycles.use_denoising=True;sc.cycles.transparent_max_bounces=12;sc.render.threads_mode='FIXED';sc.render.threads=int(os.environ.get("TH","4"));sc.render.resolution_x=int(W_);sc.render.resolution_y=int(H_);sc.view_settings.view_transform='AgX';sc.view_settings.look='AgX - High Contrast';sc.view_settings.exposure=(.4 if view=='face' else .0);sc.render.filepath=out;

sc.render.resolution_percentage=100
sc.cycles.max_bounces=5
try:
    pref=bpy.context.preferences.addons['cycles'].preferences
    pref.compute_device_type='OPTIX'
    pref.get_devices()
    for dev in pref.devices:dev.use=dev.type=='OPTIX'
    if any(d.use for d in pref.devices):sc.cycles.device='GPU'
except Exception: pass
if os.environ.get("BAKE"):
    import bake
    bake.write(globals())
if os.environ.get('SAVE'):
    for im in bpy.data.images:
        if im.source=='GENERATED': im.pack()
    bpy.ops.wm.save_as_mainfile(filepath=out[:-4]+'.blend',compress=True)
bpy.ops.render.render(write_still=True)








