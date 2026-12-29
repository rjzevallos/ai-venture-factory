extends CharacterBody2D
## Nave de Rescoldo: inercia, giro, combustible, casco, disparo, choques y mejoras.
##
## Los números de juego salen de res://balance.json; aquí solo se ajusta el aspecto.
##   - Está en el grupo "player".
##   - planet.gd entrega lo extraído con collect("iron" | "ice" | "crystal", cantidad).
##   - game.gd suma kills, escucha defeated y puede poner controls_enabled = false.
##   - Un dron tiene take_damage(amount); un asteroide está en el grupo "asteroids".
## Solo este archivo resta casco.

## Aviso de derrota: el casco ha llegado a cero.
signal defeated

const SHOT_SCRIPT: GDScript = preload("res://shot.gd")
const PLAYER_GROUP: StringName = &"player"
const ASTEROID_GROUP: StringName = &"asteroids"
const PLANET_GROUP: StringName = &"planets"
const DAMAGE_METHOD: StringName = &"take_damage"
const MAX_RESULTS: int = 16
const AMOUNT_EPSILON: float = 0.001

@export_group("Choque")
@export_range(0.0, 1.0) var bounciness: float = 0.6
@export var bounce_min_speed: float = 180.0
## Holgura para detectar a un dron que embiste a la nave parada.
@export var contact_margin: float = 5.0
@export var hit_flash_time: float = 0.25
@export var impact_time: float = 0.4
@export var impact_radius: float = 54.0
@export var spark_amount: int = 90
@export var spark_lifetime: float = 0.95

@export_group("Disparo")
@export var muzzle_distance: float = 26.0
@export var muzzle_flash_time: float = 0.07
## Ángulo a cada lado del morro en el que se corrige el tiro. Con 0 no hay ayuda.
@export_range(0.0, 180.0) var aim_assist_deg: float = 20.0

@export_group("Aspecto")
@export var sprite_length: float = 52.0
@export var exhaust_distance: float = 20.0
@export var flame_length: float = 26.0
@export var outline_color: Color = Color(0.05, 0.03, 0.08)
@export var ember_color: Color = Color(1.0, 0.55, 0.2)
@export var core_color: Color = Color(1.0, 0.95, 0.75)
@export var hit_color: Color = Color(1.0, 0.35, 0.3)
@export var shield_color: Color = Color(0.55, 0.85, 1.0)

@export_group("Mensajes")
@export var message_time: float = 1.6
@export var message_font_size: int = 18
## Separación entre el centro de la nave y la placa del mensaje.
@export var message_height: float = 56.0
@export var message_padding: Vector2 = Vector2(14.0, 7.0)

# Estado público: lo leen el HUD, el juego y los planetas.
var iron: float = 0.0
var crystal: float = 0.0
var max_fuel: float = 0.0
var fuel: float = 0.0:
	set(value):
		fuel = clampf(value, 0.0, max_fuel)
var max_hull: int = 0
var hull: int = 0
var thrust_power: float = 0.0
var engine_level: int = 1
var hull_level: int = 1
var gun_level: int = 1
var kills: int = 0
var controls_enabled: bool = true
var is_thrusting: bool = false

# Valores leídos de balance.json.
var _balance: Dictionary = {}
var _max_speed: float = 0.0
var _turn_speed: float = 0.0
var _linear_damp: float = 0.0
var _radius: float = 1.0
var _burn_rate: float = 0.0
var _reserve_ratio: float = 0.0
var _fuel_per_ice: float = 0.0
var _max_level: int = 1
var _fire_interval: float = 0.0
var _hull_damage: int = 0
var _min_hit_speed: float = 0.0
var _protection_time: float = 0.0
var _defeat_hull: int = 0
var _shot_speed: float = 0.0
var _shot_range: float = 0.0
var _shot_data: Dictionary = {}

