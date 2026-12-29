"""Check a synthetic OmniRoute wire fixture without contacting or activating a gateway."""

import argparse
import json
import re
import sys


def check(packet):
    provider, model = packet['expected_provider'], packet['expected_model']
    if not all(isinstance(value, str) and re.fullmatch(r'[A-Za-z0-9._/-]{1,120}', value) for value in (provider, model)):
        raise ValueError('explicit provider and model identifiers are required')
    if any(value.casefold() == 'auto' or value.casefold().startswith('auto/') for value in (provider, model)):
        raise ValueError('automatic routing is not admitted')
    raw = packet['headers']
    h = {key.lower(): value for key, value in raw.items()}
    if len(h) != len(raw):
        raise ValueError('duplicate telemetry headers')
    if (h.get('x-omniroute-version') != '3.8.56' or h.get('x-omniroute-provider') != provider
            or h.get('x-omniroute-model') != model or any('fallback' in key and value not in ('0', 'false') for key, value in h.items())
            or h.get('x-omniroute-cache-hit') != 'false'
            or dict(part.strip().split('=', 1) for part in h.get('x-omniroute-decision', '').split(';')).get('strategy') != 'single'
            or h.get('x-omniroute-compression', '').split(';', 1)[0].strip() not in ('off', 'passthrough')):
        raise ValueError('version, effective route or passthrough policy not proven in this fixture')
    sent = packet['sent_messages']
    if not isinstance(sent, list) or not sent or sent != packet['upstream_messages']:
        raise ValueError('the upstream messages differ from the original contract')
    return {'result': 'fixture-compatible', 'provider': provider, 'model': model, 'activated': False}


def main():
    argparse.ArgumentParser(description=__doc__).parse_args()
    try:
        raw = sys.stdin.buffer.read(256_001)
        if len(raw) > 256_000:
            raise ValueError('fixture exceeds 256 KB')
        print(json.dumps(check(json.loads(raw))))
    except (ValueError, KeyError, TypeError, AttributeError):
        print('OmniRoute fixture refused: missing or mismatched route, passthrough, or message evidence.', file=sys.stderr)
        return 2
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
