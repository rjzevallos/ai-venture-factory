extends CharacterBody2D
## Dron sólido con forma de estrella de tres púas. Dos tipos:
##   - Inerte: no ataca ni se mueve.
##   - Cazador: patrulla la zona del cristal, persigue a la nave y la embiste.
##     Nunca dispara ni sale de su zona.
##
## Lo crea game.gd, por código:
##   var enemy: CharacterBody2D = preload("res://enemy.gd").new()
##   enemy.setup(dron, tipo, centro_zona, radio_zona)
##   enemy.died.connect(_on_enemy_died)
##   contenedor.add_child(enemy)
##
## "dron" es un elemento de "drones" en balance.json (id, type, position).
## "tipo" es su bloque de "drone_types" (health, speed, detection_range,
## collision_radius). Los demás valores exportados también se pueden incluir
## en ese bloque con su mismo nombre; si faltan, se usa el valor de este archivo.
## La zona del cazador es la del planeta de cristal, en coordenadas globales.
##
## Lo que ofrece a los demás nodos:
##   - Grupo "enemies" mientras está vivo.
##   - take_damage(amount), que llama shot.gd.
##   - died(enemy): se emite una sola vez, para que game.gd sume kills.
##   - velocity: velocidad real, que se conserva un instante tras el contacto
##     para que ship.gd calcule la velocidad relativa del choque.
##   - rammed_ship(enemy, impact_velocity): aviso opcional del contacto.
## No resta casco: el choque lo calcula ship.gd.
## Tras morir dibuja la explosión y se libera solo; nadie más debe liberarlo.

signal died(enemy: Node2D)
signal rammed_ship(enemy: Node2D, impact_velocity: Vector2)

enum Phase { PATROL, CHASE, WINDUP, RAM, CONTACT, REBOUND }

@export_group("Datos del dron")
@export var health: int = 2
@export var speed: float = 260.0
@export var detection_range: float = 450.0
@export var collision_radius: float = 18.0

@export_group("Comportamiento")
@export var acceleration: float = 700.0
@export var patrol_speed_ratio: float = 0.45
@export var patrol_radius_ratio: float = 0.8
@export var chase_speed_ratio: float = 0.75
@export var ram_range: float = 190.0
@export var windup_time: float = 0.35
@export var ram_time: float = 0.7
@export var contact_time: float = 0.1
@export var rebound_time: float = 0.6
@export var rebound_speed_ratio: float = 0.6

@export_group("Aspecto")
@export_file("*.svg") var texture_path: String = "res://hazards.svg"
## Tamaño de la celda 0. Con (0, 0) se toma un cuadrado del lado menor.
@export var sprite_cell: Vector2 = Vector2.ZERO
@export var sprite_scale: float = 1.8
@export var hit_flash_time: float = 0.3
@export var explosion_time: float = 0.9
@export var explosion_radius: float = 80.0
@export var inert_color: Color = Color(0.86, 0.92, 1.0)
@export var hunter_color: Color = Color(1.0, 0.32, 0.26)
@export var fire_color: Color = Color(1.0, 0.6, 0.24)
@export var core_color: Color = Color(1.0, 0.98, 0.88)
@export var outline_color: Color = Color(0.05, 0.03, 0.08, 0.9)

const ENEMY_GROUP: StringName = &"enemies"
const PLAYER_GROUP: StringName = &"player"
const HUNTER_TYPE: String = "hunter"
const PATROL_LEAD: float = 0.5
const ARRIVAL_GAIN: float = 4.0
const SPARKS: int = 12

var _hunter: bool = false
var _max_health: int = 2
var _dead: bool = false
var _has_start: bool = false
var _start: Vector2 = Vector2.ZERO
var _zone_center: Vector2 = Vector2.ZERO
var _zone_radius: float = 0.0
var _zone_limit: float = 0.0
var _phase: Phase = Phase.PATROL
var _phase_left: float = 0.0
var _ram_direction: Vector2 = Vector2.RIGHT
var _contact_velocity: Vector2 = Vector2.ZERO
var _hit_left: float = 0.0
var _explosion_left: float = 0.0
var _spin: float = -PI / 2.0
var _clock: float = 0.0
var _ship: Node2D
var _texture: Texture2D
var _circle: CircleShape2D
var _shape_node: CollisionShape2D


