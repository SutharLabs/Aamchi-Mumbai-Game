extends Control

signal play_requested
signal new_game_requested
signal appearance_requested
signal resume_requested
signal main_menu_requested
signal quit_requested
signal abandon_job_requested

const BACKDROP := "res://startup/art/mumbai-dusk.webp"
const MARK := "res://startup/art/amg-mark.png"
const DEVANAGARI := "res://startup/art/NotoSansDevanagari.ttf"
const CREDITS := "res://startup/credits_data.gd"
const Controls := preload("res://startup/control_bindings.gd")
const RanwarMap := preload("res://startup/ranwar_map.gd")
const DistrictServicesView := preload("res://startup/district_services_map.gd")
const SeaLinkPreview := preload("res://startup/sea_link_preview.gd")
const NAVY := Color("0c1725")
const PANEL := Color("182638")
const BORDER := Color("405268")
const CREAM := Color("f9f1e3")
const MUTED := Color("bfc9d4")
const GOLD := Color("f3c684")

var preferences: Node
var progress_available: Callable
var _paused_menu := false
var _character_name := ""
var _map_roads: Array[PackedVector3Array] = []
var _map_footway := PackedVector3Array()
var _map_position := Vector3.ZERO
var _map_destination := Vector3.INF
var _map_facilities: Array[Dictionary] = []
var _map_landmarks: Dictionary = {}
var _can_abandon_job := false
var _session_status := ""
var _page: StringName = &"top"
var _canvas: ColorRect
var _art: TextureRect
var _shade: TextureRect
var _scroll: ScrollContainer
var _content: VBoxContainer
var _notice: Label
var _profile_name: LineEdit
var _volume: HSlider
var _dialogue_volume: HSlider
var _look: HSlider
var _fullscreen: CheckButton
var _live_map: CheckButton
var _quality: OptionButton
var _vsync: CheckButton
var _subtitles: CheckButton
var _speaker_names: CheckButton
var _subtitle_size: OptionButton
var _settings_header: VBoxContainer
var _settings_footer: VBoxContainer
var _settings_targets: Dictionary[String, Control] = {}
var _credits_parent: StringName = &"top"
var _binding_device := Controls.KEYBOARD
var _binding_action := ""
var _binding_button: Button


func _ready() -> void:
	process_mode = Node.PROCESS_MODE_ALWAYS
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	theme = _make_theme()
	_canvas = ColorRect.new()
	_canvas.color = NAVY
	_add_backdrop(_canvas)
	_art = TextureRect.new()
	_art.texture = _read_texture(BACKDROP)
	_art.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	_art.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_COVERED
	_add_backdrop(_art)
	_shade = TextureRect.new()
	_shade.texture = _make_shade()
	_shade.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	_add_backdrop(_shade)
	_scroll = ScrollContainer.new()
	_scroll.name = "MenuScroll"
	_scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	_scroll.follow_focus = true
	_scroll.scroll_deadzone = 10
	_scroll.add_theme_constant_override("scrollbar_h_separation", 10)
	add_child(_scroll)
	resized.connect(_position_content)
	show_home()


func show_home() -> void:
	_paused_menu = false
	_map_roads = []
	_map_footway = PackedVector3Array()
	_map_destination = Vector3.INF
	_map_facilities = []
	_map_landmarks = {}
	_can_abandon_job = false
	_session_status = ""
	show()
	_show_page(&"top")


func show_pause(character_name: String, roads: Array[PackedVector3Array], footway: PackedVector3Array,
		position: Vector3, destination: Vector3 = Vector3.INF, can_abandon_job: bool = false,
		session_status: String = "", facilities: Array[Dictionary] = [], landmarks: Dictionary = {}) -> void:
	_paused_menu = true
	_character_name = character_name
	_map_roads = roads
	_map_footway = footway
	_map_position = position
	_map_destination = destination
	_map_facilities = facilities
	_map_landmarks = landmarks
	_can_abandon_job = can_abandon_job
	_session_status = session_status
	show()
	_show_page(&"top")


func back_requested() -> bool:
	if not is_visible_in_tree() or _page == &"top":
		return false
	match _page:
		&"bindings": _show_page(&"settings")
		&"district_services", &"landmarks": _show_page(&"map")
		&"sea_link": _show_page(&"landmarks")
		&"credits": _show_page(_credits_parent)
		_: _show_page(&"top")
	return true


