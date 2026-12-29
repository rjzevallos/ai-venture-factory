extends Node2D
## Partida de Rescoldo: crea el mundo y decide victoria, derrota y reinicio.
##
## Posiciones, tamaños y costes salen de res://balance.json.
## Todo lo de una partida cuelga de _world: al reiniciar se retira entero.
## Solo "drones" y "asteroids" son obstáculos sólidos.

enum State { PLAYING, WON, LOST }

const SHIP_SCRIPT: GDScript = preload("res://ship.gd")
const PLANET_SCRIPT: GDScript = preload("res://planet.gd")
const ENEMY_SCRIPT: GDScript = preload("res://enemy.gd")
const HUD_SCRIPT: GDScript = preload("res://hud.gd")
const SITES_TEXTURE: Texture2D = preload("res://sites.svg")
const HAZARDS_TEXTURE: Texture2D = preload("res://hazards.svg")
const RESTART_ACTION: StringName = &"restart"
const WORLD_GROUPS: Array[StringName] = [&"player", &"enemies", &"planets", &"asteroids"]
const AMOUNT_EPSILON: float = 0.001

@export_group("Nave")
@export var ship_sprite_length: float = 96.0
@export var ship_muzzle_distance: float = 48.0
@export var ship_exhaust_distance: float = 40.0
@export var ship_message_height: float = 72.0

@export_group("Cámara")
## Adelanto horizontal: deja la nave en el tercio izquierdo de la vista.
@export var camera_lead: float = 280.0

@export_group("Fondo")
@export var space_color: Color = Color(0.035, 0.025, 0.07)
@export var star_color: Color = Color(0.85, 0.88, 1.0)
@export var warm_star_color: Color = Color(1.0, 0.75, 0.5)
@export_range(0, 600) var star_count: int = 220
@export var star_seed: int = 7
@export var star_min_size: float = 0.8
@export var star_max_size: float = 2.4
@export_range(0.0, 1.0) var star_far_depth: float = 0.08
@export_range(0.0, 1.0) var star_near_depth: float = 0.55
@export var star_margin: float = 200.0

@export_group("Láminas")
## Celdas contadas desde 0, de izquierda a derecha y de arriba abajo.
@export var beacon_cell: int = 3
@export var asteroid_cell: int = 1
## Columnas y filas. Con (0, 0) se deducen de la proporción de la lámina.
@export var sites_grid: Vector2i = Vector2i.ZERO
@export var hazards_grid: Vector2i = Vector2i.ZERO

@export_group("Baliza")
@export var beacon_off_color: Color = Color(0.6, 0.57, 0.7)
@export var beacon_ready_color: Color = Color(1.0, 0.62, 0.28)
@export var beacon_lit_color: Color = Color(1.0, 0.85, 0.45)
@export var beacon_off_tint: Color = Color(0.8, 0.8, 0.86)
@export var crystal_color: Color = Color(0.85, 0.65, 1.0)
@export var core_color: Color = Color(1.0, 0.98, 0.88)
@export var outline_color: Color = Color(0.05, 0.03, 0.08)
## Altura de la lámpara sobre el centro de la baliza.
@export var beacon_height: float = 96.0
@export var beam_height: float = 420.0
@export var beam_grow_time: float = 0.25
@export var flash_time: float = 0.6
@export_range(4, 64) var beacon_dashes: int = 28

@export_group("Rótulo de la baliza")
@export var title_font_size: int = 20
@export var status_font_size: int = 18
@export var status_color: Color = Color(0.94, 0.92, 1.0)
## Franjas de pantalla reservadas al HUD, en píxeles.
@export var safe_top: float = 150.0
@export var safe_bottom: float = 90.0
@export var safe_side: float = 32.0

@export_group("Efectos finales")
@export var defeat_color: Color = Color(1.0, 0.5, 0.25)
@export_range(1, 200) var burst_amount: int = 60
@export var burst_time: float = 0.9
@export var burst_speed: float = 280.0

var _balance: Dictionary = {}
var _state: State = State.PLAYING
var _world: Node2D
var _ship: CharacterBody2D
var _beacon: Node2D
var _camera: Camera2D
var _ship_camera: Camera2D
var _ship_camera_rest: Vector2 = Vector2.ZERO
var _clock: float = 0.0
var _lit_time: float = 0.0

