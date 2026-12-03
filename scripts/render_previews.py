#!/usr/bin/env python3
"""Render current UI screenshots using fictional data, with no radio or GPS access."""
import json
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'vendor')]
from meshcore_zero.store import Store
from meshcore_zero.ui import UI
from meshcore_zero.channels import join_private

STAMP=1796227200  # Fixed demo time for reproducible message/position ages.


def main():
    with tempfile.TemporaryDirectory() as directory, patch('time.time',return_value=STAMP):
        store=Store(directory)
        store.set('name','Zero 💨')
        store.join('#testing')
        private=join_private(store,'Family',bytes(range(1,17)).hex())
        store.dm('a'*64,'Ari 🪐')
        store.add('public','Sam','Hello from the mesh!',timestamp=STAMP-900)
        store.add(private,'Alex','Meet at the park at 3?',timestamp=STAMP-400)
        store.add('a'*64,'Ari 🪐','See you this afternoon!',timestamp=STAMP-300)
        for index,(sender,body,status) in enumerate([
            ('Zero 💨','Hello from my Cardputer!','sent'),
            ('Ari 🪐','Loud and clear! 👋','received'),
            ('Zero 💨','No phone needed. Just the mesh.','sent'),
            ('Ari 🪐','See you out there!','received')]):
            mid=store.add('#testing',sender,body,timestamp=STAMP-120+index*20,status=status)
            if index==0:
                store.bind_tx(mid,'synthetic-preview')
                store.heard('synthetic-preview',1)
        ui=UI(store);ui.battery=75
        target=ROOT/'screenshots';target.mkdir(exist_ok=True)
        def capture(name):ui.render().save(target/(name+'.png'))
        capture('inbox')
        ui.open_chat(next(c for c in store.chats() if c['id']=='#testing'))
        capture('chat')
        # Fictional nodes around an arbitrary demonstration centre, not device GPS.
        store.set('map_position','51.5000, -0.1200')
        for key,name,kind,lat,lon in [
            ('b'*64,'Hilltop',2,51.516,-0.103),
            ('a'*64,'Ari 🪐',1,51.491,-0.138),
            ('c'*64,'Park relay',2,51.507,-0.150)]:
            node=dict(public_key=key,name=name,adv_type=kind,gps_lat=lat,gps_lon=lon,
                last_advert_timestamp=STAMP-60,map_position_at=STAMP-60)
            with store.db:store.db.execute('INSERT INTO nodes VALUES(?,?)',(key,json.dumps(node)))
        ui.screen='map';capture('map')
        ui.screen='join';ui.join_ui.type=1;ui.join_ui.private_name='Family';ui.join_ui.field=1
        capture('join')
        ui.repeater_passwords.save('b'*64,'demo-only')
        ui.screen='nodes';ui.selected=0;capture('nodes')
        ui.repeater=ui.nodes()[0];ui.repeater_state='result'
        ui.repeater_settings.open();capture('repeater-settings')
        store.db.close()


if __name__=='__main__':main()