func _show_page(page: StringName) -> void:
	_binding_action = ""
	_binding_button = null
	if is_instance_valid(_settings_header):
		remove_child(_settings_header)
		_settings_header.queue_free()
		_settings_header = null
	if is_instance_valid(_settings_footer):
		remove_child(_settings_footer)
		_settings_footer.queue_free()
		_settings_footer = null
	_settings_targets.clear()
	if page == &"credits":
		_credits_parent = _page
	_page = page
	_canvas.color = Color(0.03, 0.06, 0.10, 0.68) if _paused_menu else NAVY
	_art.visible = not _paused_menu
	if is_instance_valid(_content):
		_scroll.remove_child(_content)
		_content.queue_free()
	_content = VBoxContainer.new()
	_content.name = "Page"
	_content.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_content.size_flags_vertical = Control.SIZE_EXPAND_FILL
	_content.add_theme_constant_override("separation", 8 if page == &"top" else 12)
	_content.alignment = BoxContainer.ALIGNMENT_CENTER if page == &"top" else BoxContainer.ALIGNMENT_BEGIN
	_scroll.add_child(_content)
	_scroll.set_deferred("scroll_vertical", 0)
	_position_content()
	match page:
		&"new_game": _show_new_game_confirmation()
		&"profiles": _show_profiles()
		&"settings": _show_settings()
		&"bindings": _show_bindings()
		&"help": _show_help()
		&"map": _show_map()
		&"district_services": _show_district_services()
		&"landmarks": _show_landmarks()
		&"sea_link": _show_sea_link()
		&"credits": _show_credits()
		_: _show_top()


func _show_top() -> void:
	if _paused_menu:
		_label(_content, "Paused", 54, CREAM)
		_label(_content, _character_name, 19, MUTED)
		if not _session_status.is_empty():
			_label(_content, _session_status, 17, GOLD)
		_space(_content, 12)
		_focus.call_deferred(_button(_content, "ResumeButton", "Resume", func(): resume_requested.emit(), true))
		_route_button("MapButton", "Map", &"map")
		if _can_abandon_job:
			_button(_content, "AbandonJobButton", "Abandon job", func(): abandon_job_requested.emit())
		_route_button("SettingsButton", "Settings", &"settings")
		_route_button("HelpButton", "Controls", &"help")
		_button(_content, "MainMenuButton", "Main Menu", func(): main_menu_requested.emit())
		return
	var identity := HBoxContainer.new()
	identity.add_theme_constant_override("separation", 15)
	_content.add_child(identity)
	var mark := TextureRect.new()
	mark.texture = _read_texture(MARK)
	mark.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	mark.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	mark.custom_minimum_size = Vector2(50, 50)
	mark.mouse_filter = Control.MOUSE_FILTER_IGNORE
	if mark.texture != null:
		identity.add_child(mark)
	else:
		mark.free()
	_label(identity, "RANWAR, BANDRA WEST", 16, GOLD)
	var title := _label(_content, "Aamchi\nMumbai Game", 53, CREAM)
	title.add_theme_font_override("font", _display_font())
	title.add_theme_constant_override("line_spacing", -7)
	var name_meaning := HBoxContainer.new()
	name_meaning.add_theme_constant_override("separation", 15)
	_content.add_child(name_meaning)
	if ResourceLoader.exists(DEVANAGARI, "Font"):
		var marathi := _label(name_meaning, "आमची मुंबई", 24, GOLD)
		marathi.add_theme_font_override("font", load(DEVANAGARI) as Font)
	_label(name_meaning, "Our Mumbai", 20, GOLD)
	_label(_content, "Profile  ·  %s" % preferences.active_profile_name, 17, MUTED).text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
	_space(_content, 7)
	var can_continue := progress_available.is_valid() and bool(progress_available.call())
	if can_continue:
		_focus.call_deferred(_button(_content, "ContinueButton", "Continue", func(): play_requested.emit(), true))
		_route_button("PlayButton", "New Game", &"new_game")
	else:
		_focus.call_deferred(_button(_content, "PlayButton", "New Game", func(): new_game_requested.emit(), true))
	_button(_content, "AppearanceButton", "Character Creator", func(): appearance_requested.emit())
	_route_button("ProfilesButton", "Profiles", &"profiles")
	_route_button("SettingsButton", "Settings", &"settings")
	_route_button("HelpButton", "Controls", &"help")
	_route_button("CreditsButton", "Credits", &"credits")
	if not Controls.uses_touch_ui():
		_button(_content, "QuitButton", "Quit to Desktop", func(): quit_requested.emit())


func _show_new_game_confirmation() -> void:
	_page_header("Start a New Game?")
	var detail := _label(_content, "Begin the story again on this profile. Continue will use the new game once it is saved.", 19, CREAM)
	detail.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_focus.call_deferred(_button(_content, "CancelNewGameButton", "Cancel", _show_page.bind(&"top"), true))
	_button(_content, "ConfirmNewGameButton", "Start New Game", func(): new_game_requested.emit())
	_notice = _label(_content, "", 17, GOLD)
	_notice.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART


