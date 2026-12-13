"""Generate the Padmini's low-speed driving take on a flat, rigid road.

The rear axle follows a kinematic bicycle path. Compute each wheel's steering
and signed roll from its own velocity, then animate the sprung body separately.
The motion is keyed for review and exchange at 30 fps.
"""

from math import atan2, copysign, cos, degrees, hypot, pi, radians, sin, tan


FPS = 30
SECONDS = 5.8
LAST_FRAME = round(SECONDS * FPS) + 1
WHEEL_CODES = ("FL", "FR", "RL", "RR")
SUBSTEPS = 4
STEERING_RATIO = 15.0  # Representative period steering ratio for the authored rig.
STEERING_COLUMN_AXIS = (.958, 0.0, -.286)
UP = (0.0, 0.0, 1.0)
SPINDLE = (0.0, 1.0, 0.0)
SPEED_CUES = ((0.0, 0.0), (.20, 0.0), (1.55, 1.78), (3.85, 1.78), (5.17, 0.0), (SECONDS, 0.0))
STEER_CUES = (
    (0.0, 0.0), (.62, 0.0), (1.55, 21.0), (2.00, 21.0), (2.68, 0.0),
    (3.20, -20.0), (3.74, -20.0), (4.70, 0.0), (SECONDS, 0.0),
)


def _cue(cues, time):
    """Return a value and slope with zero slope and acceleration at each knot."""
    for (start, initial), (end, final) in zip(cues, cues[1:]):
        if time <= end:
            progress = max(0.0, (time - start) / (end - start))
            taper = progress**3 * (10 - 15 * progress + 6 * progress**2)
            slope = 30 * progress**2 * (1 - progress)**2
            return initial + (final - initial) * taper, (final - initial) * slope / (end - start)
    return cues[-1][1], 0.0


def _follow(position, velocity, target, dt, frequency):
    angular_frequency = 2 * pi * frequency
    force = (target - position) * angular_frequency**2 - velocity * (2 * .78 * angular_frequency)
    next_velocity = velocity + force * dt
    return position + next_velocity * dt, next_velocity


def _tilt_axis(roll, pitch):
    """Compose a chassis pitch and roll as Blender's axis-angle input."""
    sr, cr = sin(roll / 2), cos(roll / 2)
    sp, cp = sin(pitch / 2), cos(pitch / 2)
    vector = (sr * cp, cr * sp, sr * sp)
    length = hypot(*vector)
    if length < 1e-12:
        return UP, 0.0
    return tuple(component / length for component in vector), degrees(2 * atan2(length, cr * cp))


def _steering_angle(curvature, axle_offset, lateral_offset):
    # In the native +X forward, +Y left basis, the inside wheel slows and turns tighter.
    return atan2(curvature * axle_offset, 1 - curvature * lateral_offset)