# Estado interno.
var _is_defeated: bool = false
var _protection_left: float = 0.0
var _fire_left: float = 0.0
var _muzzle_left: float = 0.0
var _muzzle_direction: Vector2 = Vector2.RIGHT
var _hit_flash_left: float = 0.0
var _impact_left: float = 0.0
var _impact_point: Vector2 = Vector2.ZERO
var _message: String = ""
var _message_color: Color = Color.WHITE
var _message_left: float = 0.0
var _clock: float = 0.0
var _sprite: Sprite2D
var _trail: CPUParticles2D
var _sparks: CPUParticles2D
var _overlay: Node2D
var _hazard_query: PhysicsShapeQueryParameters2D


func _init() -> void:
	add_to_group(PLAYER_GROUP)
	motion_mode = CharacterBody2D.MOTION_MODE_FLOATING


func _ready() -> void:
	_load_balance()
	_apply_balance()
	_build_collision()
	_build_sprite()
	_build_effects()
	_ensure_camera.call_deferred()


func _physics_process(delta: float) -> void:
	_clock += delta
	_protection_left = maxf(_protection_left - delta, 0.0)
	_fire_left = maxf(_fire_left - delta, 0.0)
	_muzzle_left = maxf(_muzzle_left - delta, 0.0)
	_hit_flash_left = maxf(_hit_flash_left - delta, 0.0)
	_impact_left = maxf(_impact_left - delta, 0.0)
	_message_left = maxf(_message_left - delta, 0.0)

	is_thrusting = false
	if not _is_defeated:
		if controls_enabled:
			_read_upgrades()
			_steer(delta)
			_thrust(delta)
			_try_fire()
		_move(delta)

	_trail.emitting = is_thrusting
	_update_tint()
	queue_redraw()
	# La capa de avisos no gira con la nave.
	_overlay.global_rotation = 0.0
	_overlay.queue_redraw()


## Recibe lo extraído por un planeta. El hielo se convierte en combustible.
func collect(resource: String, amount: float) -> void:
	if amount <= 0.0 or _is_defeated:
		return
	match resource:
		"iron":
			iron = _tidy(iron + amount)
		"crystal":
			crystal = _tidy(crystal + amount)
		"ice":
			fuel += amount * _fuel_per_ice
		_:
			push_warning("Recurso desconocido: %s" % resource)


## Evita que 3 unidades extraídas poco a poco se queden en 2,9999.
func _tidy(amount: float) -> float:
	var whole: float = roundf(amount)
	return whole if absf(amount - whole) < AMOUNT_EPSILON else amount


func _read_upgrades() -> void:
	if _just_pressed(&"upgrade") and _pay_upgrade("engine", engine_level):
		engine_level += 1
		thrust_power = _level_number("engine.thrust_by_level", engine_level)
	if _just_pressed(&"upgrade_hull") and _pay_upgrade("hull", hull_level):
		hull_level += 1
		max_hull = roundi(_level_number("hull.max_hull_by_level", hull_level))
		var restored: int = roundi(_number("upgrades.hull.hull_restored_on_upgrade"))
		hull = mini(hull + restored, max_hull)
	if _just_pressed(&"upgrade_gun") and _pay_upgrade("cannon", gun_level):
		gun_level += 1
		_fire_interval = _level_number("cannon.fire_interval_by_level", gun_level)


## Cobra la mejora y devuelve true. Si no se puede pagar, no cambia nada.
func _pay_upgrade(key: String, level: int) -> bool:
	var title: String = str(_value("upgrades.%s.name" % key))
	if level >= _max_level:
		_show_message("%s ya está al máximo" % title, shield_color)
		return false
	var cost: float = _number("upgrades.%s.cost.iron" % key)
	if iron + AMOUNT_EPSILON < cost:
		_show_message("Falta hierro: %d de %d" % [floori(iron), roundi(cost)], hit_color)
		return false
	iron = maxf(_tidy(iron - cost), 0.0)
	_show_message("%s mejorado a nivel %d" % [title, level + 1], core_color)
	return true


func _show_message(text: String, color: Color) -> void:
	_message = text
	_message_color = color
	_message_left = message_time


func _steer(delta: float) -> void:
	var turn: float = _strength(&"turn_right") - _strength(&"turn_left")
	rotation = wrapf(rotation + turn * _turn_speed * delta, -PI, PI)


