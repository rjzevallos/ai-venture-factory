extends Area2D
## Planeta de Rescoldo: zona no sólida que entrega un recurso a la nave.
##
## Los números de juego salen de res://balance.json. Los valores exportados solo
## ajustan el aspecto y los avisos que ese archivo no define.
##
## Uso desde game.gd, con cualquiera de estas dos opciones antes de add_child():
##   - planet.setup(entrada), con un elemento de la lista "planets".
##   - planet.planet_id = "planet_iron" | "planet_ice" | "planet_crystal".
## El planeta toma su posición de esos datos y está en el grupo "planets".
##
## Al mantener "mine" dentro del radio llama a ship.collect(recurso, cantidad).
## La nave convierte el hielo en combustible: nunca se guarda ni paga mejoras.
## Los planetas no se agotan.

## Lados del planeta donde pueden ir los textos, por orden de preferencia.
enum Side { ABOVE, BELOW, RIGHT, LEFT }

const PLAYER_GROUP: StringName = &"player"
const PLANET_GROUP: StringName = &"planets"
const MINE_ACTION: StringName = &"mine"
const COLLECT_METHOD: StringName = &"collect"

## Identificador en balance.json. Se ignora si se ha llamado a setup().
@export var planet_id: String = "planet_iron"

@export_group("Celda de sites.svg")
## Columnas y filas de la lámina. Con 0 se deducen de su proporción.
@export_range(0, 8) var sheet_columns: int = 0
@export_range(0, 8) var sheet_rows: int = 0
## Orden de las siluetas en la lámina, de izquierda a derecha y de arriba abajo.
@export var cell_order: PackedStringArray = PackedStringArray(["craters", "ring", "prisms"])
## Tamaño de la celda respecto al diámetro visual del planeta.
@export var sprite_fill: float = 1.15

@export_group("Colores")
@export var iron_color: Color = Color(1.0, 0.58, 0.3)
@export var ice_color: Color = Color(0.55, 0.88, 1.0)
@export var crystal_color: Color = Color(0.85, 0.55, 1.0)
@export var core_color: Color = Color(1.0, 0.97, 0.88)
@export var outline_color: Color = Color(0.05, 0.03, 0.08)

@export_group("Radio de extracción")
@export_range(4, 96) var dash_count: int = 40
@export_range(0.1, 1.0) var dash_ratio: float = 0.6
@export var ring_width: float = 2.5
@export var ring_spin_speed: float = 0.5
@export_range(0.0, 1.0) var idle_alpha: float = 0.4
@export_range(0.0, 1.0) var ready_alpha: float = 0.8
@export_range(0.0, 1.0) var fill_alpha: float = 0.05
## Hasta qué múltiplo del radio se avisa de que la nave está lejos.
@export var far_notice_ratio: float = 1.6

@export_group("Haz")
@export var beam_width: float = 12.0
@export_range(0.0, 1.0) var beam_start_ratio: float = 0.6
@export var beam_ship_gap: float = 18.0
@export_range(1, 40) var mote_count: int = 12
@export var mote_size: float = 4.5
@export var mote_trips_per_second: float = 1.4
@export var mote_sway: float = 9.0

@export_group("Textos")
@export var name_font_size: int = 18
@export var status_font_size: int = 16
@export var text_gap: float = 18.0
@export var line_gap: float = 4.0
## Altura reservada a las franjas del HUD, en píxeles de la vista.
@export var hud_top_margin: float = 120.0
@export var hud_bottom_margin: float = 120.0
@export var side_margin: float = 16.0
## Semilado del cuadrado que se deja libre alrededor de la nave.
@export var ship_clearance: float = 48.0
## Espacio extra exigido para cambiar de lado; evita saltos continuos.
@export var side_switch_margin: float = 24.0
## Margen para considerar lleno el depósito y evitar parpadeos del aviso.
@export var full_fuel_margin: float = 0.05