func show_new_game_error() -> void:
	if _page != &"new_game":
		_show_page(&"new_game")
	_notice.text = "The new game could not be saved. Your current progress is available under Continue."


func _show_map() -> void:
	_page_header("Ranwar map")
	_focus.call_deferred(_back_button())
	if not _map_facilities.is_empty():
		_route_button("DistrictServicesButton", "District services", &"district_services")
	if not _map_landmarks.is_empty():
		_route_button("BandraLandmarksButton", "Bandra landmarks", &"landmarks")
	var map_view := RanwarMap.new()
	map_view.name = "RanwarMap"
	map_view.set_snapshot(_map_roads, _map_footway, _map_position, _map_destination)
	_content.add_child(map_view)
	_label(_content, "Your position (gold marker)", 17, GOLD)
	_label(_content, "Nagrana Lane (dashed walking route)", 17, RanwarMap.FOOTWAY)
	if _map_destination.is_finite():
		_label(_content, "Objective (orange diamond)", 17, RanwarMap.DESTINATION)


func _show_district_services() -> void:
	_page_header("District services")
	_focus.call_deferred(_button(_content, "BackButton", "Back to Ranwar", _show_page.bind(&"map")))
	var map_view := DistrictServicesView.new()
	map_view.name = "DistrictServicesMap"
	map_view.set_data(_map_roads, _map_facilities)
	_content.add_child(map_view)
	_show_place_list(_map_facilities)


func _show_landmarks() -> void:
	_page_header("Bandra landmarks")
	_focus.call_deferred(_button(_content, "BackButton", "Back to Ranwar", _show_page.bind(&"map")))
	_route_button("SeaLinkPreviewButton", "View 3D Sea Link", &"sea_link")
	var map_view := DistrictServicesView.new()
	map_view.name = "BandraLandmarksMap"
	var places: Array[Dictionary] = _map_landmarks["places"]
	map_view.set_data(_map_roads, places, _map_landmarks["sea_link"])
	_content.add_child(map_view)
	_label(_content, "Bandra–Worli Sea Link (teal route)", 16, DistrictServicesView.BRIDGE)
	_show_place_list(places)


func _show_sea_link() -> void:
	_page_header("Bandra–Worli Sea Link")
	var navigation := HBoxContainer.new()
	navigation.add_theme_constant_override("separation", 10)
	_content.add_child(navigation)
	var back := _button(navigation, "BackButton", "Back to landmarks", _show_page.bind(&"landmarks"))
	back.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_focus.call_deferred(back)
	var model := SeaLinkPreview.new()
	model.name = "SeaLinkModel"
	var change_view := _button(navigation, "RotateSeaLinkButton", "Change view", model.rotate_view)
	change_view.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_content.add_child(model)
	_label(_content, "Bandra channel · 600 m span over Mahim Bay", 16, MUTED).autowrap_mode = TextServer.AUTOWRAP_WORD_SMART


func _show_place_list(places: Array[Dictionary]) -> void:
	for index in places.size():
		var record := places[index]
		var playable: bool = record["playable"]
		var district_label := "  ·  Beyond playable streets" if not playable else ""
		var caption := "%d. %s  ·  %s%s" % [index + 1, record["label"], record["kind"], district_label]
		_label(_content, caption, 16, CREAM if playable else MUTED).autowrap_mode = TextServer.AUTOWRAP_WORD_SMART


func _show_profiles() -> void:
	_page_header("Profiles")
	_label(_content, "Active profile", 19, MUTED)
	var selector := OptionButton.new()
	selector.name = "ProfileSelector"
	selector.accessibility_name = "Active profile"
	selector.custom_minimum_size.y = 50
	selector.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
	_style_button(selector)
	var active_index := 0
	for profile: Dictionary in preferences.profiles:
		if String(profile["id"]) == preferences.active_profile_id:
			active_index = selector.item_count
		selector.add_item(String(profile["name"]))
	selector.select(active_index)
	selector.item_selected.connect(_select_profile)
	_content.add_child(selector)
	_space(_content, 5)
	_label(_content, "Profile name", 19, MUTED)
	_profile_name = LineEdit.new()
	_profile_name.name = "ProfileNameInput"
	_profile_name.accessibility_name = "Profile name"
	_profile_name.placeholder_text = "Enter a name"
	_profile_name.max_length = 32
	_profile_name.custom_minimum_size.y = 50
	_profile_name.clear_button_enabled = true
	_content.add_child(_profile_name)
	_button(_content, "CreateProfileButton", "Create profile", _create_profile, true)
	_button(_content, "RenameProfileButton", "Rename active profile", _rename_profile)
	_notice = _label(_content, "", 17, GOLD)
	_back_button()
	_focus.call_deferred(selector)


