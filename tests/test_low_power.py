import asyncio
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import AsyncMock
from meshcore_zero.low_power_guard import Lease
from meshcore_zero.store import Store
from meshcore_zero.ui import UI

class LeaseTests(unittest.TestCase):
    def test_restore_original_on_and_leave_original_off(self):
        with tempfile.TemporaryDirectory() as tmp:
            state=[True];calls=[]
            def radio(value=None):
                if value is not None:state[0]=value;calls.append(value)
                return state[0]
            with Lease(tmp,radio) as lease:
                lease.enable();self.assertFalse(state[0]);self.assertTrue(lease.journal.exists())
                self.assertEqual(lease.journal.stat().st_mode&0o777,0o600)
                with self.assertRaises(RuntimeError):
                    with Lease(tmp,radio):pass
            self.assertTrue(state[0]);self.assertEqual(calls,[False,True])
            state[0]=False;calls.clear()
            with Lease(tmp,radio) as lease:lease.enable()
            self.assertFalse(state[0]);self.assertFalse(calls)
    def test_partial_failure_rolls_back_and_failed_restore_retains_journal(self):
        with tempfile.TemporaryDirectory() as tmp:
            state=[True];fail=[False]
            def radio(value=None):
                if value is False:state[0]=False;raise RuntimeError('partial failure')
                if value is True:
                    if fail[0]:raise RuntimeError('restore failed')
                    state[0]=True
                return state[0]
            with self.assertRaises(RuntimeError):
                with Lease(tmp,radio) as lease:lease.enable()
            self.assertTrue(state[0]);self.assertFalse((Path(tmp)/'wifi.json').exists())
            fail[0]=True
            with self.assertRaises(RuntimeError):
                with Lease(tmp,radio) as lease:lease.enable()
            self.assertTrue((Path(tmp)/'wifi.json').exists())
            fail[0]=False
            with Lease(tmp,radio) as lease:lease.recover()
            self.assertTrue(state[0]);self.assertFalse(lease.journal.exists())

class GuardCrashTests(unittest.TestCase):
    def test_killed_parent_restores_wifi_without_next_app_launch(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);state=root/'state';state.write_text('enabled')
            nm=root/'nmcli';nm.write_text('#!'+sys.executable+'\n'+'''import os,sys
from pathlib import Path
p=Path(os.environ['FAKE_WIFI'])
if sys.argv[-1] in ('on','off'):p.write_text('enabled' if sys.argv[-1]=='on' else 'disabled')
else:print(p.read_text())
''');nm.chmod(0o700)
            pulse=root/'pactl';pulse.write_text('#!'+sys.executable+'\nimport sys\nprint("[]" if "-f" in sys.argv else "")\n');pulse.chmod(0o700)
            guard=str(Path('meshcore_zero/low_power_guard.py').resolve())
            worker='''import subprocess,sys,time
p=subprocess.Popen([sys.executable,sys.argv[1],'hold'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,start_new_session=True)
assert p.stdout.readline()==b'enabled\\n'
print('ready',flush=True)
time.sleep(60)
'''
            env={**os.environ,'PATH':tmp+os.pathsep+os.environ['PATH'],'XDG_CACHE_HOME':tmp,'FAKE_WIFI':str(state)}
            p=subprocess.Popen([sys.executable,'-c',worker,guard],stdout=subprocess.PIPE,env=env)
            try:
                self.assertEqual(p.stdout.readline(),b'ready\n');self.assertEqual(state.read_text(),'disabled')
                p.kill();p.wait(timeout=5)
                end=time.monotonic()+5
                while time.monotonic()<end and state.read_text()!='enabled':time.sleep(.03)
                self.assertEqual(state.read_text(),'enabled')
                end=time.monotonic()+2
                journal=root/'meshcore-zero-power/wifi.json'
                while journal.exists() and time.monotonic()<end:time.sleep(.03)
                self.assertFalse(journal.exists())
            finally:
                if p.poll() is None:p.kill();p.wait()
                p.stdout.close()

