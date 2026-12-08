"""App-local timeout with wake-key consumption; never rewrite system settings."""
import asyncio
import json
import logging
from pathlib import Path
import time

log = logging.getLogger(__name__)


AUTO_DIM=(30,60,300,0)

def auto_dim(store):
    try:value=int(store.get('auto_dim','30'))
    except (TypeError,ValueError):return 30
    return value if value in AUTO_DIM else 30

def dim_label(value):return 'Never' if value==0 else str(value)+'s'

class ScreenIdle:
    def __init__(self, config=None, backlight=None, clock=time.monotonic, timeout=None, inhibit=None):
        self.config = config or Path.home()/'.config/cardputerzero/config.json'
        self.backlight = backlight or Path('/sys/class/backlight/backlight/brightness')
        self.inhibit = inhibit or (lambda: False)
        self.inhibited = False
        self.clock = clock
        self.last_activity = clock()
        self.message_deadline = None
        self.next_refresh = 0
        self.app_timeout = timeout
        self.timeout = 30 if timeout is None else timeout
        self.brightness = 40
        self.sleeping = False
        self.owned = False
        self.failed = False
        self.lock = asyncio.Lock()

    def tick(self):
        if self.failed:
            return
        now = self.clock()
        try:
            if now >= self.next_refresh:
                try:
                    settings = json.loads(self.config.read_text())
                    timeout = int(settings.get('dark_time', 30))
                    if self.app_timeout is None and timeout >= 0:
                        self.timeout = timeout  # Zero is the launcher's Never setting.
                    saved = int(settings.get('brightness', self.brightness))
                    if saved > 0:
                        self.brightness = saved
                except (OSError, ValueError, TypeError, AttributeError):
                    pass  # A missing/temporarily replaced config uses the last value.
                self.next_refresh = now + 2
            current = int(self.backlight.read_text())
            if current > 0:
                self.brightness = current
                self.sleeping = False
                self.owned = False
            else:
                self.sleeping = True
            if self.inhibit():
                self.message_deadline = None
                self.last_activity = now
                self.inhibited = True
                if current == 0:
                    self.backlight.write_text(str(self.brightness))
                self.sleeping = self.owned = False
                return
            if self.inhibited:
                self.last_activity = now
                self.inhibited = False
            if self.message_deadline is not None and now >= self.message_deadline:
                self.backlight.write_text('0')
                self.sleeping = self.owned = True
                self.message_deadline = None
            elif not self.timeout:
                self.restore()
            elif self.message_deadline is None and not self.sleeping and now-self.last_activity >= self.timeout:
                self.backlight.write_text('0')
                self.sleeping = self.owned = True
                log.info('Display asleep after %ss; radio remains active', self.timeout)
        except (OSError, ValueError):
            log.warning('Screen timeout unavailable', exc_info=True)
            self.failed = True

    async def set_timeout(self, value):
        if value not in AUTO_DIM:raise ValueError('Invalid auto-dim interval')
        async with self.lock:
            self.app_timeout=self.timeout=value
            self.message_deadline=None
            self.last_activity=self.clock()
            await asyncio.to_thread(self.restore)

    def restore(self):
        if self.owned:
            if int(self.backlight.read_text()) == 0:
                self.backlight.write_text(str(self.brightness))
            self.sleeping = self.owned = False

    async def message(self):
        """Briefly wake a sleeping display without extending normal user activity."""
        async with self.lock:
            if not self.sleeping and self.message_deadline is None:
                return
            try:
                await asyncio.to_thread(self.backlight.write_text, str(self.brightness))
                self.sleeping = self.owned = False
                self.message_deadline = self.clock() + 10
            except OSError:
                log.warning('Could not wake display for message', exc_info=True)

    async def activity(self):
        async with self.lock:
            self.last_activity = self.clock()
            self.message_deadline = None
            if not self.sleeping:
                return False
            try:
                await asyncio.to_thread(self.backlight.write_text, str(self.brightness))
                self.sleeping = self.owned = False
                return True  # Consume the wake-up key instead of sending/activating it.
            except OSError:
                log.warning('Could not wake display', exc_info=True)
                return True

    async def run(self):
        while True:
            async with self.lock:
                await asyncio.to_thread(self.tick)
            await asyncio.sleep(.25)

    async def close(self):
        try:
            await asyncio.to_thread(self.restore)
        except (OSError, ValueError):
            log.warning('Could not restore display on exit', exc_info=True)