var _beacon_title: String = ""
var _beacon_position: Vector2 = Vector2.ZERO
var _beacon_radius: float = 0.0
var _crystal_goal: int = 0
var _defeat_hull: float = 0.0

# Recortes de las láminas y hueco que ocupa la baliza.
var _beacon_region: Rect2 = Rect2()
var _beacon_rect: Rect2 = Rect2()
var _asteroid_region: Rect2 = Rect2()

# Estrellas: posición de 0 a 1, profundidad y tamaño.
var _star_places: PackedVector2Array = PackedVector2Array()
var _star_depths: PackedFloat32Array = PackedFloat32Array()
var _star_sizes: PackedFloat32Array = PackedFloat32Array()


func _ready() -> void:
	_create_stars()
	if not _load_balance():
		set_physics_process(false)
		return
	_beacon_title = str(_value("beacon.name"))
	_beacon_position = _place(_value("beacon"))
	_beacon_radius = _number("beacon.activation_radius")
	_crystal_goal = roundi(_number("beacon.cost.crystal"))
	_defeat_hull = _number("outcome.defeat.hull_threshold")
	_prepare_art()
	_clear_scene_actors()
	_start_run()
	_ensure_hud()


func _physics_process(delta: float) -> void:
	_clock += delta
	if InputMap.has_action(RESTART_ACTION) and Input.is_action_just_pressed(RESTART_ACTION):
		_start_run()
	else:
		_check_outcome()
	if _state == State.WON:
		_lit_time += delta
	_update_camera()
	_beacon.queue_redraw()
	queue_redraw()


# --- Partida ---


## Retira la partida anterior completa y crea una nueva desde los datos.
func _start_run() -> void:
	if _world != null:
		# Sale del árbol ya mismo: la nave vieja deja el grupo "player".
		remove_child(_world)
		_world.queue_free()
	_state = State.PLAYING
	_lit_time = 0.0
	_world = Node2D.new()
	_world.name = "World"
	add_child(_world)

	_create_planets()
	_create_beacon()
	_create_asteroids()
	_create_drones()
	_create_ship()
	_create_camera()


func _check_outcome() -> void:
	if _state != State.PLAYING or not is_instance_valid(_ship):
		return
	if _ship_number(&"hull") <= _defeat_hull:
		_finish(false)
	elif _has_crystals() and _is_ship_at_beacon():
		_finish(true)


func _finish(won: bool) -> void:
	if _state != State.PLAYING:
		return
	_state = State.WON if won else State.LOST
	_ship.set(&"controls_enabled", false)
	if won:
		_lit_time = 0.0
		_burst(_beacon_position + Vector2(0.0, -beacon_height), beacon_lit_color)
	else:
		_burst(_ship.global_position, defeat_color)


func _on_ship_defeated() -> void:
	_finish(false)


## La conexión es de un solo uso: cada dron suma como máximo una vez.
func _on_enemy_died(_enemy: Node2D) -> void:
	if is_instance_valid(_ship):
		_ship.set(&"kills", roundi(_ship_number(&"kills")) + 1)


func _has_crystals() -> bool:
	return _ship_number(&"crystal") + AMOUNT_EPSILON >= float(_crystal_goal)


func _carried_crystals() -> int:
	return clampi(floori(_ship_number(&"crystal") + AMOUNT_EPSILON), 0, _crystal_goal)


func _is_ship_at_beacon() -> bool:
	return _ship.global_position.distance_to(_beacon.global_position) <= _beacon_radius


func _ship_number(property: StringName) -> float:
	if not is_instance_valid(_ship):
		return 0.0
	var value: Variant = _ship.get(property)
	if value is float or value is int:
		return float(value)
	return 0.0


# --- Creación del mundo ---


func _create_planets() -> void:
	for data: Dictionary in _entries("planets"):
		var planet: Area2D = PLANET_SCRIPT.new()
		planet.call(&"setup", data)
		_world.add_child(planet)


func _create_beacon() -> void:
	_beacon = Node2D.new()
	_beacon.name = "Beacon"
	_beacon.position = _beacon_position
	_beacon.draw.connect(_draw_beacon)
	_world.add_child(_beacon)