def _samples(wheels, root_pivot):
    """Yield frame poses from the measured wheel pivots, in Blender coordinates."""
    rear_x = (wheels["RL"][0] + wheels["RR"][0]) / 2
    rear_y = (wheels["RL"][1] + wheels["RR"][1]) / 2
    front_x = (wheels["FL"][0] + wheels["FR"][0]) / 2
    wheelbase = front_x - rear_x
    if wheelbase <= 0 or min(position[2] for position in wheels.values()) <= 0:
        raise ValueError("Driving take requires positive wheelbase and grounded wheel centers")
    offsets = {code: (x - rear_x, y - rear_y, z) for code, (x, y, z) in wheels.items()}
    lever_x, lever_y = root_pivot[0] - rear_x, root_pivot[1] - rear_y
    heading = 0.0
    body_roll = body_pitch = body_heave = 0.0
    roll_velocity = pitch_velocity = heave_velocity = 0.0
    spins = {code: 0.0 for code in WHEEL_CODES}
    dt = 1 / (FPS * SUBSTEPS)

    for frame in range(1, LAST_FRAME + 1):
        time = (frame - 1) / FPS
        if frame > 1:
            for step in range(SUBSTEPS):
                midpoint = time - (SUBSTEPS - step - .5) * dt
                speed, acceleration = _cue(SPEED_CUES, midpoint)
                steer, _ = _cue(STEER_CUES, midpoint)
                curvature = tan(radians(steer)) / wheelbase
                yaw_rate = speed * curvature
                # The exact constant-speed arc over this small midpoint sample avoids drift.
                half_turn = yaw_rate * dt / 2
                arc_factor = sin(half_turn) / half_turn if abs(half_turn) > 1e-10 else 1.0
                rear_x += speed * dt * arc_factor * cos(heading + half_turn)
                rear_y += speed * dt * arc_factor * sin(heading + half_turn)
                heading += 2 * half_turn
                for code, (x, y, radius) in offsets.items():
                    longitudinal = speed - yaw_rate * y
                    lateral = yaw_rate * x
                    spins[code] += copysign(hypot(longitudinal, lateral), longitudinal) * dt / radius

                lateral_acceleration = speed * yaw_rate
                body_roll, roll_velocity = _follow(body_roll, roll_velocity, .034 * lateral_acceleration, dt, 2.1)
                body_pitch, pitch_velocity = _follow(body_pitch, pitch_velocity, -.011 * acceleration, dt, 2.4)
                heave_target = -.0032 * abs(acceleration) - .002 * abs(lateral_acceleration)
                body_heave, heave_velocity = _follow(body_heave, heave_velocity, heave_target, dt, 2.7)

        steer, _ = _cue(STEER_CUES, time)
        curvature = tan(radians(steer)) / wheelbase
        root_translation = (
            rear_x + cos(heading) * lever_x - sin(heading) * lever_y - root_pivot[0],
            rear_y + sin(heading) * lever_x + cos(heading) * lever_y - root_pivot[1],
            0.0,
        )
        steering = {code: degrees(_steering_angle(curvature, *offsets[code][:2])) for code in ("FL", "FR")}
        yield frame, root_translation, degrees(heading), steering, steer, spins.copy(), (body_roll, body_pitch, body_heave)


def _linear_keys(animation_data):
    # The path and controls are already densely sampled, so interpolation should not overshoot.
    for layer in animation_data.action.layers:
        for strip in layer.strips:
            channels = strip.channelbag(animation_data.action_slot)
            if channels is not None:
                for curve in channels.fcurves:
                    for key in curve.keyframe_points:
                        key.interpolation = "LINEAR"


def drive(rig, move):
    """Key a stopped start, pull-away, left and right steering and a braked stop."""
    bones = rig.pose.bones
    rest = rig.data.bones
    wheels = {code: tuple(rest[f"Wheel_{code}"].head_local) for code in WHEEL_CODES}
    root_pivot = tuple(rest["Root"].head_local)
    for code in WHEEL_CODES:
        # Flat road: rolling centers follow the ground. Pitch and roll move only the sprung chassis.
        for frame in (1, LAST_FRAME):
            move(bones[f"Suspension_{code}"], frame, location=(0.0, 0.0, 0.0))

    for frame, translation, heading, front, steer, spins, (roll, pitch, heave) in _samples(wheels, root_pivot):
        move(bones["Root"], frame, axis=UP, angle=heading, location=translation)
        tilt_axis, tilt = _tilt_axis(roll, pitch)
        move(bones["Body"], frame, axis=tilt_axis, angle=tilt, location=(0.0, 0.0, heave))
        # Viewed from the driver's seat, steering left rotates the top of the rim toward +Y.
        move(bones["SteeringWheel"], frame, axis=STEERING_COLUMN_AXIS, angle=-steer * STEERING_RATIO)
        for code in ("FL", "FR"):
            move(bones[f"Steer_{code}"], frame, axis=UP, angle=front[code])
        for code in WHEEL_CODES:
            move(bones[f"Wheel_{code}"], frame, axis=SPINDLE, angle=degrees(spins[code]))
    _linear_keys(rig.animation_data)
    return LAST_FRAME