func _select_profile(index: int) -> void:
	var profile: Dictionary = preferences.profiles[index]
	var result: Error = preferences.select_profile(String(profile["id"]))
	_show_page(&"profiles")
	_notice.text = "Profile selected." if result == OK else _profile_error(result)


func _create_profile() -> void:
	var result: Error = preferences.create_profile(_profile_name.text)
	if result == OK:
		_show_page(&"profiles")
	_notice.text = "Profile created." if result == OK else _profile_error(result)


func _rename_profile() -> void:
	var result: Error = preferences.rename_profile(preferences.active_profile_id, _profile_name.text)
	if result == OK:
		_show_page(&"profiles")
	_notice.text = "Profile renamed." if result == OK else _profile_error(result)


func _profile_error(result: Error) -> String:
	match result:
		ERR_INVALID_PARAMETER: return "Enter a valid name of up to 32 characters."
		ERR_ALREADY_EXISTS: return "A profile already uses that name."
		ERR_OUT_OF_MEMORY: return "This device has reached its profile limit."
		_: return "The profile change could not be saved."


func _show_settings() -> void:
	_settings_section("Gameplay")
	_live_map = _setting_toggle("LiveMapToggle", "Live Map", preferences.live_map)
	_settings_section("Controls")
	_look = _slider("LookSensitivitySlider", "Camera Sensitivity", 0.25, 2.0, 0.05, preferences.look_sensitivity, false)
	if not Controls.uses_touch_ui():
		_route_button("ControlBindingsButton", "Control Bindings", &"bindings")
	_settings_section("Audio")
	_volume = _slider("MasterVolumeSlider", "Master Volume", 0.0, 1.0, 0.01, preferences.master_volume, true)
	_dialogue_volume = _slider("DialogueVolumeSlider", "Dialogue Volume", 0.0, 1.0, 0.01, preferences.dialogue_volume, true)
	_settings_section("Display")
	var desktop_display: bool = preferences.supports_fullscreen and not Controls.uses_touch_ui()
	_fullscreen = null
	_vsync = null
	if desktop_display:
		_fullscreen = _setting_toggle("FullscreenToggle", "Window Mode", preferences.fullscreen, "Windowed", "Fullscreen")
	_quality = _setting_choice("GraphicsQuality", "Graphics Quality", ["Low", "Medium", "High"], preferences.graphics_quality)
	if desktop_display:
		_vsync = _setting_toggle("VSyncToggle", "VSync", preferences.vsync)
	_settings_section("Accessibility")
	_subtitles = _setting_toggle("SubtitlesToggle", "Subtitles", preferences.subtitle_enabled)
	_speaker_names = _setting_toggle("SpeakerNamesToggle", "Speaker Names", preferences.subtitle_speaker_names)
	_subtitle_size = _setting_choice("SubtitleSize", "Subtitle Size", ["Standard", "Large"], int(preferences.subtitle_large))
	_subtitles.toggled.connect(_set_subtitle_controls_enabled)
	_set_subtitle_controls_enabled(_subtitles.button_pressed)
	_build_settings_header({
		"Gameplay": _live_map,
		"Controls": _look,
		"Audio": _volume,
		"Display": _fullscreen if is_instance_valid(_fullscreen) else _quality,
		"Accessibility": _subtitles,
	})
	_build_settings_footer()
	_focus.call_deferred(_live_map)


func _settings_section(title: String) -> void:
	var rule := HSeparator.new()
	_content.add_child(rule)
	_settings_targets[title] = _label(_content, title, 21, GOLD)


func _build_settings_header(fields: Dictionary) -> void:
	_settings_header = VBoxContainer.new()
	_settings_header.add_theme_constant_override("separation", 8)
	add_child(_settings_header)
	_label(_settings_header, "AAMCHI MUMBAI GAME", 16, GOLD)
	var heading := _label(_settings_header, "Settings", 46, CREAM)
	heading.add_theme_font_override("font", _display_font())
	var sections := HFlowContainer.new()
	sections.add_theme_constant_override("h_separation", 6)
	sections.add_theme_constant_override("v_separation", 6)
	_settings_header.add_child(sections)
	for caption: String in fields:
		var jump := _button(sections, "JumpTo" + caption, caption, _jump_to_setting.bind(caption))
		jump.text_overrun_behavior = TextServer.OVERRUN_NO_TRIMMING
		jump.custom_minimum_size.y = 44 if Controls.uses_touch_ui() else 37
		jump.add_theme_font_size_override("font_size", 16)
		for state: StringName in [&"normal", &"hover", &"pressed", &"focus"]:
			var style := jump.get_theme_stylebox(state).duplicate() as StyleBoxFlat
			style.content_margin_left = 11.0
			style.content_margin_right = 11.0
			jump.add_theme_stylebox_override(state, style)
		jump.focus_neighbor_bottom = jump.get_path_to(fields[caption])
	_settings_header.minimum_size_changed.connect(func(): _position_content.call_deferred())