# Estado público, solo de lectura para los demás archivos.
var is_extracting: bool = false
var is_ship_in_range: bool = false
var resource_id: String = ""

# Valores leídos de balance.json.
var _balance: Dictionary = {}
var _data: Dictionary = {}
var _title: String = ""
var _resource_name: String = ""
var _silhouette: String = ""
var _visual_radius: float = 1.0
var _extraction_radius: float = 1.0
var _rate: float = 0.0
var _fuel_per_ice: float = 0.0

# Estado interno.
var _ship: Node2D
var _sprite: Sprite2D
var _shape_node: CollisionShape2D
var _color: Color = Color.WHITE
var _clock: float = 0.0
var _spin: float = 0.0
var _unit_progress: float = 0.0
var _is_mine_held: bool = false
var _is_ship_near: bool = false
var _text_side: int = Side.ABOVE


func _init() -> void:
	add_to_group(PLANET_GROUP)
	# Sin capa ni máscara: ni la nave ni los disparos chocan con el planeta.
	collision_layer = 0
	collision_mask = 0
	monitoring = false
	monitorable = false


## Recibe un elemento de la lista "planets" de balance.json.
func setup(data: Dictionary) -> void:
	_data = data
	planet_id = str(data.get("id", planet_id))
	if is_node_ready():
		_apply_data()


func _ready() -> void:
	_load_balance()
	if _data.is_empty():
		_data = _find_planet(planet_id)
	_apply_data()


## Redibuja en cada fotograma: los textos dependen de la cámara y de la nave.
func _process(_delta: float) -> void:
	queue_redraw()


func _physics_process(delta: float) -> void:
	_clock += delta
	_update_ship_state()
	is_extracting = is_ship_in_range and _is_mine_held
	if is_extracting:
		_extract(delta)
		_spin = wrapf(_spin + ring_spin_speed * delta, 0.0, TAU)


# --- Extracción ---


## La distancia se mide de centro a centro, como indica balance.json.
func _update_ship_state() -> void:
	is_ship_in_range = false
	_is_ship_near = false
	_is_mine_held = false
	if not is_instance_valid(_ship):
		_ship = get_tree().get_first_node_in_group(PLAYER_GROUP) as Node2D
	if _ship == null or not _can_ship_mine():
		return
	var distance: float = global_position.distance_to(_ship.global_position)
	is_ship_in_range = distance <= _extraction_radius
	_is_ship_near = distance <= _extraction_radius * far_notice_ratio
	_is_mine_held = InputMap.has_action(MINE_ACTION) and Input.is_action_pressed(MINE_ACTION)


func _can_ship_mine() -> bool:
	if not _ship.has_method(COLLECT_METHOD):
		return false
	var enabled: Variant = _ship.get(&"controls_enabled")
	if enabled is bool and not enabled:
		return false
	return _ship_number(&"hull", 1.0) > 0.0


func _extract(delta: float) -> void:
	var amount: float = _rate * delta
	if amount <= 0.0:
		return
	_ship.call(COLLECT_METHOD, resource_id, amount)
	_unit_progress = fmod(_unit_progress + amount, 1.0)


func _is_tank_full() -> bool:
	if resource_id != "ice" or not is_instance_valid(_ship):
		return false
	var max_fuel: float = _ship_number(&"max_fuel", 0.0)
	return max_fuel > 0.0 and _ship_number(&"fuel", 0.0) >= max_fuel - full_fuel_margin


func _ship_number(property: StringName, fallback: float) -> float:
	var value: Variant = _ship.get(property)
	if value is float or value is int:
		return float(value)
	return fallback


# --- Datos ---


func _load_balance() -> void:
	var file: FileAccess = FileAccess.open("res://balance.json", FileAccess.READ)
	if file == null:
		push_error("No se puede abrir balance.json.")
		return
	var parsed: Variant = JSON.parse_string(file.get_as_text())
	if parsed is Dictionary:
		_balance = parsed
	else:
		push_error("balance.json no contiene datos válidos.")