func _thrust(delta: float) -> void:
	if not _pressed(&"thrust"):
		return
	is_thrusting = true
	# Sin combustible queda un empuje de reserva para no bloquear la partida.
	var ratio: float = 1.0 if fuel > 0.0 else _reserve_ratio
	velocity += Vector2.from_angle(rotation) * thrust_power * ratio * delta
	fuel -= _burn_rate * delta


func _try_fire() -> void:
	if _fire_left > 0.0 or not (_pressed(&"fire") or _just_pressed(&"fire")):
		return
	var container: Node = get_parent()
	if container == null:
		return
	var direction: Vector2 = _aim_direction(container)
	var shot: Node2D = SHOT_SCRIPT.new()
	shot.call(&"setup", global_position + direction * muzzle_distance, direction, _shot_data)
	container.add_child(shot)
	_fire_left = _fire_interval
	_muzzle_left = muzzle_flash_time
	_muzzle_direction = direction.rotated(-global_rotation)


## Corrige el tiro hacia el dron más cercano frente al morro; si no hay, va recto.
func _aim_direction(container: Node) -> Vector2:
	var forward: Vector2 = Vector2.from_angle(global_rotation)
	var best: Vector2 = forward
	var best_distance: float = _shot_range + muzzle_distance
	for node: Node in container.find_children("*", "Node2D", true, false):
		var drone: Node2D = node as Node2D
		if not _is_drone(drone):
			continue
		var offset: Vector2 = drone.global_position - global_position
		var distance: float = offset.length()
		if distance >= best_distance or is_zero_approx(distance):
			continue
		# Se adelanta a la marcha del dron según lo que tarda el proyectil.
		var flight: float = maxf(distance - muzzle_distance, 0.0) / maxf(_shot_speed, 1.0)
		var lead: Vector2 = offset + _velocity_of(drone) * flight
		if lead.is_zero_approx():
			lead = offset
		if absf(forward.angle_to(lead)) > deg_to_rad(aim_assist_deg):
			continue
		best_distance = distance
		best = lead.normalized()
	return best


func _is_drone(node: Node2D) -> bool:
	if node == null or node == self or node.is_queued_for_deletion():
		return false
	if node.is_in_group(ASTEROID_GROUP) or node.is_in_group(PLANET_GROUP):
		return false
	return node.has_method(DAMAGE_METHOD) and node.is_visible_in_tree()


func _velocity_of(node: Node2D) -> Vector2:
	var raw: Variant = node.get(&"velocity")
	if raw is Vector2:
		return raw
	return Vector2.ZERO


func _move(delta: float) -> void:
	velocity *= maxf(1.0 - _linear_damp * delta, 0.0)
	velocity = velocity.limit_length(_max_speed)

	var collision: KinematicCollision2D = move_and_collide(velocity * delta)
	if collision != null:
		var normal: Vector2 = collision.get_normal()
		var hazard: Node2D = _find_hazard(collision.get_collider() as Node)
		if hazard != null:
			_touch(hazard, normal, collision.get_position())
			return
		velocity = velocity.slide(normal)
	_check_nearby_hazards()


## Detecta también áreas y drones que alcanzan a la nave por su propio movimiento.
func _check_nearby_hazards() -> void:
	_hazard_query.transform = Transform2D(0.0, global_position)
	var space: PhysicsDirectSpaceState2D = get_world_2d().direct_space_state
	var hits: Array[Dictionary] = space.intersect_shape(_hazard_query, MAX_RESULTS)
	for hit: Dictionary in hits:
		var hazard: Node2D = _find_hazard(hit.get("collider") as Node)
		if hazard == null:
			continue
		var normal: Vector2 = (global_position - hazard.global_position).normalized()
		if normal.is_zero_approx():
			normal = -Vector2.from_angle(global_rotation)
		_touch(hazard, normal, global_position - normal * _radius)
		if _is_defeated:
			return


