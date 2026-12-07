"""Optional browser client, served in-process.

By default it listens on loopback without a login, for use through an SSH
tunnel. Wi-Fi access listens on the local network and requires pairing.
Responses are built from explicit field lists so channel keys, the device
identity and saved passwords are never included.
"""
import asyncio
import ipaddress
import json
import logging
from pathlib import Path
import re
import socket
import time
import unicodedata
from urllib.parse import parse_qs, urlsplit

from .web_auth import Auth, COOKIE, SESSION_SECONDS, cookie_token

log = logging.getLogger(__name__)

HOST = '127.0.0.1'
PORT = 8470
MAX_HEADER = 16 * 1024
MAX_BODY = 8 * 1024
MAX_CLIENTS = 16
TIMEOUT = 10
STATIC = {
    '/': ('index.html', 'text/html; charset=utf-8'),
    '/app.js': ('app.js', 'text/javascript; charset=utf-8'),
    '/signal.js': ('signal.js', 'text/javascript; charset=utf-8'),
    '/start.js': ('start.js', 'text/javascript; charset=utf-8'),
    '/map.js': ('map.js', 'text/javascript; charset=utf-8'),
    '/favicon.png': ('favicon.png', 'image/png'),
    '/channels.js': ('channels.js', 'text/javascript; charset=utf-8'),
    '/repeater.js': ('repeater.js', 'text/javascript; charset=utf-8'),
    '/settings.js': ('settings.js', 'text/javascript; charset=utf-8'),
    '/emoji.js': ('emoji.js', 'text/javascript; charset=utf-8'),
    '/style.css': ('style.css', 'text/css; charset=utf-8'),
}
SECURITY = (
    "Content-Security-Policy: default-src 'none'; script-src 'self'; style-src 'self'; "
    "connect-src 'self'; img-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'\r\n"
    'X-Content-Type-Options: nosniff\r\n'
    'Referrer-Policy: no-referrer\r\n'
    'Cache-Control: no-store\r\n'
)
REASONS = {200: 'OK', 202: 'Accepted', 400: 'Bad Request', 401: 'Unauthorized', 403: 'Forbidden', 404: 'Not Found',
           405: 'Method Not Allowed', 409: 'Conflict', 413: 'Content Too Large', 500: 'Internal Server Error'}
CHAT_NODE = 1  # Repeaters, rooms and sensors cannot receive plain direct messages.


class HTTPError(Exception):
    def __init__(self, status, message):
        super().__init__(message)
        self.status = status


def local_authority(value):
    """Accept only loopback names, which defeats DNS rebinding."""
    return bool(re.fullmatch(r'(127\.0\.0\.1|localhost)(:[0-9]{1,5})?', value or ''))


def address_authority(value):
    """Accept IPv4 literals too. A rebinding page always carries a host name."""
    match = re.fullmatch(r'([0-9.]{7,15})(:[0-9]{1,5})?', value or '')
    try:
        return bool(match) and bool(ipaddress.IPv4Address(match[1]))
    except ValueError:
        return False


def local_peer(peer):
    try:
        address = ipaddress.ip_address(peer)
    except ValueError:
        return False
    return address.is_loopback or address.is_private or address.is_link_local


