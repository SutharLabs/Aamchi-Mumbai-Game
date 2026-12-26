import bpy, json
from pathlib import Path
from mathutils import Vector
root=Path.cwd()/'assets/generated'
variants={
    'v1': (root/'mumbai-bajaj-re-v001/RickshawDriving.glb',['Rickshaw_Finish_'] ),
    'v2': (root/'mumbai-bajaj-re-v002/MumbaiBajajRE_v2.glb',['Dashboard','dashboard','meter','Front windshield','Rear bench','Safety','Doorway','headlamp','Headlamp','Steering'] ),
    'bhushan': (root/'licensed-ranwar-vehicles/bhushan-rickshaw/Body.glb', ['Material'] ),
    'cargo': (root/'mumbai-cargo-rickshaw-v001/CargoRickshaw.blend', ['cab','Cab','dashboard','Dashboard','windshield','Windscreen','Wiper','tray','Tray','latch','Latch','rack','Rack','bench','seat','Seat','steering','Steering','handlebar','Handlebar','floor','Floor','Wheel'])
}
rows={}
for name,(asset, filters) in variants.items():
 bpy.ops.wm.read_factory_settings(use_empty=True)
 if asset.suffix=='.blend':
  bpy.ops.wm.open_mainfile(filepath=str(asset))
 else: bpy.ops.import_scene.gltf(filepath=str(asset))
 bpy.context.view_layer.update()
 meshes=[o for o in bpy.context.scene.objects if o.type=='MESH']
 pts=[o.matrix_world@Vector(c) for o in meshes for c in o.bound_box]
 fmt=lambda p: [round(n,3) for n in p]
 bounds=lambda points: [fmt(min(p[a] for p in points) for a in range(3)),fmt(max(p[a] for p in points) for a in range(3))]
 rows[name]={'bounds':bounds(pts),'meshes':len(meshes),'parts':{},'slot_bounds':{}}
 for o in meshes:
  if any(k in o.name for k in filters):
   rows[name]['parts'][o.name]=[bounds([o.matrix_world@Vector(c) for c in o.bound_box]),o.parent.name if o.parent else None]
  if len(meshes)<5:
   groups={}
   for f in o.data.polygons:
    if f.material_index<len(o.material_slots):
     groups.setdefault(o.material_slots[f.material_index].material.name,set()).update(f.vertices)
   for m,idx in groups.items():rows[name]['slot_bounds'][m]=bounds([o.matrix_world@o.data.vertices[j].co for j in idx])
(root/'fleet-workshop-20261215/three-wheelers/inventory.json').write_text(json.dumps(rows,indent=2))