## Devuelve el dron o asteroide al que pertenece el nodo, o null si no daña.
func _find_hazard(node: Node) -> Node2D:
	if node == null or node == self or node.is_queued_for_deletion():
		return null
	var parent: Node = node.get_parent()
	if parent == self or node.is_in_group(PLANET_GROUP):
		return null
	if parent != null and parent.is_in_group(PLANET_GROUP):
		return null
	if node.has_method(DAMAGE_METHOD) or node.is_in_group(ASTEROID_GROUP):
		return node as Node2D
	if node is PhysicsBody2D:
		return node as Node2D
	# Un área auxiliar de un cuerpo (por ejemplo, su detección) no es un choque.
	if parent == null or parent is PhysicsBody2D:
		return null
	if parent.has_method(DAMAGE_METHOD) or parent.is_in_group(ASTEROID_GROUP):
		return parent as Node2D
	return null


func _touch(other: Node2D, normal: Vector2, point: Vector2) -> void:
	var relative: Vector2 = velocity - _velocity_of(other)
	var closing: float = -relative.dot(normal)
	if closing <= 0.0:
		return

	velocity += normal * closing * (1.0 + bounciness)
	if relative.length() < _min_hit_speed:
		return

	var outward: float = velocity.dot(normal)
	if outward < bounce_min_speed:
		velocity += normal * (bounce_min_speed - outward)
	velocity = velocity.limit_length(_max_speed)

	_sparks.global_position = point
	_sparks.global_rotation = normal.angle()
	_sparks.restart()
	_impact_point = point
	_impact_left = impact_time
	_hit_flash_left = hit_flash_time
	_lose_hull()


## El aviso escrito del choque lo muestra el HUD.
func _lose_hull() -> void:
	if _protection_left > 0.0 or _is_defeated or not controls_enabled:
		return
	hull = maxi(hull - _hull_damage, 0)
	_protection_left = _protection_time
	if hull <= _defeat_hull:
		_is_defeated = true
		is_thrusting = false
		velocity = Vector2.ZERO
		defeated.emit()


func _pressed(action: StringName) -> bool:
	return InputMap.has_action(action) and Input.is_action_pressed(action)


func _just_pressed(action: StringName) -> bool:
	return InputMap.has_action(action) and Input.is_action_just_pressed(action)


func _strength(action: StringName) -> float:
	return Input.get_action_strength(action) if InputMap.has_action(action) else 0.0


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


func _apply_balance() -> void:
	position = Vector2(_number("ship.start.x"), _number("ship.start.y"))
	rotation = deg_to_rad(_number("ship.start.rotation_deg"))
	_max_speed = _number("ship.max_speed")
	_turn_speed = deg_to_rad(_number("ship.turn_speed_deg"))
	_linear_damp = _number("ship.linear_damp")
	_radius = maxf(_number("ship.collision_radius"), 1.0)

	max_fuel = _number("fuel.max")
	fuel = _number("fuel.start")
	_burn_rate = _number("fuel.burn_per_second")
	_reserve_ratio = _number("fuel.reserve_thrust_ratio")
	_fuel_per_ice = _number("fuel.refill_per_ice")
	iron = _number("resources.iron.start_amount")
	crystal = _number("resources.crystal.start_amount")

	var start_level: int = roundi(_number("upgrades.start_level"))
	_max_level = roundi(_number("upgrades.max_level"))
	engine_level = start_level
	hull_level = start_level
	gun_level = start_level
	thrust_power = _level_number("engine.thrust_by_level", engine_level)
	max_hull = roundi(_level_number("hull.max_hull_by_level", hull_level))
	hull = max_hull
	_fire_interval = _level_number("cannon.fire_interval_by_level", gun_level)

	_hull_damage = roundi(_number("collision.hull_damage"))
	_min_hit_speed = _number("collision.min_speed")
	_protection_time = _number("collision.invulnerability_time")
	_defeat_hull = roundi(_number("outcome.defeat.hull_threshold"))

	_shot_speed = _number("projectile.speed")
	var lifetime: float = _number("projectile.lifetime")
	_shot_range = _shot_speed * lifetime
	_shot_data = {
		"speed": _shot_speed,
		"damage": _number("projectile.damage"),
		"lifetime": lifetime,
		"radius": _number("projectile.collision_radius"),
	}


