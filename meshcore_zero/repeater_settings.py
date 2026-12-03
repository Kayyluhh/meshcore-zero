"""Allowlisted remote settings, using the authenticated status session."""
import asyncio
import unicodedata

# Label, firmware setting, input limit and guidance. No arbitrary CLI input.
FIELDS = (
    ('Name', 'name', 31, 'Up to 31 UTF-8 bytes; adverts may truncate to 23.'),
    ('Owner info', 'owner.info', 80, 'Up to 80 UTF-8 bytes. | starts a new line.'),
    ('Flood advert interval', 'flood.advert.interval', 3, 'Hours: 3–168, or 0 to disable.'),
    ('Path hash size', 'path.hash.mode', 1, '1, 2 or 3 bytes. Requires firmware 1.14+.'),
)


def validate(index, value):
    value = value.strip()
    label, setting, limit, _ = FIELDS[index]
    if not value or len(value.encode()) > limit or any(unicodedata.category(c) in ('Cc','Cs') for c in value):
        raise ValueError(f'{label}: invalid value or too long')
    if index == 2 and (not value.isascii() or not value.isdigit() or int(value) not in (0, *range(3, 169))):
        raise ValueError('Enter 0 or 3–168 hours')
    if index == 3 and value not in ('1', '2', '3'):
        raise ValueError('Enter 1, 2 or 3 bytes')
    return str(int(value) - 1) if index == 3 else value


async def command(backend, public_key, index, value=None):
    if not backend or not backend.engine or not backend.engine.is_running:
        raise ValueError('Radio offline')
    setting = FIELDS[index][1]
    wire = None if value is None else validate(index, value)
    async with backend.send_lock:
        result = await backend.engine.send_repeater_command(bytes.fromhex(public_key),
            ('get ' + setting) if wire is None else ('set ' + setting + ' ' + wire))
    reply = str(result.get('response') or '').strip()
    if not result.get('success'):
        raise ValueError('No reply · outcome unknown; request status / retry')
    if wire is not None:
        if reply != 'OK' and not reply.startswith('OK -'):
            raise ValueError(reply[:100] or 'Change not confirmed')
        return value.strip()
    if reply != '>' and not reply.startswith('> '):
        raise ValueError(reply[:100] or 'Setting unavailable; request status again')
    value = reply[2:].strip()
    if index == 3:
        if value not in ('0', '1', '2'):raise ValueError('Unsupported path hash mode')
        value = str(int(value) + 1)
    return value


class RepeaterSettings:
    def __init__(self, ui):
        self.ui = ui
        self.state = 'menu'
        self.selected = 0
        self.input = self.error = ''
        self.choice = 1
        self.task = None

    def open(self):
        self.state = 'menu'; self.selected = 0; self.input = self.error = ''
        self.ui.screen = 'repeater_settings'

    def render_key(self):return self.state, self.selected, self.input, self.error, self.choice

    def start(self, save=False):
        self.state = 'busy'
        async def work():
            try:
                value = await command(self.ui.backend, self.ui.repeater['public_key'], self.selected,
                    self.input if save else None)
                if save:
                    self.state = 'menu'; self.ui.notice('Repeater confirmed change')
                else:self.input = value; self.state = 'edit'
            except Exception as exc:
                self.error = str(exc); self.state = 'error'
        self.task = asyncio.create_task(work())
        self.ui.tasks.add(self.task); self.task.add_done_callback(self.ui.tasks.discard)

    async def key(self, key):
        if key == 'escape':
            if self.state == 'busy':
                self.ui.notice('Waiting for reply; Esc is available when complete')
            elif self.state == 'menu':self.ui.screen = 'repeater'
            else:self.state = 'menu'; self.input = ''
        elif self.state == 'menu':
            if key in ('up', 'down'):self.selected = max(0, min(len(FIELDS)-1, self.selected + (1 if key=='down' else -1)))
            elif key == 'enter':self.start()
        elif self.state == 'edit':
            if key == 'backspace':self.input = self.input[:-1]
            elif key == 'enter':
                try:validate(self.selected, self.input)
                except ValueError as exc:self.ui.notice(str(exc))
                else:self.state = 'confirm'; self.choice = 1
            elif len(key)==1 and key.isprintable() and len((self.input+key).encode()) <= FIELDS[self.selected][2]:self.input += key
        elif self.state == 'confirm':
            if key in ('tab','left','right','up','down'):self.choice = 1-self.choice
            elif key == 'enter':
                if self.choice == 0:self.start(save=True)
                else:self.state = 'edit'
        elif self.state == 'error' and key == 'enter':self.state = 'menu'

    def draw(self, d, text):
        from .ui import TEXT, MUTED, SELECT, PANEL, ACCENT
        text(10,25,'Repeater settings',size=13,bold=True)
        if self.state == 'menu':
            for i,(label,*_) in enumerate(FIELDS):
                y=48+i*25
                d.rounded_rectangle((7,y,312,y+23),4,fill=SELECT if i==self.selected else PANEL)
                text(13,y+4,label,size=11)
            return 'Enter read / edit    Esc status'
        text(10,48,FIELDS[self.selected][0],size=12,bold=True)
        if self.state == 'busy':
            text(10,78,'Waiting for repeater reply…',MUTED,11)
            return 'Remote request in progress'
        if self.state == 'error':
            text(10,76,self.error,MUTED,11,width=300)
            return 'Enter settings    Esc back'
        d.rounded_rectangle((8,70,311,96),4,fill=SELECT)
        text(14,76,self.input+('|' if self.state=='edit' else ''),ACCENT,11,width=290)
        if self.state == 'confirm':
            text(10,105,'Apply this change to the repeater?',MUTED,10)
            for i,(x,label) in enumerate(((10,'Apply'),(168,'Cancel'))):
                d.rounded_rectangle((x,123,x+140,147),4,fill=SELECT if i==self.choice else PANEL)
                text(x+42,128,label,ACCENT if i==self.choice else TEXT,11)
            return 'Arrows choose    Enter select'
        text(10,110,FIELDS[self.selected][3],MUTED,10,width=300)
        return 'Enter review change    Esc cancel'
