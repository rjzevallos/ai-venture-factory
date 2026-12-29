#!/usr/bin/env python3
"""Weighted score of technology options, and whether the winner survives a change of weights.

usage: score.py matrix.json

{"weights": {"destination": 40, "export": 30, "licence": 30},
 "options": [{"name": "Godot", "scores": {"destination": 5, "export": 5, "licence": 5}, "blocked": null}, ...]}

`blocked` is a text with the reason, or null. Scores go from 0 to 5.
"""
import json
import math
import sys


def totals(options, weights):
    whole = sum(weights.values())
    return sorted(((round(sum(o['scores'][c] * w for c, w in weights.items()) / whole, 2), o['name']) for o in options), reverse=True)


def number(value, low, high):
    return type(value) in (int, float) and math.isfinite(value) and low <= value <= high


def check(data):
    weights, options = data['weights'], data['options']
    if not isinstance(weights, dict) or not isinstance(options, list) or any(not isinstance(o, dict) or not isinstance(o.get('name'), str) for o in options):
        raise ValueError('write "weights" as names with numbers and "options" as a list, each one with a name')
    if len(options) < 3:
        raise ValueError('compare at least three options')
    if not weights or any(not number(w, 1e-6, 1e6) for w in weights.values()):
        raise ValueError('weights are positive numbers')
    for option in options:
        scores = option.get('scores')
        if not isinstance(scores, dict) or set(scores) != set(weights) or any(not number(s, 0, 5) for s in scores.values()):
            raise ValueError(f'{option["name"]}: it needs one score from 0 to 5 for each of {", ".join(weights)}')
    return weights, options


def main(argv):
    if argv[:1] in (['-h'], ['--help']):
        print(__doc__)
        return 0
    if len(argv) != 1:
        sys.exit(__doc__)
    try:
        with open(argv[0], encoding='utf-8') as source:
            weights, options = check(json.load(source))
    except (OSError, ValueError, KeyError, TypeError) as error:
        sys.exit(f'score.py: {error}')
    viable = [o for o in options if not o.get('blocked')]
    for option in options:
        if option.get('blocked'):
            print(f'blocked  {option["name"]}: {option["blocked"]}')
    if not viable:
        sys.exit('every option is blocked: look for others or ask the owner to solve a blocker')
    ranking = totals(viable, weights)
    for total, name in ranking:
        print(f'{total:>7}  {name}')
    if len(ranking) > 1 and ranking[0][0] == ranking[1][0]:
        print(f'\nTie between {" and ".join(name for total, name in ranking if total == ranking[0][0])}: decide with a small test.')
        return 0
    winner, fragile = ranking[0][1], []
    for name in weights:
        for factor in (0.5, 2):
            other = totals(viable, {**weights, name: weights[name] * factor})[0][1]
            if other != winner:
                fragile.append(f'{other} wins if the weight of "{name}" is {"halved" if factor < 1 else "doubled"}')
    print(f'\nWinner: {winner}. ' + ('Fragile: ' + '; '.join(fragile) + '. Decide with a small test.' if fragile else
                                      'It stays first when any one weight is halved or doubled.'))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