func _init() -> void:
	z_index = 5
	motion_mode = CharacterBody2D.MOTION_MODE_FLOATING
	_circle = CircleShape2D.new()
	_circle.radius = collision_radius
	_shape_node = CollisionShape2D.new()
	_shape_node.shape = _circle
	add_child(_shape_node)


## Se llama una vez, preferiblemente antes de add_child().
func setup(
	drone: Dictionary,
	type_data: Dictionary,
	zone_center: Vector2 = Vector2.ZERO,
	zone_radius: float = 0.0
) -> void:
	health = maxi(roundi(_number(type_data, "health", float(health))), 1)
	speed = maxf(_number(type_data, "speed", speed), 0.0)
	detection_range = maxf(_number(type_data, "detection_range", detection_range), 0.0)
	collision_radius = maxf(_number(type_data, "collision_radius", collision_radius), 1.0)
	acceleration = maxf(_number(type_data, "acceleration", acceleration), 1.0)
	patrol_speed_ratio = clampf(_number(type_data, "patrol_speed_ratio", patrol_speed_ratio), 0.0, 1.0)
	patrol_radius_ratio = clampf(_number(type_data, "patrol_radius_ratio", patrol_radius_ratio), 0.0, 1.0)
	chase_speed_ratio = clampf(_number(type_data, "chase_speed_ratio", chase_speed_ratio), 0.0, 1.0)
	ram_range = maxf(_number(type_data, "ram_range", ram_range), 0.0)
	windup_time = maxf(_number(type_data, "windup_time", windup_time), 0.05)
	ram_time = maxf(_number(type_data, "ram_time", ram_time), 0.05)
	contact_time = maxf(_number(type_data, "contact_time", contact_time), 0.0)
	rebound_time = maxf(_number(type_data, "rebound_time", rebound_time), 0.05)
	rebound_speed_ratio = clampf(_number(type_data, "rebound_speed_ratio", rebound_speed_ratio), 0.0, 1.0)
	sprite_scale = maxf(_number(type_data, "sprite_scale", sprite_scale), 0.1)
	hit_flash_time = maxf(_number(type_data, "hit_flash_time", hit_flash_time), 0.05)
	explosion_time = maxf(_number(type_data, "explosion_time", explosion_time), 0.1)
	explosion_radius = maxf(_number(type_data, "explosion_radius", explosion_radius), 1.0)

	_hunter = str(drone.get("type", "")) == HUNTER_TYPE and speed > 0.0
	_zone_center = zone_center
	_zone_radius = zone_radius
	_zone_limit = maxf(zone_radius - collision_radius, 0.0)
	if _hunter and _zone_limit <= 0.0:
		push_warning("Cazador sin zona válida: se queda quieto. Revisa la llamada a setup().")
		_hunter = false

	var place: Variant = drone.get("position")
	if place is Dictionary:
		_start = Vector2(_number(place, "x", 0.0), _number(place, "y", 0.0))
		if _hunter:
			_start = _inside_zone(_start)
		_has_start = true

	# El radio y la posición quedan listos antes de entrar en el árbol: así el
	# dron nunca aparece en el origen, donde nace la nave, ni la empuja.
	_circle.radius = collision_radius
	if is_inside_tree():
		_apply_setup()
	elif _has_start:
		position = _start


func _ready() -> void:
	add_to_group(ENEMY_GROUP)
	if ResourceLoader.exists(texture_path):
		_texture = load(texture_path) as Texture2D
	if _texture == null:
		push_warning("No se pudo cargar la imagen del dron; se dibuja una estrella simple.")
	_apply_setup()


func _apply_setup() -> void:
	_max_health = health
	_circle.radius = collision_radius
	if _has_start:
		# Corrige la posición si el contenedor tiene su propia transformación.
		global_position = _start
		reset_physics_interpolation()
	queue_redraw()


func is_alive() -> bool:
	return not _dead


## La llama el disparo. El destello empieza en el siguiente fotograma dibujado.
func take_damage(amount: int) -> void:
	if _dead or amount <= 0:
		return
	health = maxi(health - amount, 0)
	_hit_left = hit_flash_time
	queue_redraw()
	if health == 0:
		_die()