func _create_asteroids() -> void:
	for data: Dictionary in _entries("asteroids"):
		var circle: CircleShape2D = CircleShape2D.new()
		circle.radius = maxf(_number("collision_radius", data), 1.0)
		var shape_node: CollisionShape2D = CollisionShape2D.new()
		shape_node.shape = circle
		var rock: StaticBody2D = StaticBody2D.new()
		rock.position = _place(data)
		rock.add_to_group(&"asteroids")
		rock.add_child(shape_node)
		rock.draw.connect(_draw_asteroid.bind(rock, circle.radius))
		_world.add_child(rock)


## Los cazadores vigilan la zona de extracción del planeta de cristal.
func _create_drones() -> void:
	var zone_center: Vector2 = Vector2.ZERO
	for planet: Dictionary in _entries("planets"):
		if str(planet.get("resource", "")) == "crystal":
			zone_center = _place(planet)
	var zone_radius: float = _number("extraction.radius")

	for data: Dictionary in _entries("drones"):
		var type_data: Variant = _value("drone_types.%s" % str(data.get("type", "")))
		if not (type_data is Dictionary):
			continue
		var enemy: CharacterBody2D = ENEMY_SCRIPT.new()
		enemy.call(&"setup", data, type_data, zone_center, zone_radius)
		enemy.connect(&"died", _on_enemy_died, CONNECT_ONE_SHOT)
		_world.add_child(enemy)


## Las medidas se asignan antes de add_child para que valgan en su _ready.
## Posición, recursos y niveles iniciales los toma la nave de los datos.
func _create_ship() -> void:
	_ship = SHIP_SCRIPT.new()
	_ship.name = "Ship"
	_ship.set(&"sprite_length", ship_sprite_length)
	_ship.set(&"muzzle_distance", ship_muzzle_distance)
	_ship.set(&"exhaust_distance", ship_exhaust_distance)
	_ship.set(&"message_height", ship_message_height)
	_ship.connect(&"defeated", _on_ship_defeated)
	_world.add_child(_ship)


## El adelanto va en "offset", que no gira con la nave. Si la nave trae su
## cámara, se respetan su zoom y su temblor.
func _create_camera() -> void:
	_ship_camera = null
	_camera = Camera2D.new()
	_camera.name = "LeadCamera"
	for node: Node in _ship.find_children("*", "Camera2D", true, false):
		_ship_camera = node as Camera2D
		_ship_camera_rest = _ship_camera.offset
		_camera.zoom = _ship_camera.zoom
		break
	_ship.add_child(_camera)
	_update_camera()
	_camera.make_current()


## Centra la acción en la franja libre entre los paneles del HUD.
func _update_camera() -> void:
	if not is_instance_valid(_camera):
		return
	var lift: float = (safe_top - safe_bottom) * 0.5 / maxf(_camera.zoom.y, 0.01)
	var shake: Vector2 = Vector2.ZERO
	if is_instance_valid(_ship_camera):
		shake = _ship_camera.offset - _ship_camera_rest
	_camera.offset = Vector2(camera_lead, -lift) + shake


## Si la escena ya trae actores, se retiran para no duplicarlos.
func _clear_scene_actors() -> void:
	for group: StringName in WORLD_GROUPS:
		for node: Node in get_tree().get_nodes_in_group(group):
			if is_ancestor_of(node):
				node.get_parent().remove_child(node)
				node.queue_free()


## Usa el HUD de la escena si existe; si no, crea uno.
func _ensure_hud() -> void:
	for child: Node in get_children():
		if child.get_script() == HUD_SCRIPT:
			return
	var hud: CanvasLayer = HUD_SCRIPT.new()
	hud.name = "Hud"
	add_child(hud)


