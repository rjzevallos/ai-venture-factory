# Guardia NPC: percepción, decisión y movimiento

**Este código no se ha compilado ni ejecutado en Unity.** Solo se ha revisado por lectura. No hay resultados de pruebas ni tiempos medidos.

## 1. Alcance y supuestos

Veinte guardias patrullan, detectan, persiguen, buscan y regresan en Unity 6.3 con URP, con un frame de 16,6 ms.

- Supuesto: hay un solo jugador y un NavMesh horneado para el tipo de agente usado.
- Supuesto: los obstáculos visuales tienen capas distintas de las del jugador y los guardias.
- Supuesto: los valores de `GuardTuning` son puntos de partida sin probar.

## 2. Responsabilidades

- `GuardBrain` decide; no consulta física ni NavMesh.
- `GuardPerception` comprueba distancia, ángulo y línea de visión.
- `GuardMovement` mueve el `NavMeshAgent` e informa del resultado.
- `GuardController` conecta las clases con Unity.
- `GuardSquad` escalona la percepción.

La animación solo debe leer `State` y `Velocity`.

## 3. Transiciones

«Detecta» significa jugador activo, visible y sin enfriamiento.

| Desde | Hacia | Condición |
|---|---|---|
| Patrol | Chase | Detecta |
| Chase | Return | Jugador destruido o desactivado |
| Chase | Search | `loseSightDelay` segundos sin verlo |
| Chase | Return | Destino inalcanzable durante `blockedTimeout`; inicia enfriamiento |
| Search | Return | Jugador destruido o desactivado |
| Search | Chase | Detecta |
| Search | Return | Agota `searchDuration` parado o `searchMaxTime` total |
| Return | Chase | Detecta |
| Return | Patrol | Llega al punto de ruta |
| Cualquiera | Return | Se reactiva o se recoloca en el NavMesh |

## 4. Código

Cada bloque es un archivo.

### GuardTypes.cs

~~~csharp
using System;
using UnityEngine;

public enum GuardState { Patrol, Chase, Search, Return }
public enum MoveStatus { Idle, Moving, Arrived, Unreachable }
public enum OrderKind { None, Move, Repath, Face, LookAround }

public struct GuardSenses
{
  public bool HasTarget, CanSee, SensedNow;
  public Vector3 TargetPosition, SelfPosition;
  public MoveStatus Move;
}

public struct GuardOrder
{
  public OrderKind Kind;
  public Vector3 Point;
  public bool Run;

  public GuardOrder(OrderKind kind, Vector3 point, bool run)
  {
    Kind = kind; Point = point; Run = run;
  }
}

[Serializable]
public sealed class GuardTuning
{
  public LayerMask obstacleMask;
  [Range(1f, 360f)] public float viewAngle = 100f;
  [Min(0.05f)] public float senseInterval = 0.2f, viewDistance = 15f;
  [Min(0f)] public float loseSightDelay = 1f, chaseCooldown = 5f;
  [Min(0.1f)] public float blockedTimeout = 3f, searchDuration = 4f,
    searchMaxTime = 15f, waypointWait = 1f, repathDistance = 0.5f;
  [Min(0.1f)] public float walkSpeed = 2f, runSpeed = 5f,
    turnSpeed = 120f, sampleRadius = 2f, arrivalTolerance = 0.3f,
    stuckTime = 2f, stuckDistance = 0.25f;
}
~~~

### GuardBrain.cs

~~~csharp
using UnityEngine;

public sealed class GuardBrain
{
  private readonly GuardTuning tuning;
  private readonly Vector3[] route; // Al menos un punto.
  private int index;
  private bool entering;
  private float stateTime, unseen, blocked, look, wait, cooldown;
  private Vector3 lastKnown, ordered;

  public GuardState State { get; private set; }

  public GuardBrain(GuardTuning tuning, Vector3[] route)
  {
    this.tuning = tuning;
    this.route = route;
  }

  public void Restart(Vector3 position)
  {
    cooldown = 0f;
    ChangeState(GuardState.Return, position);
  }

  public GuardOrder Tick(in GuardSenses s, float dt)
  {
    stateTime += dt;
    cooldown = Mathf.Max(0f, cooldown - dt);
    if (s.SensedNow && s.CanSee) lastKnown = s.TargetPosition;

    GuardState next = Decide(in s, dt);
    if (next != State) ChangeState(next, s.SelfPosition);
    if (!entering) return Continue(in s, dt);

    entering = false;
    if (State == GuardState.Patrol || State == GuardState.Return)
      return new GuardOrder(OrderKind.Move, route[index], false);
    ordered = lastKnown;
    return new GuardOrder(OrderKind.Move, lastKnown, true);
  }

