extends CanvasLayer
## HUD de Rescoldo: solo lee la nave (grupo "player") y res://balance.json.
## En el centro solo asoma, junto al borde, una flecha con la distancia.

## Fases del objetivo, en orden.
enum Step { IRON, UPGRADE, CRYSTAL, BEACON }

const PLAYER_GROUP: StringName = &"player"
const AMOUNT_EPSILON := 0.001
const NO_BINDING := "-"
const ALIGN_RIGHT := HORIZONTAL_ALIGNMENT_RIGHT
const ALIGN_CENTER := HORIZONTAL_ALIGNMENT_CENTER
const DARK_COLOR := Color(0.04, 0.03, 0.08)

const KEY_NAMES: Dictionary = {
	"Space": "Espacio",
	"Left": "Izq.",
	"Right": "Der.",
	"Up": "Arriba",
	"Down": "Abajo",
	"Enter": "Intro",
	"Escape": "Esc",
	"Shift": "Mayús",
}

const PAD_NAMES: Dictionary = {
	JOY_BUTTON_A: "A",
	JOY_BUTTON_B: "B",
	JOY_BUTTON_X: "X",
	JOY_BUTTON_Y: "Y",
	JOY_BUTTON_BACK: "Select",
	JOY_BUTTON_START: "Start",
	JOY_BUTTON_LEFT_STICK: "L3",
	JOY_BUTTON_RIGHT_STICK: "R3",
	JOY_BUTTON_LEFT_SHOULDER: "LB",
	JOY_BUTTON_RIGHT_SHOULDER: "RB",
	JOY_BUTTON_DPAD_UP: "Cruceta arriba",
	JOY_BUTTON_DPAD_DOWN: "Cruceta abajo",
	JOY_BUTTON_DPAD_LEFT: "Cruceta izq.",
	JOY_BUTTON_DPAD_RIGHT: "Cruceta der.",
}

@export_group("Distribución")
@export var top_height := 90.0
@export var bottom_height := 130.0
@export var margin := 16.0
@export var gap := 10.0
@export var iron_width := 130.0
@export var help_width := 304.0
@export var side_width := 398.0
@export var arrow_inset := 28.0

@export_group("Texto")
@export var title_size := 22
@export var body_size := 16
@export var small_size := 15
@export var notice_size := 20

@export_group("Avisos")
@export var crash_notice_time := 1.5
@export var blink_speed := 18.0
@export_range(0.0, 1.0) var low_fuel_ratio := 0.3
## Redondeo de la distancia, para que la cifra no parpadee.
@export_range(1.0, 100.0) var distance_step := 10.0

@export_group("Colores")
@export var strip_color := Color(0.04, 0.03, 0.08, 0.9)
@export var card_color := Color(0.11, 0.09, 0.16)
@export var ready_card_color := Color(0.25, 0.14, 0.08)
@export var edge_color := Color(0.34, 0.3, 0.42)
@export var empty_color := Color(0.22, 0.2, 0.28)
@export var text_color := Color(0.96, 0.95, 0.98)
@export var muted_color := Color(0.76, 0.74, 0.82)
@export var ember_color := Color(1.0, 0.62, 0.28)
@export var ice_color := Color(0.55, 0.85, 1.0)
@export var crystal_color := Color(0.85, 0.65, 1.0)
@export var danger_color := Color(1.0, 0.45, 0.4)
@export var success_color := Color(0.6, 0.95, 0.65)

var _balance: Dictionary = {}
var _upgrades: Array[Dictionary] = []
var _planets: Dictionary = {}
var _canvas: Control
var _font: Font
var _player: Node2D

# Datos de balance.json.
var _max_level := 1
var _extraction_radius := 0.0
var _iron_goal := 0
var _crystal_goal := 0
var _beacon_position := Vector2.ZERO
var _beacon_radius := 0.0
var _defeat_hull := 0
var _victory_text := ""
var _defeat_text := ""

# Lectura de la nave.
var _iron := 0.0
var _crystal := 0.0
var _fuel_ratio := 0.0
var _hull := 0
var _max_hull := 0
var _near_resource := ""
var _step: Step = Step.IRON
var _target := Vector2.ZERO
var _distance := 0

