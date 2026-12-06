from pathlib import Path
import tempfile
import unittest
from unittest.mock import AsyncMock,patch
from PIL import Image
import zxingcpp
from meshcore_zero.donations import ADDRESS,URI,valid_address
from meshcore_zero.settings_ui import ROOT,GROUPS
from meshcore_zero.store import Store
from meshcore_zero.ui import UI

ROOTDIR=Path(__file__).resolve().parents[1]

class DonationTests(unittest.TestCase):
    def test_exact_destination_checksum_and_generated_codes(self):
        # This is the public destination decoded from the supplied wallet image.
        self.assertEqual(ADDRESS,'bc1qfza9fgyrp7pe8kule4g690mhz7gavat8chqdu5')
        self.assertTrue(valid_address(ADDRESS));self.assertTrue(valid_address(ADDRESS.upper()))
        self.assertFalse(valid_address(ADDRESS[:-1]+'q'));self.assertFalse(valid_address('bC'+ADDRESS[2:]))
        for path in ('assets/donation-qr.png','docs/images/donate-bitcoin.png'):
            result=zxingcpp.read_barcode(Image.open(ROOTDIR/path))
            self.assertIsNotNone(result);self.assertEqual(result.text,URI)
        with tempfile.TemporaryDirectory() as tmp:
            store=Store(tmp);ui=UI(store);ui.screen='donate';ui.battery=100
            frame=ui.render();result=zxingcpp.read_barcode(frame)
            self.assertIsNotNone(result);self.assertEqual(result.text,URI)
            with patch.object(ui.text,'draw',wraps=ui.text.draw) as draw:ui.render()
            drawn=[call.args[2] for call in draw.call_args_list]
            self.assertTrue(all(ADDRESS[i:i+14] in drawn for i in range(0,len(ADDRESS),14)))
            self.assertEqual(ui.active_tab(),4);store.db.close()

class GroupedSettingsTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.store=Store(self.tmp.name);self.ui=UI(self.store);self.ui.switch_tab(4)
    async def asyncTearDown(self):self.store.db.close();self.tmp.cleanup()
    async def test_donate_is_first_display_only_and_escape_returns(self):
        self.assertEqual(ROOT[0][0],'donate')
        before=list(self.store.db.iterdump())
        await self.ui.key('enter');self.assertEqual(self.ui.screen,'donate')
        await self.ui.key('enter');await self.ui.key('x');self.ui.render()
        self.assertEqual(list(self.store.db.iterdump()),before)
        await self.ui.key('escape');self.assertEqual((self.ui.screen,self.ui.selected),('settings',0))
        await self.ui.key('tab');self.assertEqual(self.ui.screen,'inbox')
    async def test_all_actions_available_once_and_groups_back_correctly(self):
        actions=[key for items in GROUPS.values() for key,_ in items]+[key for key,_ in ROOT if key not in GROUPS]
        self.assertEqual(len(actions),14);self.assertEqual(len(set(actions)),14)
        for group in GROUPS:
            self.ui.switch_tab(4);self.ui.selected=next(i for i,(k,_) in enumerate(ROOT) if k==group)
            await self.ui.key('enter');self.assertEqual(self.ui.settings_ui.group,group);self.ui.render()
            await self.ui.key('escape');self.assertIsNone(self.ui.settings_ui.group)
            self.assertEqual(ROOT[self.ui.selected][0],group)
    async def test_nested_pages_return_to_origin_group(self):
        for action,screen in [('identity','identity'),('backup','backup'),('protocol','protocol'),('web','web'),('region','regions'),('gps','gps_sharing'),('name','name')]:
            self.ui.settings_ui.focus(action);group=self.ui.settings_ui.group
            await self.ui.key('enter');self.assertEqual(self.ui.screen,screen)
            await self.ui.key('escape');self.assertEqual(self.ui.screen,'settings')
            self.assertEqual(self.ui.settings_ui.group,group)
            self.assertEqual(self.ui.settings_ui.entries()[self.ui.selected][0],action)
        self.ui.settings_ui.focus('update')
        with patch.object(self.ui,'start_update'):
            await self.ui.key('enter');self.assertEqual(self.ui.screen,'update')
            await self.ui.key('escape');self.assertEqual(self.ui.settings_ui.entries()[self.ui.selected][0],'update')
