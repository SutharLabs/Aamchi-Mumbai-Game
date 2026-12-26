"""Fit seat mounts to the actual interior floor and keep moving seat parts constrained."""
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

from mechanisms import attach, new_pivot, swing, translate
from workshop_parts import box, spindle


def surface(obj):
    world = [obj.matrix_world @ v.co for v in obj.data.vertices]
    return BVHTree.FromPolygons(world, [tuple(f.vertices) for f in obj.data.polygons])


def vertical_hit(meshes, x, y, z, direction):
    hits = [mesh.ray_cast(Vector((x,y,z)),Vector((0,0,direction)))[0] for mesh in meshes]
    heights = [hit.z for hit in hits if hit is not None]
    if not heights:
        raise ValueError(f"No support plane at ({x}, {y}, {z})")
    return max(heights) if direction < 0 else min(heights)


def column(name, x, y, foot, crown, mats, collection, width=.044, depth=.057):
    box(name+" floor mounting plate",(x,y,foot+.002),(depth+.033,width+.027,.014),
        .004,mats["steel"],collection)
    box(name+" pressed riser",(x,y,(foot+crown)/2),(depth,width,crown-foot+.008),
        .007,mats["steel"],collection)
    for offset in (-1,1):
        spindle(name+" mounting bolt",(x+offset*(depth*.5+.007),y,foot+.012),
                .006,.007,mats["chromed"],collection,axis="Z")


def thar_seats(collection, mats):
    floor = surface(bpy.data.objects["Thar continuous rubber floor and raised cargo deck"])
    clips, stations = [], []
    for side, y in (("left",.409),("right",-.409)):
        prefix = "Thar front "+side+" | "
        for part in list(bpy.context.scene.objects):
            if part.name.startswith(prefix) and ("steel seat runner" in part.name or "formed rail mount" in part.name):
                bpy.data.objects.remove(part,do_unlink=True)
        slide = new_pivot(f"Thar {side} slider assembly",(-.345,y,.578),collection)
        cushion = slide if side == "left" else new_pivot("Thar right driver seat adjustment rails",
                                                        (-.345,y,.641),collection,slide)
        hinge = new_pivot("Thar left co-driver backrest hinge",(-.543,y,.747),collection,slide) if side=="left" else cushion
        for part in list(bpy.context.scene.objects):
            if not part.name.startswith(prefix) or "buckle" in part.name:
                continue
            folds = any(word in part.name for word in ("tapered back","woven back","headrest"))
            attach(part,hinge if folds else cushion)
        for lane in (y-.127,y+.127):
            mount_tag=f"Thar {side} front rail {lane:+.3f}"
            for x in (-.405,-.16):
                foot=vertical_hit([floor],x,lane,.654,-1)
                column(mount_tag,x,lane,foot,.564,mats,collection)
                stations.append({"name":mount_tag,"xy_m":[x,lane],"floor_m":foot,"fixed_rail_top_m":.577})
            box(mount_tag+" fixed floor track",(-.292,lane,.566),(.53,.043,.025),
                .005,mats["steel"],collection)
            carriage=box(mount_tag+" nested moving carriage",(-.346,lane,.582),(.29,.037,.021),
                        .005,mats["vinyl"],collection)
            attach(carriage,slide)
            for x in (-.432,-.242):
                lower=box(mount_tag+" lower riser sleeve",(x,lane,.613),(.047,.042,.065),
                          .005,mats["steel"],collection)
                upper=box(mount_tag+" upper seat-pan post",(x,lane,.644),(.033,.031,.061),
                          .005,mats["steel"],collection)
                attach(lower,slide)
                attach(upper,cushion)
            pan=box(mount_tag+" seat-pan crossmember",(-.345,lane,.667),(.300,.048,.022),
                    .006,mats["vinyl"],collection)
            attach(pan,cushion)
        if side=="left":
            fold="Left co-driver tip and slide"
            swing(hinge,fold,(0,1,0),[(1,0),(23,34),(86,34),(106,0)])
            translate(slide,fold,[(1,(0,0,0)),(23,(0,0,0)),(45,(.142,0,0)),(65,(.142,0,0)),
                                   (86,(0,0,0)),(106,(0,0,0))])
            release=box("Thar co-driver release handle",(-.642,.555,1.111),(.029,.034,.079),.009,
                        mats["vinyl"],collection)
            attach(release,hinge)
            clips.append(fold)
        else:
            adjust="Driver seat slide and height"
            translate(slide,adjust,[(1,(0,0,0)),(24,(.095,0,0)),(65,(.095,0,0)),(86,(0,0,0)),(107,(0,0,0))])
            translate(cushion,adjust,[(1,(0,0,0)),(24,(0,0,0)),(45,(0,0,.028)),(86,(0,0,.028)),(107,(0,0,0))])
            clips.append(adjust)
    for side,y in (("left",.269),("right",-.269)):
        for lane in (y-.127,y+.127):
            mount_tag=f"Thar {side} rear rail {lane:+.3f}"
            for x in (-1.277,-1.06):
                foot=vertical_hit([floor],x,lane,.748,-1)
                column(mount_tag,x,lane,foot,.778,mats,collection)
                stations.append({"name":mount_tag,"xy_m":[x,lane],"floor_m":foot,"seat_contact_m":.778})
            box(mount_tag+" seat-pan runner",(-1.165,lane,.768),(.335,.052,.025),
                .006,mats["steel"],collection)
    return clips, stations


def nano_seats(collection, mats):
    carpet = surface(bpy.data.objects["Body section - carpet"])
    deck = surface(bpy.data.objects["Body section - Nano LX sand polypropylene"])
    bench = surface(bpy.data.objects["Nano rear full-width cushion"])
    for y in (-.322,.329):
        # The source upholstery is open underneath. Close it with a pan
        # below the visible cushion so the mounting tabs cannot pierce the cloth.
        box("Nano formed front seat underpan",(.142,y,.564),(.423,.377,.023),.010,
            mats["vinyl"],collection)
    stations = []
    for y in (-.431,-.214,.220,.437):
        name=f"Nano front floor rail {y:+.3f}"
        for x in (.051,.252):
            foot = vertical_hit([carpet],x,y,.543,-1)
            column(name,x,y,foot,.566,mats,collection,width=.032)
            top = .577
            box(name+" cushion mounting tab",(x,y,(.563+top)/2),
                (.046,.035,top-.563),.003,mats["steel"],collection)
            stations.append({"name":name,"xy_m":[x,y],"floor_m":foot,"seat_contact_m":top})
        box(name+" stamped seat rail",(.098,y,.566),(.433,.038,.026),.005,mats["steel"],collection)
        box(name+" upper slider carrier",(.088,y,.568),(.315,.036,.019),.004,mats["vinyl"],collection)
    for y in (-.325,.325):
        name=f"Nano rear bench bracket {y:+.3f}"
        for x in (-.722,-.579):
            foot=vertical_hit([carpet,deck],x,y,.608,-1)
            seat=vertical_hit([bench],x,y,.609,1)
            column(name,x,y,foot,seat+.012,mats,collection,width=.039,depth=.050)
            stations.append({"name":name,"xy_m":[x,y],"floor_m":foot,"seat_contact_m":seat+.012})
        box(name+" longitudinal brace",(-.651,y,.610),(.235,.044,.031),.005,mats["steel"],collection)
    return stations

