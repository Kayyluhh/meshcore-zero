import socket
import tempfile
import unittest

from meshcore_zero.backup import apply_restore, validate, snapshot
from meshcore_zero.store import Store
from meshcore_zero.ui import UI


class WebUITests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = Store(self.tmp.name)
        self.ui = UI(self.store)
        self.ui.screen, self.ui.selected = 'settings', 9
        await self.ui.key('down')
        await self.ui.key('enter')

    async def asyncTearDown(self):
        await self.ui.web.close()
        self.store.db.close()
        self.tmp.cleanup()

    async def test_toggle_and_port_apply_live(self):
        with socket.socket() as probe:
            probe.bind(('127.0.0.1', 0))
            port = str(probe.getsockname()[1])
        self.assertEqual(self.ui.screen, 'web')
        before = self.ui.render_key()
        for _ in range(4): await self.ui.key('down')
        await self.ui.key('enter')
        for _ in range(5): await self.ui.key('backspace')
        for key in port + 'fxzc': await self.ui.key(key)
        self.assertEqual(self.ui.web_ui.input, port)
        await self.ui.key('enter')
        self.assertIsNone(self.ui.web.server)  # Saving a port does not turn it on.
        for _ in range(4): await self.ui.key('up')
        await self.ui.key('enter')
        self.assertEqual(self.ui.web.status(), 'Running on 127.0.0.1:' + port)
        self.assertNotEqual(self.ui.render_key(), before)
        self.assertEqual(self.ui.render().size, (320, 170))
        await self.ui.key('enter')
        self.assertIsNone(self.ui.web.server)
        await self.ui.key('escape')
        self.assertEqual((self.ui.screen, self.ui.selected), ('settings', 10))
        self.ui.render()

    async def test_invalid_port_is_kept_for_editing(self):
        for _ in range(4): await self.ui.key('down')
        await self.ui.key('enter')
        for _ in range(5): await self.ui.key('backspace')
        for key in '80': await self.ui.key(key)
        await self.ui.key('enter')
        self.assertEqual((self.ui.web_ui.state, self.store.get('web_port')), ('port', None))
        self.ui.render()
        await self.ui.key('escape')
        self.assertEqual(self.ui.web_ui.state, 'menu')

    async def test_wifi_needs_confirmation_and_pairing_code_is_shown(self):
        with socket.socket() as probe:
            probe.bind(('127.0.0.1', 0))
            self.store.set('web_port', probe.getsockname()[1])
        await self.ui.key('down'); await self.ui.key('enter')
        self.assertEqual(self.ui.web_ui.state, 'confirm')
        self.ui.render()
        await self.ui.key('enter')  # Cancel is selected first.
        self.assertIsNone(self.store.get('web_access'))
        await self.ui.key('enter'); await self.ui.key('right'); await self.ui.key('enter')
        self.assertEqual(self.store.get('web_access'), 'wifi')
        self.assertIsNone(self.ui.web.server)  # Choosing access does not turn it on.
        await self.ui.key('down'); await self.ui.key('enter')
        self.assertIsNone(self.ui.web.auth.code)
        for _ in range(2): await self.ui.key('up')
        await self.ui.key('enter')
        self.assertIsNotNone(self.ui.web.server.auth)
        for _ in range(2): await self.ui.key('down')
        await self.ui.key('enter')
        self.assertEqual(self.ui.web_ui.state, 'pair')
        self.assertRegex(self.ui.web.auth.code, '^[0-9]{6}$')
        self.ui.render()
        self.ui.web.auth.pair(self.ui.web.auth.code)
        self.ui.render_key()
        self.assertEqual((self.ui.web_ui.state, self.ui.toast), ('menu', 'Browser paired'))
        await self.ui.key('enter'); await self.ui.key('escape')
        self.assertIsNone(self.ui.web.auth.code)  # Leaving the screen cancels the code.
        await self.ui.key('down'); await self.ui.key('enter')
        self.assertEqual(self.ui.web.auth.count(), 0)
        for _ in range(2): await self.ui.key('up')
        await self.ui.key('enter')
        self.assertIsNone(self.ui.web.server.auth)

    async def test_code_is_cancelled_when_another_screen_takes_over(self):
        self.ui.web_ui.state = 'pair'
        self.ui.web.auth.start()
        self.ui.screen = 'update'
        self.ui.render_key()
        self.assertIsNone(self.ui.web.auth.code)

    async def test_restore_turns_network_access_off(self):
        self.store.set('web_enabled', 'on'); self.store.set('web_access', 'wifi'); self.store.set('web_port', 9000)
        data = snapshot(self.tmp.name)
        auth = self.ui.web.auth
        auth.start()
        token = auth.pair(auth.code)
        apply_restore(self.store, data, 'correct horse')
        self.assertEqual([self.store.get(k) for k in ('web_enabled', 'web_access', 'web_port')], [None, None, '9000'])
        self.assertFalse(auth.valid(token))

    async def test_backup_omits_sessions(self):
        auth = self.ui.web.auth
        auth.start()
        token = auth.pair(auth.code)
        from meshcore_zero.web_auth import digest
        self.assertNotIn(digest(token), repr(snapshot(self.tmp.name)))

    async def test_backup_validates_settings(self):
        self.store.set('web_enabled', 'on'); self.store.set('web_port', 9000)
        data = snapshot(self.tmp.name)
        for key, value in (('web_enabled', 'maybe'), ('web_port', '80'), ('web_access', 'internet')):
            bad = dict(data, settings=[r for r in data['settings'] if r['key'] != key] + [{'key': key, 'value': value}])
            with self.assertRaises(ValueError): validate(bad)


if __name__ == '__main__':
    unittest.main()
