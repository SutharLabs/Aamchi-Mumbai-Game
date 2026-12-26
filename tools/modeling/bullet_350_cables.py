"""Visible factory-style control, brake and electrical runs for the UCE Bullet."""

from bullet_350_body import spline
from bullet_350_rolling import (
    BRAKE_MASTER, CLUTCH_FERRULE, FRONT_INDICATOR_STEM, IGNITION_SWITCH,
    SPEEDOMETER, SPEEDOMETER_NORMAL, WARNING_INSTRUMENT, switch_pod,
)


def at_steering_axis(z):
    # Both rigid export groups hand over inside the steering stem. A point on
    # this axis remains coincident with its mate as the fork turns.
    return (.362 - (.6975 - .362) * (z - .928) / (.928 - .325), 0, z)


def routed(api, name, points, radius, group="Body"):
    api.tube(name, tuple(spline(points, steps=8)), radius, "rubber", group, sides=12)


def hand_controls(api):
    clutch_joint = at_steering_axis(.904)
    clutch_barrel = CLUTCH_FERRULE
    api.cylinder("Left clutch lever threaded barrel", (.219, .263, 1.083), clutch_barrel,
                 .0050, "alloy", 24, .0007, "Fork")
    routed(api, "Clutch cable bend from lever barrel", (clutch_barrel, (.249, .218, 1.075),
           (.295, .151, 1.046), (.315, .098, 1.014), (.320, .061, .964),
           (.340, .034, .930), clutch_joint), .0031, "Fork")
    clutch_case = (-.148, -.082, .424)
    routed(api, "Clutch cable to gearbox release", (clutch_joint, (.338, -.045, .861),
           (.288, -.065, .808), (.203, -.081, .724), (.111, -.106, .684),
           (-.008, -.112, .613), (-.108, -.103, .495), (-.140, -.083, .444)), .0031)
    api.cylinder("Clutch cable case adjuster", (-.140, -.083, .446), clutch_case,
                 .0057, "steel", 12, .0006)
    api.cylinder("Clutch release cable rubber entry boot", clutch_case,
                 (-.153, -.082, .408), .0073, "black", 20, .0015)

    api.box("Right throttle cable guide bracket", (-.146, -.053, .551),
            (.040, .023, .015), "iron", .0028)
    api.box("Throttle guide pressed mounting web", (-.144, -.040, .538),
            (.025, .016, .038), "iron", .002, rotation=(.66, 0, 0))
    api.cylinder("Throttle butterfly spindle and cable quadrant", (-.143, -.030, .516),
                 (-.143, -.060, .516), .0135, "iron", 36, .001)
    for row, label in enumerate(("Opening", "Closing")):
        offset = row * .009
        throttle_joint = at_steering_axis(.912 + offset)
        guide = (.203, -.267 - offset, 1.085)
        outlet = (.234, -.251 - offset, 1.077)
        api.tube(f"{label} throttle twist-grip guide",
                 (guide, (.221, -.264 - offset, 1.083), outlet),
                 .0038, "steel", "Fork", sides=14)
        routed(api, f"{label} throttle cable steering loop", (outlet,
               (.284, -.208 - offset, 1.057), (.320, -.148 - offset, 1.021),
               (.331, -.091 - offset, .972), (.327, -.044 - offset, .947),
               throttle_joint), .0025, "Fork")
        end = (-.154 + offset * 2, -.062, .558)
        routed(api, f"{label} throttle cable to butterfly", (throttle_joint,
               (.329, -.050 - offset, .862), (.280, -.061 - offset, .808),
               (.185, -.076 - offset, .720), (.054, -.081 - offset, .692),
               (-.070, -.087 - offset, .663), (-.125, -.074, .610), end), .0025)
        api.cylinder(f"{label} throttle threaded adjuster", end,
                     (end[0], -.062, .543), .0043, "steel", 12, .0005)
        api.tube(f"{label} throttle exposed inner cable",
                 ((end[0], -.062, .544), (end[0], -.063, .529),
                  (-.143, -.057, .516 + (1 - row * 2) * .010)), .00095, "steel", sides=10)


