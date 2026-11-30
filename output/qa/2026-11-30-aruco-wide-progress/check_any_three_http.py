"""Run the public handler on an owned ephemeral port with generated fixtures."""
import base64
import json
from pathlib import Path
import sys
from threading import Thread
from urllib.request import ProxyHandler, Request, build_opener

ROOT = Path(__file__).resolve().parents[3]
DEMO = ROOT / 'research/2026-11-24-aruco-localisation/demo'
sys.path.insert(0, str(DEMO))
import app

fixtures = Path(sys.argv[1])
layout = json.loads((fixtures / 'layout.json').read_text())
server = app.ThreadingHTTPServer(('127.0.0.1', 0), app.Handler)
thread = Thread(target=server.serve_forever, daemon=True)
thread.start()
opener = build_opener(ProxyHandler({}))
results = []
try:
    for method in ['affine_approx', 'projective']:
        for missing in [None, 0, 1, 2, 3]:
            file = fixtures / f'missing_{missing if missing is not None else "none"}.png'
            payload = {'layout': {**layout, 'three_reference_method': method},
                       'coordinate_mode': 'table', 'detect_objects': False,
                       'image': base64.b64encode(file.read_bytes()).decode()}
            request = Request(f'http://127.0.0.1:{server.server_port}/api/frame',
                              json.dumps(payload).encode(), {'Content-Type': 'application/json'})
            with opener.open(request, timeout=10) as response:
                result = json.load(response)
            assert result['status'] == 'TRACKING', result
            assert result['reference_ids_used'] == [i for i in range(4) if i != missing]
            assert result['coordinate_units'] == 'mm'
            if method == 'affine_approx':
                assert result['coordinate_quality'] == 'approximate'
                target = next(item for item in result['marker_positions'] if item['id'] == 4)
                assert target['coordinate_source'] == 'approximate_vision'
            results.append({'method': method, 'missing': missing,
                            'status': result['status'], 'used': result['reference_ids_used'],
                            'mapping_mode': result['mapping_mode']})
finally:
    server.shutdown()
    server.server_close()
    thread.join(timeout=2)
report = {'synthetic_only': True, 'cases': results, 'physical_accuracy_tested': False}
Path(__file__).with_name('any-three-http-results.json').write_text(json.dumps(report, indent=2) + '\n')
print(json.dumps({'http_cases_passed': len(results), 'synthetic_only': True}))
