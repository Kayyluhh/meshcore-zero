#!/usr/bin/env python3
"""Local-only disposable web UI preview; no radio, credentials or real device data."""
import asyncio,sys,tempfile,time,json
from pathlib import Path
from types import SimpleNamespace
sys.path[:0]=[str(Path(__file__).resolve().parents[1]),str(Path(__file__).resolve().parents[1]/'vendor')]
from meshcore_zero.store import Store,radio_config
from meshcore_zero.ui import UI
from meshcore_zero.web import WebServer
from meshcore_zero.signal_log import SignalLog
from meshcore_zero.channels import join_private
from openhop_core import LocalIdentity

class PreviewBackend:
    def __init__(self,s):
        self.store=s;self.region='US';self.config=radio_config(s);self.state='USA · CAP LoRa-1262';self.error='';self.send_lock=asyncio.Lock();self.signal=SignalLog()
        self.radio=SimpleNamespace(crc_error_count=0,get_noise_floor=lambda:-112)
        self.engine=SimpleNamespace(is_running=True,prefs=SimpleNamespace(node_name='Field Zero',path_hash_mode=1),get_default_flood_scope=lambda:('',None),get_public_key=lambda:b'\x21'*32)
    def update_location_policy(self):pass
    async def close(self):pass
    async def start(self):self.config=radio_config(self.store);self.engine.prefs.path_hash_mode=int(self.store.get('path_bytes_US','1'))-1
    async def send(self,chat,text):self.store.add(chat['id'],'Field Zero',text,status='sent')
    def sync_channels(self):pass

async def main():
    with tempfile.TemporaryDirectory(prefix='meshcore-web-preview-') as root:
        s=Store(root);s.set('name','Field Zero');s.set('path_bytes_US','2');s.join('#field');join_private(s,'Trail Crew','11'*16)
        people=[(LocalIdentity().get_public_key().hex(),'Alex 👋',1),(LocalIdentity().get_public_key().hex(),'Ridge repeater',2)]
        for key,name,kind in people:s.db.execute('INSERT INTO nodes VALUES(?,?)',(key,json.dumps(dict(public_key=key,name=name,adv_type=kind,map_heard_at=int(time.time()),map_snr=8.5,map_rssi=-76))))
        s.db.commit();s.dm(people[0][0],people[0][1])
        now=int(time.time());s.add('public','Sam','Hello from base camp 👋',timestamp=now-300)
        s.add('#field','Alex 👋','Made it to the trailhead. Signal looks good 📻',timestamp=now-150)
        s.add('#field','Field Zero','Great! We’ll meet you by the bridge 🙂',timestamp=now-120,status='sent')
        s.add('#field','Sam','On my way. Bringing coffee ☕',timestamp=now-60)
        ui=UI(s);ui.backend=PreviewBackend(s)
        web=WebServer(ui,port=int(sys.argv[1]) if len(sys.argv)>1 else 8488)
        if not await web.start():raise RuntimeError('Preview port unavailable')
        print('Disposable preview: http://localhost:'+str(web.port),flush=True)
        try:await asyncio.Event().wait()
        finally:await web.close();s.db.close()
asyncio.run(main())