# Estado de los avisos.
var _player_id := 0
var _last_hull := 0
var _last_crystal := 0.0
var _lost_hull := 0
var _crash_left := 0.0
var _won := false
var _lost := false
var _clock := 0.0


func _ready() -> void:
	layer = 10
	process_mode = Node.PROCESS_MODE_ALWAYS
	_font = ThemeDB.fallback_font
	_load_balance()
	_apply_balance()
	_canvas = Control.new()
	_canvas.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(_canvas)
	_canvas.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_canvas.draw.connect(_on_canvas_draw)


func _physics_process(delta: float) -> void:
	_clock += delta
	_crash_left = maxf(_crash_left - delta, 0.0)
	_player = get_tree().get_first_node_in_group(PLAYER_GROUP) as Node2D
	if _player != null:
		_read_player()
	_canvas.queue_redraw()


func _read_player() -> void:
	_iron = _read(&"iron")
	_crystal = _read(&"crystal")
	_hull = roundi(_read(&"hull"))
	_max_hull = maxi(roundi(_read(&"max_hull")), _hull)
	_fuel_ratio = clampf(_read(&"fuel") / maxf(_read(&"max_fuel"), 0.01), 0.0, 1.0)

	# Una nave nueva significa una partida nueva.
	var id: int = _player.get_instance_id()
	if id != _player_id:
		_player_id = id
		_last_hull = _hull
		_last_crystal = _crystal
		_crash_left = 0.0
		_won = false

	if _hull < _last_hull:
		_lost_hull = _last_hull - _hull
		_crash_left = crash_notice_time
	_last_hull = _hull
	_lost = _hull <= _defeat_hull

	var place: Vector2 = _player.global_position
	if InputMap.has_action(&"restart") and Input.is_action_just_pressed(&"restart"):
		_won = false
	elif not _lost and place.distance_to(_beacon_position) <= _beacon_radius:
		# La baliza puede haber gastado ya los cristales.
		if maxf(_crystal, _last_crystal) + AMOUNT_EPSILON >= float(_crystal_goal):
			_won = true
	_last_crystal = _crystal

	_near_resource = ""
	for resource: String in _planets:
		var center: Vector2 = _planets[resource]
		if place.distance_to(center) <= _extraction_radius:
			_near_resource = resource
			break

	_step = _next_step()
	_target = _beacon_position
	var radius: float = _beacon_radius
	if _step == Step.IRON:
		_target = _planets.get("iron", _beacon_position)
		radius = _extraction_radius
	elif _step == Step.CRYSTAL:
		_target = _planets.get("crystal", _beacon_position)
		radius = _extraction_radius
	# Llega a cero donde ya se puede extraer o encender la baliza.
	var left: float = maxf(place.distance_to(_target) - radius, 0.0)
	_distance = roundi(ceilf(left / distance_step) * distance_step)


## Con los cristales a bordo, siempre baliza.
func _next_step() -> Step:
	if _crystal + AMOUNT_EPSILON >= float(_crystal_goal):
		return Step.BEACON
	for data: Dictionary in _upgrades:
		if roundi(_read(data["property"])) > 1:
			return Step.CRYSTAL
	if _iron + AMOUNT_EPSILON >= float(_iron_goal):
		return Step.UPGRADE
	return Step.IRON


func _read(property: StringName) -> float:
	var value: Variant = _player.get(property)
	if value is float or value is int:
		return float(value)
	return 0.0


func _on_canvas_draw() -> void:
	if _font == null:
		return
	var area: Vector2 = _canvas.size
	var bottom_y: float = area.y - bottom_height
	_canvas.draw_rect(Rect2(0.0, 0.0, area.x, top_height), strip_color)
	_canvas.draw_rect(Rect2(0.0, bottom_y, area.x, bottom_height), strip_color)
	_canvas.draw_rect(Rect2(0.0, top_height - 2.0, area.x, 2.0), edge_color)
	_canvas.draw_rect(Rect2(0.0, bottom_y, area.x, 2.0), edge_color)

	if _player != null:
		_draw_status()
		_draw_objective(area)
		_draw_notice(area)
		_draw_iron(bottom_y)
		_draw_upgrades(area, bottom_y)
		if not _won and not _lost:
			_draw_edge_arrow(area)
	_draw_help(area, bottom_y)


