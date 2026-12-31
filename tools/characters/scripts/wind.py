"""Run in the Blender Text Editor after opening either DASP scene."""
import bpy,sys,numpy as np,os
from pathlib import Path
root=Path(bpy.data.filepath).parent.parent/'scripts'
sys.path.insert(0,str(root))
import hair
scene=bpy.context.scene
ob=next(o for o in scene.objects if o.type=='CURVES' and o.name.startswith(('Ink','Umber')))
v=np.empty(len(scene.objects['body'].data.vertices)*3,'f4')
scene.objects['body'].data.vertices.foreach_get('co',v)
v=v.reshape(-1,3)
female=ob.name.startswith('Ink')
sim=hair.GuideMotion(hair.guides(v,female,n=720),hair.head_fit(v))
sim.count=18000
sim.transform=None
full=ob.data
full.use_fake_user=True
live=bpy.data.hair_curves.new('Motion preview')
live.add_curves([24]*sim.count)
live.materials.append(full.materials[0])
live.attributes.new('radius','FLOAT','POINT').data.foreach_set('value',np.tile(np.linspace(.000084,.000012,24,dtype='f4'),sim.count))
sim.curves=live
ob.data=live
def dasp_wind(sc,*args):
    t=sc.frame_current/sc.render.fps
    if sc.frame_current<=1:
        sim.p[:]=sim.rest
        sim.prev[:]=sim.rest
    hair.advance(sim,1/sc.render.fps,wind=(2.4*np.sin(t*4),.6,0))
hooks=bpy.app.handlers.frame_change_pre
for old in list(hooks):
    if old.__name__=='dasp_wind':hooks.remove(old)
hooks.append(dasp_wind)
dasp_wind(scene)
scene.frame_end=120
