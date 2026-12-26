import bpy
from mathutils import Vector
from pathlib import Path

HERE=Path(__file__).resolve().parent
for model in ("ertiga-tour-m","wagonr-taxi"):
    bpy.ops.wm.open_mainfile(filepath=str(HERE.parent/"seat-mounts-ertiga-wagonr"/model/"SeatMounts.blend"),load_ui=False)
    ertiga=model=="ertiga-tour-m"
    groups=(-.286,-.382,-.463) if ertiga else (-.230,-.360,-.470)
    lows=(.817,.381) if ertiga else (.657,.609)
    highs=(.966,.585) if ertiga else (.806,.809)
    results={}
    bpy.context.scene.frame_set(1)
    for obj in bpy.context.scene.objects:
        if obj.type!="MESH" or obj.parent:
            continue
        mesh=obj.data
        positions=[obj.matrix_world @ v.co for v in mesh.vertices]
        mesh.calc_loop_triangles()
        for tri in mesh.loop_triangles:
            points=[positions[index] for index in tri.vertices]
            for y in groups:
                if all(lows[0]<=v.x<=highs[0] and lows[1]<=v.z<=highs[1] and abs(v.y-y)<=.038 for v in points):
                    key=(y,obj.name,mesh.materials[tri.material_index].name if mesh.materials else "")
                    count,a,b=results.get(key,(0,[999]*3,[-999]*3))
                    results[key]=(count+1,[min(a[i],*(p[i] for p in points)) for i in range(3)],[max(b[i],*(p[i] for p in points)) for i in range(3)])
    print("SCAN", model, flush=True)
    for k,(n,a,b) in sorted(results.items()):
        print(k,n,tuple(round(v,4) for v in a),tuple(round(v,4) for v in b),flush=True)
    scene=bpy.context.scene
    depsgraph=bpy.context.evaluated_depsgraph_get()
    for y in groups:
        planes=(.68,.46,.521) if ertiga else (.884,.665,.81)
        for z in planes:
            origin=(.895 if ertiga else .802,y,z)
            hit,pos,n,i,obj,matrix=scene.ray_cast(depsgraph,origin,Vector((1,0,0)),distance=.65)
            print("RAY",y,z,tuple(round(v,4) for v in pos) if hit else None,obj.name if hit else None,flush=True)
        for x in ((.89,.93,.98) if ertiga else (.75,.81,.85,.90,.94)):
            for z,direction in ((.72 if ertiga else .90,1),(.385 if ertiga else .600,-1)):
                hit,pos,n,i,obj,matrix=scene.ray_cast(depsgraph,(x,y,z),Vector((0,0,direction)),distance=.4)
                print("VERTICAL",x,y,z,direction,tuple(round(v,4) for v in pos) if hit else None,obj.name if hit else None,flush=True)