func _jump_to_setting(caption: String) -> void:
	var section := _settings_targets.get(caption) as Control
	if is_instance_valid(section):
		_scroll.scroll_vertical = roundi(section.position.y)


func _setting_toggle(node_name: String, caption: String, value: bool, off := "Off", on := "On") -> CheckButton:
	var row := _settings_row(caption)
	var toggle := CheckButton.new()
	toggle.name = node_name
	toggle.accessibility_name = caption
	toggle.custom_minimum_size = Vector2(132, 42)
	toggle.button_pressed = value
	toggle.text = on if value else off
	toggle.toggled.connect(func(enabled: bool): toggle.text = on if enabled else off)
	row.add_child(toggle)
	return toggle


func _setting_choice(node_name: String, caption: String, items: PackedStringArray, value: int) -> OptionButton:
	var row := _settings_row(caption)
	var choices := OptionButton.new()
	choices.name = node_name
	choices.accessibility_name = caption
	choices.custom_minimum_size = Vector2(132, 42)
	_style_button(choices)
	for item: String in items:
		choices.add_item(item)
	choices.select(value)
	row.add_child(choices)
	return choices


func _settings_row(caption: String) -> HBoxContainer:
	var row := HBoxContainer.new()
	_content.add_child(row)
	var label := _label(row, caption, 19, CREAM)
	label.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	return row


func _set_subtitle_controls_enabled(enabled: bool) -> void:
	_speaker_names.disabled = not enabled
	_subtitle_size.disabled = not enabled


func _build_settings_footer() -> void:
	_settings_footer = VBoxContainer.new()
	_settings_footer.add_theme_constant_override("separation", 5)
	add_child(_settings_footer)
	_notice = _label(_settings_footer, "", 16, GOLD)
	_notice.accessibility_live = AccessibilityServer.LIVE_POLITE
	var actions := HBoxContainer.new()
	actions.add_theme_constant_override("separation", 10)
	_settings_footer.add_child(actions)
	_button(actions, "ApplySettingsButton", "Apply Settings", _apply_settings, true).size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_button(actions, "BackButton", "Back", _show_page.bind(&"top")).custom_minimum_size.x = 120
	_settings_footer.minimum_size_changed.connect(func(): _position_content.call_deferred())
	_position_content()


func _apply_settings() -> void:
	var changes := {
		"master_volume": _volume.value,
		"dialogue_volume": _dialogue_volume.value,
		"look_sensitivity": _look.value,
		"live_map": _live_map.button_pressed,
		"graphics_quality": _quality.selected,
		"subtitle_enabled": _subtitles.button_pressed,
		"subtitle_speaker_names": _speaker_names.button_pressed,
		"subtitle_large": _subtitle_size.selected == 1,
	}
	if is_instance_valid(_fullscreen):
		changes["fullscreen"] = _fullscreen.button_pressed
		changes["vsync"] = _vsync.button_pressed
	var result: Error = preferences.update_settings(changes)
	_notice.text = "Settings saved." if result == OK else "Settings could not be saved."


func _show_bindings() -> void:
	_page_header("Control bindings")
	_button(_content, "BindingsBackButton", "Back to settings", func(): _show_page(&"settings"))
	var devices := HBoxContainer.new()
	devices.add_theme_constant_override("separation", 8)
	_content.add_child(devices)
	var keyboard := _button(devices, "KeyboardBindingsButton", "Keyboard", _select_binding_device.bind(Controls.KEYBOARD), _binding_device == Controls.KEYBOARD)
	var gamepad := _button(devices, "GamepadBindingsButton", "Gamepad", _select_binding_device.bind(Controls.GAMEPAD), _binding_device == Controls.GAMEPAD)
	keyboard.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	gamepad.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_focus.call_deferred(keyboard if _binding_device == Controls.KEYBOARD else gamepad)
	_notice = _label(_content, "Select an action to change its binding.", 17, GOLD)
	_notice.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	for action: String in Controls.actions_for(_binding_device):
		var row := HBoxContainer.new()
		row.add_theme_constant_override("separation", 8)
		_content.add_child(row)
		_label(row, Controls.ACTION_LABELS[action], 18, CREAM).size_flags_horizontal = Control.SIZE_EXPAND_FILL
		var binding := Controls.label(action, _binding_device)
		var button := _button(row, "Bind_" + action, binding, _begin_binding.bind(action))
		button.custom_minimum_size.x = 194.0
	_button(_content, "RestoreBindingsButton", "Restore defaults for this device", _restore_bindings)


func _select_binding_device(device: String) -> void:
	_binding_device = device
	_show_page(&"bindings")