## Casco y combustible, arriba a la izquierda.
func _draw_status() -> void:
	var bar_x: float = margin + 108.0
	_text(Vector2(margin, 33.0), "Casco", body_size, text_color)
	var blink: bool = _crash_left > 0.0 and sin(_clock * blink_speed) > 0.0
	for index: int in _max_hull:
		var color: Color = ember_color if index < _hull else empty_color
		if blink and index >= _hull and index < _hull + _lost_hull:
			color = danger_color
		var segment := Rect2(bar_x + float(index) * 32.0, 18.0, 27.0, 18.0)
		_canvas.draw_rect(segment, color)
		_canvas.draw_rect(segment, edge_color, false, 1.0)

	var low: bool = _fuel_ratio <= low_fuel_ratio
	var fuel_color: Color = danger_color if low else ice_color
	_text(Vector2(margin, 69.0), "Combustible", body_size, text_color)
	var bar := Rect2(bar_x, 54.0, 155.0, 18.0)
	_canvas.draw_rect(bar, empty_color)
	_canvas.draw_rect(Rect2(bar.position, Vector2(bar.size.x * _fuel_ratio, bar.size.y)), fuel_color)
	_canvas.draw_rect(bar, edge_color, false, 1.0)
	if low:
		_text(Vector2(bar.end.x + 8.0, 69.0), "Busca hielo", body_size, danger_color)


## Cristales, fase, distancia y flecha, arriba a la derecha.
func _draw_objective(area: Vector2) -> void:
	var right: float = area.x - margin
	var left: float = right - side_width
	var width: float = side_width - 66.0
	var shown: int = mini(floori(_crystal + AMOUNT_EPSILON), _crystal_goal)
	_text(Vector2(left, 37.0), "Cristales %d/%d" % [shown, _crystal_goal], title_size, crystal_color)
	_text(Vector2(left, 69.0), _goal_text(), body_size, text_color, width, ALIGN_RIGHT)

	var center := Vector2(right - 25.0, 44.0)
	_canvas.draw_circle(center, 25.0, card_color)
	_canvas.draw_arc(center, 25.0, 0.0, TAU, 40, edge_color, 2.0)
	if _won:
		_canvas.draw_circle(center, 9.0, success_color)
	elif _step == Step.UPGRADE:
		_draw_arrow(center, PI * 0.5, 16.0)
	else:
		_draw_arrow(center, (_target - _player.global_position).angle(), 16.0)
		var label: String = "Distancia %d" % _distance if _distance > 0 else "Has llegado"
		_text(Vector2(left, 37.0), label, notice_size, _goal_color(), width, ALIGN_RIGHT)


func _goal_color() -> Color:
	return crystal_color if _step == Step.CRYSTAL else ember_color


func _goal_text() -> String:
	if _won:
		return "Objetivo cumplido"
	var goal := "vuelve a la baliza"
	match _step:
		Step.IRON:
			goal = "extrae hierro (%d/%d)" % [floori(_iron + AMOUNT_EPSILON), _iron_goal]
		Step.UPGRADE:
			goal = "elige una mejora abajo"
		Step.CRYSTAL:
			goal = "ve al planeta de cristal"
			if _near_resource == "crystal":
				goal = "extrae cristal aquí"
	return "Objetivo %d/%d: %s" % [int(_step) + 1, Step.size(), goal]


## Un solo aviso a la vez: final, choque o extracción.
func _draw_notice(area: Vector2) -> void:
	var left: float = margin + side_width + gap
	var box := Rect2(left, 10.0, area.x - left * 2.0, top_height - 22.0)
	if _won or _lost:
		var color: Color = success_color if _won else danger_color
		_panel(box, card_color, color)
		_centered(box, 28.0, _victory_text if _won else _defeat_text, notice_size, color)
		_centered(box, 54.0, "Reiniciar: " + _controls(&"restart"), body_size, text_color)
	elif _crash_left > 0.0:
		_panel(box, card_color, danger_color)
		_centered(box, 41.0, "¡Choque! Casco -%d" % _lost_hull, title_size, danger_color)
	elif not _near_resource.is_empty():
		var resource: String = str(_value("resources.%s.name" % _near_resource)).to_lower()
		_panel(box, card_color, edge_color)
		_centered(box, 28.0, "Mantén para extraer %s" % resource, body_size + 2, text_color)
		_centered(box, 54.0, _controls(&"mine"), body_size + 2, ember_color)