  private GuardState Decide(in GuardSenses s, float dt)
  {
    bool detects = s.HasTarget && s.CanSee && cooldown == 0f;
    switch (State)
    {
      case GuardState.Chase:
        if (!s.HasTarget) return GuardState.Return;
        unseen = s.CanSee ? 0f : unseen + dt;
        blocked = s.Move == MoveStatus.Unreachable ? blocked + dt : 0f;
        if (!s.CanSee && unseen >= tuning.loseSightDelay)
          return GuardState.Search;
        if (blocked >= tuning.blockedTimeout)
        {
          cooldown = tuning.chaseCooldown;
          return GuardState.Return;
        }
        return State;

      case GuardState.Search:
        if (!s.HasTarget) return GuardState.Return;
        if (detects) return GuardState.Chase;
        if (s.Move != MoveStatus.Moving) look += dt;
        return look >= tuning.searchDuration
          || stateTime >= tuning.searchMaxTime ? GuardState.Return : State;

      case GuardState.Return:
        if (detects) return GuardState.Chase;
        return s.Move == MoveStatus.Arrived ? GuardState.Patrol : State;

      default:
        return detects ? GuardState.Chase : State;
    }
  }

  private void ChangeState(GuardState next, Vector3 position)
  {
    State = next;
    entering = true;
    stateTime = unseen = blocked = look = wait = 0f;
    if (next == GuardState.Return) index = Nearest(position);
    if (next == GuardState.Patrol) index = (index + 1) % route.Length;
  }

  private GuardOrder Continue(in GuardSenses s, float dt)
  {
    bool stopped = s.Move != MoveStatus.Moving;
    if (State == GuardState.Chase)
    {
      float limit = tuning.repathDistance * tuning.repathDistance;
      if (s.SensedNow && s.CanSee
        && (lastKnown - ordered).sqrMagnitude > limit)
      {
        ordered = lastKnown;
        return new GuardOrder(OrderKind.Repath, lastKnown, true);
      }
    }
    if (!stopped) return default;
    if (State == GuardState.Chase)
      return new GuardOrder(OrderKind.Face, lastKnown, false);
    if (State == GuardState.Search)
      return new GuardOrder(OrderKind.LookAround, lastKnown, false);

    // La espera también limita los reintentos de ruta.
    wait += dt;
    if (tuning.waypointWait > wait) return default;
    wait = 0f;
    index = (index + 1) % route.Length;
    return new GuardOrder(OrderKind.Move, route[index], false);
  }

  private int Nearest(Vector3 position)
  {
    int best = 0;
    float bestSqr = float.PositiveInfinity;
    for (int i = 0; i != route.Length; i++)
    {
      float sqr = (route[i] - position).sqrMagnitude;
      if (sqr >= bestSqr) continue;
      bestSqr = sqr;
      best = i;
    }
    return best;
  }
}
~~~

### GuardPerception.cs

~~~csharp
using UnityEngine;

public sealed class GuardPerception
{
  private readonly Transform eyes, target, aim;
  private readonly GuardTuning tuning;
  private float nextSense;

  public bool HasTarget { get; private set; }
  public bool CanSee { get; private set; }
  public Vector3 TargetPosition { get; private set; }

  public GuardPerception(Transform eyes, Transform target,
    Transform aim, GuardTuning tuning)
  {
    this.eyes = eyes;
    this.target = target;
    this.aim = aim;
    this.tuning = tuning;
  }

  public void Restart(float now, float phase)
  {
    Clear();
    float step = tuning.senseInterval;
    nextSense = (Mathf.Floor(now / step) + 1f + phase) * step;
  }

  public void Clear() { HasTarget = CanSee = false; }

  public bool Tick(float now)
  {
    if (nextSense > now) return false;
    // Salta turnos perdidos y conserva la fase.
    float step = tuning.senseInterval;
    nextSense += (Mathf.Floor((now - nextSense) / step) + 1f) * step;

    Clear();
    if (target == null || !target.gameObject.activeInHierarchy)
      return true;
    HasTarget = true;
    TargetPosition = target.position;
    CanSee = IsVisible(aim != null ? aim.position : TargetPosition);
    return true;
  }