## Busca un dato por su ruta, por ejemplo "ship.max_speed".
func _value(path: String) -> Variant:
	var current: Variant = _balance
	for key: String in path.split("."):
		if not (current is Dictionary) or not (current as Dictionary).has(key):
			push_error("Falta el dato %s en balance.json." % path)
			return null
		current = (current as Dictionary)[key]
	return current


func _number(path: String) -> float:
	var value: Variant = _value(path)
	if value is float or value is int:
		return float(value)
	return 0.0


func _level_number(path: String, level: int) -> float:
	return _number("upgrades.%s.%d" % [path, level])


func _build_collision() -> void:
	var circle: CircleShape2D = CircleShape2D.new()
	circle.radius = _radius
	var shape_node: CollisionShape2D = null
	for child: Node in get_children():
		if child is CollisionShape2D:
			shape_node = child
			break
	if shape_node == null:
		shape_node = CollisionShape2D.new()
		add_child(shape_node)
	shape_node.shape = circle

	var query_circle: CircleShape2D = CircleShape2D.new()
	query_circle.radius = _radius + contact_margin
	_hazard_query = PhysicsShapeQueryParameters2D.new()
	_hazard_query.shape = query_circle
	_hazard_query.collide_with_areas = true
	_hazard_query.exclude = [get_rid()]


## Usa el Sprite2D de la escena si existe; si no, crea uno con ship.svg.
func _build_sprite() -> void:
	for child: Node in get_children():
		if child is Sprite2D and (child as Sprite2D).texture != null:
			_sprite = child
			return
	var texture: Texture2D = load("res://ship.svg") as Texture2D
	if texture == null:
		return
	_sprite = Sprite2D.new()
	_sprite.texture = texture
	var longest: float = maxf(texture.get_size().x, texture.get_size().y)
	_sprite.scale = Vector2.ONE * (sprite_length / maxf(longest, 1.0))
	add_child(_sprite)


func _build_effects() -> void:
	_trail = _new_particles(48, 0.7, 14.0, 0.35)
	_trail.show_behind_parent = true
	_trail.position = Vector2(-exhaust_distance, 0.0)
	_trail.direction = Vector2.LEFT
	_trail.initial_velocity_min = 60.0
	_trail.initial_velocity_max = 130.0
	_trail.scale_amount_min = 3.0
	_trail.scale_amount_max = 6.0

	# Chispas grandes y aditivas: brillan también sobre la roca.
	_sparks = _new_particles(spark_amount, spark_lifetime, 75.0, 0.6)
	_sparks.one_shot = true
	_sparks.explosiveness = 1.0
	_sparks.z_index = 10
	_sparks.direction = Vector2.RIGHT
	_sparks.initial_velocity_min = 140.0
	_sparks.initial_velocity_max = 460.0
	_sparks.damping_min = 120.0
	_sparks.damping_max = 260.0
	_sparks.scale_amount_min = 5.0
	_sparks.scale_amount_max = 11.0
	var glow: CanvasItemMaterial = CanvasItemMaterial.new()
	glow.blend_mode = CanvasItemMaterial.BLEND_MODE_ADD
	_sparks.material = glow

	_overlay = Node2D.new()
	_overlay.z_index = 20
	_overlay.draw.connect(_draw_overlay)
	add_child(_overlay)


## hold es la parte de su vida en la que cada partícula sigue opaca.
func _new_particles(
	count: int, duration: float, spread_deg: float, hold: float
) -> CPUParticles2D:
	var particles: CPUParticles2D = CPUParticles2D.new()
	particles.emitting = false
	particles.amount = maxi(count, 1)
	particles.lifetime = duration
	particles.spread = spread_deg
	particles.gravity = Vector2.ZERO
	var ramp: Gradient = Gradient.new()
	ramp.offsets = PackedFloat32Array([0.0, hold, 1.0])
	ramp.colors = PackedColorArray([core_color, ember_color, Color(ember_color, 0.0)])
	particles.color_ramp = ramp
	add_child(particles)
	return particles


## Solo crea una cámara si la escena no tiene ninguna activa.
func _ensure_camera() -> void:
	if not is_inside_tree() or get_viewport().get_camera_2d() != null:
		return
	var camera: Camera2D = Camera2D.new()
	add_child(camera)
	camera.make_current()