func _begin_binding(action: String) -> void:
	if is_instance_valid(_binding_button):
		_binding_button.text = Controls.label(_binding_action, _binding_device)
	_binding_action = action
	_binding_button = _content.find_child("Bind_" + action, true, false) as Button
	_binding_button.text = "Waiting for input…"
	_notice.text = "Press a key. Esc cancels." if _binding_device == Controls.KEYBOARD else "Press a button or move a stick firmly. B cancels."


func capture_control_input(event: InputEvent) -> bool:
	if _binding_action.is_empty() or not is_visible_in_tree():
		return false
	if event.is_action_pressed(&"ui_cancel"):
		_finish_binding("Binding unchanged.")
		return true
	if Controls.input_device(event) != _binding_device:
		return false
	if event is InputEventJoypadMotion:
		if absf(event.axis_value) < 0.75:
			return true
		if _binding_action == "pause_game":
			_notice.text = "Choose a button for Pause."
			return true
	elif not event.is_pressed() or event.is_echo():
		return true
	var result: Error = preferences.set_control_binding(_binding_action, _binding_device, event)
	match result:
		OK: _finish_binding("Binding saved.")
		ERR_ALREADY_EXISTS:
			_binding_button.text = "Input in use"
			_notice.text = "Already assigned to %s. Choose another input." % Controls.conflict(_binding_action, _binding_device, event)
		ERR_INVALID_PARAMETER:
			_binding_button.text = "Try another input"
			_notice.text = "Choose another input."
		_: _finish_binding("The binding could not be saved.")
	return true


func _finish_binding(message: String) -> void:
	_binding_button.text = Controls.label(_binding_action, _binding_device)
	_binding_action = ""
	_binding_button = null
	_notice.text = message


func _restore_bindings() -> void:
	var result: Error = preferences.reset_control_bindings(_binding_device)
	_show_page(&"bindings")
	_notice.text = "Default bindings restored." if result == OK else "The bindings could not be saved."


func _slider(node_name: String, caption: String, minimum: float, maximum: float, step: float, value: float, percent: bool) -> HSlider:
	var row := HBoxContainer.new()
	_content.add_child(row)
	_label(row, caption, 20, CREAM).size_flags_horizontal = Control.SIZE_EXPAND_FILL
	var readout := _label(row, _setting_value(value, percent), 18, GOLD)
	var slider := HSlider.new()
	slider.name = node_name
	slider.accessibility_name = caption
	slider.min_value = minimum
	slider.max_value = maximum
	slider.step = step
	slider.value = value
	slider.custom_minimum_size.y = 42
	slider.value_changed.connect(func(updated: float): readout.text = _setting_value(updated, percent))
	_content.add_child(slider)
	return slider


func _setting_value(value: float, percent: bool) -> String:
	return "%d%%" % roundi(value * 100.0) if percent else "%.2f×" % value


func _show_help() -> void:
	_page_header("Controls")
	_focus.call_deferred(_back_button())
	if _paused_menu:
		_route_button("CreditsButton", "Credits", &"credits")
	if Controls.uses_touch_ui():
		_control_group("On foot", {
			"Left stick": "Walk near the center, run at the outer edge",
			"Drag the right side": "Look around",
			"Jump": "Jump",
			"Interact": "Talk, enter or mount",
		})
		_control_group("Driving", {
			"Left stick": "Steer and control speed",
			"Brake": "Slow down and stop",
			"Interact": "Exit when stopped",
			"Refuel": "Fill the Bullet 350 tank while stopped",
		})
		_control_group("General", {"Reset": "Return to the start", "Pause": "Open the pause menu"})
	else:
		var keys := Controls.KEYBOARD
		var pad := Controls.GAMEPAD
		var movement := Controls.direction_label(Controls.MOVE_ACTIONS, keys)
		_control_group("On foot", {
			movement: "Walk",
			Controls.label("run", keys): "Run while moving",
			Controls.label("brake", keys): "Jump",
			"Mouse": "Look around",
			Controls.label("interact", keys): "Talk, enter or mount",
			Controls.label("cycle_parked_vehicle", keys): "Change the model at a parking bay",
		})
		_control_group("Driving", {
			movement: "Steer and control speed",
			Controls.label("brake", keys): "Brake",
			Controls.label("interact", keys): "Exit when stopped",
			Controls.label("refuel_bullet", keys) if not Controls.label("refuel_bullet", keys).is_empty() else "Unbound":
				"Refill a working fuel tank while stopped",
		})
		_control_group("General", {
			Controls.label("recover", keys): "Return to the start",
			Controls.label("pause_game", keys): "Pause",
		})
		_control_group("Gamepad", {
			Controls.direction_label(Controls.MOVE_ACTIONS, pad): "Walk, steer and control speed",
			Controls.direction_label(Controls.LOOK_ACTIONS, pad): "Look around",
			Controls.label("run", pad): "Run while moving",
			Controls.label("interact", pad): "Talk, enter, mount or exit",
			Controls.label("cycle_parked_vehicle", pad): "Change the model at a parking bay",
			Controls.label("brake", pad): "Jump on foot / brake while driving",
			Controls.label("refuel_bullet", pad) if not Controls.label("refuel_bullet", pad).is_empty() else "Unbound":
				"Refill a working fuel tank while stopped",
			Controls.label("recover", pad): "Return to the start",
			Controls.label("pause_game", pad): "Pause",
			"D-pad / left stick": "Navigate menus",
			"A / B": "Select / go back in menus",
		})