  private bool IsVisible(Vector3 point)
  {
    Vector3 origin = eyes.position;
    Vector3 offset = point - origin;
    float distance = offset.magnitude;
    if (distance > tuning.viewDistance) return false;
    float cos = Mathf.Cos(tuning.viewAngle * 0.5f * Mathf.Deg2Rad);
    if (cos * distance > Vector3.Dot(eyes.forward, offset)) return false;
    // Devuelve bool: no crea una matriz de resultados.
    return !Physics.Linecast(origin, point, tuning.obstacleMask,
      QueryTriggerInteraction.Ignore);
  }
}
~~~

### GuardMovement.cs

~~~csharp
using UnityEngine;
using UnityEngine.AI;

public sealed class GuardMovement
{
  private readonly NavMeshAgent agent;
  private readonly Transform body;
  private readonly GuardTuning tuning;
  private bool hasOrder;
  private Vector3 goal, progressPoint;
  private float progressTime;

  public MoveStatus Status { get; private set; }
  public bool IsReady => agent != null && agent.isActiveAndEnabled
    && agent.isOnNavMesh;

  public GuardMovement(NavMeshAgent agent, GuardTuning tuning)
  {
    this.agent = agent;
    this.tuning = tuning;
    body = agent.transform;
  }

  public void MoveTo(Vector3 point, bool run, bool newGoal, float now)
  {
    agent.speed = run ? tuning.runSpeed : tuning.walkSpeed;
    NavMeshHit hit;
    if (!NavMesh.SamplePosition(point, out hit, tuning.sampleRadius,
      agent.areaMask) || !agent.SetDestination(hit.position))
    {
      Stop();
      Status = MoveStatus.Unreachable;
      return;
    }
    goal = hit.position;
    if (newGoal || !hasOrder) ResetProgress(now);
    if (newGoal) Status = MoveStatus.Moving;
    hasOrder = true;
  }

  public void Refresh(float now)
  {
    if (!hasOrder || agent.pathPending) return;
    if (agent.pathStatus == NavMeshPathStatus.PathInvalid)
    {
      Status = MoveStatus.Unreachable;
      return;
    }
    float reach = agent.stoppingDistance + tuning.arrivalTolerance;
    if (reach >= agent.remainingDistance)
    {
      Vector3 gap = goal - body.position;
      gap.y = 0f;
      bool arrived = agent.pathStatus == NavMeshPathStatus.PathComplete
        && reach >= gap.magnitude;
      Status = arrived ? MoveStatus.Arrived : MoveStatus.Unreachable;
      ResetProgress(now);
      return;
    }
    if ((body.position - progressPoint).magnitude >= tuning.stuckDistance)
      ResetProgress(now);
    Status = now - progressTime >= tuning.stuckTime
      ? MoveStatus.Unreachable : MoveStatus.Moving;
  }

  public void Stop()
  {
    hasOrder = false;
    Status = MoveStatus.Idle;
    if (IsReady) agent.ResetPath();
  }

  public bool TryRecover()
  {
    if (agent == null || !agent.isActiveAndEnabled) return false;
    NavMeshHit hit;
    if (!NavMesh.SamplePosition(body.position, out hit,
      tuning.sampleRadius, agent.areaMask)) return false;
    Stop();
    return agent.Warp(hit.position);
  }

  public void Face(Vector3 point, float dt)
  {
    Vector3 direction = point - body.position;
    direction.y = 0f;
    if (0.001f > direction.sqrMagnitude) return;
    body.rotation = Quaternion.RotateTowards(body.rotation,
      Quaternion.LookRotation(direction), tuning.turnSpeed * dt);
  }

  public void LookAround(float dt)
  {
    body.Rotate(0f, tuning.turnSpeed * dt, 0f);
  }

  private void ResetProgress(float now)
  {
    progressPoint = body.position;
    progressTime = now;
  }
}
~~~

### GuardController.cs

~~~csharp
using UnityEngine;
using UnityEngine.AI;

[RequireComponent(typeof(NavMeshAgent))]
public sealed class GuardController : MonoBehaviour
{
  [SerializeField] private NavMeshAgent agent;
  [SerializeField] private Transform eyes, target, aimPoint;
  [SerializeField] private Transform[] patrolPoints;
  [SerializeField] private GuardTuning tuning = new GuardTuning();

