"""Check the motion written to the binary GLBs independently of Blender."""
from bisect import bisect_left
import hashlib
import json
import math
from pathlib import Path
import struct


class GlbMotion:
    def __init__(self, path):
        raw = path.read_bytes()
        magic, version, total, json_size, json_chunk = struct.unpack_from("<4sIII4s", raw)
        if (magic, version, total, json_chunk) != (b"glTF", 2, len(raw), b"JSON"):
            raise ValueError(f"Invalid GLB header in {path}")
        self.document = json.loads(raw[20:20 + json_size])
        size, tag = struct.unpack_from("<I4s", raw, 20 + json_size)
        if tag != b"BIN\x00" or 28 + json_size + size != total:
            raise ValueError(f"Invalid GLB buffer in {path}")
        self.buffer = memoryview(raw)[28 + json_size:]
        self.digest = hashlib.sha256(raw).hexdigest()
        self.nodes = self.document["nodes"]
        self.node_ids = {node["name"]: i for i, node in enumerate(self.nodes) if "name" in node}
        self.parents = {c: p for p,node in enumerate(self.nodes) for c in node.get("children", [])}
        self.animations = {animation["name"]: animation for animation in self.document["animations"]}

    def accessor(self, index):
        data = self.document["accessors"][index]
        view = self.document["bufferViews"][data["bufferView"]]
        dims = {"SCALAR": 1, "VEC3": 3, "VEC4": 4}[data["type"]]
        if data["componentType"] != 5126 or view.get("buffer", 0) != 0:
            raise ValueError(f"Unsupported animation accessor {index}")
        offset = view.get("byteOffset", 0) + data.get("byteOffset", 0)
        size = struct.Struct("<" + "f" * dims)
        stride = view.get("byteStride", size.size)
        result = [size.unpack_from(self.buffer, offset + i * stride) for i in range(data["count"])]
        if not all(math.isfinite(v) for group in result for v in group):
            raise ValueError(f"Invalid floating-point value in accessor {index}")
        return result

    def track(self, clip, node, motion):
        animation = self.animations[clip]
        node_id = self.node_ids[node]
        matches = [c for c in animation["channels"] if c["target"] == {"node": node_id, "path": motion}]
        if len(matches) != 1:
            raise ValueError(f"Expected one {motion} channel for {clip}: {node}")
        s = animation["samplers"][matches[0]["sampler"]]
        t = [point[0] for point in self.accessor(s["input"])]
        v = self.accessor(s["output"])
        if len(t) != len(v) or len(t) < 2 or any(a >= b for a,b in zip(t,t[1:])):
            raise ValueError(f"Bad key timing for {clip}: {node}")
        return t, v

    def frame(self, clip, node, motion, frame):
        timeline, values = self.track(clip, node, motion)
        index = bisect_left(timeline, frame / 30)
        choices = [i for i in (index - 1, index) if 0 <= i < len(timeline)]
        selected = min(choices, key=lambda choice: abs(timeline[choice] - frame / 30))
        if abs(timeline[selected] - frame / 30) > 1 / 60 + 1e-5:
            raise ValueError(f"Requested proof frame was outside the exported samples: {clip} {node} {frame}")
        return values[selected]

    def active_morph(self, clip, node):
        animation = self.animations[clip]
        node_id = self.node_ids[node]
        for channel in animation["channels"]:
            if channel["target"] != {"node": node_id, "path": "weights"}:
                continue
            sampler = animation["samplers"][channel["sampler"]]
            weights = [v[0] for v in self.accessor(sampler["output"])]
            return len(weights) > 25 and .99 < max(weights) < 1.01
        return False

    def linked(self, mesh, parent):
        mesh_id = self.node_ids[mesh]
        return self.nodes[mesh_id].get("mesh") is not None and self.parents.get(mesh_id) == self.node_ids[parent]

    def angle(self, clip, node, frame):
        initial = self.frame(clip, node, "rotation", 1)
        sample = self.frame(clip, node, "rotation", frame)
        return degrees(initial, sample)

    def travel(self, clip, node, frame):
        initial = self.frame(clip, node, "translation", 1)
        sample = self.frame(clip, node, "translation", frame)
        return [b - a for a, b in zip(initial, sample, strict=True)]


def degrees(a, b):
    dot = abs(sum(left * right for left,right in zip(a,b,strict=True)))
    return math.degrees(2 * math.acos(min(1.0, dot)))


def require(value, message):
    if not value:
        raise RuntimeError(message)


