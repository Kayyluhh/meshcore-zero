import json
import re
import tempfile
import unittest
from unittest.mock import patch

from meshcore_zero import web, web_auth
from meshcore_zero.store import Store
try:
    import test_web
except ImportError:
    from tests import test_web


class AuthTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = Store(self.tmp.name)
        self.auth = web_auth.Auth(self.store)

    def tearDown(self):
        self.store.db.close()
        self.tmp.cleanup()

    def wrong(self):
        return '000000' if self.auth.code != '000000' else '111111'

    def test_code_works_once_and_only_the_hash_is_stored(self):
        self.auth.start()
        code = self.auth.code
        token = self.auth.pair(code)
        self.assertTrue(self.auth.valid(token))
        self.assertNotIn(token, repr([tuple(r) for r in self.store.db.execute('SELECT * FROM web_sessions')]))
        with self.assertRaises(ValueError): self.auth.pair(code)

    def test_wrong_codes_void_the_code(self):
        self.auth.start()
        code, wrong = self.auth.code, self.wrong()
        for _ in range(web_auth.CODE_TRIES):
            with self.assertRaises(ValueError): self.auth.pair(wrong)
        with self.assertRaises(ValueError): self.auth.pair(code)
        self.assertEqual(self.auth.count(), 0)

    def test_code_expires_and_malformed_codes_are_refused(self):
        with patch.object(web_auth.time, 'monotonic', return_value=0):
            self.auth.start()
            for value in (None, 5, '', '12345', '1234567', 'abcdef', []):
                with self.assertRaises(ValueError): self.auth.pair(value)
        code = self.auth.code
        with patch.object(web_auth.time, 'monotonic', return_value=web_auth.CODE_SECONDS):
            with self.assertRaises(ValueError): self.auth.pair(code)

    def test_sessions_expire_are_bounded_and_can_be_revoked(self):
        tokens = []
        for _ in range(web_auth.SESSIONS + 2):
            self.auth.start()
            tokens.append(self.auth.pair(self.auth.code))
        self.assertEqual(self.auth.count(), web_auth.SESSIONS)
        self.assertFalse(self.auth.valid(tokens[0]))
        self.assertTrue(self.auth.valid(tokens[-1]))
        self.auth.revoke(tokens[-1])
        self.assertFalse(self.auth.valid(tokens[-1]))
        with self.store.db: self.store.db.execute('UPDATE web_sessions SET created=created-?', (web_auth.SESSION_SECONDS,))
        self.assertFalse(self.auth.valid(tokens[-2]))
        self.auth.revoke_all()
        self.assertEqual(self.store.db.execute('SELECT count(*) FROM web_sessions').fetchone()[0], 0)

    def test_cookie_parsing(self):
        token = 'a' * 43
        self.assertEqual(web_auth.cookie_token(f'x=1; {web_auth.COOKIE}={token}'), token)
        for header in (None, '', 'x=1', web_auth.COOKIE + '=', f'{web_auth.COOKIE}={token}a', f'other{web_auth.COOKIE}={token}'):
            self.assertIsNone(web_auth.cookie_token(header))


class AddressTests(unittest.TestCase):
    def test_peers_and_hosts(self):
        for peer in ('127.0.0.1', '192.168.0.9', '10.1.2.3', '172.16.0.1', '169.254.1.1'):
            self.assertTrue(web.local_peer(peer), peer)
        for peer in ('8.8.8.8', '1.1.1.1', '', 'x', '2606:4700::1111'):
            self.assertFalse(web.local_peer(peer), peer)
        for host in ('192.168.1.50:8470', '10.0.0.1'):
            self.assertTrue(web.address_authority(host))
        for host in ('evil.example:8470', '192.168.1.50.evil.example', '999.1.1.1', '1.2.3', None, '192.168.0.2:8470@evil'):
            self.assertFalse(web.address_authority(host))


class PairedServerTests(test_web.WebTests):
    """Repeat nothing from the base class except its helpers."""
    async def asyncSetUp(self):
        await super().asyncSetUp()
        await self.server.close()
        self.auth = web_auth.Auth(self.store)
        self.server = web.WebServer(self.ui, port=0, auth=self.auth)
        self.server.wifi_host = '127.0.0.1'
        self.assertTrue(await self.server.start())

    async def test_everything_private_needs_pairing(self):
        for path in web.STATIC:
            self.assertEqual((await self.call('GET', path))[0], 200)
        for path in ('/api/state', '/api/nodes', '/api/signal', '/api/map', '/api/none'):
            self.assertEqual((await self.call('GET', path))[0], 401, path)
        for path in ('send', 'read', 'join', 'dm', 'spot', 'position', 'logout', 'reply', 'message-dm', 'repeater', 'leave', 'map/gps', 'none'):
            self.assertEqual((await self.post('/api/' + path, {'chat': 'public', 'text': 'x'}))[0], 401, path)
        self.assertEqual((await self.call('GET', '/api/state', Cookie=f'{web_auth.COOKIE}={"a" * 43}'))[0], 401)
        self.assertEqual(self.backend.sent, [])

    async def test_pair_use_and_sign_out(self):
        self.assertEqual((await self.post('/api/pair', {'code': '123456'}))[0], 400)  # None active.
        self.auth.start()
        host = f'192.168.1.50:{self.server.port}'
        status, head, _ = await self.call('POST', '/api/pair', {'code': self.auth.code}, Host=host, Origin='http://' + host)
        self.assertEqual(status, 200)
        cookie = re.search('Set-Cookie: ([^\r]+)', head)[1]
        self.assertIn('HttpOnly', cookie)
        self.assertIn('SameSite=Strict', cookie)
        cookie = cookie.split(';')[0]
        status, _, body = await self.call('GET', '/api/state', Host=host, Cookie=cookie)
        self.assertEqual((status, json.loads(body)['paired']), (200, True))
        self.assertEqual((await self.post('/api/send', {'chat': 'public', 'text': 'x'}, Host=host, Cookie=cookie, Origin='http://evil.example'))[0], 403)
        self.assertEqual((await self.post('/api/send', {'chat': 'public', 'text': 'x'}, Host=host, Cookie=cookie))[0], 202)
        self.assertEqual((await self.post('/api/logout', {}, Host=host, Cookie=cookie))[0], 200)
        self.assertEqual((await self.call('GET', '/api/state', Host=host, Cookie=cookie))[0], 401)

    async def test_names_are_refused_and_pairing_cannot_be_cross_site(self):
        self.auth.start()
        for host in ('evil.example', 'cardputer.local'):
            self.assertEqual((await self.call('GET', '/', Host=host))[0], 403)
        self.assertEqual((await self.post('/api/pair', {'code': self.auth.code}, Origin='http://evil.example'))[0], 403)
        self.assertEqual(self.auth.count(), 0)


for name in dir(test_web.WebTests):
    if name.startswith('test_') and name not in PairedServerTests.__dict__:
        setattr(PairedServerTests, name, None)


if __name__ == '__main__':
    unittest.main()