func _die() -> void:
	_dead = true
	_explosion_left = explosion_time
	velocity = Vector2.ZERO
	remove_from_group(ENEMY_GROUP)
	_shape_node.set_deferred("disabled", true)
	died.emit(self)


func _physics_process(delta: float) -> void:
	_clock += delta
	if _dead:
		_explosion_left -= delta
		if _explosion_left <= 0.0:
			queue_free()
		else:
			queue_redraw()
		return

	_hit_left = maxf(_hit_left - delta, 0.0)
	if _hunter:
		_think(delta)
		_move(delta)
		var spin_speed: float = 9.0 if _phase == Phase.WINDUP or _phase == Phase.RAM else 2.2
		_spin = wrapf(_spin + spin_speed * delta, 0.0, TAU)
	queue_redraw()


## Decide la fase y la velocidad deseada. "speed" es siempre el máximo.
func _think(delta: float) -> void:
	_phase_left = maxf(_phase_left - delta, 0.0)
	var visible_ship: bool = _sees_ship()

	match _phase:
		Phase.PATROL:
			if visible_ship:
				_enter(Phase.CHASE, 0.0)
			else:
				_patrol(delta)
		Phase.CHASE:
			if not visible_ship:
				_enter(Phase.PATROL, 0.0)
			elif _can_ram():
				_enter(Phase.WINDUP, windup_time)
			else:
				_steer(_inside_zone(_ship.global_position), speed * chase_speed_ratio, delta)
		Phase.WINDUP:
			velocity = velocity.move_toward(Vector2.ZERO, acceleration * 2.0 * delta)
			if not visible_ship:
				_enter(Phase.PATROL, 0.0)
			else:
				var offset: Vector2 = _ship.global_position - global_position
				if not offset.is_zero_approx():
					_ram_direction = offset.normalized()
				if _phase_left <= 0.0:
					_enter(Phase.RAM, ram_time)
		Phase.RAM:
			# La dirección queda fijada: la nave puede esquivar la embestida.
			velocity = _ram_direction * speed
			if _phase_left <= 0.0:
				_enter(Phase.REBOUND, rebound_time)
				_ram_direction = Vector2.ZERO
		Phase.CONTACT:
			velocity = _contact_velocity
			if _phase_left <= 0.0:
				_enter(Phase.REBOUND, rebound_time)
		Phase.REBOUND:
			var target_velocity: Vector2 = _ram_direction * speed * rebound_speed_ratio
			velocity = velocity.move_toward(target_velocity, acceleration * 2.0 * delta)
			if _phase_left <= 0.0:
				_enter(Phase.PATROL, 0.0)


func _enter(next_phase: Phase, duration: float) -> void:
	_phase = next_phase
	_phase_left = duration


func _patrol(delta: float) -> void:
	var angle: float = (global_position - _zone_center).angle() + PATROL_LEAD
	var orbit: float = _zone_limit * patrol_radius_ratio
	var target: Vector2 = _zone_center + Vector2.from_angle(angle) * orbit
	_steer(target, speed * patrol_speed_ratio, delta)


## Acelera hacia un punto y frena al acercarse, para no vibrar en el borde.
func _steer(target: Vector2, max_speed: float, delta: float) -> void:
	var desired: Vector2 = ((target - global_position) * ARRIVAL_GAIN).limit_length(max_speed)
	velocity = velocity.move_toward(desired, acceleration * delta)


## Todo desplazamiento se recorta antes de aplicarse: el dron no sale de la zona.
func _move(delta: float) -> void:
	var motion: Vector2 = _inside_zone(global_position + velocity * delta) - global_position
	velocity = motion / delta
	var collision: KinematicCollision2D = move_and_collide(motion)
	if collision != null:
		if _is_ship(collision.get_collider() as Node):
			_touch_ship()
		else:
			var slide: Vector2 = collision.get_remainder().slide(collision.get_normal())
			slide = _inside_zone(global_position + slide) - global_position
			var second: KinematicCollision2D = move_and_collide(slide)
			if second != null and _is_ship(second.get_collider() as Node):
				_touch_ship()
	global_position = _inside_zone(global_position)