def steering_checks(model, data):
    axes = ["FrontLeft", "FrontRight", "RearLeft", "RearRight"]
    for axis in axes:
        pivot = axis + "Wheel axle"
        _, samples = data.track("Wheel roll", pivot, "rotation")
        accumulated = sum(degrees(a,b) for a,b in zip(samples,samples[1:]))
        require(abs(accumulated - 360) < .2, f"Incomplete wheel revolution {pivot}: {accumulated:.3f}")
        require(any(child in data.parents and data.parents[child] == data.node_ids[pivot]
                    and data.nodes[child].get("mesh") is not None for child in data.parents),
                f"Missing mounted tire geometry beneath {pivot}")
    clip = "Steering left and right"
    left = data.angle(clip, "FrontLeftWheel steering knuckle", 25)
    right = data.angle(clip, "FrontRightWheel steering knuckle", 25)
    require(27.8 < left < 28.2 and 20.8 < right < 21.2, "The inside front tire must steer further in a left turn")
    require(data.angle(clip, model + " steering column", 25)>100,"Steering wheel has no turn signal demonstration")


def thar_checks(data):
    clip = "Rear swing gate then lift glass"
    gate = "Thar right-hand rear swing-gate hinge"
    glass = "Thar hardtop flip-glass top hinge"
    require(data.angle(clip,gate,33)>95 and data.angle(clip,glass,33)<.12,"Thar hatch must remain shut until the swing gate is open")
    require(data.angle(clip,gate,58)>95 and 77.8<data.angle(clip,glass,58)<78.2,"Thar glass must lift on a separate top hinge")
    require(data.angle(clip,gate,101)>95 and data.angle(clip,glass,101)<.12,"Thar glass must close ahead of the swing gate")
    require(data.angle(clip,gate,132)<.12,"Thar rear gate does not return to closed")
    for mesh, pivot in [("Thar rear | mounted spare tyre",gate),("Thar rear | mounted spare rim",gate),
                        ("Thar rear | flip-glass glazing",glass)]:
        require(data.linked(mesh,pivot),f"Thar detached load-bearing geometry: {mesh}")
    for node in ("Thar lift glass damper rod", "Thar lift glass damper rod.001"):
        closed = data.frame(clip,node,"scale",1)
        extended = data.frame(clip,node,"scale",58)
        require(math.dist(closed,extended)>.05,f"Thar lift glass damper travel missing: {node}")
    clip = "Left co-driver tip and slide"
    hinge = "Thar left co-driver backrest hinge"
    slider = "Thar left slider assembly"
    require(data.angle(clip,hinge,23)>33 and data.travel(clip,slider,45)[0]>.140,
            "Thar backrest must tip before its horizontal slider moves the seat")
    require(data.linked("Thar front left | contoured base and bolsters",slider),
            "Thar co-driver cushion must stay on its slider")
    require(data.linked("Thar front left | tapered back and shoulder bolsters",hinge),
            "Thar co-driver backrest must tip independently")
    for side in ("left", "right"):
        track = f"Thar {side} power rearward-slanted front glass track"
        require(data.linked(f"Thar {side} door | front drop glass",track) and
                data.travel(f"{side.title()} power window",track,32)[1]<-.408,
                f"Thar {side} door glass must drop independently")
        lip=f"Thar {side} fixed upper jamb painted steel return"
        seal=f"Thar {side} upper jamb rubber weatherseal"
        skin=f"Thar {side} door | skin and window frame"
        def material_ids(name):
            mesh=data.nodes[data.node_ids[name]]["mesh"]
            return {item.get("material") for item in data.document["meshes"][mesh]["primitives"]}
        require(material_ids(lip)==material_ids(skin) and material_ids(lip)!=material_ids(seal),
                f"Thar {side} painted jamb and rubber must export with distinct finishes")
        require(all(data.node_ids[name] not in data.parents for name in (lip,seal)),
                f"Thar {side} jamb and weatherseal must stay fixed when the door opens")
        pivot = f"Thar {side} front wiper motor shaft"
        require(data.angle("Twin windshield wipe",pivot,17)>45,"Thar blade must follow its motor sweep")
        require(data.active_morph("Twin windshield wipe",f"Thar {side} front wiper rubber blade contact strip"),
                f"Thar {side} wiper contact keyframes missing")
    require(data.travel("Transfer range 2H 4H N 4L","Thar transfer selector push-down detent",65)[1]<-.012,
            "Thar transfer selector must press down when changing through neutral")
    reverse = "Thar gear selector | N to R"
    require(data.travel(reverse,"Thar gearbox reverse lockout collar travel",8)[1]>.011,
            "Thar six-speed reverse lockout ring must lift")


