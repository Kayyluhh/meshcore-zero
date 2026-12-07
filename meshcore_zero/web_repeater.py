"""Bounded, explicit browser repeater requests; no polling sends radio traffic."""
import asyncio
import math
import time
from .repeater import request_status, status_lines
from .repeater_settings import FIELDS, command, validate


def public_values(value):
    """Exclude protocol bytes and secrets; retain decoded numeric telemetry."""
    if value is None or isinstance(value, (str, bool, int)):
        return value
    if isinstance(value, float):
        return value if math.isfinite(value) else None
    if isinstance(value, list):
        return [public_values(v) for v in value[:100]]
    if isinstance(value, dict):
        return {str(k): public_values(v) for k, v in value.items()
                if k not in ('raw_bytes', 'frame_bytes', 'password', 'key') and isinstance(v, (str, bool, int, float, list, dict, type(None)))}
    return None


class WebRepeater:
    def __init__(self, ui):
        self.ui = ui
        self.task = None
        self.result = {'state': 'idle'}
        self.authorized = {}
        self.sequence = 0

    def node(self, key):
        if not isinstance(key, str):raise ValueError('Repeater required')
        node = next((n for n in self.ui.nodes() if n['public_key'] == key and n.get('adv_type') == 2), None)
        if not node:raise ValueError('Repeater not found')
        return node

    def start(self, body):
        key = self.node(body.get('key'))['public_key']
        action = body.get('action')
        if action not in ('status', 'telemetry', 'read', 'write', 'forget'):raise ValueError('Unknown repeater action')
        if self.task and not self.task.done():raise ValueError('Radio busy · try again in a moment')
        if action=='forget':
            if body.get('confirm') is not True:raise ValueError('Confirm forgetting the saved password')
            self.ui.repeater_passwords.forget(key)
            self.sequence+=1
            self.result={'state':'done','key':key,'action':action,'job':self.sequence,'received_at':time.time()}
            self.authorized.pop(key,None)
            return {'state':'done','job':self.sequence}
        if type(body.get('save_password',False)) is not bool:raise ValueError('Invalid password saving choice')
        backend = self.ui.backend
        if self.task and not self.task.done() or backend.send_lock.locked():raise ValueError('Radio busy · try again in a moment')
        if not backend.engine or not backend.engine.is_running:raise ValueError('Radio offline')
        password = None
        field = body.get('field')
        value = body.get('value')
        if action == 'status':
            password = body.get('password')
            if body.get('use_saved') is True:password = self.ui.repeater_passwords.get(key)
            if not isinstance(password, str) or len(password.encode()) > 15:raise ValueError('Enter a password (up to 15 UTF-8 bytes), or use a saved password')
            self.authorized.pop(key, None)
        else:
            if self.authorized.get(key, 0) <= time.monotonic():raise ValueError('Request status with the repeater password first')
            if action in ('read', 'write'):
                if type(field) is not int or not 0 <= field < len(FIELDS):raise ValueError('Unknown setting')
                if action == 'write':
                    if body.get('confirm') is not True:raise ValueError('Confirm the change first')
                    if not isinstance(value, str):raise ValueError('Setting value required')
                    validate(field, value)
        self.sequence += 1
        job = self.sequence
        self.result = {'state': 'busy', 'key': key, 'action': action, 'job': job}
        async def work():
            try:
                if action == 'status':
                    stats, clock = await request_status(backend, key, password)
                    if body.get('save_password') is True:self.ui.repeater_passwords.save(key,password)
                    self.authorized = {key: time.monotonic() + 600}
                    data = {'summary': status_lines(stats, clock), 'stats': public_values(stats), 'clock': clock}
                elif action == 'telemetry':
                    async with backend.send_lock:
                        result = await backend.engine.send_telemetry_request(bytes.fromhex(key), timeout=20)
                    if not result.get('success'):raise ValueError('No telemetry reply · unsupported, not permitted or unreachable')
                    data = {'telemetry': public_values(result.get('telemetry_data', {}))}
                else:
                    data = {'field': field, 'value': await command(backend, key, field, value if action == 'write' else None)}
                self.result = {'state': 'done', 'job': job, 'key': key, 'action': action, 'received_at': time.time(), **data}
            except Exception:
                # Firmware/transport errors must never echo supplied credentials.
                self.result = {'state': 'error', 'job': job, 'key': key, 'action': action,
                    'error': 'Repeater request failed · check password, permissions and reachability; retry status if needed'}
        self.task = asyncio.create_task(work())
        self.ui.tasks.add(self.task)
        self.task.add_done_callback(self.ui.tasks.discard)
        return {'state': 'busy', 'job': job}

    async def close(self):
        if self.task and not self.task.done():
            self.task.cancel()
            await asyncio.gather(self.task, return_exceptions=True)
        self.authorized.clear()
