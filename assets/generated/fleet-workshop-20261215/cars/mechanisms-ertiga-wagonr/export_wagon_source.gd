extends SceneTree

func _initialize() -> void:
    call_deferred("_build")

func _build() -> void:
    var args := OS.get_cmdline_user_args()
    if args.size() != 1:
        quit(2)
        return
    var ref := Node3D.new()
    ref.name = "WagonR named factory-style source"
    root.add_child(ref)
    var car := preload("res://vehicle/phase1_car.gd").new()
    ref.add_child(car)
    car.rotation.y = -PI * 0.5
    car.position.y = 0.5
    var scene := GLTFDocument.new()
    var state := GLTFState.new()
    var result := scene.append_from_scene(ref, state)
    if result == OK:
        result = scene.write_to_filesystem(state, args[0])
    print("WagonR named source export status ", result)
    quit(result)