class SettingsTests(unittest.IsolatedAsyncioTestCase):
    async def test_confirmation_default_cancel_and_mode_is_session_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            store=Store(tmp);ui=UI(store);power=ui.low_power_ui
            power.control.enable=AsyncMock();power.control.close=AsyncMock()
            power.control.usb_permission_needed=lambda:False
            self.assertFalse(power.control.active)
            ui.settings_ui.focus('low_power');await ui.key('enter')
            self.assertEqual(ui.screen,'low_power');ui.render()
            await ui.key('enter');power.control.enable.assert_not_called()
            await ui.key('enter');await ui.key('right');await ui.key('enter')
            await asyncio.gather(*list(ui.tasks))
            power.control.enable.assert_awaited_once_with('')
            self.assertIsNone(store.get('low_power'))
            store.db.close()

    async def test_password_prompt_when_usb_permission_is_needed(self):
        with tempfile.TemporaryDirectory() as tmp:
            store=Store(tmp);ui=UI(store);power=ui.low_power_ui
            power.control.enable=AsyncMock();power.control.usb_permission_needed=lambda:True
            power.open();await ui.key('right');await ui.key('enter')
            self.assertEqual(power.state,'password')
            for key in 'dummy':await ui.key(key)
            self.assertEqual(power.password,'dummy');ui.render()
            await ui.key('escape');self.assertEqual(power.password,'')
            power.control.enable.assert_not_called();store.db.close()

class USBTests(unittest.TestCase):
    def test_exact_chip_only_autosuspend_then_restore(self):
        from meshcore_zero.usb_power_guard import USBLease
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);devices=root/'devices';devices.mkdir()
            for name,vid,pid in [('1-1','0fe6','9900'),('1-2','1234','9900')]:
                p=devices/name;p.mkdir();(p/'power').mkdir()
                for field,value in [('idVendor',vid),('idProduct',pid),('devnum','3'),('power/control','on')]:p.joinpath(field).write_text(value)
            with USBLease(root/'cache',devices) as lease:
                lease.enable();self.assertEqual((devices/'1-1/power/control').read_text(),'auto')
                self.assertEqual((devices/'1-2/power/control').read_text(),'on')
            self.assertEqual((devices/'1-1/power/control').read_text(),'on')
            (devices/'1-1/power/control').write_text('auto')
            with USBLease(root/'cache',devices) as lease:lease.enable()
            self.assertEqual((devices/'1-1/power/control').read_text(),'auto')

class AudioTests(unittest.TestCase):
    def test_park_only_launcher_then_restore_exact_sink(self):
        from unittest.mock import patch
        from meshcore_zero.power_audio import AudioLease,SINK
        streams=[{'index':9,'sink':1,'properties':{'application.process.id':'123'}},
                 {'index':10,'sink':1,'properties':{'application.process.id':'456'}}]
        sinks=[{'index':1,'name':'original'},{'index':2,'name':SINK}];calls=[]
        def listing(kind):return streams if kind=='sink-inputs' else sinks
        def pactl(*args):
            calls.append(args)
            if args[0]=='move-sink-input':next(s for s in streams if s['index']==int(args[1]))['sink']=2 if args[2]==SINK else 1
            return ''
        with tempfile.TemporaryDirectory() as tmp,patch('meshcore_zero.power_audio.listing',side_effect=listing),patch('meshcore_zero.power_audio.pactl',side_effect=pactl),patch('meshcore_zero.power_audio.launcher_stream',side_effect=lambda s:s['index']==9):
            lease=AudioLease(tmp);lease.enable()
            self.assertEqual([s['sink'] for s in streams],[2,1]);self.assertTrue(lease.path.exists())
            lease.recover();self.assertEqual([s['sink'] for s in streams],[1,1]);self.assertFalse(lease.path.exists())
    def test_chime_gate_does_not_change_saved_sound_preference(self):
        from unittest.mock import patch
        from meshcore_zero.sound import MessageSound
        with tempfile.TemporaryDirectory() as tmp:
            store=Store(tmp);store.set('message_sound','on');sound=MessageSound(store,allowed=lambda:False)
            with patch.object(sound,'play') as play:sound.received();play.assert_not_called()
            self.assertEqual(store.get('message_sound'),'on');store.db.close()