func _draw_iron(bottom_y: float) -> void:
	var box := Rect2(margin, bottom_y + 8.0, iron_width, bottom_height - 16.0)
	_panel(box, card_color, edge_color)
	_centered(box, 30.0, "Hierro", body_size + 2, text_color)
	_centered(box, 80.0, str(floori(_iron + AMOUNT_EPSILON)), 42, ember_color)


func _draw_upgrades(area: Vector2, bottom_y: float) -> void:
	var left: float = margin + iron_width + gap
	var available: float = area.x - left - margin - help_width - gap
	var count: int = _upgrades.size()
	var width: float = (available - gap * float(count - 1)) / float(maxi(count, 1))
	for index: int in count:
		var x: float = left + float(index) * (width + gap)
		_draw_upgrade(Rect2(x, bottom_y + 8.0, width, bottom_height - 16.0), _upgrades[index])


## Tecla, nombre, niveles, efecto y coste de una mejora.
func _draw_upgrade(box: Rect2, data: Dictionary) -> void:
	var action: StringName = data["action"]
	var values: Array = data["values"]
	var cost: int = data["cost"]
	var level: int = clampi(roundi(_read(data["property"])), 1, _max_level)
	var maxed: bool = level >= _max_level
	var missing: int = maxi(ceili(float(cost) - _iron - AMOUNT_EPSILON), 0)
	var can_buy: bool = not maxed and missing == 0 and not _won and not _lost

	var border: Color = edge_color
	if maxed:
		border = success_color
	elif can_buy:
		border = ember_color
	_panel(box, ready_card_color if can_buy else card_color, border)

	var x: float = box.position.x + 10.0
	var y: float = box.position.y
	var inner: float = box.size.x - 20.0
	var main_color: Color = text_color if can_buy or maxed else muted_color

	var key: String = _key(action)
	var key_width: float = maxf(_measure(key, body_size) + 14.0, 28.0)
	var key_color: Color = DARK_COLOR if can_buy else text_color
	var chip := Rect2(x, y + 8.0, key_width, 25.0)
	_canvas.draw_rect(chip, ember_color if can_buy else empty_color)
	_text(Vector2(x, y + 27.0), key, body_size, key_color, key_width, ALIGN_CENTER)
	_text(Vector2(chip.end.x + 8.0, y + 27.0), str(data["title"]), body_size + 2, main_color)
	_text(Vector2(x, y + 26.0), _pad(action), small_size, muted_color, inner, ALIGN_RIGHT)

	var now: String = values[level - 1]
	var levels: String = "Nivel actual %d (máximo)" % level
	var effect: String = "%s: %s" % [data["effect"], now]
	if not maxed:
		levels = "Nivel actual %d, siguiente %d" % [level, level + 1]
		effect += " a %s" % values[level]
	_text(Vector2(x, y + 54.0), levels, body_size, main_color, inner)
	_text(Vector2(x, y + 78.0), effect, body_size, main_color, inner)
	var last := Vector2(x, y + 102.0)
	if maxed:
		_text(last, "Mejora comprada", body_size, success_color, inner)
		return

	_text(last, "Coste: %d hierro" % cost, body_size, main_color, inner)
	var state: String = "Lista" if missing == 0 else "Faltan %d" % missing
	if missing == 1:
		state = "Falta 1"
	_text(last, state, body_size, ember_color if can_buy else muted_color, inner, ALIGN_RIGHT)


## Teclas y botones de mando, abajo a la derecha.
func _draw_help(area: Vector2, bottom_y: float) -> void:
	var x: float = area.x - margin - help_width
	var box := Rect2(x, bottom_y + 8.0, help_width, bottom_height - 16.0)
	_panel(box, card_color, edge_color)
	var rows: Array[Array] = [
		["Ayuda", "Teclado", "Mando"],
		[
			"Girar",
			_join(_key(&"turn_left"), _key(&"turn_right")),
			_join(_pad(&"turn_left"), _pad(&"turn_right")),
		],
		["Acelerar", _key(&"thrust"), _pad(&"thrust")],
		["Disparar", _key(&"fire"), _pad(&"fire")],
		["Extraer", _key(&"mine"), _pad(&"mine")],
		["Reiniciar", _key(&"restart"), _pad(&"restart")],
	]
	var y: float = box.position.y + 17.0
	for index: int in rows.size():
		var row: Array = rows[index]
		var color: Color = ember_color if index == 0 else text_color
		_text(Vector2(x + 10.0, y), str(row[0]), small_size, color, 78.0)
		_text(Vector2(x + 92.0, y), str(row[1]), small_size, color, 90.0)
		_text(Vector2(x + 186.0, y), str(row[2]), small_size, color, help_width - 192.0)
		y += 18.0