func _control_group(title: String, bindings: Dictionary) -> void:
	_label(_content, title, 22, GOLD)
	var table := GridContainer.new()
	table.columns = 2
	table.add_theme_constant_override("h_separation", 18)
	table.add_theme_constant_override("v_separation", 7)
	_content.add_child(table)
	for binding: String in bindings:
		var input_label := _label(table, binding, 17, CREAM)
		if not Controls.uses_touch_ui():
			var font := input_label.get_theme_font("font")
			var width := font.get_string_size(binding, HORIZONTAL_ALIGNMENT_LEFT, -1, 17).x
			input_label.custom_minimum_size.x = minf(ceilf(width) + 1.0, 220.0)
			input_label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
		var action := _label(table, bindings[binding], 17, MUTED)
		action.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		action.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART


func _show_credits() -> void:
	_page_header("Credits")
	var back := _button(_content, "BackButton", "Back", _show_page.bind(_credits_parent))
	if not ResourceLoader.exists(CREDITS):
		_label(_content, "Credit information is unavailable.", 18, MUTED)
		_focus.call_deferred(back)
		return
	var credit_data: Script = load(CREDITS)
	var credit_constants := credit_data.get_script_constant_map()
	var sections: Array = credit_constants[&"SECTIONS"]
	for section: Dictionary in sections:
		_add_credit_section(_content, section)
	var vehicle_notices := VBoxContainer.new()
	vehicle_notices.name = "VehicleLicenseNotices"
	vehicle_notices.hide()
	var disclosure := _button(_content, "VehicleLicenseNoticesButton", "Vehicle license notices", func() -> void:
		vehicle_notices.visible = not vehicle_notices.visible
	)
	disclosure.toggle_mode = true
	_content.add_child(vehicle_notices)
	_add_credit_section(vehicle_notices, credit_constants[&"VEHICLE_LICENSE_NOTICES"])
	_notice = _label(_content, "", 17, GOLD)
	_focus.call_deferred(back)


func _add_credit_section(parent: Control, section: Dictionary) -> void:
	_space(parent, 5)
	_label(parent, String(section["title"]), 21, GOLD)
	var paragraph := _label(parent, String(section["body"]), 17, CREAM)
	paragraph.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	for item: Dictionary in section.get("links", []):
		var address := String(item["url"])
		# Credits use authored external web URLs. No user data is passed to the shell.
		if address.begins_with("https://"):
			_button(parent, "CreditLink", String(item["label"]), _open_credit.bind(address))


func _open_credit(address: String) -> void:
	var result := OS.shell_open(address)
	_notice.text = "" if result == OK else "The link could not be opened."


func _page_header(caption: String) -> void:
	_label(_content, "AAMCHI MUMBAI GAME", 16, GOLD)
	var title := _label(_content, caption, 49, CREAM)
	title.add_theme_font_override("font", _display_font())
	_space(_content, 7)


func _back_button() -> Button:
	return _button(_content, "BackButton", "Back", func(): _show_page(&"top"))


func _route_button(node_name: String, caption: String, page: StringName) -> void:
	_button(_content, node_name, caption, _show_page.bind(page))


func _focus(control: Control) -> void:
	if is_instance_valid(control) and control.is_inside_tree() and control.is_visible_in_tree():
		control.grab_focus()


func _button(parent: Control, node_name: String, caption: String, handler: Callable, primary := false) -> Button:
	var button := Button.new()
	button.name = node_name
	button.text = caption
	button.alignment = HORIZONTAL_ALIGNMENT_LEFT
	button.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
	button.custom_minimum_size.y = 44 if _page == &"top" and not Controls.uses_touch_ui() else 48
	button.mouse_default_cursor_shape = Control.CURSOR_POINTING_HAND
	_style_button(button, primary)
	button.pressed.connect(handler)
	parent.add_child(button)
	return button


