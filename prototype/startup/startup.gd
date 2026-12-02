extends Node

const Preferences := preload("res://startup/preferences.gd")
const Menu := preload("res://startup/menu.gd")
const AvatarCreator := preload("res://startup/avatar_creator.gd")
const Ranwar := preload("res://phase1.tscn")
const MissionProgress := preload("res://mission/mission_progress.gd")
const Career := preload("res://mission/ranwar_career.gd")

var preferences := Preferences.new()
var menu := Menu.new()
var gameplay: Node3D
var mission_progress_directory := "user://"
var _session_careers: Dictionary[String, Career] = {}
var _avatar_creator: AvatarCreator


func _ready() -> void:
	process_mode = Node.PROCESS_MODE_ALWAYS
	add_child(preferences)
	preferences.changed.connect(_apply_gameplay_preferences)
	menu.preferences = preferences
	menu.progress_available = _active_profile_has_progress
	var menu_layer := CanvasLayer.new()
	menu_layer.layer = 10
	add_child(menu_layer)
	menu_layer.add_child(menu)
	menu.play_requested.connect(_start_game)
	menu.new_game_requested.connect(_start_new_game)
	menu.appearance_requested.connect(_open_avatar_creator)
	menu.resume_requested.connect(_resume_game)
	menu.main_menu_requested.connect(_return_to_title)
	menu.abandon_job_requested.connect(_abandon_job)
	menu.quit_requested.connect(get_tree().quit)
	_show_title()


func _input(event: InputEvent) -> void:
	if menu.capture_control_input(event):
		get_viewport().set_input_as_handled()
		return
	var menu_back := (menu.visible or _avatar_creator != null) and event.is_action_pressed(&"ui_cancel")
	var game_pause := gameplay != null and not get_tree().paused and event.is_action_pressed(&"pause_game", false, true)
	var gamepad_start: bool = (
		gameplay != null and get_tree().paused
		and event is InputEventJoypadButton
		and event.button_index == JOY_BUTTON_START and event.pressed
	)
	if game_pause or gamepad_start:
		gameplay.hud.set_gamepad_input(event is InputEventJoypadButton)
	if (menu_back or game_pause or gamepad_start) and _go_back():
		get_viewport().set_input_as_handled()


func _notification(what: int) -> void:
	if what == NOTIFICATION_WM_GO_BACK_REQUEST and is_node_ready():
		_go_back()


func _go_back() -> bool:
	if _avatar_creator != null:
		if not _avatar_creator.dismiss_popup():
			_close_avatar_creator()
		return true
	if menu.visible and menu.back_requested():
		return true
	if gameplay == null:
		return false
	if get_tree().paused:
		_resume_game()
	else:
		_pause_game()
	return true


func _open_avatar_creator() -> void:
	if gameplay != null or _avatar_creator != null:
		return
	_avatar_creator = AvatarCreator.new()
	_avatar_creator.configure(preferences.active_avatar_options)
	_avatar_creator.applied.connect(_apply_avatar_options)
	_avatar_creator.closed.connect(_close_avatar_creator)
	menu.hide()
	menu.get_parent().add_child(_avatar_creator)


func _apply_avatar_options(options: Dictionary) -> void:
	if preferences.set_avatar_options(options) != OK:
		_avatar_creator.show_error("Could not save your character. Try again.")
		return
	_close_avatar_creator()


func _close_avatar_creator() -> void:
	if _avatar_creator != null:
		_avatar_creator.hide()
		_avatar_creator.queue_free()
		_avatar_creator = null
	_show_title()


func _start_game() -> void:
	if gameplay != null:
		return
	gameplay = Ranwar.instantiate()
	gameplay.process_mode = Node.PROCESS_MODE_PAUSABLE
	gameplay.startup_pause_enabled = true
	var profile_id := preferences.active_profile_id
	gameplay.delivery_progress = _active_profile_progress()
	gameplay.career = _session_careers.get(profile_id)
	gameplay.dialogue_preferences = preferences
	gameplay.avatar_options = preferences.active_avatar_options
	_apply_gameplay_preferences()
	gameplay.pause_requested.connect(_pause_game)
	add_child(gameplay)
	_session_careers[profile_id] = gameplay.career
	_resume_game()


func _start_new_game() -> void:
	if gameplay != null:
		return
	if _active_profile_has_progress():
		var profile := preferences.active_profile_id
		var generation := preferences.active_campaign_generation + 1
		# A recovered preferences backup can point to an older run. Keep later files intact.
		while MissionProgress.new(profile, mission_progress_directory, generation).save_files_exist():
			generation += 1
		if preferences.start_new_campaign(generation) != OK:
			menu.show_new_game_error()
			return
		_session_careers.erase(profile)
	_start_game()


func _active_profile_progress() -> MissionProgress:
	return MissionProgress.new(preferences.active_profile_id, mission_progress_directory, preferences.active_campaign_generation)


func _active_profile_has_progress() -> bool:
	return _active_profile_progress().has_progress()


func _pause_game() -> void:
	if gameplay == null or get_tree().paused:
		return
	gameplay.hud.clear_touch_input()
	gameplay.hud.hide()
	get_tree().paused = true
	Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
	Input.emulate_mouse_from_touch = true
	var landmarks := {"places": gameplay.world.landmark_markers(), "sea_link": gameplay.world.sea_link_route()}
	menu.show_pause(gameplay.player.display_name, gameplay.world.map_road_geometry(), gameplay.world._gully,
		gameplay._actor_position(), gameplay.story_target(), gameplay.can_abandon_delivery(), gameplay.session_status(),
		gameplay.world.facility_markers(), landmarks)


func _abandon_job() -> void:
	if gameplay != null and get_tree().paused and gameplay.can_abandon_delivery():
		gameplay.abandon_delivery()
		_resume_game()


func _resume_game() -> void:
	if gameplay == null:
		return
	menu.hide()
	gameplay.hud.refresh_bindings()
	gameplay.hud.show()
	Input.emulate_mouse_from_touch = false
	get_tree().paused = false
	if not gameplay.hud.touch_enabled and DisplayServer.get_name() != "headless":
		Input.mouse_mode = Input.MOUSE_MODE_CAPTURED


func _return_to_title() -> void:
	if gameplay != null:
		remove_child(gameplay)
		gameplay.queue_free()
		gameplay = null
	get_tree().paused = false
	_show_title()


func _show_title() -> void:
	Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
	Input.emulate_mouse_from_touch = true
	menu.show_home()


func _apply_gameplay_preferences() -> void:
	if gameplay != null:
		gameplay.look_sensitivity = preferences.look_sensitivity
		gameplay.hud.set_live_map_enabled(preferences.live_map)