## Flecha en el borde: hacia las mejoras o un destino oculto.
func _draw_edge_arrow(area: Vector2) -> void:
	var free_area := Rect2(0.0, top_height, area.x, area.y - top_height - bottom_height)
	if _step == Step.UPGRADE:
		var cards_x: float = (area.x + iron_width - help_width) * 0.5
		_draw_arrow(Vector2(cards_x, free_area.end.y - arrow_inset), PI * 0.5, 20.0)
		return
	var on_screen: Vector2 = _player.get_viewport().get_canvas_transform() * _target
	if free_area.has_point(on_screen):
		return
	var center: Vector2 = free_area.get_center()
	var offset: Vector2 = on_screen - center
	var half: Vector2 = free_area.size * 0.5 - Vector2.ONE * arrow_inset
	var ratio: float = minf(
		half.x / maxf(absf(offset.x), 0.01), half.y / maxf(absf(offset.y), 0.01)
	)
	var spot: Vector2 = center + offset * ratio
	_draw_arrow(spot, offset.angle(), 20.0)
	if _distance <= 0:
		return

	# La cifra va detrás de la flecha, con contorno.
	var label := str(_distance)
	var half_width: float = _measure(label, notice_size) * 0.5
	var back: Vector2 = -offset.normalized()
	var origin: Vector2 = spot + Vector2(back.x * (half_width + 26.0), back.y * 36.0)
	origin += Vector2(-half_width, 7.0)
	_canvas.draw_string_outline(
		_font, origin, label, HORIZONTAL_ALIGNMENT_LEFT, -1.0, notice_size, 6, DARK_COLOR
	)
	_text(origin, label, notice_size, _goal_color())


func _draw_arrow(center: Vector2, angle: float, length: float) -> void:
	var points := PackedVector2Array([
		Vector2(length, 0.0),
		Vector2(-length * 0.7, -length * 0.7),
		Vector2(-length * 0.3, 0.0),
		Vector2(-length * 0.7, length * 0.7),
	])
	points = Transform2D(angle, center) * points
	_canvas.draw_colored_polygon(points, _goal_color())
	points.append(points[0])
	_canvas.draw_polyline(points, DARK_COLOR, 2.0, true)


func _panel(box: Rect2, fill: Color, border: Color) -> void:
	_canvas.draw_rect(box, fill)
	_canvas.draw_rect(box, border, false, 2.0)


func _text(
	origin: Vector2, text: String, font_size: int, color: Color,
	width: float = -1.0, alignment: HorizontalAlignment = HORIZONTAL_ALIGNMENT_LEFT
) -> void:
	_canvas.draw_string(_font, origin, text, alignment, width, font_size, color)


func _centered(box: Rect2, y: float, text: String, font_size: int, color: Color) -> void:
	var origin: Vector2 = box.position + Vector2(6.0, y)
	_text(origin, text, font_size, color, box.size.x - 12.0, ALIGN_CENTER)


func _measure(text: String, font_size: int) -> float:
	return _font.get_string_size(text, HORIZONTAL_ALIGNMENT_LEFT, -1.0, font_size).x


func _controls(action: StringName) -> String:
	return "%s / mando %s" % [_key(action), _pad(action)]


## Primera tecla asignada a la acción.
func _key(action: StringName) -> String:
	if not InputMap.has_action(action):
		return NO_BINDING
	for event: InputEvent in InputMap.action_get_events(action):
		if event is InputEventKey:
			var key_event: InputEventKey = event
			var title: String = key_event.as_text_keycode()
			if key_event.physical_keycode != KEY_NONE:
				title = key_event.as_text_physical_keycode()
			return str(KEY_NAMES.get(title, title))
	return NO_BINDING