func _label(parent: Control, caption: String, font_size: int, color: Color) -> Label:
	var label := Label.new()
	label.text = caption
	label.add_theme_font_size_override("font_size", font_size)
	label.add_theme_color_override("font_color", color)
	parent.add_child(label)
	return label


func _space(parent: Control, height: float) -> void:
	var spacer := Control.new()
	spacer.custom_minimum_size.y = height
	spacer.mouse_filter = Control.MOUSE_FILTER_IGNORE
	parent.add_child(spacer)


func _position_content() -> void:
	var left := clampf(size.x * 0.052, 22.0, 80.0)
	var top := clampf(size.y * 0.063, 16.0, 48.0)
	var preferred_width := 460.0 if _page == &"top" else 510.0
	if _page in [&"map", &"district_services", &"landmarks"]:
		preferred_width = 620.0
	elif _page == &"sea_link":
		preferred_width = 860.0
	var width := minf(preferred_width, size.x - left * 2.0)
	var scroll_height := size.y - top * 2.0
	var scroll_top := top
	if is_instance_valid(_settings_header):
		var header_height := _settings_header.get_combined_minimum_size().y
		_settings_header.position = Vector2(left, top)
		_settings_header.size = Vector2(width, header_height)
		scroll_top += header_height + 12.0
		scroll_height -= header_height + 12.0
	if is_instance_valid(_settings_footer):
		var footer_height := _settings_footer.get_combined_minimum_size().y
		_settings_footer.position = Vector2(left, size.y - top - footer_height)
		_settings_footer.size = Vector2(width, footer_height)
		scroll_height -= footer_height + 12.0
	_scroll.position = Vector2(left, scroll_top)
	_scroll.size = Vector2(width, maxf(scroll_height, 1.0))


func _add_backdrop(backdrop: Control) -> void:
	backdrop.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(backdrop)
	backdrop.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)


func _read_texture(path: String) -> Texture2D:
	return load(path) as Texture2D if ResourceLoader.exists(path, "Texture2D") else null


func _make_shade() -> GradientTexture2D:
	var gradient := Gradient.new()
	gradient.offsets = PackedFloat32Array([0.0, 0.36, 0.65, 1.0])
	gradient.colors = PackedColorArray([
		Color(0.035, 0.067, 0.109, 0.99), Color(0.035, 0.067, 0.109, 0.96),
		Color(0.035, 0.067, 0.109, 0.31), Color(0.035, 0.067, 0.109, 0.06),
	])
	var texture := GradientTexture2D.new()
	texture.gradient = gradient
	texture.fill_from = Vector2(0.0, 0.5)
	texture.fill_to = Vector2(1.0, 0.5)
	texture.width = 256
	texture.height = 2
	return texture


func _display_font() -> FontVariation:
	var type := FontVariation.new()
	type.base_font = ThemeDB.fallback_font
	type.variation_embolden = 0.8
	return type


func _make_theme() -> Theme:
	var skin := Theme.new()
	skin.default_font_size = 20
	skin.set_color("font_color", "Label", CREAM)
	skin.set_color("font_color", "LineEdit", CREAM)
	skin.set_color("font_placeholder_color", "LineEdit", MUTED)
	skin.set_stylebox("normal", "LineEdit", _panel(PANEL, BORDER))
	skin.set_stylebox("focus", "LineEdit", _panel(Color.TRANSPARENT, GOLD, 2))
	skin.set_stylebox("slider", "HSlider", _panel(PANEL, BORDER))
	skin.set_stylebox("grabber_area", "HSlider", _panel(Color("a7804e"), Color("a7804e")))
	skin.set_stylebox("grabber_area_highlight", "HSlider", _panel(GOLD, GOLD))
	return skin


func _style_button(button: Button, primary := false) -> void:
	var normal := GOLD if primary else PANEL
	var edge := Color("f8d9a7") if primary else BORDER
	var text := Color("1b1410") if primary else CREAM
	var hover := Color("ffdda7") if primary else Color("28405a")
	button.add_theme_stylebox_override("normal", _panel(normal, edge))
	button.add_theme_stylebox_override("hover", _panel(hover, GOLD))
	button.add_theme_stylebox_override("pressed", _panel(hover.darkened(0.09), GOLD))
	button.add_theme_stylebox_override("focus", _panel(Color.TRANSPARENT, Color("fff0c9"), 2))
	for style: StringName in [&"font_color", &"font_hover_color", &"font_pressed_color", &"font_focus_color"]:
		button.add_theme_color_override(style, text)


func _panel(fill: Color, edge: Color, width := 1) -> StyleBoxFlat:
	var style := StyleBoxFlat.new()
	style.bg_color = fill
	style.border_color = edge
	style.set_border_width_all(width)
	style.set_corner_radius_all(7)
	style.content_margin_left = 18.0
	style.content_margin_right = 18.0
	return style