func _find_planet(id: String) -> Dictionary:
	var planets: Variant = _balance.get("planets")
	if planets is Array:
		for entry: Variant in planets:
			if entry is Dictionary and str((entry as Dictionary).get("id", "")) == id:
				return entry
	push_error("No existe el planeta %s en balance.json." % id)
	return {}


func _apply_data() -> void:
	if _data.is_empty():
		return
	position = Vector2(_number(_data, "position.x"), _number(_data, "position.y"))
	resource_id = str(_data.get("resource", ""))
	_title = str(_data.get("name", ""))
	_silhouette = str(_data.get("silhouette", ""))
	_visual_radius = maxf(_number(_data, "visual_radius"), 1.0)
	_extraction_radius = maxf(_number(_balance, "extraction.radius"), 1.0)
	_rate = _number(_balance, "resources.%s.extraction_per_second" % resource_id)
	_resource_name = str(_value(_balance, "resources.%s.name" % resource_id)).to_lower()
	_fuel_per_ice = _number(_balance, "fuel.refill_per_ice")
	_color = _resource_color()
	_build_collision()
	_build_sprite()
	queue_redraw()


## Busca un dato por su ruta, por ejemplo "extraction.radius".
func _value(source: Dictionary, path: String) -> Variant:
	var current: Variant = source
	for key: String in path.split("."):
		if not (current is Dictionary) or not (current as Dictionary).has(key):
			push_error("Falta el dato %s en balance.json." % path)
			return null
		current = (current as Dictionary)[key]
	return current


func _number(source: Dictionary, path: String) -> float:
	var value: Variant = _value(source, path)
	if value is float or value is int:
		return float(value)
	return 0.0


func _resource_color() -> Color:
	match resource_id:
		"iron":
			return iron_color
		"ice":
			return ice_color
		"crystal":
			return crystal_color
	return core_color


# --- Construcción de nodos ---


func _build_collision() -> void:
	if _shape_node == null:
		for child: Node in get_children():
			if child is CollisionShape2D:
				_shape_node = child
				break
	if _shape_node == null:
		_shape_node = CollisionShape2D.new()
		add_child(_shape_node)
	var circle: CircleShape2D = CircleShape2D.new()
	circle.radius = _extraction_radius
	_shape_node.shape = circle


## Recorta la celda de la silueta. Sin lámina, _draw dibuja el planeta.
func _build_sprite() -> void:
	var cell: int = cell_order.find(_silhouette)
	var texture: Texture2D = null
	if cell >= 0 and ResourceLoader.exists("res://sites.svg"):
		texture = load("res://sites.svg") as Texture2D
	if texture == null:
		if _sprite != null:
			_sprite.queue_free()
			_sprite = null
		return

	var grid: Vector2i = _sheet_grid(texture.get_size())
	var cell_size: Vector2 = texture.get_size() / Vector2(grid)
	var column: int = cell % grid.x
	var row: int = floori(float(cell) / float(grid.x))
	if _sprite == null:
		_sprite = Sprite2D.new()
		# Así el haz y los avisos de _draw quedan por encima de la imagen.
		_sprite.show_behind_parent = true
		add_child(_sprite)
	_sprite.texture = texture
	_sprite.region_enabled = true
	_sprite.region_filter_clip_enabled = true
	_sprite.region_rect = Rect2(Vector2(column, row) * cell_size, cell_size)
	var longest: float = maxf(maxf(cell_size.x, cell_size.y), 1.0)
	_sprite.scale = Vector2.ONE * (_visual_radius * 2.0 * sprite_fill / longest)


