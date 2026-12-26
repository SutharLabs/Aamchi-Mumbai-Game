from pathlib import Path
import bpy

PATH=Path(__file__).resolve().parent.parent/"pedals-ertiga-wagonr"/"reference-fitment"/"wagonr-taxi"/"Pedals.blend"
bpy.ops.wm.open_mainfile(filepath=str(PATH),load_ui=False)
bpy.context.scene.frame_set(1)
for section,links in {
    "Body section - Hatchback_Finish_10":(3039,2965,2961,2957,3025),
    "Body section - Hatchback_Finish_06":(845,849,853,875,946,777,769),
    "Body section - Hatchback_Finish_07":(2741,9731,9617),
    "DoorFrontRight | Body section - Hatchback_Finish_10":(28,31),
    "DoorFrontRight | Body section - Hatchback_Finish_03":(39,),
    "DoorFrontRight | Body section - Hatchback_Finish_06":(210,212,214,215,229),
    "DoorFrontRight | Body section - Hatchback_Finish_07":(113,816,814,819),
}.items():
    obj=bpy.data.objects.get(section)
    print("FACES",section,flush=True)
    if obj:
        for index in links:
            if index<len(obj.data.polygons):
                face=obj.data.polygons[index]
                pts=[obj.matrix_world@obj.data.vertices[i].co for i in face.vertices]
                print(index,round(face.area,6),[tuple(round(v,4) for v in p) for p in pts],flush=True)
