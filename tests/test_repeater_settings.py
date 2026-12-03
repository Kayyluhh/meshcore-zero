import asyncio
import json
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock
from meshcore_zero.store import Store
from meshcore_zero.ui import UI
from meshcore_zero.repeater_settings import command, validate

KEY='ab'*32

class SettingsTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.store=Store(self.tmp.name);self.addCleanup(self.store.db.close)
        self.engine=SimpleNamespace(is_running=True,send_repeater_command=AsyncMock(return_value={'success':True,'response':'> Old name'}))
        self.backend=SimpleNamespace(engine=self.engine,send_lock=asyncio.Lock())
        self.ui=UI(self.store,self.backend)
        self.ui.repeater={'public_key':KEY,'name':'Test repeater'}
        self.ui.screen='repeater';self.ui.repeater_state='result'

    async def test_saved_nodes_sort_first_without_exposing_password(self):
        for key in ('11'*32,KEY,'ff'*32):
            with self.store.db:self.store.db.execute('INSERT INTO nodes VALUES(?,?)',(key,json.dumps({'public_key':key,'name':key,'adv_type':2})))
        self.ui.repeater_passwords.save(KEY,'dummy-password')
        self.assertEqual([n['public_key'] for n in self.ui.nodes()],[KEY,'11'*32,'ff'*32])
        self.assertNotIn('dummy-password',str(self.ui.nodes()))
        self.ui.repeater_passwords.forget(KEY)
        self.assertEqual(self.ui.nodes()[0]['public_key'],'11'*32)

    async def test_editor_reads_before_edit_and_requires_apply(self):
        await self.ui.key('s');self.assertEqual(self.ui.screen,'repeater_settings');self.assertEqual(self.ui.active_tab(),2)
        await self.ui.key('enter');await self.ui.repeater_settings.task
        self.engine.send_repeater_command.assert_awaited_once_with(bytes.fromhex(KEY),'get name')
        editor=self.ui.repeater_settings
        self.assertEqual(editor.input,'Old name')
        await self.ui.key('f');await self.ui.key('x')
        self.assertEqual(editor.input,'Old namefx')
        await self.ui.key('enter');self.assertEqual(editor.choice,1)
        await self.ui.key('enter');self.assertEqual(editor.state,'edit')
        self.assertEqual(self.engine.send_repeater_command.await_count,1)
        await self.ui.key('enter');await self.ui.key('left')
        self.engine.send_repeater_command.return_value={'success':True,'response':'OK'}
        await self.ui.key('enter');await editor.task
        self.engine.send_repeater_command.assert_awaited_with(bytes.fromhex(KEY),'set name Old namefx')
        self.assertEqual(editor.state,'menu');self.assertEqual(self.ui.render().size,(320,170))
        await self.ui.key('escape');self.assertEqual(self.ui.screen,'repeater')

    async def test_denied_timeout_and_unsupported_never_show_success(self):
        for result in ({'success':True,'response':'ERR: denied'},{'success':False},{'success':True,'response':'Unknown command'}):
            self.engine.send_repeater_command.return_value=result
            with self.assertRaises(ValueError):await command(self.backend,KEY,0,'New name')
        self.engine.send_repeater_command.return_value={'success':True,'response':'Error: unknown setting'}
        with self.assertRaises(ValueError):await command(self.backend,KEY,3)

    async def test_path_mode_translation_and_empty_owner_info(self):
        self.engine.send_repeater_command.return_value={'success':True,'response':'> 2'}
        self.assertEqual(await command(self.backend,KEY,3),'3')
        self.engine.send_repeater_command.return_value={'success':True,'response':'OK'}
        await command(self.backend,KEY,3,'2')
        self.engine.send_repeater_command.assert_awaited_with(bytes.fromhex(KEY),'set path.hash.mode 1')
        self.engine.send_repeater_command.return_value={'success':True,'response':'> '}
        self.assertEqual(await command(self.backend,KEY,1),'')

    async def test_validation_blocks_command_injection_and_numeric_overflow(self):
        for index,value in ((0,'x\nreboot'),(0,'x\0'),(0,'💨'*8),(2,'2'),(2,'169'),(2,'-1'),(3,'0'),(3,'4')):
            with self.assertRaises(ValueError):await command(self.backend,KEY,index,value)
        self.engine.send_repeater_command.assert_not_awaited()
        self.assertEqual(validate(0,'K4TTL 💨'),'K4TTL 💨')
        self.assertEqual(validate(2,'168'),'168')