def network_address():
    """The device's address on its default network. Sends no packets."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
        try:
            probe.connect(('192.0.2.1', 9))
            return probe.getsockname()[0]
        except OSError:
            return None


class WebServer:
    wifi_host = '0.0.0.0'  # Peers are also checked in client().

    def __init__(self, ui, port=None, auth=None):
        self.ui = ui
        self.store = ui.store
        self.port = PORT if port is None else port
        self.auth = auth  # Set for Wi-Fi access, which requires pairing.
        self.server = None
        self.clients = set()
        self.sending = None
        self.gps_until = 0
        from .web_repeater import WebRepeater
        self.repeaters = WebRepeater(ui)
        from .web_settings import WebSettings
        self.settings = WebSettings(ui)
        hostname = socket.gethostname().lower().rstrip('.')
        self.hostnames = {hostname, hostname + '.local'} if re.fullmatch(r'[a-z0-9](?:[a-z0-9.-]*[a-z0-9])?', hostname) else set()
        if hostname.endswith('.local'):self.hostnames.add(hostname[:-6])
        root = Path(__file__).with_name('web_static')
        self.static = {path: ((root / name).read_bytes(), kind) for path, (name, kind) in STATIC.items()}

    async def start(self):
        try:
            self.server = await asyncio.start_server(self.client, self.wifi_host if self.auth else HOST, self.port, limit=MAX_HEADER)
        except OSError as exc:
            # The radio client must work even if the port is taken.
            log.warning('Web client unavailable: %s', exc)
            return False
        self.port = self.server.sockets[0].getsockname()[1]
        log.info('Web client on port %d (%s)', self.port, 'Wi-Fi' if self.auth else 'this device')
        return True

    async def close(self):
        if not self.server:
            return
        await self.repeaters.close()
        self.server.close()
        tasks = list(self.clients)
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        try:
            await asyncio.wait_for(self.server.wait_closed(), 2)
        except asyncio.TimeoutError:
            log.warning('Web client did not close cleanly')
        self.server = None

    async def client(self, reader, writer):
        task = asyncio.current_task()
        self.clients.add(task)
        finished = False
        try:
            peer = (writer.get_extra_info('peername') or ('',))[0]
            if len(self.clients) <= MAX_CLIENTS and local_peer(peer):
                status, kind, body, extra = await self.respond(reader)
                writer.write((f'HTTP/1.1 {status} {REASONS[status]}\r\nContent-Type: {kind}\r\n'
                              f'Content-Length: {len(body)}\r\nConnection: close\r\n{SECURITY}{extra}\r\n').encode() + body)
                await asyncio.wait_for(writer.drain(), TIMEOUT)
                finished = True
        except (asyncio.TimeoutError, OSError, asyncio.IncompleteReadError, asyncio.LimitOverrunError):
            pass
        finally:
            self.clients.discard(task)
            if finished:
                writer.close()
            else:
                writer.transport.abort()  # A stalled peer must not delay shutdown.

    async def respond(self, reader):
        try:
            async with asyncio.timeout(TIMEOUT):
                method, target, headers = await self.read_head(reader)
                host = headers.get('host')
                name = (host or '').lower().split(':')[0].rstrip('.')
                valid_name = bool(re.fullmatch(r'[a-zA-Z0-9.-]+(?::[0-9]{1,5})?', host or '')) and name in self.hostnames
                if not local_authority(host) and not (self.auth and (address_authority(host) or valid_name)):
                    raise HTTPError(403, 'Open this page by the device hostname or numeric address' if self.auth else 'Open this page through localhost')
                body = await self.read_body(reader, headers) if method == 'POST' else None
            url = urlsplit(target)
            token = cookie_token(headers.get('cookie')) if self.auth else None
            if self.auth and method == 'POST' and url.path == '/api/pair':
                token = self.auth.pair(body.get('code'))
                cookie = f'{COOKIE}={token}; Path=/; HttpOnly; SameSite=Strict; Max-Age={SESSION_SECONDS}'
                return 200, 'application/json', b'{}', f'Set-Cookie: {cookie}\r\n'
            # The page itself holds nothing private; everything under /api does.
            if self.auth and url.path not in self.static and not self.auth.valid(token):
                raise HTTPError(401, 'Pair this browser first')
            if self.auth and method == 'POST' and url.path == '/api/logout':
                self.auth.revoke(token)
                return 200, 'application/json', b'{}', f'Set-Cookie: {COOKIE}=; Path=/; HttpOnly; SameSite=Strict; Max-Age=0\r\n'
            if method == 'GET':
                if url.path in self.static:
                    data, kind = self.static[url.path]
                    return 200, kind, data, ''
                status, result = 200, self.get(url.path, parse_qs(url.query))
            elif method == 'POST':
                status, result = await self.post(url.path, body)
            else:
                raise HTTPError(405, 'Method not allowed')
        except HTTPError as exc:
            status, result = exc.status, {'error': str(exc)}
        except ValueError as exc:
            status, result = 400, {'error': str(exc)}
        except (asyncio.TimeoutError, OSError, asyncio.IncompleteReadError, asyncio.LimitOverrunError):
            raise
        except Exception:
            log.exception('Web request')
            status, result = 500, {'error': 'Request failed · see the app log'}
        return status, 'application/json', json.dumps(result).encode(), ''

    async def read_head(self, reader):
        raw = (await reader.readuntil(b'\r\n\r\n')).decode('latin-1')
        lines = raw.split('\r\n')
        parts = lines[0].split(' ')
        if len(parts) != 3:
            raise HTTPError(400, 'Malformed request')
        headers = {}
        for line in lines[1:]:
            name, separator, value = line.partition(':')
            if separator:
                headers[name.strip().lower()] = value.strip()
        return parts[0], parts[1], headers

    async def read_body(self, reader, headers):
        # A cross-site page can neither send JSON nor forge Origin without a
        # CORS preflight, which this server never grants.
        if headers.get('content-type', '').split(';')[0].strip().lower() != 'application/json':
            raise HTTPError(400, 'JSON required')
        origin = headers.get('origin')
        if origin is not None and origin != 'http://' + headers['host']:
            raise HTTPError(403, 'Cross-site request refused')
        length = headers.get('content-length', '')
        if not re.fullmatch('[0-9]{1,9}', length):
            raise HTTPError(400, 'Content-Length required')
        if int(length) > MAX_BODY:
            raise HTTPError(413, 'Request too large')
        raw = await reader.readexactly(int(length))
        try:
            body = json.loads(raw)
        except (ValueError, RecursionError):
            raise HTTPError(400, 'Invalid JSON') from None
        if not isinstance(body, dict):
            raise HTTPError(400, 'JSON object required')
        return body

    def get(self, path, query):
        if path == '/api/settings':return self.settings.snapshot()
        if path == '/api/state':
            return self.state(query.get('chat', [''])[0])
        if path == '/api/repeater':
            return self.repeaters.result
        if path == '/api/nodes':
            return {'nodes': self.nodes()}
        if path == '/api/signal':
            return self.ui.backend.signal.snapshot(self.ui.backend)
        if path == '/api/map':
            return self.map(query.get('mode',['auto'])[0])
        raise HTTPError(404, 'Not found')

    def state(self, selected):
        backend = self.ui.backend
        from .channels import channel_type
        from .message_actions import valid_route
        chats = [{'type': channel_type(c), 'id': c['id'], 'name': c['name'], 'kind': c['kind'], 'unread': c['unread'],
                  'muted': bool(c['muted']), 'preview': c['preview'], 'timestamp': c['timestamp']}
                 for c in self.store.chats()]
        rows=self.store.history(selected) if selected else []
        history = [{k: m[k] for k in ('id', 'sender', 'text', 'timestamp', 'status', 'heard_hops')}
                   for m in rows]
        routes={m['id']:m.get('route') for m in rows}
        for message in history:
            message['outgoing'] = message['status'] != 'received'
            raw=routes.get(message['id'])
            route=json.loads(raw) if raw and valid_route(raw) else None
            message['hops']=(message['heard_hops'] if message['outgoing'] else
                len(route['hops']) if route and route['kind']=='flood' else None)
            if message['outgoing'] and message['sender']=='You':message['sender']=self.ui.local_name()
        name = self.ui.local_name()
        return {'name': name, 'paired': bool(self.auth), 'online': bool(backend.engine and backend.engine.is_running),
                'radio': backend.state, 'error': backend.error, 'chats': chats, 'history': history,
                'limit': 16 if backend.region == 'JP' else 150, 'prefix': len((name + ': ').encode())}

    def nodes(self):
        fields = ('public_key', 'name', 'adv_type', 'map_heard_at', 'map_rssi', 'map_snr')
        exists=self.store.db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='repeater_passwords'").fetchone()
        saved={r[0] for r in self.store.db.execute('SELECT public_key FROM repeater_passwords')} if exists else set()
        return [{**{k:n.get(k) for k in fields},'saved_password':n.get('public_key') in saved} for n in self.ui.nodes()]

    def map(self,mode='auto'):
        if mode not in ('auto','gps','manual'):raise ValueError('Unknown map centre mode')
        centre, source = self.ui.map_ui.centre()
        gps=getattr(self.ui,'gps',None)
        if mode=='gps':
            fix=gps.fresh() if gps else None
            centre=(fix.latitude,fix.longitude) if fix else None
            source='Device GPS' if fix else ('Device GPS · '+gps.status if gps else 'Device GPS unavailable')
        elif mode=='manual':
            from .map_ui import manual_position
            centre=manual_position(self.store.get('map_position',''));source='Manual'
        # Ages and positions do not depend on the centre, so any origin will do.
        dots = self.ui.map_ui.dots(centre or (0.0, 0.0))
        nodes = []
        for dot in dots:
            node = dot['node']
            rssi = node.get('map_rssi')
            nodes.append({'key': node['public_key'], 'name': node.get('name') or node['public_key'][:8],
                          'type': node.get('adv_type'), 'lat': float(node['gps_lat']), 'lon': float(node['gps_lon']),
                          'rssi': rssi if isinstance(rssi, (int, float)) else None,
                          'age': dot['age'], 'stale': dot['stale']})
        return {'centre': centre, 'source': source, 'nodes': nodes, 'total': len(self.ui.nodes())}

    def chat(self, body):
        cid = body.get('chat')
        row = None
        if isinstance(cid, str):
            row = self.store.db.execute('SELECT * FROM chats WHERE id=?', (cid,)).fetchone()
        if not row:
            raise HTTPError(404, 'Conversation not found')
        return dict(row)

    async def post(self, path, body):
        if path == '/api/settings':return 200, await self.settings.save(body)
        if path == '/api/settings/restart':return 202, self.settings.restart(body)
        if path == '/api/repeater':
            return 202, self.repeaters.start(body)
        if path == '/api/message-dm':
            chat=self.chat(body);name,candidates=self.message_recipient(chat,body.get('message'))
            chosen=body.get('key')
            if chosen is None and len(candidates)==1:chosen=candidates[0]['key']
            if chosen is not None:
                target=next((n for n in candidates if n['key']==chosen),None)
                if not target:raise ValueError('Select one of the matching chat nodes')
                return 200, {'chat':self.store.dm(target['key'],target['name'])}
            return 200, {'name':name,'candidates':candidates}
        if path == '/api/reply':
            chat = self.chat(body)
            mid = body.get('message')
            row = self.store.db.execute('SELECT sender,status FROM messages WHERE id=? AND chat=?', (mid, chat['id'])).fetchone() if type(mid) is int else None
            if not row:raise HTTPError(404, 'Message not found')
            name = self.ui.local_name() if row['sender']=='You' and row['status']!='received' else row['sender']
            prefix = '@' + ' '.join(name.split()) + ': '
            limit = (16 if self.ui.backend.region=='JP' else 150) - (len((self.ui.local_name()+': ').encode()) if chat['kind']=='channel' else 0)
            draft = body.get('draft', '')
            if not isinstance(draft,str) or len((prefix+draft).encode())>limit:raise ValueError('Shorten your draft before replying')
            return 200, {'text': prefix+draft}
        if path == '/api/send':
            return await self.send(self.chat(body), body.get('text'))
        if path == '/api/read':
            self.store.read(self.chat(body)['id'])
            return 200, {}
        if path == '/api/join':
            name = body.get('name','')
            kind = body.get('type')
            if not isinstance(name,str):raise HTTPError(400,'Channel name required')
            if kind is None:kind='public' if name.strip().lower()=='public' else 'hashtag'
            if kind=='private':
                from .channels import join_private
                key=body.get('key')
                if not isinstance(key,str) or len(key)>96:raise ValueError('Use a 16-byte shared key in Hex or Base64')
                cid=join_private(self.store,name,key)
            elif kind=='public':cid=self.store.join_public()
            elif kind=='hashtag':cid=self.store.join(name)
            else:raise ValueError('Choose Hashtag, Private or Public')
            self.ui.backend.sync_channels()
            return 200, {'chat': cid}
        if path == '/api/leave':
            chat=self.chat(body)
            if chat['kind']!='channel':raise ValueError('Select a channel to leave')
            if body.get('confirm') is not True:raise ValueError('Confirm leaving this channel and deleting its local history')
            if self.sending or self.ui.backend.send_lock.locked():raise HTTPError(409,'Radio busy · try leaving after sending')
            self.ui.backend.leave_channel(chat['id'])
            getattr(self.ui,'drafts',{}).pop(chat['id'],None)
            if getattr(self.ui,'chat',None) and self.ui.chat['id']==chat['id']:
                self.ui.chat=None;self.ui.draft='';self.ui.screen='inbox'
                if getattr(self.ui,'message_actions',None):self.ui.message_actions.reset()
            channel_ui=getattr(self.ui,'channel_ui',None)
            if channel_ui and channel_ui.chat and channel_ui.chat['id']==chat['id']:
                channel_ui.chat=None
                if self.ui.screen=='channel_options':self.ui.screen='inbox'
            target=getattr(self.ui,'leave_target',None)
            if target and target['id']==chat['id']:self.ui.leave_target=None
            if hasattr(self.ui,'selected'):self.ui.selected=min(self.ui.selected,max(0,len(self.store.chats())-1))
            return 200, {}
        if path == '/api/map/gps':
            self.gps_until=time.monotonic()+30
            return 200, {'status':'Local GPS requested; location broadcasting unchanged'}
        if path == '/api/spot':
            label = body.get('label')
            if not isinstance(label, str):
                raise HTTPError(400, 'Spot name required')
            self.ui.backend.signal.mark(label, self.ui.backend)
            return 200, {}
        if path == '/api/position':
            text = body.get('text')
            if not isinstance(text, str) or len(text) > 50:
                raise HTTPError(400, 'Use latitude, longitude (decimal degrees)')
            from .map_ui import manual_position
            point = manual_position(text)
            self.store.set('map_position', f'{point[0]:.6f},{point[1]:.6f}' if point else '')
            return 200, {}
        if path == '/api/contact':
            key=self.ui.backend.ensure_contact(body.get('key'),body.get('name'))
            return 200, {'chat':self.store.dm(key,body['name'].strip())}
        if path == '/api/dm':
            key = body.get('key')
            node = next((n for n in self.ui.nodes() if n['public_key'] == key), None)
            if not node or node.get('adv_type') != CHAT_NODE:
                raise HTTPError(404, 'This node cannot receive direct messages')
            return 200, {'chat': self.store.dm(node['public_key'], node['name'])}
        raise HTTPError(404, 'Not found')

    def message_recipient(self, chat, mid):
        row=self.store.db.execute('SELECT sender,status FROM messages WHERE id=? AND chat=?',(mid,chat['id'])).fetchone() if type(mid) is int else None
        if not row:raise HTTPError(404,'Message not found')
        if row['status']!='received':raise ValueError('Choose an incoming message sender')
        if chat['kind']=='dm':return row['sender'],[{'key':chat['id'],'name':chat['name']}]
        # Channel names are shared-key text, not a cryptographic sender identity.
        # Exact, normalized matches only; never guess using a prefix/fuzzy match.
        def name(value):return unicodedata.normalize('NFC',value).strip()
        candidates=[];own=None
        engine=self.ui.backend.engine
        if engine and callable(getattr(engine,'get_public_key',None)):own=engine.get_public_key().hex()
        nodes={n['public_key']:n for n in self.ui.nodes()}
        for saved in self.store.db.execute("SELECT id,name FROM chats WHERE kind='dm'"):
            nodes.setdefault(saved['id'],{'public_key':saved['id'],'name':saved['name'],'adv_type':CHAT_NODE})
        for node in nodes.values():
            key=node.get('public_key')
            if (node.get('adv_type')==CHAT_NODE and isinstance(key,str) and re.fullmatch('[0-9a-fA-F]{64}',key)
                and key!=own and name(node.get('name',''))==name(row['sender'])):
                candidates.append({'key':key,'name':node.get('name') or key[:8]})
        return row['sender'],candidates

    async def send(self, chat, text):
        if not isinstance(text, str) or not text.strip():
            raise HTTPError(400, 'Message required')
        # Joiners are needed for emoji; other control characters are not typeable on the device.
        if any(unicodedata.category(c) in ('Cc', 'Cs') for c in text if c != '\n'):
            raise HTTPError(400, 'Message contains unsupported characters')
        if self.sending or self.ui.backend.send_lock.locked():
            raise HTTPError(409, 'Radio busy · try again in a moment')
        task = asyncio.create_task(self.ui.backend.send(chat, text))
        self.sending = task
        self.ui.tasks.add(task)
        task.add_done_callback(self.sent)
        # Validation fails at once; waiting longer would hold the page open for
        # a direct message's acknowledgement. Its outcome appears in history.
        await asyncio.wait({task}, timeout=.5)
        if task.done() and not task.cancelled() and task.exception():
            error = task.exception()
            if isinstance(error, ValueError):
                raise error
            raise HTTPError(500, 'Send failed · see the app log')
        return 202, {}

    def sent(self, task):
        self.sending = None
        self.ui.tasks.discard(task)
        if not task.cancelled() and task.exception():
            log.warning('Web send failed: %s', task.exception())
            self.ui.notice(str(task.exception()))


def parse_port(value):
    if not re.fullmatch('[0-9]{4,5}', value) or not 1024 <= int(value) <= 65535:
        raise ValueError('Use a port from 1024 to 65535')
    return int(value)


def web_enabled(store):
    return store.get('web_enabled', 'off') == 'on'


def web_wifi(store):
    return store.get('web_access', 'device') == 'wifi'


def web_port(store):
    try:
        return parse_port(store.get('web_port', str(PORT)))
    except ValueError:
        return PORT


class WebControl:
    """Match the running server to the saved settings."""
    def __init__(self, ui):
        self.ui = ui
        self.server = None
        self.error = ''
        self.auth = Auth(ui.store)
        self.address, self.checked = None, 0

    def status(self):
        if self.server and self.server.auth:
            if time.monotonic() - self.checked > 5 or not self.checked:
                self.address, self.checked = network_address(), time.monotonic()
            hostname = socket.gethostname().lower().rstrip('.')
            hostname = hostname if hostname.endswith('.local') else hostname + '.local'
            return f'http://{hostname}:{self.server.port}' if self.address and hostname in self.server.hostnames else (f'http://{self.address}:{self.server.port}' if self.address else 'On · waiting for a network')
        if self.server:
            return f'Running on {HOST}:{self.server.port}'
        return self.error or 'Off'

    async def apply(self):
        await self.close()
        self.error = ''
        self.auth.cancel()
        self.checked = 0
        power=getattr(self.ui,'low_power_ui',None)
        if power and power.control.active:
            self.error='Paused · low power mode';return
        if not web_enabled(self.ui.store):
            return
        port = web_port(self.ui.store)
        try:
            server = WebServer(self.ui, port, self.auth if web_wifi(self.ui.store) else None)
            if await server.start():
                self.server = server
            else:
                self.error = f'Port {port} is in use · choose another'
        except Exception:
            log.exception('Web client startup')
            self.error = 'Web interface failed · see the app log'

    async def close(self):
        server, self.server = self.server, None
        if server:
            await server.close()
