"""Fixed functional check runner (Python-owned). Executed only inside the verified isolation.

Prints one JSON object: unit test results of the generated test suite and an end-to-end HTTP smoke
test over loopback that loads the page and calls every declared function with its spec example.
"""

import io
import json
from pathlib import Path
import sys
import threading
import traceback
import unittest
import urllib.request

sys.path.insert(0, str(Path(__file__).resolve().parent))  # /app inside the isolation
report = {'unit': None, 'smoke': []}
try:
    suite = unittest.defaultTestLoader.loadTestsFromName('test_domain')
    stream = io.StringIO()
    result = unittest.TextTestRunner(stream=stream, verbosity=2).run(suite)
    report['unit'] = {
        'run': result.testsRun, 'passed': result.wasSuccessful(),
        'failures': [{'test': t.id(), 'detail': d[-600:]} for t, d in result.failures],
        'errors': [{'test': t.id(), 'detail': d[-600:]} for t, d in result.errors],
        'tests': [line for line in stream.getvalue().splitlines() if line.endswith(('ok', 'FAIL', 'ERROR'))][:40],
    }
except Exception:
    report['unit'] = {'run': 0, 'passed': False, 'failures': [], 'errors': [{'test': 'import', 'detail': traceback.format_exc()[-600:]}], 'tests': []}

try:
    import server
    from spec import SPEC
    httpd = server.serve(0)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    base = f'http://127.0.0.1:{httpd.server_address[1]}'
    with urllib.request.urlopen(base + '/', timeout=5) as page:
        report['smoke'].append({'check': 'GET /', 'status': page.status, 'passed': page.status == 200 and b'<html' in page.read().lower()})
    for fn in SPEC['functions']:
        request = urllib.request.Request(base + '/api/' + fn['name'], data=json.dumps(fn['example']).encode(),
                                         headers={'Content-Type': 'application/json'}, method='POST')
        try:
            with urllib.request.urlopen(request, timeout=5) as reply:
                body = json.loads(reply.read())
                report['smoke'].append({'check': f'POST /api/{fn["name"]}', 'status': reply.status,
                                        'passed': reply.status == 200 and 'result' in body, 'requirement': fn['requirement']})
        except urllib.error.HTTPError as error:
            report['smoke'].append({'check': f'POST /api/{fn["name"]}', 'status': error.code, 'passed': False,
                                    'requirement': fn['requirement']})
    httpd.shutdown()
except Exception:
    report['smoke'].append({'check': 'server', 'passed': False, 'detail': traceback.format_exc()[-600:]})

print(json.dumps(report))
