extends Node2D
## Disparo de la nave. Avanza en línea recta, quita vida al dron que toca,
## se detiene en los asteroides, muestra un destello y desaparece.
##
## Solo lo crea ship.gd, por código:
##   var shot: Node2D = preload("res://shot.gd").new()
##   shot.setup(posicion_global, direccion, datos)
##   contenedor.add_child(shot)
##
## "datos" es el bloque del disparo en balance.json. Claves que lee:
##   speed, damage, lifetime, radius, trail_length, flash_time, flash_radius
##   y, opcional, color (texto, por ejemplo "#ff9a3c").
## Si falta una clave se usa el valor exportado de este archivo.
##
## Lo que espera de los demás nodos:
##   - Nave: en el grupo "player"; el disparo la ignora.
##   - Dron: con colisión y el método take_damage(amount: int).
##   - Asteroide: un cuerpo físico, o un Area2D en el grupo "asteroids".
##   - Las demás áreas (por ejemplo, el radio de extracción) no lo detienen.
## No suma kills ni toca recursos.

@export_group("Movimiento")
@export var speed: float = 720.0
@export var lifetime: float = 1.1
@export var radius: float = 5.0

@export_group("Impacto")
@export var damage: int = 1
@export var flash_time: float = 0.22
@export var flash_radius: float = 30.0
@export_flags_2d_physics var hit_mask: int = 0xFFFFFFFF

@export_group("Aspecto")
@export var trail_length: float = 34.0
@export var shot_color: Color = Color(1.0, 0.6, 0.24)
@export var core_color: Color = Color(1.0, 0.98, 0.88)
@export var outline_color: Color = Color(0.05, 0.03, 0.08, 0.9)
@export var rock_flash_color: Color = Color(0.82, 0.86, 0.95)

const PLAYER_GROUP: StringName = &"player"
const ASTEROID_GROUP: StringName = &"asteroids"
const DAMAGE_METHOD: StringName = &"take_damage"
const MAX_RESULTS: int = 16
const FLASH_RAYS: int = 8
const FADE_TIME: float = 0.12

var _configured: bool = false
var _start: Vector2 = Vector2.ZERO
var _heading: Vector2 = Vector2.RIGHT
var _life_left: float = 0.0
var _travelled: float = 0.0
var _impacting: bool = false
var _flash_left: float = 0.0
var _flash_color: Color = Color.WHITE
var _query: PhysicsShapeQueryParameters2D


func _init() -> void:
	# El disparo no hereda el movimiento de su nodo padre.
	top_level = true
	z_index = 10


## La nave la llama una sola vez, antes o después de add_child().
func setup(start_position: Vector2, direction: Vector2, data: Dictionary) -> void:
	if _configured:
		push_warning("El disparo ya estaba configurado; se ignora la segunda llamada.")
		return

	speed = maxf(_number(data, "speed", speed), 0.0)
	lifetime = maxf(_number(data, "lifetime", lifetime), 0.05)
	radius = maxf(_number(data, "radius", radius), 1.0)
	damage = maxi(roundi(_number(data, "damage", float(damage))), 0)
	trail_length = maxf(_number(data, "trail_length", trail_length), 0.0)
	flash_time = maxf(_number(data, "flash_time", flash_time), 0.05)
	flash_radius = maxf(_number(data, "flash_radius", flash_radius), 1.0)
	var color_value: Variant = data.get("color")
	if color_value is String:
		shot_color = Color.from_string(color_value, shot_color)

	_start = start_position
	if not direction.is_zero_approx():
		_heading = direction.normalized()
	_life_left = lifetime
	_configured = true

	var circle: CircleShape2D = CircleShape2D.new()
	circle.radius = radius
	_query = PhysicsShapeQueryParameters2D.new()
	_query.shape = circle
	_query.collision_mask = hit_mask
	_query.collide_with_bodies = true
	_query.collide_with_areas = true

	if is_inside_tree():
		_place()


func _ready() -> void:
	if _configured:
		_place()


func _place() -> void:
	global_position = _start
	rotation = _heading.angle()
	reset_physics_interpolation()
	queue_redraw()


func _physics_process(delta: float) -> void:
	if not _configured:
		push_warning("Disparo sin configurar: la nave debe llamar a setup().")
		queue_free()
		return

	if _impacting:
		_flash_left -= delta
		if _flash_left <= 0.0:
			queue_free()
		else:
			queue_redraw()
		return

	_life_left -= delta
	if _life_left <= 0.0:
		queue_free()
		return

	_advance(speed * delta)
	queue_redraw()


