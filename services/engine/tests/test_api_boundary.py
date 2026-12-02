import asyncio
import json
import importlib.util
import types
import os
import sys
import unittest
from unittest.mock import patch
from pathlib import Path

ENGINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ENGINE.parent / 'common' / 'src'))
sys.path.insert(0, str(ENGINE))
# Carrega a autenticacao real sem exigir as dependencias AMQP para este teste isolado.
common_auth = ENGINE.parent / 'common' / 'src' / 'agency_common' / 'auth.py'
spec = importlib.util.spec_from_file_location('agency_common.auth', common_auth)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
from src.main import app

async def request(method, path, body=None, key=None):
    data = json.dumps(body).encode() if body is not None else b''
    headers = [(b'content-type', b'application/json')]
    if key is not None:
        headers.append((b'x-agency-key', key.encode()))
    scope = {'type': 'http', 'asgi': {'version': '3.0'}, 'http_version': '1.1',
             'method': method, 'scheme': 'http', 'path': path, 'raw_path': path.encode(),
             'query_string': b'', 'headers': headers, 'server': ('localhost', 8000),
             'client': ('localhost', 1234), 'root_path': ''}
    events = []
    async def receive():
        return {'type': 'http.request', 'body': data, 'more_body': False}
    async def send(event):
        events.append(event)
    await app(scope, receive, send)
    return events[0]['status'], json.loads(events[-1].get('body', b'{}'))

class ApiBoundaryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.modules_patch = patch.dict(sys.modules, {
            'agency_common': types.ModuleType('agency_common'),
            'agency_common.auth': module,
        })
        cls.modules_patch.start()
        cls.addClassCleanup(cls.modules_patch.stop)

    def setUp(self):
        self.previous = os.environ.get('AGENCY_SECRET_KEY')
        os.environ['AGENCY_SECRET_KEY'] = 'test-key'
    def tearDown(self):
        if self.previous is None: os.environ.pop('AGENCY_SECRET_KEY', None)
        else: os.environ['AGENCY_SECRET_KEY'] = self.previous
    def call(self, *args): return asyncio.run(request(*args))
    def test_health_does_not_claim_readiness(self):
        self.assertEqual(self.call('GET', '/api/v1/health')[0], 503)
    def test_run_requires_key(self):
        self.assertEqual(self.call('POST', '/api/v1/run', {'agent_id': 'a', 'task': 't'})[0], 401)
    def test_run_rejects_missing_task(self):
        self.assertEqual(self.call('POST', '/api/v1/run', {'agent_id': 'a'}, 'test-key')[0], 422)
    def test_routes_do_not_pretend_engine_is_connected(self):
        for method, path, body in [('POST', '/api/v1/run', {'agent_id':'a','task':'t'}),
                                   ('GET', '/api/v1/run/id', None),
                                   ('POST', '/api/v1/run/id/resume', {'decision':'aprovado'})]:
            with self.subTest(path=path):
                self.assertEqual(self.call(method, path, body, 'test-key')[0], 503)

if __name__ == '__main__': unittest.main()
