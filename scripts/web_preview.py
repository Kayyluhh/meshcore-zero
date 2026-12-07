#!/usr/bin/env python3
"""Serve the browser client with disposable demo data. Uses no radio or CAP."""
import asyncio
import json
import random
from pathlib import Path
import sys
import tempfile
import time
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from meshcore_zero.store import Store,radio_config
from meshcore_zero.repeater_passwords import RepeaterPasswords
from meshcore_zero.signal_log import SignalLog
from meshcore_zero.web import WebServer
from meshcore_zero.web_auth import Auth


class DemoBackend:
    def __init__(self, store):
        self.store, self.region, self.error = store, store.get('region','US'), ''
        self.config=radio_config(store)
        self.state = 'Demo · no radio'
        self.engine = SimpleNamespace(is_running=True, send_telemetry_request=self.telemetry, prefs=SimpleNamespace(node_name='Zero-demo',path_hash_mode=0), get_default_flood_scope=lambda:('',None))
        self.send_lock = asyncio.Lock()
        self.radio = SimpleNamespace(crc_error_count=0, get_noise_floor=lambda: -107.5)
        self.signal = SignalLog()
        self.demo_signal()

    async def close(self):pass

    async def start(self):
        from meshcore_zero.regions import protocol_config
        self.region=self.store.get('region','US');self.config=radio_config(self.store)
        scope,size=protocol_config(self.store);self.engine.prefs.path_hash_mode=size-1
        self.engine.get_default_flood_scope=lambda:(scope,None)

    async def telemetry(self, *args, **kwargs):
        return {'success': True, 'telemetry_data': {'sensors': [{'channel': 1, 'type': 'voltage', 'value': 3.91}, {'channel': 2, 'type': 'temperature', 'value': 18.2}]}}

    def sync_channels(self):
        pass

    def leave_channel(self, cid):self.store.leave(cid)

    def demo_signal(self):
        rng, now = random.Random(1), time.time()
        for age in sorted((rng.uniform(0, 3500) for _ in range(160)), reverse=True):
            packet = SimpleNamespace(get_payload_type=lambda k=rng.choice((4, 5, 5, 8)): k,
                                     get_path_hash_count=lambda h=rng.randint(0, 9): h)
            self.signal.packet(packet, rng.randint(40, 180), rng.uniform(-115, -80), rng.uniform(-12, 11))
            self.signal.packets[-1]['time'] = now - age
        self.signal.minutes.clear()
        for minute in range(59, -1, -1):
            self.signal.minutes[int(now // 60 - minute) * 60] = [rng.randint(0, 6), rng.randint(0, 2)]
        self.signal.spots[-1].seconds = 3600
        self.signal.spots[-1].errors = 20

    async def send(self, chat, text):
        async with self.send_lock:
            mid = self.store.add(chat['id'], 'Zero-demo', text, status='sending')
            await asyncio.sleep(1)
            self.store.status(mid, 'sent' if chat['kind'] == 'channel' else 'delivered')


def demo_ui(store):
    def nodes():
        return [json.loads(r[0]) for r in store.db.execute('SELECT data FROM nodes ORDER BY key')]
    return SimpleNamespace(store=store, backend=DemoBackend(store), tasks=set(), nodes=nodes,
                           repeater_passwords=RepeaterPasswords(store), notice=print, local_name=lambda: 'Zero-demo',
                           gps=SimpleNamespace(fresh=lambda: SimpleNamespace(latitude=55.95,longitude=-3.19),status='GPS fix'),
                           map_ui=SimpleNamespace(centre=lambda: demo_centre(store), dots=lambda _: demo_dots(nodes())))


def demo_centre(store):
    text = store.get('map_position', '55.95,-3.19')
    return (tuple(map(float, text.split(','))), 'Manual') if text else (None, 'GPS idle')


def demo_dots(nodes):
    return [{'node': n, 'age': i * 30000, 'stale': i * 30000 > 86400} for i, n in enumerate(nodes) if 'gps_lat' in n]


async def main():
    from meshcore_zero import web_repeater
    async def status(*args):
        await asyncio.sleep(.2)
        return {'batt_milli_volts': 3910, 'total_up_time_secs': 172860, 'noise_floor': -110, 'last_snr': 7.5}, time.time()
    async def command(backend, key, field, value=None):
        await asyncio.sleep(.2)
        return value if value is not None else ('Hilltop', 'Demo repeater', '12', '2')[field]
    web_repeater.request_status = status
    web_repeater.command = command
    with tempfile.TemporaryDirectory() as directory:
        store = Store(directory)
        try:
            store.join('#meshcore')
            store.add('public', 'Mom', 'Anyone out on the mesh today?', unread=True,route=json.dumps({'kind':'flood','size':2,'hops':['aabb','ccdd'],'rssi':-95,'snr':4.5}))
            store.add('public','Zero-demo','Heading to the hill this afternoon.',status='sent')
            store.add('#meshcore', 'Sam', '<b>Markup must show as text</b>')
            with store.db:
                for key, name, kind, lat, lon in (('a' * 64, 'Mom', 1, 55.97, -3.17), ('b' * 64, 'Hilltop', 2, 55.88, -3.30),
                        ('c' * 64, 'Far repeater', 2, 56.40, -3.43), ('d' * 64, 'Old sensor', 4, 55.94, -3.05)):
                    store.db.execute('INSERT INTO nodes VALUES(?,?)', (key, json.dumps(
                        {'public_key': key, 'name': name, 'adv_type': kind, 'map_heard_at': time.time(), 'map_rssi': -92, 'gps_lat': lat, 'gps_lon': lon})))
            auth = Auth(store) if 'pair' in sys.argv else None
            server = WebServer(demo_ui(store), int(sys.argv[1]) if sys.argv[1:] else None, auth)
            server.wifi_host = '127.0.0.1'  # Never expose the demo.
            if auth:
                auth.start()
                auth.code = '123456'  # Demo data only.
            if not await server.start():
                raise SystemExit('Port in use')
            print(f'http://localhost:{server.port}', flush=True)
            try:
                await asyncio.Event().wait()
            finally:
                await server.close()
        finally:
            store.db.close()


if __name__ == '__main__':
    asyncio.run(main())