## Conserva la velocidad del impacto un instante y después retrocede.
func _touch_ship() -> void:
	if _phase == Phase.CONTACT or _phase == Phase.REBOUND:
		return
	_contact_velocity = velocity
	_ram_direction = Vector2.ZERO
	if is_instance_valid(_ship):
		_ram_direction = (global_position - _ship.global_position).normalized()
	_enter(Phase.CONTACT, contact_time)
	rammed_ship.emit(self, _contact_velocity)


func _inside_zone(point: Vector2) -> Vector2:
	return _zone_center + (point - _zone_center).limit_length(_zone_limit)


func _sees_ship() -> bool:
	if not is_instance_valid(_ship):
		_ship = get_tree().get_first_node_in_group(PLAYER_GROUP) as Node2D
	if _ship == null:
		return false
	var hull: Variant = _ship.get("hull")
	if (hull is int or hull is float) and float(hull) <= 0.0:
		return false
	return global_position.distance_to(_ship.global_position) <= detection_range


## Solo embiste si la nave está cerca y dentro de la zona del cristal.
func _can_ram() -> bool:
	if global_position.distance_to(_ship.global_position) > ram_range:
		return false
	return _zone_center.distance_to(_ship.global_position) <= _zone_radius


func _is_ship(node: Node) -> bool:
	if node == null:
		return false
	if node.is_in_group(PLAYER_GROUP):
		return true
	var parent: Node = node.get_parent()
	return parent != null and parent.is_in_group(PLAYER_GROUP)


func _draw() -> void:
	if _dead:
		_draw_explosion()
		return
	if _hunter:
		_draw_hunter_signals()
	else:
		_draw_inert_halo()
	_draw_body()
	if _hit_left > 0.0:
		_draw_hit()
	if health < _max_health:
		_draw_health()


## Halo claro y fijo: separa al dron inerte del fondo casi negro.
func _draw_inert_halo() -> void:
	var reach: float = collision_radius * sprite_scale
	draw_circle(Vector2.ZERO, reach * 1.1, _faded(inert_color, 0.14))
	draw_arc(Vector2.ZERO, reach * 1.1, 0.0, TAU, 40, _faded(inert_color, 0.4), 1.5)


## Halo rojo del cazador y aviso visible antes de embestir.
func _draw_hunter_signals() -> void:
	var pulse: float = 0.5 + 0.5 * sin(_clock * 5.0)
	var glow: float = 0.16 + 0.08 * pulse
	if _phase != Phase.PATROL:
		glow += 0.14
	var reach: float = collision_radius * sprite_scale
	draw_circle(Vector2.ZERO, reach * 1.25, _faded(hunter_color, glow))

	if _phase == Phase.WINDUP:
		var charge: float = 1.0 - clampf(_phase_left / windup_time, 0.0, 1.0)
		var ring: float = reach * lerpf(2.2, 1.1, charge)
		draw_arc(Vector2.ZERO, ring, 0.0, TAU, 40, _faded(hunter_color, 0.95), 3.0)
		draw_line(
			_ram_direction * reach * 1.15,
			_ram_direction * reach * lerpf(1.6, 3.3, charge),
			_faded(core_color, 0.85),
			3.0
		)
	elif _phase == Phase.RAM:
		var side: Vector2 = _ram_direction.orthogonal() * collision_radius * 0.6
		for i: int in range(-1, 2):
			var origin: Vector2 = side * float(i) - _ram_direction * reach * 0.8
			draw_line(
				origin,
				origin - _ram_direction * collision_radius * 1.8,
				_faded(fire_color, 0.65),
				3.0
			)