## Estallido de partículas. Cuelga de _world y desaparece al reiniciar.
func _burst(place: Vector2, color: Color) -> void:
	var ramp: Gradient = Gradient.new()
	ramp.offsets = PackedFloat32Array([0.0, 0.35, 1.0])
	ramp.colors = PackedColorArray([core_color, color, Color(color, 0.0)])
	var particles: CPUParticles2D = CPUParticles2D.new()
	particles.position = place
	particles.z_index = 6
	particles.emitting = false
	particles.one_shot = true
	particles.explosiveness = 1.0
	particles.amount = burst_amount
	particles.lifetime = burst_time
	particles.spread = 180.0
	particles.gravity = Vector2.ZERO
	particles.initial_velocity_min = burst_speed * 0.25
	particles.initial_velocity_max = burst_speed
	particles.scale_amount_min = 2.0
	particles.scale_amount_max = 6.0
	particles.color_ramp = ramp
	_world.add_child(particles)
	particles.emitting = true


# --- Láminas ---


func _prepare_art() -> void:
	_asteroid_region = _cell_region(HAZARDS_TEXTURE, hazards_grid, asteroid_cell)
	_beacon_region = _cell_region(SITES_TEXTURE, sites_grid, beacon_cell)
	# La punta queda en la lámpara y la base, justo sobre los rombos.
	var height: float = beacon_height + 28.0
	var width: float = height * _beacon_region.size.x / maxf(_beacon_region.size.y, 1.0)
	_beacon_rect = Rect2(-width * 0.5, -beacon_height - 14.0, width, height)


## Recorte de una celda sin sus márgenes transparentes: así el dibujo
## coincide con el tamaño de colisión.
func _cell_region(texture: Texture2D, grid: Vector2i, index: int) -> Rect2:
	var size: Vector2 = texture.get_size()
	var cells: Vector2i = grid
	if cells.x < 1 or cells.y < 1:
		cells = _guess_grid(size)
	var cell_index: int = clampi(index, 0, cells.x * cells.y - 1)
	var cell_size: Vector2 = size / Vector2(cells)
	var column: int = cell_index % cells.x
	var row: int = floori(float(cell_index) / float(cells.x))
	var cell: Rect2 = Rect2(Vector2(column, row) * cell_size, cell_size)
	var image: Image = texture.get_image()
	if image == null or (image.is_compressed() and image.decompress() != OK):
		return cell
	var used: Rect2i = image.get_region(Rect2i(cell)).get_used_rect()
	if not used.has_area():
		return cell
	return Rect2(cell.position + Vector2(used.position), Vector2(used.size))


## Celdas cuadradas: tira horizontal, tira vertical o cuadrícula de 2 x 2.
func _guess_grid(size: Vector2) -> Vector2i:
	var ratio: float = size.x / maxf(size.y, 1.0)
	if ratio >= 1.5:
		return Vector2i(roundi(ratio), 1)
	if ratio <= 0.67:
		return Vector2i(1, roundi(1.0 / maxf(ratio, 0.01)))
	return Vector2i(2, 2)


func _draw_asteroid(rock: Node2D, radius: float) -> void:
	var source: Vector2 = _asteroid_region.size
	var size: Vector2 = source * (radius * 2.0 / maxf(maxf(source.x, source.y), 1.0))
	rock.draw_texture_rect_region(HAZARDS_TEXTURE, Rect2(-size * 0.5, size), _asteroid_region)


# --- Fondo de estrellas ---


func _create_stars() -> void:
	var random: RandomNumberGenerator = RandomNumberGenerator.new()
	random.seed = star_seed
	for index: int in star_count:
		var nearness: float = random.randf()
		_star_places.append(Vector2(random.randf(), random.randf()))
		_star_depths.append(lerpf(star_far_depth, star_near_depth, nearness))
		_star_sizes.append(lerpf(star_min_size, star_max_size, nearness * nearness))


func _screen_to_world() -> Transform2D:
	return get_viewport().get_canvas_transform().affine_inverse()


## Cada estrella que sale por un borde entra por el otro.
func _draw() -> void:
	var view: Rect2 = _screen_to_world() * get_viewport_rect()
	var area: Rect2 = view.grow(star_margin)
	draw_rect(area, space_color)
	var center: Vector2 = view.get_center()
	for index: int in _star_places.size():
		var drift: Vector2 = _star_places[index] * area.size - center * _star_depths[index]
		var point: Vector2 = area.position + drift.posmodv(area.size)
		var twinkle: float = 0.65 + 0.25 * sin(_clock * 1.6 + float(index) * 1.7)
		var color: Color = warm_star_color if index % 6 == 0 else star_color
		draw_circle(point, _star_sizes[index], Color(color, twinkle))


