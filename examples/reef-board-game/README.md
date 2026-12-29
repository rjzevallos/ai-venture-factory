# A cooperative board game about saving a coral reef

> Quiero crear un juego de mesa cooperativo sobre salvar un arrecife de coral, para familias.
>
> *(I want to create a cooperative board game about saving a coral reef, for families.)*

![The board: five zones of a reef with their life, a summary of the turn and the turn counter](pictures/board.png)

This idea was not used to develop the program: it was tried once, at the end, with criteria written before.

**What the company decided.** The customer finally holds a printed game, so the result is not a video game nor a page about it. Sheets of vector drawings to print at
home won over a paid design suite, 3D pieces and a digital game. Three people were hired: game design, illustration, and production and safety. Five of the staff
did the market, the business, the launch, and a simulator with its tests. The Director reopened the plan twice, because the drafts disagreed about effects, number of
cards and sizes.

**The game.** Two to four players, five zones. In each turn somebody plays one of two hidden cards and then a threat appears: heat, fishing or pollution. Everybody wins
after 18 threats, and everybody loses when two zones are bleached at the same time.

**The business in five lines.** The closest alternative already exists and is cooperative, and the plan says so. A copy costs 4-11 USD to make according to a manufacturer, and
the price of 25-35 USD is an assumption. Experiment: fifteen families in 14 days, and going on with five reservations without payment.

**What it made**

- `tablero.svg`, `cartas-accion.svg`, `cartas-amenaza.svg`, `fichas.svg`: four A4 sheets to print and cut.
- `reglamento.md`, `guia-prueba-familias.md` and `ficha-produccion.md`: rules with examples, a script to try it with families, and how to produce it.
- `simulador.py`, `test_simulador.py` and `datos-juego.json`: a program that plays thousands of games to check the balance, with 25 tests. In 2,000 games of
  each kind, careful players won 85% of the times when they were two and 94% when they were four; players who chose at random won almost never.

| Action cards | Threat cards |
| --- | --- |
| ![Action cards](pictures/action-cards.png) | ![Threat cards](pictures/threat-cards.png) |

**How it was judged.** The 25 tests of the simulator passed, but the evaluator **has not accepted it yet**. It asked in turn for threat cards that differ from the action cards
without colour and whose text is not cut, for the laws that apply, and for files that agree: after the second correction two tokens carried the animal of another zone.
After three corrections, one more than the limit fixed beforehand for this
test, the scores are 4 in function, 3 in appearance and 3 in experience, and one criterion fails: two documents give different advice if too few families reserve it. [All the records](evaluation.md)

**What is missing.** No family has played it and nobody has printed it. The simulator says how often it is won, not if it is fun. To sell it in the European Union it needs the CE marking
of toys, with a laboratory: the 12 mm tokens are small parts.

```bash
cd product
python3 -m unittest test_simulador.py
```