## Primer botón o eje de mando asignado a la acción.
func _pad(action: StringName) -> String:
	if not InputMap.has_action(action):
		return NO_BINDING
	for event: InputEvent in InputMap.action_get_events(action):
		if event is InputEventJoypadButton:
			var index: int = (event as InputEventJoypadButton).button_index
			return str(PAD_NAMES.get(index, "Botón %d" % index))
		if event is InputEventJoypadMotion:
			return _axis_name(event as InputEventJoypadMotion)
	return NO_BINDING


func _axis_name(event: InputEventJoypadMotion) -> String:
	match event.axis:
		JOY_AXIS_TRIGGER_LEFT:
			return "LT"
		JOY_AXIS_TRIGGER_RIGHT:
			return "RT"
		JOY_AXIS_LEFT_X:
			return "Stick izq."
		JOY_AXIS_RIGHT_X:
			return "Stick der."
		JOY_AXIS_LEFT_Y, JOY_AXIS_RIGHT_Y:
			return "Stick arriba" if event.axis_value < 0.0 else "Stick abajo"
	return "Eje %d" % event.axis


func _join(first: String, second: String) -> String:
	if first == second or first == NO_BINDING:
		return second
	if second == NO_BINDING:
		return first
	return "%s / %s" % [first, second]


func _load_balance() -> void:
	var file := FileAccess.open("res://balance.json", FileAccess.READ)
	if file == null:
		push_error("No se puede abrir balance.json.")
		return
	var parsed: Variant = JSON.parse_string(file.get_as_text())
	if parsed is Dictionary:
		_balance = parsed
	else:
		push_error("balance.json no es válido.")


func _apply_balance() -> void:
	_max_level = maxi(roundi(_number("upgrades.max_level")), 1)
	_extraction_radius = _number("extraction.radius")
	_crystal_goal = roundi(_number("beacon.cost.crystal"))
	_beacon_position = Vector2(_number("beacon.position.x"), _number("beacon.position.y"))
	_beacon_radius = _number("beacon.activation_radius")
	_defeat_hull = roundi(_number("outcome.defeat.hull_threshold"))
	_victory_text = str(_value("outcome.victory.text"))
	_defeat_text = str(_value("outcome.defeat.text"))

	_add_upgrade("engine", &"upgrade", &"engine_level", "thrust_by_level")
	_add_upgrade("hull", &"upgrade_hull", &"hull_level", "max_hull_by_level")
	_add_upgrade("cannon", &"upgrade_gun", &"gun_level", "fire_interval_by_level")
	# La primera fase pide el hierro de la mejora más barata.
	_iron_goal = _upgrades[0]["cost"]
	for data: Dictionary in _upgrades:
		_iron_goal = mini(_iron_goal, int(data["cost"]))

	var planets: Variant = _value("planets")
	if not (planets is Array):
		return
	for planet: Dictionary in planets:
		var place: Dictionary = planet["position"]
		_planets[str(planet["resource"])] = Vector2(float(place["x"]), float(place["y"]))


func _add_upgrade(key: String, action: StringName, property: StringName, table: String) -> void:
	var values: Array[String] = []
	for level: int in range(1, _max_level + 1):
		var amount: float = _number("upgrades.%s.%s.%d" % [key, table, level])
		if key == "cannon":
			# Se muestra como disparos por segundo: más es mejor.
			values.append(("%.1f/s" % (1.0 / maxf(amount, 0.01))).replace(".", ","))
		else:
			values.append(str(roundi(amount)))
	_upgrades.append({
		"title": str(_value("upgrades.%s.name" % key)),
		"effect": str(_value("upgrades.%s.effect_text" % key)).get_slice(":", 0),
		"cost": roundi(_number("upgrades.%s.cost.iron" % key)),
		"action": action,
		"property": property,
		"values": values,
	})


## Busca un dato por su ruta, por ejemplo "beacon.cost.crystal".
func _value(path: String) -> Variant:
	var current: Variant = _balance
	for key: String in path.split("."):
		if not (current is Dictionary) or not (current as Dictionary).has(key):
			push_error("Falta el dato %s en balance.json." % path)
			return ""
		current = (current as Dictionary)[key]
	return current


func _number(path: String) -> float:
	var value: Variant = _value(path)
	if value is float or value is int:
		return float(value)
	return 0.0