# --- Baliza ---


func _draw_beacon() -> void:
	var lit: bool = _state == State.WON
	var active: bool = lit or _has_crystals()
	var color: Color = beacon_off_color
	var text_color: Color = status_color
	var status: String = "Cristales: %d de %d" % [_carried_crystals(), _crystal_goal]
	if lit:
		color = beacon_lit_color
		status = "Encendida"
	elif active:
		color = beacon_ready_color
		status = "Acércate para encenderla"
	if active:
		text_color = color.lightened(0.35)
	var lamp: Vector2 = Vector2(0.0, -beacon_height)

	_draw_beacon_range(color, active)
	_beacon.draw_texture_rect_region(
		SITES_TEXTURE, _beacon_rect, _beacon_region, Color.WHITE if active else beacon_off_tint
	)
	if lit:
		_draw_beacon_light(lamp)
	_draw_beacon_lamp(lamp, color, lit, active)
	_draw_beacon_slots(lit)
	_draw_beacon_label(status, text_color)


## Círculo discontinuo que marca hasta dónde hay que acercarse.
func _draw_beacon_range(color: Color, active: bool) -> void:
	var alpha: float = 0.35
	var spin: float = 0.0
	if active:
		alpha = 0.7 + 0.25 * sin(_clock * 5.0)
		spin = _clock * 0.4
	_beacon.draw_circle(Vector2.ZERO, _beacon_radius, Color(color, 0.05))
	var step: float = TAU / float(beacon_dashes)
	for index: int in beacon_dashes:
		var from: float = spin + step * float(index)
		_beacon.draw_arc(
			Vector2.ZERO, _beacon_radius, from, from + step * 0.55, 6, Color(color, alpha), 2.5
		)


func _draw_beacon_lamp(lamp: Vector2, color: Color, lit: bool, active: bool) -> void:
	if active:
		var pulse: float = 0.5 + 0.5 * sin(_clock * 6.0)
		_beacon.draw_circle(lamp, 20.0 + 5.0 * pulse, Color(color, 0.3))
	_beacon.draw_circle(lamp, 13.0, outline_color)
	_beacon.draw_circle(lamp, 10.0, color if active else color.darkened(0.5))
	if lit:
		_beacon.draw_circle(lamp, 6.0, core_color)
	_beacon.draw_arc(lamp, 12.0, 0.0, TAU, 28, color, 2.0)


## Un rombo por cristal necesario: lleno si la nave ya lo lleva.
func _draw_beacon_slots(lit: bool) -> void:
	var gap: float = 22.0
	var left: float = -gap * float(_crystal_goal - 1) * 0.5
	var carried: int = _crystal_goal if lit else _carried_crystals()
	for index: int in _crystal_goal:
		var center: Vector2 = Vector2(left + gap * float(index), 34.0)
		var gem: PackedVector2Array = PackedVector2Array([
			center + Vector2(0.0, -10.0),
			center + Vector2(7.0, 0.0),
			center + Vector2(0.0, 10.0),
			center + Vector2(-7.0, 0.0),
		])
		_beacon.draw_colored_polygon(gem, crystal_color if index < carried else outline_color)
		gem.append(gem[0])
		_beacon.draw_polyline(gem, crystal_color, 2.0, true)


## Columna de luz, ondas y destello inicial de la victoria.
func _draw_beacon_light(lamp: Vector2) -> void:
	var growth: float = clampf(_lit_time / maxf(beam_grow_time, 0.01), 0.15, 1.0)
	var top: float = lamp.y - beam_height * growth
	for layer: int in 3:
		var half: float = 54.0 - 17.0 * float(layer)
		var beam: PackedVector2Array = PackedVector2Array([
			lamp + Vector2(-5.0, 0.0),
			Vector2(-half, top),
			Vector2(half, top),
			lamp + Vector2(5.0, 0.0),
		])
		_beacon.draw_colored_polygon(beam, Color(beacon_lit_color, 0.13))

	for index: int in 3:
		var travel: float = fposmod(_lit_time * 0.6 + float(index) / 3.0, 1.0)
		var reach: float = lerpf(16.0, _beacon_radius * 1.8, travel)
		_beacon.draw_arc(
			lamp, reach, 0.0, TAU, 56, Color(beacon_lit_color, 0.8 * (1.0 - travel)), 4.0
		)

	var flash: float = 1.0 - clampf(_lit_time / maxf(flash_time, 0.01), 0.0, 1.0)
	if flash > 0.0:
		_beacon.draw_circle(lamp, _beacon_radius * (1.6 - 0.6 * flash), Color(core_color, 0.7 * flash))