func _draw_body() -> void:
	# Los dos tipos usan los colores originales de la imagen, sin oscurecerlos.
	var tint: Color = Color.WHITE
	if _hit_left > 0.0:
		tint = Color(2.5, 2.5, 2.5)

	draw_set_transform(Vector2.ZERO, _spin + PI / 2.0, Vector2.ONE)
	if _texture != null:
		var cell: Vector2 = sprite_cell
		if cell.x <= 0.0 or cell.y <= 0.0:
			var texture_size: Vector2 = _texture.get_size()
			cell = Vector2.ONE * minf(texture_size.x, texture_size.y)
		var width: float = collision_radius * 2.0 * sprite_scale
		var size: Vector2 = Vector2(width, width * cell.y / cell.x)
		draw_texture_rect_region(_texture, Rect2(-size * 0.5, size), Rect2(Vector2.ZERO, cell), tint)
	else:
		var fill: Color = hunter_color if _hunter else inert_color
		if _hit_left > 0.0:
			fill = core_color
		draw_colored_polygon(_star(collision_radius * sprite_scale + 3.0), outline_color)
		draw_colored_polygon(_star(collision_radius * sprite_scale), fill)
	draw_set_transform(Vector2.ZERO, 0.0, Vector2.ONE)


## Estrella de tres púas iguales, sin morro.
func _star(reach: float) -> PackedVector2Array:
	var points: PackedVector2Array = PackedVector2Array()
	for i: int in 6:
		var distance: float = reach if i % 2 == 0 else reach * 0.4
		points.append(Vector2.from_angle(-PI / 2.0 + TAU * float(i) / 6.0) * distance)
	return points


func _draw_hit() -> void:
	var remaining: float = clampf(_hit_left / hit_flash_time, 0.0, 1.0)
	var base: float = collision_radius * sprite_scale
	var reach: float = base * lerpf(1.7, 0.9, remaining)
	draw_circle(Vector2.ZERO, base * 0.8, _faded(core_color, 0.6 * remaining))
	draw_arc(Vector2.ZERO, reach, 0.0, TAU, 32, _faded(fire_color, remaining), 4.0)


## Tras el primer impacto, un punto por cada unidad de vida: lleno o vacío.
func _draw_health() -> void:
	var gap: float = 12.0
	var left: float = -gap * float(_max_health - 1) * 0.5
	var height: float = -collision_radius * sprite_scale - 14.0
	for i: int in _max_health:
		var center: Vector2 = Vector2(left + gap * float(i), height)
		draw_circle(center, 5.5, outline_color)
		if i < health:
			draw_circle(center, 3.5, core_color)
		else:
			draw_arc(center, 3.5, 0.0, TAU, 16, _faded(hunter_color, 0.9), 1.5)


## Destello, onda, chispas y las tres púas que salen despedidas.
func _draw_explosion() -> void:
	var remaining: float = clampf(_explosion_left / explosion_time, 0.0, 1.0)
	var progress: float = 1.0 - remaining
	var spread: float = sqrt(progress)
	var reach: float = explosion_radius * lerpf(0.35, 1.0, spread)

	draw_circle(Vector2.ZERO, reach, _faded(fire_color, 0.4 * remaining))
	draw_circle(Vector2.ZERO, explosion_radius * 0.55 * remaining, _faded(core_color, remaining))
	draw_arc(Vector2.ZERO, reach, 0.0, TAU, 48, _faded(fire_color, remaining), 4.0)

	for i: int in SPARKS:
		var ray: Vector2 = Vector2.from_angle(_spin + TAU * float(i) / float(SPARKS))
		var ray_scale: float = 1.3 if i % 2 == 0 else 0.95
		draw_line(
			ray * reach * 0.6,
			ray * reach * ray_scale,
			_faded(core_color, remaining),
			2.5
		)

	var shard_color: Color = hunter_color if _hunter else inert_color
	for i: int in 3:
		var angle: float = _spin + TAU * float(i) / 3.0
		var center: Vector2 = Vector2.from_angle(angle) * explosion_radius * spread
		var facing: float = angle + progress * 5.0
		var shard: PackedVector2Array = PackedVector2Array([
			center + Vector2.from_angle(facing) * collision_radius * 0.9,
			center + Vector2.from_angle(facing + 2.5) * collision_radius * 0.45,
			center + Vector2.from_angle(facing - 2.5) * collision_radius * 0.45,
		])
		draw_colored_polygon(shard, _faded(shard_color, remaining))


func _faded(color: Color, alpha: float) -> Color:
	return Color(color.r, color.g, color.b, alpha)


## Lee un número de los datos; si falta o no es válido, usa el valor de reserva.
func _number(data: Dictionary, key: String, fallback: float) -> float:
	var value: Variant = data.get(key)
	if value is float or value is int:
		return float(value)
	return fallback