func _update_tint() -> void:
	if _sprite == null:
		return
	if _is_defeated:
		_sprite.modulate = Color(0.35, 0.33, 0.38)
	else:
		_sprite.modulate = hit_color if _hit_flash_left > 0.0 else Color.WHITE


func _draw() -> void:
	if is_thrusting:
		_draw_flame()
	if _muzzle_left > 0.0:
		var muzzle: Vector2 = _muzzle_direction * muzzle_distance
		draw_circle(muzzle, 9.0, Color(ember_color, 0.5))
		draw_circle(muzzle, 5.0, core_color)
	if _protection_left > 0.0 and not _is_defeated:
		var pulse: float = 0.55 + 0.35 * sin(_clock * 24.0)
		draw_arc(Vector2.ZERO, _radius + 14.0, 0.0, TAU, 40, Color(shield_color, pulse), 2.5)


## La llama crece con el motor y se encoge cuando solo queda la reserva.
func _draw_flame() -> void:
	var length: float = flame_length * (1.0 + 0.35 * float(engine_level - 1))
	if fuel <= 0.0:
		length *= 0.5
	length *= 1.0 + 0.15 * sin(_clock * 50.0)
	var base: float = -exhaust_distance + 4.0
	draw_colored_polygon(PackedVector2Array([
		Vector2(base, -8.0), Vector2(base - length, 0.0), Vector2(base, 8.0),
	]), ember_color)
	draw_colored_polygon(PackedVector2Array([
		Vector2(base, -4.0), Vector2(base - length * 0.55, 0.0), Vector2(base, 4.0),
	]), core_color)


## Destello del choque y mensajes, por encima de planetas y rocas.
func _draw_overlay() -> void:
	if _impact_left > 0.0:
		var life: float = _impact_left / maxf(impact_time, 0.01)
		var center: Vector2 = _overlay.to_local(_impact_point)
		var reach: float = impact_radius * (1.0 - life * life)
		_overlay.draw_circle(center, impact_radius * 0.45 * life, Color(core_color, life))
		_overlay.draw_arc(center, reach + 4.0, 0.0, TAU, 40, Color(ember_color, life), 5.0)
	if _message_left > 0.0:
		_draw_message()


## Placa oscura situada al lado de la nave opuesto al planeta más cercano.
func _draw_message() -> void:
	var font: Font = ThemeDB.fallback_font
	if font == null:
		return
	var alpha: float = clampf(_message_left / 0.3, 0.0, 1.0)
	var text_size: Vector2 = font.get_string_size(
		_message, HORIZONTAL_ALIGNMENT_LEFT, -1.0, message_font_size
	)
	var half: Vector2 = text_size * 0.5 + message_padding
	var away: Vector2 = _away_from_planet()
	# Toda la placa queda más allá de la nave, sea cual sea la dirección.
	var center: Vector2 = away * (message_height + half.dot(away.abs()))
	var plate: Rect2 = Rect2(center - half, half * 2.0)
	_overlay.draw_rect(plate, Color(outline_color, 0.92 * alpha))
	_overlay.draw_rect(plate, Color(_message_color, alpha), false, 2.0)
	var ascent: float = font.get_ascent(message_font_size)
	var descent: float = font.get_descent(message_font_size)
	var origin: Vector2 = center + Vector2(-text_size.x * 0.5, (ascent - descent) * 0.5)
	_overlay.draw_string(
		font, origin, _message, HORIZONTAL_ALIGNMENT_LEFT, -1.0,
		message_font_size, Color(_message_color, alpha)
	)


func _away_from_planet() -> Vector2:
	var away: Vector2 = Vector2.UP
	var nearest: float = INF
	for node: Node in get_tree().get_nodes_in_group(PLANET_GROUP):
		var planet: Node2D = node as Node2D
		if planet == null:
			continue
		var offset: Vector2 = global_position - planet.global_position
		if offset.length() < nearest and not offset.is_zero_approx():
			nearest = offset.length()
			away = offset.normalized()
	return away