## Título y estado bajo la baliza, siempre dentro del área libre de HUD.
## Si abajo no caben, pasan encima; sin baliza a la vista no se dibujan.
func _draw_beacon_label(status: String, color: Color) -> void:
	var font: Font = ThemeDB.fallback_font
	if font == null:
		return
	var screen: Rect2 = get_viewport_rect().grow_individual(
		-safe_side, -safe_top, -safe_side, -safe_bottom
	)
	var safe: Rect2 = _screen_to_world() * screen
	safe.position -= _beacon.global_position
	var body: Rect2 = _beacon_rect.merge(Rect2(-32.0, 0.0, 64.0, 46.0))
	if not safe.intersects(body):
		return

	var title_width: float = _text_width(font, _beacon_title, title_font_size)
	var status_width: float = _text_width(font, status, status_font_size)
	var box: Vector2 = Vector2(
		maxf(title_width, status_width) + 24.0, float(title_font_size + status_font_size) + 20.0
	)
	var top: float = body.end.y + 4.0
	if top + box.y > safe.end.y:
		top = body.position.y - 12.0 - box.y
	var corner: Vector2 = Vector2(
		clampf(-box.x * 0.5, safe.position.x, maxf(safe.position.x, safe.end.x - box.x)),
		clampf(top, safe.position.y, maxf(safe.position.y, safe.end.y - box.y))
	)
	_beacon.draw_rect(Rect2(corner, box), Color(outline_color, 0.75))
	var line: Vector2 = corner + Vector2(0.0, float(title_font_size) + 3.0)
	_beacon_text(font, _beacon_title, line, box.x, title_font_size, core_color)
	line.y += float(status_font_size) + 7.0
	_beacon_text(font, status, line, box.x, status_font_size, color)


func _text_width(font: Font, text: String, font_size: int) -> float:
	return font.get_string_size(text, HORIZONTAL_ALIGNMENT_LEFT, -1.0, font_size).x


func _beacon_text(
	font: Font, text: String, origin: Vector2, width: float, font_size: int, color: Color
) -> void:
	_beacon.draw_string_outline(
		font, origin, text, HORIZONTAL_ALIGNMENT_CENTER, width, font_size, 6, outline_color
	)
	_beacon.draw_string(font, origin, text, HORIZONTAL_ALIGNMENT_CENTER, width, font_size, color)


# --- Datos ---


func _load_balance() -> bool:
	var file: FileAccess = FileAccess.open("res://balance.json", FileAccess.READ)
	if file == null:
		push_error("No se puede abrir balance.json.")
		return false
	var parsed: Variant = JSON.parse_string(file.get_as_text())
	if not (parsed is Dictionary):
		push_error("balance.json no contiene datos válidos.")
		return false
	_balance = parsed
	return true


## Busca un dato por su ruta, por ejemplo "beacon.cost.crystal".
func _value(path: String, source: Dictionary = _balance) -> Variant:
	var current: Variant = source
	for key: String in path.split("."):
		if not (current is Dictionary) or not (current as Dictionary).has(key):
			push_error("Falta el dato %s en balance.json." % path)
			return null
		current = (current as Dictionary)[key]
	return current


func _number(path: String, source: Dictionary = _balance) -> float:
	var value: Variant = _value(path, source)
	if value is float or value is int:
		return float(value)
	return 0.0


func _place(data: Variant) -> Vector2:
	if not (data is Dictionary):
		return Vector2.ZERO
	return Vector2(_number("position.x", data), _number("position.y", data))


## Devuelve los elementos válidos de una lista de balance.json.
func _entries(path: String) -> Array[Dictionary]:
	var result: Array[Dictionary] = []
	var list: Variant = _value(path)
	if list is Array:
		for entry: Variant in list:
			if entry is Dictionary:
				result.append(entry)
	return result