## Avanza en pasos no mayores que el radio para no atravesar objetivos finos.
func _advance(distance: float) -> void:
	if _check_hit():
		return
	var steps: int = maxi(ceili(distance / radius), 1)
	var step_length: float = distance / float(steps)
	for _i: int in steps:
		global_position += _heading * step_length
		_travelled += step_length
		if _check_hit():
			return


## Devuelve true si el disparo ha impactado. El dron tiene prioridad.
func _check_hit() -> bool:
	_query.transform = Transform2D(0.0, global_position)
	var space: PhysicsDirectSpaceState2D = get_world_2d().direct_space_state
	var hits: Array[Dictionary] = space.intersect_shape(_query, MAX_RESULTS)
	var blocked: bool = false

	for hit: Dictionary in hits:
		var node: Node = hit.get("collider") as Node
		if node == null or node.is_queued_for_deletion():
			continue
		if _belongs_to_player(node):
			continue
		var target: Node = _find_damageable(node)
		if target != null:
			if target.is_queued_for_deletion():
				continue
			target.call(DAMAGE_METHOD, damage)
			_start_flash(shot_color)
			return true
		if _is_obstacle(node):
			blocked = true

	if blocked:
		_start_flash(rock_flash_color)
	return blocked


func _belongs_to_player(node: Node) -> bool:
	if node.is_in_group(PLAYER_GROUP):
		return true
	var parent: Node = node.get_parent()
	return parent != null and parent.is_in_group(PLAYER_GROUP)


## Busca el método de daño en el nodo tocado o en su padre directo.
func _find_damageable(node: Node) -> Node:
	if node.has_method(DAMAGE_METHOD):
		return node
	var parent: Node = node.get_parent()
	if parent != null and parent.has_method(DAMAGE_METHOD):
		return parent
	return null


func _is_obstacle(node: Node) -> bool:
	if node is PhysicsBody2D or node.is_in_group(ASTEROID_GROUP):
		return true
	var parent: Node = node.get_parent()
	return parent != null and parent.is_in_group(ASTEROID_GROUP)


func _start_flash(color: Color) -> void:
	_impacting = true
	_flash_left = flash_time
	_flash_color = color
	queue_redraw()


func _draw() -> void:
	if not _configured:
		return
	if _impacting:
		_draw_flash()
	else:
		_draw_shot()


## Núcleo claro, halo cálido y borde oscuro: se lee sobre fondo oscuro o claro.
func _draw_shot() -> void:
	var alpha: float = clampf(_life_left / FADE_TIME, 0.0, 1.0)
	var tail: float = minf(trail_length, _travelled)

	if tail > 1.0:
		var points: PackedVector2Array = PackedVector2Array([
			Vector2(-tail, 0.0),
			Vector2(-tail * 0.5, 0.0),
			Vector2.ZERO,
		])
		var colors: PackedColorArray = PackedColorArray([
			_faded(shot_color, 0.0),
			_faded(shot_color, 0.35 * alpha),
			_faded(shot_color, 0.9 * alpha),
		])
		draw_polyline_colors(points, colors, radius * 1.3)

	draw_circle(Vector2.ZERO, radius * 2.2, _faded(shot_color, 0.22 * alpha))
	draw_circle(Vector2.ZERO, radius + 2.0, _faded(outline_color, outline_color.a * alpha))
	draw_circle(Vector2.ZERO, radius, _faded(shot_color, alpha))
	draw_circle(Vector2.ZERO, radius * 0.55, _faded(core_color, alpha))


## El destello sale con brillo máximo desde el primer fotograma y se apaga.
func _draw_flash() -> void:
	var remaining: float = clampf(_flash_left / flash_time, 0.0, 1.0)
	var progress: float = 1.0 - remaining
	var reach: float = flash_radius * lerpf(0.45, 1.0, sqrt(progress))

	draw_circle(Vector2.ZERO, reach, _faded(_flash_color, 0.35 * remaining))
	draw_circle(Vector2.ZERO, flash_radius * 0.45 * remaining, _faded(core_color, remaining))
	draw_arc(Vector2.ZERO, reach, 0.0, TAU, 32, _faded(_flash_color, remaining), 2.5)

	for i: int in FLASH_RAYS:
		var ray: Vector2 = Vector2.from_angle(TAU * float(i) / float(FLASH_RAYS))
		var ray_scale: float = 1.25 if i % 2 == 0 else 0.9
		draw_line(
			ray * reach * 0.5,
			ray * reach * ray_scale,
			_faded(core_color, remaining),
			2.0
		)


func _faded(color: Color, alpha: float) -> Color:
	return Color(color.r, color.g, color.b, alpha)


## Lee un número de los datos; si falta o no es válido, usa el valor de reserva.
func _number(data: Dictionary, key: String, fallback: float) -> float:
	var value: Variant = data.get(key)
	if value is float or value is int:
		return float(value)
	return fallback