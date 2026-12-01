#!/usr/bin/env python3
"""Serve the browser client with disposable demo data. Uses no radio or CAP."""
import asyncio
import json
from pathlib import Path
import sys
import tempfile
import time
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from meshcore_zero.store import Store
from meshcore_zero.web import WebServer
from meshcore_zero.web_auth import Auth


class DemoBackend:
    def __init__(self, store):
        self.store, self.region, self.error = store, 'SCO', ''
        self.state = 'Demo · no radio'
        self.engine = SimpleNamespace(is_running=True)
        self.send_lock = asyncio.Lock()

    def sync_channels(self):
        pass

    async def send(self, chat, text):
        async with self.send_lock:
            mid = self.store.add(chat['id'], 'Zero-demo', text, status='sending')
            await asyncio.sleep(1)
            self.store.status(mid, 'sent' if chat['kind'] == 'channel' else 'delivered')


def demo_ui(store):
    def nodes():
        return [json.loads(r[0]) for r in store.db.execute('SELECT data FROM nodes ORDER BY key')]
    return SimpleNamespace(store=store, backend=DemoBackend(store), tasks=set(), nodes=nodes,
                           notice=print, local_name=lambda: 'Zero-demo')


async def main():
    with tempfile.TemporaryDirectory() as directory:
        store = Store(directory)
        try:
            store.join('#meshcore')
            store.add('public', 'Alex', 'Anyone out on the mesh today?', unread=True)
            store.add('#meshcore', 'Sam', '<b>Markup must show as text</b>')
            with store.db:
                for key, name, kind in (('a' * 64, 'Mom', 1), ('b' * 64, 'Hilltop', 2)):
                    store.db.execute('INSERT INTO nodes VALUES(?,?)', (key, json.dumps(
                        {'public_key': key, 'name': name, 'adv_type': kind, 'map_heard_at': time.time(), 'map_rssi': -92})))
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
