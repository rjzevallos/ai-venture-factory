extends SceneTree
# Fixed player of the factory: opens the main scene of a generated project, presses the declared controls, measures what
# changes and saves what the player sees. The generated project never writes this file nor its script of steps, and it
# shares this process. The key that signs the report is read here, in _init: the engine creates this object before any
# autoload, scene or script of the project, so nobody else finds it on stdin. It is never stored in a member: only the
# pending call and then the local variables of _run hold it, and the results too.

func _init() -> void:
	_run.call_deferred(OS.read_string_from_stdin(256).strip_edges())

func _frames(count: int) -> void:
	for _i in count:
		await physics_frame
	await process_frame

func _shot(name: String) -> PackedByteArray:
	await RenderingServer.frame_post_draw
	var image := root.get_texture().get_image()
	if image == null:
		return PackedByteArray()
	var data := image.get_data()
	if image.get_width() > 1024:
		image.resize(1024, int(1024.0 * image.get_height() / image.get_width()), Image.INTERPOLATE_LANCZOS)
	image.save_png("/out/%s.png" % name)
	return data

func _value(step: Dictionary) -> Variant:
	var node := get_first_node_in_group(step.target)
	return null if node == null else node.get_indexed(NodePath(step.property))

func _size(value: Variant) -> float:
	match typeof(value):
		TYPE_BOOL, TYPE_INT, TYPE_FLOAT: return float(value)
		TYPE_VECTOR2, TYPE_VECTOR3, TYPE_VECTOR2I, TYPE_VECTOR3I: return value.length()
	return NAN

func _near(a: Variant, b: Variant, margin: float) -> bool:
	if typeof(a) != typeof(b):
		return false
	match typeof(a):
		TYPE_VECTOR2, TYPE_VECTOR3: return a.distance_to(b) <= margin
		TYPE_INT, TYPE_FLOAT: return absf(a - b) <= margin
	return a == b

func _judge(step: Dictionary, before: Variant, after: Variant, first: Variant) -> bool:
	var margin := float(step.get("tolerance", 1.0 if step.expect == "returns" else 0.001))
	match step.expect:
		"changes": return not _near(before, after, margin)
		"same": return _near(before, after, margin)
		"increases": return _size(after) > _size(before) + margin
		"decreases": return _size(after) < _size(before) - margin
		"returns": return _near(first, after, margin)
		"at-least": return _size(after) >= float(step.value)
		"at-most": return _size(after) <= float(step.value)
		"contains": return str(after).contains(str(step.value))
	return false

func _pad(step: Dictionary, down: bool) -> void:
	for control in step.get("pad", []):
		if control.has("button"):
			var press := InputEventJoypadButton.new()
			press.button_index = int(control.button)
			press.pressed = down
			press.pressure = 1.0 if down else 0.0
			Input.parse_input_event(press)
		else:
			var move := InputEventJoypadMotion.new()
			move.axis = int(control.axis)
			move.axis_value = float(control.value) if down else 0.0
			Input.parse_input_event(move)

func _run(key: String) -> void:
	while root == null or not root.is_inside_tree():
		await process_frame
	var rows := []
	var start := {}
	var steps: Array = JSON.parse_string(FileAccess.get_file_as_string("res://_factory_play.json"))
	var scene := str(ProjectSettings.get_setting("application/run/main_scene", ""))
	if scene.is_empty() or change_scene_to_file(scene) != OK:
		return _finish(key, rows, "the main scene does not open")
	await _frames(30)
	var picture: PackedByteArray = await _shot("00-start")
	var seen := {}
	for i in range(0, picture.size(), maxi(1, picture.size() / 4001)):
		seen[picture[i]] = true
	for step in steps:
		if step.has("target") and _value(step) != null and not start.has(step.target + "/" + step.property):
			start[step.target + "/" + step.property] = _value(step)
	var index := 0
	var drawn := 0  # frames really drawn while the steps are played, without the time of the pictures
	var played := 0
	for step in steps:
		index += 1
		var missing := []
		for action in step.get("press", []):
			if not InputMap.has_action(action):
				missing.append(action)
		var before: Variant = _value(step) if step.has("target") else picture
		if step.has("target") and before == null and step.expect != "returns":
			missing.append("node in group %s with %s" % [step.target, step.property])
		if missing:
			rows.append({"id": step.id, "passed": false, "detail": "not in the project: " + ", ".join(missing)})
			continue
		for action in step.get("press", []):
			Input.action_press(action)
			var event := InputEventAction.new()
			event.action = action
			event.pressed = true
			Input.parse_input_event(event)
		_pad(step, true)
		var frame := Engine.get_frames_drawn()
		var began := Time.get_ticks_usec()
		await _frames(int(60.0 * float(step.get("seconds", 0.5))))
		drawn += Engine.get_frames_drawn() - frame
		played += Time.get_ticks_usec() - began
		var middle: Variant = _value(step) if step.has("target") else null
		var shown: PackedByteArray = await _shot("%02d-%s" % [index, step.id])
		for action in step.get("press", []):
			Input.action_release(action)
			var event := InputEventAction.new()
			event.action = action
			Input.parse_input_event(event)
		_pad(step, false)
		await _frames(2)
		if step.has("target"):
			var passed := middle != null and _judge(step, before, middle, start.get(step.target + "/" + step.property))
			rows.append({"id": step.id, "passed": passed, "detail": "%s.%s: %s -> %s (expected: %s)" % [
				step.target, step.property, str(before).left(60), str(middle).left(60), step.expect]})
		else:
			var changed := shown != picture
			rows.append({"id": step.id, "passed": changed == (step.expect != "same"),
				"detail": "the picture changed" if changed else "the picture did not change"})
		picture = shown
	_finish(key, rows, "", seen.size() < 3, drawn * 1000000.0 / played if played > 500000 else 0.0)

func _finish(key: String, rows: Array, problem: String, blank := false, fps := 0.0) -> void:
	print("\n" + key + JSON.stringify({"problem": problem, "blank": blank, "steps": rows, "fps": snappedf(fps, 1.0),
		"nodes": get_node_count(), "size": [root.size.x, root.size.y]}))
	quit(0)
