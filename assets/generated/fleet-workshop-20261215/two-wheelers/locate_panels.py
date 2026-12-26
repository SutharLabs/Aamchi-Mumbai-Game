import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent))
from inspect_fleet import *
pixels={
 ACTIVA:[(245,266),(246,252),(556,237),(551,254),(393,271),(381,267),(320,192),(405,178)],
 IDS[0]:[(364,378),(408,375),(425,365),(450,375),(365,348),(428,393),(576,433),(220,440)],
 IDS[1]:[(400,324),(401,342),(400,355),(396,375),(477,384),(318,378),(401,305)],
 IDS[2]:[(402,320),(400,286),(320,308),(484,311),(402,345),(400,351),(401,264),(158,381),(153,364),(159,352),(674,367),(689,384),(699,367)],
 IDS[3]:[(459,447),(566,414),(382,451),(439,489),(399,473)],
}
for tag in (sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else pixels):
 points=pixels[tag]
 bpy.ops.wm.read_factory_settings(use_empty=True)
 out=assemble(tag)
 s=scene_for_review()
 cam=s.camera
 cam.location=(-.28,.03,1.77)
 cam.rotation_euler=(Vector((.23 if tag==ACTIVA else .52,0,1.04))-cam.location).to_track_quat("-Z","Y").to_euler()
 cam.data.ortho_scale=1.02
 bpy.context.view_layer.update()
 print(tag)
 for x,y in points:
  local=Vector(((x/800-.5)*1.02,(.5-y/560)*1.02*560/800,-.001))
  m=cam.matrix_world
  direction=m.to_quaternion()@Vector((0,0,-1))
  got, co, norm, idx, obj, mat=s.ray_cast(bpy.context.evaluated_depsgraph_get(),m@local,direction)
  if got:
   print(x,y,obj.name,[round(v,4) for v in co],[round(v,3) for v in norm], "material", obj.data.polygons[idx].material_index)
  else: print(x,y,"miss")
 if tag==ACTIVA:
  for ob in bpy.data.objects:
   if ob.type=="ARMATURE": print(ob.name, [(x.name,x.matrix.to_translation()[:]) for x in ob.pose.bones])
