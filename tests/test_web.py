import asyncio
import json
import socket
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from meshcore_zero.store import Store
from meshcore_zero import web
from meshcore_zero.signal_log import SignalLog


class FakeBackend:
    def __init__(self, store):
        self.store, self.region, self.state, self.error = store, 'SCO', 'Radio', ''
        self.engine = SimpleNamespace(is_running=True)
        self.send_lock = asyncio.Lock()
        self.sent, self.synced = [], 0
        self.radio = SimpleNamespace(crc_error_count=0, get_noise_floor=lambda: None)
        self.signal = SignalLog()
        self.failure = None
        self.gate = None

    def sync_channels(self):
        self.synced += 1

    async def send(self, chat, text):
        if self.failure:
            raise self.failure
        async with self.send_lock:
            if self.gate:
                await self.gate.wait()
            self.sent.append((chat['id'], text))


class WebTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = Store(self.tmp.name)
        self.backend = FakeBackend(self.store)
        self.notices = []
        self.ui = SimpleNamespace(store=self.store, backend=self.backend, tasks=set(), notice=self.notices.append,
            local_name=lambda: 'Zero',
            nodes=lambda: [json.loads(r[0]) for r in self.store.db.execute('SELECT data FROM nodes')])
        self.server = web.WebServer(self.ui, port=0)
        self.assertTrue(await self.server.start())

    async def asyncTearDown(self):
        await self.server.close()
        self.store.db.close()
        self.tmp.cleanup()

    async def raw(self, data):
        reader, writer = await asyncio.open_connection('127.0.0.1', self.server.port)
        writer.write(data)
        await writer.drain()
        answer = await asyncio.wait_for(reader.read(), 5)
        writer.close()
        head, _, body = answer.partition(b'\r\n\r\n')
        return int(head.split()[1]), head.decode(), body

    async def call(self, method, path, body=None, **headers):
        fields = {'Host': f'localhost:{self.server.port}'}
        payload = b''
        if body is not None:
            payload = json.dumps(body).encode()
            fields.update({'Content-Type': 'application/json', 'Content-Length': str(len(payload))})
        fields.update({k.replace('_', '-'): v for k, v in headers.items()})
        head = ''.join(f'{k}: {v}\r\n' for k, v in fields.items())
        status, head, answer = await self.raw(f'{method} {path} HTTP/1.1\r\n{head}\r\n'.encode() + payload)
        return status, head, answer

    async def post(self, path, body, **headers):
        status, _, answer = await self.call('POST', path, body, **headers)
        return status, json.loads(answer)

    async def test_binds_loopback_only(self):
        self.assertEqual({s.getsockname()[0] for s in self.server.server.sockets}, {'127.0.0.1'})

    async def test_static_pages_have_security_headers(self):
        for path in web.STATIC:
            status, head, body = await self.call('GET', path)
            self.assertEqual(status, 200)
            self.assertIn("default-src 'none'", head)
            self.assertTrue(body)
        for path in ('/../web.py', '/%2e%2e/web.py', '/index.html', '/api/none'):
            self.assertEqual((await self.call('GET', path))[0], 404)

    async def test_state_omits_secrets(self):
        self.store.set('identity', 'f' * 64)
        secret = self.store.chats()[0]['secret']
        self.store.add('public', 'Alex', 'hello', unread=True)
        status, _, body = await self.call('GET', '/api/state?chat=public')
        self.assertEqual(status, 200)
        self.assertNotIn(secret.encode(), body)
        self.assertNotIn(b'f' * 64, body)
        state = json.loads(body)
        self.assertEqual(state['history'][0]['text'], 'hello')
        self.assertEqual(state['chats'][0]['unread'], 1)  # Polling never marks messages read.

    async def test_read_clears_unread(self):
        self.store.add('public', 'Alex', 'hello', unread=True)
        self.assertEqual((await self.post('/api/read', {'chat': 'public'}))[0], 200)
        self.assertEqual(self.store.chats()[0]['unread'], 0)

    async def test_send(self):
        self.assertEqual((await self.post('/api/send', {'chat': 'public', 'text': 'hi'}))[0], 202)
        self.assertEqual(self.backend.sent, [('public', 'hi')])
        for body in ({'chat': 'public', 'text': '  '}, {'chat': 'public', 'text': 5}):
            self.assertEqual((await self.post('/api/send', body))[0], 400)
        for text in ('a\x00b', 'a\x1b[0m', '\ud800'):
            self.assertEqual((await self.post('/api/send', {'chat': 'public', 'text': text}))[0], 400)
        self.assertEqual((await self.post('/api/send', {'chat': 'public', 'text': '\U0001f469\u200d\U0001f4bb\nok'}))[0], 202)
        self.backend.sent.pop()
        for body in ({'chat': 'nope', 'text': 'x'}, {'chat': [], 'text': 'x'}, {}):
            self.assertEqual((await self.post('/api/send', body))[0], 404)

    async def test_send_reports_validation_and_hides_internals(self):
        self.backend.failure = ValueError('Radio offline')
        self.assertEqual(await self.post('/api/send', {'chat': 'public', 'text': 'x'}), (400, {'error': 'Radio offline'}))
        self.backend.failure = RuntimeError('internal detail')
        status, answer = await self.post('/api/send', {'chat': 'public', 'text': 'x'})
        self.assertEqual(status, 500)
        self.assertNotIn('internal detail', answer['error'])
        self.assertIsNone(self.server.sending)

    async def test_one_send_at_a_time_and_slow_ack_does_not_block(self):
        self.backend.gate = asyncio.Event()
        self.assertEqual((await self.post('/api/send', {'chat': 'public', 'text': 'one'}))[0], 202)
        self.assertEqual((await self.post('/api/send', {'chat': 'public', 'text': 'two'}))[0], 409)
        self.backend.gate.set()
        await asyncio.gather(*self.ui.tasks)
        self.assertEqual(self.backend.sent, [('public', 'one')])

    async def test_refuses_rebinding_and_cross_site(self):
        for host in ('evil.example', 'localhost.evil.example', '192.168.0.2:8470', 'localhost:1@evil'):
            self.assertEqual((await self.call('GET', '/api/state', Host=host))[0], 403)
        body = {'chat': 'public', 'text': 'x'}
        for origin in ('http://evil.example', 'null', 'http://localhost:1'):
            self.assertEqual((await self.post('/api/send', body, Origin=origin))[0], 403)
        self.assertEqual((await self.post('/api/send', body, Content_Type='text/plain'))[0], 400)
        self.assertEqual(self.backend.sent, [])
        own = f'http://localhost:{self.server.port}'
        self.assertEqual((await self.post('/api/send', body, Origin=own))[0], 202)

    async def test_bad_requests(self):
        host = b'Host: localhost\r\n'
        self.assertEqual((await self.raw(b'GET\r\n' + host + b'\r\n'))[0], 400)
        self.assertEqual((await self.raw(b'GET / HTTP/1.1\r\n\r\n'))[0], 403)
        self.assertEqual((await self.call('DELETE', '/'))[0], 405)
        self.assertEqual((await self.post('/api/read', {}, Content_Length='999999'))[0], 413)
        self.assertEqual((await self.post('/api/read', {}, Content_Length='-1'))[0], 400)
        self.assertEqual((await self.post('/api/read', []))[0], 400)

    async def test_join_and_dm(self):
        self.assertEqual(await self.post('/api/join', {'name': 'Test'}), (200, {'chat': '#test'}))
        self.assertEqual(self.backend.synced, 1)
        self.assertEqual((await self.post('/api/join', {'name': '#bad name'}))[0], 400)
        with self.store.db:
            for key, kind in (('a' * 64, 1), ('b' * 64, 2)):
                self.store.db.execute('INSERT INTO nodes VALUES(?,?)', (key, json.dumps(
                    {'public_key': key, 'name': 'Mom', 'adv_type': kind, 'last_advert_packet': 'private'})))
        self.assertNotIn(b'private', (await self.call('GET', '/api/nodes'))[2])
        self.assertEqual((await self.post('/api/dm', {'key': 'a' * 64}))[0], 200)
        for key in ('b' * 64, 'c' * 64, None, []):
            self.assertEqual((await self.post('/api/dm', {'key': key}))[0], 404)

    async def test_signal_and_spots(self):
        self.backend.signal.packet(SimpleNamespace(get_payload_type=lambda: 4, get_path_hash_count=lambda: 2), 50, -90, 3.5)
        status, _, body = await self.call('GET', '/api/signal')
        data = json.loads(body)
        self.assertEqual((status, data['packets'][0]['type'], data['packets'][0]['hops']), (200, 'Advert', 2))
        self.assertEqual((await self.post('/api/spot', {'label': 'Window'}))[0], 200)
        for label in ('', ' ', 'x' * 31, 'a\nb', 5, None):
            self.assertEqual((await self.post('/api/spot', {'label': label}))[0], 400)
        data = json.loads((await self.call('GET', '/api/signal'))[2])
        self.assertEqual([s['label'] for s in data['spots']], ['Since start', 'Window'])

    async def test_map_and_position(self):
        node = {'public_key': 'a' * 64, 'name': 'Hill', 'adv_type': 2, 'gps_lat': 56.0, 'gps_lon': -3.0,
                'last_advert_packet': 'private', 'map_rssi': -90}
        self.ui.map_ui = SimpleNamespace(centre=lambda: (None, 'GPS idle'),
                                         dots=lambda centre: [{'node': node, 'age': None, 'stale': True}])
        status, _, body = await self.call('GET', '/api/map')
        self.assertEqual(status, 200)
        self.assertNotIn(b'private', body)
        data = json.loads(body)
        self.assertEqual((data['centre'], data['nodes'][0]['lat'], data['nodes'][0]['stale']), (None, 56.0, True))
        self.assertEqual((await self.post('/api/position', {'text': '55.5, -3.25'}))[0], 200)
        self.assertEqual(self.store.get('map_position'), '55.500000,-3.250000')
        for text in ('91,0', 'x', 'nan,0', '1,2,3', '1' * 51, 5):
            self.assertEqual((await self.post('/api/position', {'text': text}))[0], 400)
        self.assertEqual(self.store.get('map_position'), '55.500000,-3.250000')
        self.assertEqual((await self.post('/api/position', {'text': ''}))[0], 200)
        self.assertEqual(self.store.get('map_position'), '')

    async def test_port_in_use_does_not_stop_the_app(self):
        second = web.WebServer(self.ui, port=self.server.port)
        with self.assertLogs(web.log, 'WARNING'), patch('asyncio.start_server', side_effect=OSError('in use')):
            self.assertFalse(await second.start())
        self.store.set('web_enabled', 'on')
        control = web.WebControl(self.ui)
        with self.assertLogs(web.log, 'WARNING'), patch('asyncio.start_server', side_effect=OSError('in use')):
            await control.apply()
        self.assertIsNone(control.server)
        self.assertIn('8470', control.status())

    async def test_off_by_default_and_applies_live(self):
        with socket.socket() as probe:
            probe.bind(('127.0.0.1', 0))
            port = probe.getsockname()[1]
        control = web.WebControl(self.ui)
        await control.apply()
        self.assertEqual((control.server, control.status()), (None, 'Off'))
        self.store.set('web_enabled', 'on')
        self.store.set('web_port', port)
        await control.apply()
        self.assertEqual(control.status(), f'Running on 127.0.0.1:{port}')
        self.store.set('web_enabled', 'off')
        await control.apply()
        self.assertEqual(control.status(), 'Off')
        with self.assertRaises(OSError):
            await asyncio.open_connection('127.0.0.1', port)

    async def test_port_validation(self):
        for value in ('', '80', '1023', '65536', '-8470', '8470x'):
            with self.assertRaises(ValueError): web.parse_port(value)
        self.assertEqual((web.parse_port('1024'), web.parse_port('65535')), (1024, 65535))
        self.store.set('web_port', 'bad')
        self.assertEqual(web.web_port(self.store), web.PORT)

    async def test_stalled_client_does_not_delay_shutdown(self):
        _, writer = await asyncio.open_connection('127.0.0.1', self.server.port)
        writer.write(b'GET / HTTP/1.1\r\n')
        await writer.drain()
        await asyncio.sleep(.05)
        await asyncio.wait_for(self.server.close(), 2)
        writer.close()


if __name__ == '__main__':
    unittest.main()