def front_brake_lines(api):
    input_joint, output_joint = at_steering_axis(.934), at_steering_axis(.891)
    master_x, master_y, master_z = BRAKE_MASTER
    master = (master_x + .024, master_y, master_z - .005)
    caliper = (.587, .102, .432)
    api.cylinder("Front master-cylinder hydraulic banjo bolt", (master_x + .017, master[1], master[2]),
                 (master_x + .030, master[1], master[2]), .0067, "steel", 12, .0006, "Fork")
    api.cylinder("Left caliper hydraulic banjo bolt", (.584, .098, .430),
                 (.584, .112, .430), .0063, "steel", 12, .0007, "Fork")
    routed(api, "Master cylinder hose at the headstock", (master, (.294, -.201, 1.078),
           (.339, -.144, 1.044), (.368, -.100, .998), (.355, -.057, .960), input_joint),
           .0038, "Fork")
    routed(api, "ABS outlet hose to front caliper", (output_joint, (.408, .049, .902),
           (.435, .100, .851), (.454, .127, .778), (.490, .132, .704),
           (.552, .126, .579), (.570, .126, .494), caliper), .0038, "Fork")

    api.box("Single-channel ABS carry bracket", (-.187, -.065, .532),
            (.077, .057, .044), "frame", .007)
    api.box("Single-channel front ABS hydraulic block", (-.182, -.081, .550),
            (.059, .045, .047), "alloy", .003)
    api.box("ABS control plug and pump housing", (-.190, -.104, .549),
            (.049, .021, .040), "black", .004)
    for index, (label, joint) in enumerate((("Master inlet", input_joint),
                                            ("Caliper outlet", output_joint))):
        shift = index * .012
        port = (-.170 - shift * 2, -.083 - shift, .577)
        api.cylinder(f"ABS {label} banjo bolt", (port[0], port[1], .566),
                     (port[0], port[1], .581), .006, "steel", 12, .0006)
        routed(api, f"ABS {label} chassis hose", (joint, (.330, -.035 - shift, .846),
               (.220, -.049 - shift, .774), (.064, -.051 - shift, .724),
               (-.083, -.059 - shift, .681), (-.152 - shift, -.081 - shift, .629), port), .0038)

    sensor_joint = at_steering_axis(.878)
    routed(api, "Front ABS pickup signal wire", ((.643, .080, .381), (.639, .105, .419),
           (.604, .115, .487), (.555, .115, .580), (.498, .116, .693),
           (.450, .107, .789), (.422, .062, .853), sensor_joint), .0019, "Fork")
    routed(api, "ABS signal wire to control plug", (sensor_joint, (.350, -.050, .815),
           (.195, -.057, .755), (.010, -.065, .713), (-.124, -.084, .647),
           (-.194, -.113, .572), (-.194, -.111, .552)), .0019)

    for x, z in ((.605, .487), (.556, .580), (.490, .703)):
        api.box("Fork-mounted hose and speed sensor guide", (x, .116, z),
                (.022, .031, .014), "black", .0035, group="Fork", rotation=(0, .49, 0))


def instruments_and_lamps(api):
    api.cylinder("Right hub mechanical speedometer drive collar", (.6975, -.067, .325),
                 (.6975, -.105, .325), .025, "iron", 48, .001, "Fork")
    api.cylinder("Speedometer drive angle union", (.684, -.081, .331),
                 (.677, -.111, .347), .0054, "steel", 12, .0005, "Fork")
    gauge_base = SPEEDOMETER - .050 * SPEEDOMETER_NORMAL
    routed(api, "Right hub to speedometer mechanical drive cable", ((.677, -.111, .347),
           (.653, -.134, .391), (.598, -.129, .533), (.490, -.126, .730),
           (.417, -.112, .902), (.399, -.055, .976), gauge_base), .0029, "Fork")
    api.cylinder("Speedometer cable knurled instrument nut", gauge_base,
                 SPEEDOMETER - .044 * SPEEDOMETER_NORMAL, .0055, "steel", 20, .0007, "Fork")
    nacelle = (.336, .015, 1.005)
    loom_joint = at_steering_axis(.943)
    api.box("Headlamp and switch loom junction", nacelle, (.029, .040, .030),
            "black", .003, group="Fork")
    routed(api, "Ignition barrel harness inside the casquette",
           (nacelle, (.331, .042, 1.024), IGNITION_SWITCH - .012 * SPEEDOMETER_NORMAL),
           .002, "Fork")
    routed(api, "Right warning instrument harness inside the casquette",
           (nacelle, (.340, -.029, 1.025), WARNING_INSTRUMENT - .017 * SPEEDOMETER_NORMAL),
           .002, "Fork")
    for side in (-1, 1):
        switch_x, switch_y, switch_z = switch_pod(side)
        routed(api, "Handlebar switch harness into the casquette",
               ((switch_x, switch_y, switch_z - .012), (.266, side * .194, 1.063),
                (.309, side * .128, 1.043), (.320, side * .071, 1.025), nacelle), .0024, "Fork")
        x, y, z = FRONT_INDICATOR_STEM
        routed(api, "Front indicator branched loom through the shroud",
               ((x, side * y, z), (.427, side * .082, .824), (.406, side * .078, .875),
                (.383, side * .050, .930), (.350, side * .032, .978), nacelle), .0019, "Fork")
    routed(api, "Headlamp loom lower grommet and steering loop", (nacelle,
           (.335, .022, .987), (.346, .028, .959), loom_joint), .0035, "Fork")
    routed(api, "Main loom along the frame backbone", (loom_joint, (.302, .036, .859),
           (.208, .042, .786), (.009, .044, .716), (-.143, .040, .685),
           (-.192, -.013, .659), (-.232, -.042, .607)), .0035)


def build(api):
    hand_controls(api)
    front_brake_lines(api)
    instruments_and_lamps(api)
