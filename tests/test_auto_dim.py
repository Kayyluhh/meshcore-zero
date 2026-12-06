import json
from pathlib import Path
import tempfile
import unittest
from meshcore_zero.screen_idle import ScreenIdle,auto_dim,AUTO_DIM
from meshcore_zero.store import Store
from meshcore_zero.ui import UI
from meshcore_zero.backup import snapshot,validate

class AutoDimTests(unittest.IsolatedAsyncioTestCase):
    async def test_all_intervals_override_system_without_changing_it(self):
        for interval in AUTO_DIM:
            with tempfile.TemporaryDirectory() as d:
                root=Path(d);config=root/'config';light=root/'light';now=[0]
                original=json.dumps({'dark_time':10,'brightness':40});config.write_text(original);light.write_text('40')
                screen=ScreenIdle(config,light,lambda:now[0],timeout=interval)
                now[0]=10;screen.tick();self.assertEqual(light.read_text(),'40')
                now[0]=interval-1 if interval else 100000;screen.tick();self.assertEqual(light.read_text(),'40')
                if interval:
                    now[0]=interval;screen.tick();self.assertEqual(light.read_text(),'0')
                    self.assertTrue(await screen.activity());self.assertEqual(light.read_text(),'40')
                    self.assertFalse(await screen.activity())
                    now[0]+=interval;screen.tick()
                await screen.close();self.assertEqual(light.read_text(),'40');self.assertEqual(config.read_text(),original)

    async def test_setting_reachable_persistent_and_live_timer_reset(self):
        with tempfile.TemporaryDirectory() as d:
            store=Store(d);self.addCleanup(store.db.close);ui=UI(store)
            self.assertEqual(auto_dim(store),30)
            light=Path(d)/'light';light.write_text('40');now=[0]
            screen=ScreenIdle(Path(d)/'config',light,lambda:now[0],timeout=auto_dim(store));ui.screen_idle=screen
            ui.screen='settings';ui.selected=12
            for expected in (60,300,0,30):
                now[0]+=100;await ui.key('enter');screen.tick()
                self.assertEqual(screen.timeout,expected);self.assertEqual(auto_dim(store),expected)
                self.assertEqual(light.read_text(),'40');self.assertEqual(screen.last_activity,now[0]);ui.render()
            data=snapshot(d);validate(data)
            self.assertEqual(dict((r['key'],r['value']) for r in data['settings'])['auto_dim'],'30')
            data['settings'].append({'key':'auto_dim','value':'5'})
            with self.assertRaises(ValueError):validate(data)
            store.set('auto_dim','invalid');self.assertEqual(auto_dim(store),30)

    async def test_switch_to_never_restores_owned_sleep(self):
        with tempfile.TemporaryDirectory() as d:
            light=Path(d)/'light';light.write_text('40');now=[0]
            screen=ScreenIdle(Path(d)/'config',light,lambda:now[0],timeout=30)
            now[0]=30;screen.tick();self.assertEqual(light.read_text(),'0')
            await screen.set_timeout(0);self.assertEqual(light.read_text(),'40')
            now[0]=100000;screen.tick();self.assertEqual(light.read_text(),'40')
