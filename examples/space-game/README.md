# Rescoldo: a 2D space exploration game

> Quiero crear un videojuego original de exploración espacial en 2D para PC con gestión de recursos, planetas, progresión de la nave y combate.
>
> *(I want to create an original 2D space exploration game for PC with resource management, planets, ship progression and combat.)*

![The ship shoots a drone between the iron planet and the beacon](pictures/combat.png)

**What the company decided.** The research found two complaints about similar games: long journeys and confusing controls. So everything happens in one
small sector: mine iron, choose one of three improvements, cross to the crystal planet and light a beacon. Godot 4 won over MonoGame, Unity (it needs
the owner's account and licence) and a web page. Two people of the staff and four specialists worked on it: game design, programming, art and interface.

**What it made**: a Godot 4 project with six scripts, one scene, a file of numbers to balance the game and three sheets of original drawings. Python
exported it to Windows and Linux; the programs are not in this folder because of their size.

| Mining iron | A crash costs one unit of hull |
| --- | --- |
| ![The ship extracts iron and the three improvements light up](pictures/mining.png) | ![Sparks and a warning after a crash with an asteroid](pictures/crash.png) |

**How it was judged.** Twelve steps with keyboard and gamepad in the real engine: mine, pay, improve the engine, refuse a purchase without iron, shoot down
a drone, move, crash, turn, spend fuel and restart. The plan was corrected before it was built, because its first version contradicted itself. The first
build was rejected with 2 of 5 in everything. It took three rounds of corrections to be accepted, with 3 in function, appearance and
experience. It ran at about 105 frames per second drawn only by the processor. [All the records](evaluation.md)

**What is missing.** Nobody has played it from beginning to end: victory, defeat, ice and the hunters are in the code but no step shows them.
There is no sound. The Windows program has not been opened on Windows. The name was not checked.

Open the folder `product/` with [Godot 4](https://godotengine.org) and press F5. A and D turn, W accelerates, E mines, 1-3 buy and Space shoots.