  private GuardBrain brain;
  private GuardPerception perception;
  private GuardMovement movement;
  private float phase, nextRecovery;

  public GuardState State => brain.State;
  public Vector3 Velocity => agent.velocity;
  public void SetPhase(float value) { phase = value; }

  private void Awake()
  {
    if (agent == null)
      agent = (NavMeshAgent)GetComponent(typeof(NavMeshAgent));
    if (eyes == null) eyes = transform;
    brain = new GuardBrain(tuning, BuildRoute());
    perception = new GuardPerception(eyes, target, aimPoint, tuning);
    movement = new GuardMovement(agent, tuning);
  }

  private void OnEnable()
  {
    perception.Restart(Time.time, phase);
    brain.Restart(transform.position);
  }

  private void OnDisable()
  {
    movement.Stop();
    perception.Clear();
  }

  private void Update()
  {
    float now = Time.time, dt = Time.deltaTime;
    if (!movement.IsReady)
    {
      if (nextRecovery > now) return;
      nextRecovery = now + 1f;
      if (movement.TryRecover()) brain.Restart(transform.position);
      return;
    }

    movement.Refresh(now);
    GuardSenses s = default;
    s.SensedNow = perception.Tick(now);
    s.HasTarget = perception.HasTarget;
    s.CanSee = perception.CanSee;
    s.TargetPosition = perception.TargetPosition;
    s.SelfPosition = transform.position;
    s.Move = movement.Status;

    GuardOrder order = brain.Tick(in s, dt);
    switch (order.Kind)
    {
      case OrderKind.Move:
      case OrderKind.Repath:
        movement.MoveTo(order.Point, order.Run,
          order.Kind == OrderKind.Move, now);
        break;
      case OrderKind.Face: movement.Face(order.Point, dt); break;
      case OrderKind.LookAround: movement.LookAround(dt); break;
    }
  }

  // Solo reserva memoria al inicializar.
  private Vector3[] BuildRoute()
  {
    int count = 0;
    if (patrolPoints != null)
      foreach (Transform p in patrolPoints) if (p != null) count++;
    if (count == 0) return new Vector3[] { transform.position };

    Vector3[] route = new Vector3[count];
    int i = 0;
    foreach (Transform p in patrolPoints)
      if (p != null) route[i++] = p.position;
    return route;
  }
}
~~~

### GuardSquad.cs

~~~csharp
using UnityEngine;

[DefaultExecutionOrder(-100)]
public sealed class GuardSquad : MonoBehaviour
{
  [SerializeField] private GuardController[] guards;

  private void Awake()
  {
    if (guards == null) return;
    for (int i = 0; i != guards.Length; i++)
      if (guards[i] != null) guards[i].SetPhase(i / (float)guards.Length);
  }
}
~~~

## 5. Casos límite

- **Jugador perdido:** busca en la última posición vista. Si fue destruido o desactivado, regresa tras el siguiente turno de percepción.
- **Destino inalcanzable:** cubre falta de NavMesh cercano, ruta inválida o parcial y agente atascado. Chase abandona tras el plazo; Patrol y Return prueban otro punto tras una espera.
- **Guardia desactivado en Chase:** `OnDisable` detiene el agente y borra la percepción. Al reactivarse empieza en Return.
- **Agente fuera del NavMesh:** intenta recolocarse una vez por segundo.

## 6. Rendimiento

- Veinte guardias cada 0,2 s suman unas 100 comprobaciones por segundo: una o dos por frame a 60 fps con fases uniformes. Es un cálculo, no una medición.
- `Linecast` solo se ejecuta si pasan distancia y ángulo.
- `Update` no crea objetos, matrices ni cadenas.
- Los 16,6 ms incluyen también URP, física y animación; este documento no demuestra que se cumplan.

## 7. Montaje

1. Hornear el NavMesh y colocar los guardias sobre él.
2. Asignar en cada `GuardController` ojos, jugador, ruta y `aimPoint` (torso del jugador).
3. Asignar `obstacleMask`; vacía, permite ver a través de paredes.
4. Añadir un `GuardSquad` con los veinte guardias.

## 8. Verificación pendiente

- Compilar en Unity 6.3 y probar cada transición de la tabla.
- Probar pared, ángulo, distancia, zona aislada, jugador destruido y guardia desactivado en Chase.
- Medir con el Profiler antes y después de cada optimización, con la misma escena y hardware: CPU, GC Alloc, física y navegación. Revertir lo que no mejore.