def nano_checks(data):
    for side in ("Left","Right"):
        for row in ("front","rear"):
            door = f"Nano {side} {row} door"
            require(data.angle(f"{side} {row} door",f"{door} hinge",31)>60,
                    f"{door} fails to swing far enough")
            require(data.linked(f"{door} stamped steel glazing surround",f"{door} hinge"),
                    f"{door} window frame fails to follow the door")
            for trim in ("lower moulded door card","upholstered door insert"):
                require(data.linked(f"{door} {trim}",f"{door} hinge"),
                        f"{door} interior trim fails to clear the aperture")
            require(data.linked(f"{door} roll-down glass pane",f"{door} glass track"),
                    f"{door} glass is detached from its track")
            label = f"{side} {row} {'power' if row=='front' else 'manual'} window"
            require(data.travel(label, f"{door} glass track",37)[1]<-.375, f"{door} glass does not drop")
            if row == "rear":
                _, crank = data.track(label,f"Nano {side.lower()} rear manual window crank","rotation")
                require(sum(degrees(a,b) for a,b in zip(crank,crank[1:]))>710,
                        f"{door} manual window crank does not turn")
    require(all(data.linked(mesh,"Nano LX single bench backrest hinge") for mesh in
                ("Nano rear single full-width backrest","Nano left pull strap for the rear seat")),
            "Nano rear seat is missing the single folding backrest or its release")
    require(data.angle("Full-width rear bench fold","Nano LX single bench backrest hinge",35)>74,
            "Nano rear seat does not fold forward")
    require(data.angle("Front service bonnet","Nano under-windscreen front bonnet hinge",38)>63,
            "Nano front service bonnet does not expose the spare")
    require(data.angle("Single windshield wipe", "Nano single windshield wiper shaft",17)>59 and
            "Rear windshield wipe" not in data.animations,"Nano must have the front single-blade configuration")
    require(data.active_morph("Single windshield wipe","Nano 650 mm front wiper rubber blade contact strip"),
            "Nano wiper contact keyframes missing")
    expected = {"N to "+label for label in ["1","2","3","4","R"]}
    actual = {key.split(" | ")[1] for key in data.animations if key.startswith("Nano gear selector |")}
    require(actual == expected, "Nano must have four forward gears and reverse")


def pedal_checks(vehicle, data, record):
    pedals = record["pedals"]
    measured = [pedals[name]["rest_pad"][1] for name in ("Clutch","Brake","Accelerator")]
    require(measured[0]>measured[1]>measured[2], f"{vehicle} pedal order must follow the right-hand-drive layout")
    for name, spec in pedals.items():
        label = vehicle+" "+name
        clip = name+" pedal press and return"
        pivot = label+" pedal pivot"
        require(data.linked(label+" | rubber tread pad",pivot) and
                data.linked(label+" | stamped lever shank",pivot),
                f"{vehicle} {name} pivot has a missing lever or tread")
        require(abs(data.angle(clip,pivot,23)-spec["sweep_deg"])<.3 and
                data.angle(clip,pivot,61)<.12, f"{vehicle} {name} clip fails to press and return")
        targets = {data.nodes[c["target"]["node"]]["name"] for c in data.animations[clip]["channels"]}
        require(all(target.startswith(label+" ") for target in targets),
                f"{vehicle} {name} clip also drives another control")
        if spec["linkage"]!="throttle sensor":
            link=label+(" cable end" if spec["linkage"].endswith("cable") else " pushrod")
            closed=data.frame(clip,link,"scale",1)
            pressed=data.frame(clip,link,"scale",23)
            require(math.dist(closed,pressed)>.003, f"{vehicle} {name} linkage stroke is missing")
    clip="Parking brake ratchet apply and release"
    pivot=vehicle+" parking brake lever pivot"
    key=vehicle+" parking brake thumb release"
    require(data.angle(clip,pivot,27)>20 and data.angle(clip,pivot,62)<.12,
            f"{vehicle} parking brake does not lift and return")
    require(data.travel(clip,key,47)[0]<-.0065, f"{vehicle} parking brake thumb release does not retract")


def main():
    here = Path(__file__).resolve().parent
    receipt = {}
    for model, verifier in (("Thar",thar_checks),("Nano",nano_checks)):
        directory = here / model.lower()
        spec = json.loads((directory/"mechanisms.json").read_text(encoding="utf-8"))
        data = GlbMotion(directory/"Factory.glb")
        require(data.digest == spec["export"]["glb_sha256"], f"{model} report SHA differs from the export")
        require(set(spec["clips"]) == data.animations.keys(), f"{model} report clips differ from the export")
        steering_checks(model, data)
        verifier(data)
        pedal_checks(model,data,spec)
        receipt[model] = {"artifact":f"{model.lower()}/Factory.glb","clip_count":len(data.animations),
                          "sha256":data.digest,"verified_binary_keyframes":True,
                          "four_independent_wheel_revolutions":True,
                          "independent_pedals_and_parking_brake_verified":True}
    (here/"motion-verification.json").write_text(json.dumps(receipt,indent=2)+"\n",encoding="utf-8")
    print(json.dumps(receipt,indent=2))


if __name__ == "__main__":
    main()