## Deduce una tira horizontal, una vertical o una cuadrícula de 2 x 2.
func _sheet_grid(size: Vector2) -> Vector2i:
	if sheet_columns > 0 and sheet_rows > 0:
		return Vector2i(sheet_columns, sheet_rows)
	var aspect: float = size.x / maxf(size.y, 1.0)
	if aspect >= 1.5:
		return Vector2i(roundi(aspect), 1)
	if aspect <= 0.67:
		return Vector2i(1, roundi(1.0 / maxf(aspect, 0.01)))
	return Vector2i(2, 2)


# --- Aspecto ---


func _draw() -> void:
	if _data.is_empty():
		return
	_draw_range()
	if _sprite == null:
		_draw_fallback_planet()
	if is_extracting and is_instance_valid(_ship):
		_draw_progress()
		_draw_beam()
	_draw_texts()


## Círculo discontinuo siempre visible, más intenso con la nave dentro.
func _draw_range() -> void:
	var alpha: float = ready_alpha if is_ship_in_range else idle_alpha
	var width: float = ring_width
	if is_extracting:
		alpha = 1.0
		width *= 1.6
	elif _is_mine_held and _is_ship_near:
		# Aviso inmediato de que falta acercarse.
		alpha = 0.6 + 0.4 * sin(_clock * 18.0)
	var fill: float = fill_alpha * (2.0 if is_ship_in_range else 1.0)
	draw_circle(Vector2.ZERO, _extraction_radius, Color(_color, fill))
	var step: float = TAU / float(dash_count)
	for index: int in dash_count:
		var from: float = _spin + step * float(index)
		draw_arc(
			Vector2.ZERO, _extraction_radius, from, from + step * dash_ratio,
			6, Color(_color, alpha), width
		)


## Arco que se completa con cada unidad extraída.
func _draw_progress() -> void:
	if _is_tank_full():
		return
	var radius: float = _visual_radius + 8.0
	draw_arc(Vector2.ZERO, radius, 0.0, TAU, 64, Color(outline_color, 0.6), 6.0)
	if _unit_progress > 0.01:
		var end: float = -PI * 0.5 + TAU * _unit_progress
		draw_arc(Vector2.ZERO, radius, -PI * 0.5, end, 64, core_color, 4.0)


func _draw_beam() -> void:
	var offset: Vector2 = to_local(_ship.global_position)
	var distance: float = offset.length()
	var direction: Vector2 = offset / distance if distance > 0.01 else Vector2.UP
	var target: Vector2 = direction * maxf(distance - beam_ship_gap, 0.0)
	var origin: Vector2 = direction * minf(_visual_radius * beam_start_ratio, distance * 0.5)
	var pulse: float = 1.0 + 0.2 * sin(_clock * 22.0)

	draw_line(origin, target, Color(_color, 0.22), beam_width * 2.0 * pulse)
	draw_line(origin, target, Color(_color, 0.6), beam_width * pulse)
	draw_line(origin, target, Color(core_color, 0.9), beam_width * 0.3)
	draw_circle(origin, beam_width * 1.1 * pulse, Color(_color, 0.7))
	draw_circle(origin, beam_width * 0.5, core_color)
	draw_arc(offset, beam_ship_gap + 6.0 * pulse, 0.0, TAU, 32, Color(_color, 0.8), 2.0)

	# Partículas que viajan del planeta a la nave.
	var side: Vector2 = direction.orthogonal()
	for index: int in mote_count:
		var phase: float = float(index) / float(mote_count)
		var travel: float = fposmod(_clock * mote_trips_per_second + phase, 1.0)
		var sway: float = sin(travel * TAU + float(index) * 2.4) * mote_sway
		var point: Vector2 = origin.lerp(target, travel) + side * sway * (1.0 - travel)
		var size: float = mote_size * (1.0 - 0.4 * travel)
		draw_circle(point, size + 1.5, Color(outline_color, 0.6))
		draw_circle(point, size, core_color if index % 3 == 0 else _color)


# --- Textos ---


## Coloca nombre y estado entre las franjas del HUD, en un lado del planeta
## que no se cruce con la nave. Los cálculos van en píxeles de la vista.
func _draw_texts() -> void:
	var font: Font = ThemeDB.fallback_font
	if font == null:
		return
	var status: String = _status_text()
	var to_view: Transform2D = get_global_transform_with_canvas()
	var zoom: float = maxf(absf(to_view.get_scale().y), 0.01)
	var view_size: Vector2 = get_viewport_rect().size
	var area: Rect2 = Rect2(
		side_margin, hud_top_margin,
		maxf(view_size.x - side_margin * 2.0, 1.0),
		maxf(view_size.y - hud_top_margin - hud_bottom_margin, 1.0)
	)

	# Un planeta fuera del área libre no deja su rótulo suelto en pantalla.
	var planet_rect: Rect2 = Rect2(to_view.origin, Vector2.ZERO).grow(_visual_radius * zoom)
	if not planet_rect.intersects(area) and not is_ship_in_range:
		return

	# Siempre se reservan las dos líneas: el nombre no salta al salir el estado.
	var name_height: float = font.get_height(name_font_size)
	var block: Vector2 = Vector2(
		maxf(_text_size(font, _title, name_font_size), _text_size(font, status, status_font_size)),
		name_height + line_gap + font.get_height(status_font_size)
	) * zoom
	_text_side = _pick_side(planet_rect, block, area, to_view, zoom)
	var rect: Rect2 = _side_rect(_text_side, planet_rect, block, area, zoom)

	var top_center: Vector2 = Vector2(rect.get_center().x, rect.position.y)
	var anchor: Vector2 = to_view.affine_inverse() * top_center
	_draw_text(font, _title, anchor, name_font_size, core_color)
	if not status.is_empty():
		var status_anchor: Vector2 = anchor + Vector2(0.0, name_height + line_gap)
		_draw_text(font, status, status_anchor, status_font_size, _color)


## Conserva el lado actual mientras esté libre; si no, elige el más despejado.
func _pick_side(
	planet_rect: Rect2, block: Vector2, area: Rect2, to_view: Transform2D, zoom: float
) -> int:
	var has_ship: bool = is_instance_valid(_ship)
	var ship_point: Vector2 = Vector2.ZERO
	if has_ship:
		ship_point = to_view * to_local(_ship.global_position)
	var best_side: int = _text_side
	var best_cost: float = INF
	for candidate: int in [_text_side, Side.ABOVE, Side.BELOW, Side.RIGHT, Side.LEFT]:
		var rect: Rect2 = _side_rect(candidate, planet_rect, block, area, zoom)
		var cost: float = rect.intersection(planet_rect).get_area()
		if has_ship:
			var extra: float = 0.0 if candidate == _text_side else side_switch_margin
			var ship_rect: Rect2 = Rect2(ship_point, Vector2.ZERO).grow(
				(ship_clearance + extra) * zoom
			)
			# Tapar la nave es peor que pisar el planeta.
			cost += rect.intersection(ship_rect).get_area() * 10.0
			if is_ship_in_range:
				cost += _beam_cost(rect.grow(beam_width * zoom), planet_rect, ship_point)
		if cost < best_cost:
			best_cost = cost
			best_side = candidate
		if best_cost <= 0.0:
			break
	return best_side


## Penaliza los lados por los que pasa el haz entre el planeta y la nave.
func _beam_cost(rect: Rect2, planet_rect: Rect2, ship_point: Vector2) -> float:
	var cost: float = 0.0
	for index: int in 9:
		var point: Vector2 = planet_rect.get_center().lerp(ship_point, float(index) / 8.0)
		if rect.has_point(point):
			cost += 500.0
	return cost


## Rectángulo de los textos en un lado, ajustado al área libre.
func _side_rect(
	side: int, planet_rect: Rect2, block: Vector2, area: Rect2, zoom: float
) -> Rect2:
	var gap: float = text_gap * zoom
	var top_left: Vector2 = planet_rect.get_center() - block * 0.5
	match side:
		Side.ABOVE:
			top_left.y = planet_rect.position.y - gap - block.y
		Side.BELOW:
			top_left.y = planet_rect.end.y + gap
		Side.RIGHT:
			top_left.x = planet_rect.end.x + gap
		Side.LEFT:
			top_left.x = planet_rect.position.x - gap - block.x
	top_left.x = clampf(top_left.x, area.position.x, maxf(area.end.x - block.x, area.position.x))
	top_left.y = clampf(top_left.y, area.position.y, maxf(area.end.y - block.y, area.position.y))
	return Rect2(top_left, block)


## Solo informa del estado: la instrucción de extraer ya la muestra el HUD.
func _status_text() -> String:
	if is_extracting:
		if _is_tank_full():
			return "Depósito lleno"
		if resource_id == "ice":
			return "Repostando: +%s de combustible/s" % _format(_rate * _fuel_per_ice)
		return "Extrayendo %s: +%s/s" % [_resource_name, _format(_rate)]
	if _is_mine_held and _is_ship_near:
		return "Fuera del radio de extracción"
	return ""


func _format(value: float) -> String:
	if is_equal_approx(value, roundf(value)):
		return str(roundi(value))
	return String.num(value, 1).replace(".", ",")


func _text_size(font: Font, text: String, font_size: int) -> float:
	return font.get_string_size(text, HORIZONTAL_ALIGNMENT_LEFT, -1.0, font_size).x


## El ancla es el centro del borde superior de la línea.
func _draw_text(
	font: Font, text: String, anchor: Vector2, font_size: int, color: Color
) -> void:
	var origin: Vector2 = anchor + Vector2(
		-_text_size(font, text, font_size) * 0.5, font.get_ascent(font_size)
	)
	draw_string_outline(
		font, origin, text, HORIZONTAL_ALIGNMENT_LEFT, -1.0, font_size, 6, outline_color
	)
	draw_string(font, origin, text, HORIZONTAL_ALIGNMENT_LEFT, -1.0, font_size, color)


# --- Dibujo de reserva, si falta sites.svg ---


func _draw_fallback_planet() -> void:
	var radius: float = _visual_radius
	match _silhouette:
		"ring":
			_draw_ring_half(PI)
			_draw_ball(radius * 0.62)
			_draw_ring_half(0.0)
		"prisms":
			for index: int in 7:
				var forward: Vector2 = Vector2.from_angle(TAU * float(index) / 7.0)
				var side: Vector2 = forward.orthogonal() * radius * 0.25
				var tip: Vector2 = forward * radius * (1.0 if index % 2 == 0 else 0.78)
				draw_colored_polygon(PackedVector2Array([-side, tip, side]), _color)
			_draw_ball(radius * 0.5)
		_:
			_draw_ball(radius)
			_draw_crater(Vector2(-0.35, -0.3) * radius, radius * 0.26)
			_draw_crater(Vector2(0.4, -0.1) * radius, radius * 0.2)
			_draw_crater(Vector2(-0.05, 0.45) * radius, radius * 0.3)


func _draw_ball(radius: float) -> void:
	draw_circle(Vector2.ZERO, radius, outline_color)
	draw_circle(Vector2.ZERO, maxf(radius - 4.0, 1.0), _color.darkened(0.45))


func _draw_crater(center: Vector2, radius: float) -> void:
	draw_circle(center, radius, _color.darkened(0.7))
	draw_arc(center, radius, 0.0, TAU, 28, _color, 3.0)


func _draw_ring_half(from: float) -> void:
	draw_set_transform(Vector2.ZERO, -0.3, Vector2(1.0, 0.3))
	draw_arc(Vector2.ZERO, _visual_radius, from, from + PI, 32, _color, 12.0)
	draw_set_transform(Vector2.ZERO)