"""Session-only low power mode. No saved password, root service or auto-enable."""
import asyncio
import logging
from pathlib import Path
import sys

log=logging.getLogger(__name__)

class LowPower:
    def __init__(self):self.process=None;self.usb_process=None;self.usb_ready=False;self.active=False;self.lock=asyncio.Lock()
    async def spawn(self, action):
        return await asyncio.create_subprocess_exec(sys.executable,str(Path(__file__).with_name('low_power_guard.py')),action,
            stdin=asyncio.subprocess.PIPE,stdout=asyncio.subprocess.PIPE,stderr=asyncio.subprocess.DEVNULL,start_new_session=True)
    async def recover(self):
        process=await self.spawn('recover')
        await process.communicate()
        if process.returncode:raise RuntimeError('Wi-Fi/audio recovery failed · check system settings')
        from .usb_power_guard import ROOT
        if (ROOT/'usb.json').exists():
            helper='/usr/share/meshcore-zero/meshcore_zero/usb_power_guard.py'
            usb=await asyncio.create_subprocess_exec('sudo','-n','--',sys.executable,'-I',helper,'recover',
                stdin=asyncio.subprocess.DEVNULL,stdout=asyncio.subprocess.DEVNULL,stderr=asyncio.subprocess.DEVNULL)
            await usb.wait()
            if usb.returncode:raise RuntimeError('USB recovery needs system password · enable low power to retry')
    def usb_permission_needed(self):
        from .usb_power_guard import chips,ROOT
        return (ROOT/'usb.json').exists() or any(p.joinpath('power/control').read_text().strip()=='on' for p in chips())
    async def start_usb(self,password):
        helper='/usr/share/meshcore-zero/meshcore_zero/usb_power_guard.py'
        if helper!='/usr/share/meshcore-zero/meshcore_zero/usb_power_guard.py':raise RuntimeError('USB permission requires the installed app')
        for path in (Path(helper),Path(sys.executable)):
            info=path.stat()
            if info.st_uid!=0 or info.st_mode&0o022:raise RuntimeError('Unsafe privileged helper')
        auth=await asyncio.create_subprocess_exec('sudo','-S','-p','','-v',
            stdin=asyncio.subprocess.PIPE,stdout=asyncio.subprocess.DEVNULL,stderr=asyncio.subprocess.DEVNULL)
        try:await asyncio.wait_for(auth.communicate((password+'\n').encode()),20)
        except BaseException:
            if auth.returncode is None:auth.kill();await auth.wait()
            raise
        password=''
        if auth.returncode:raise RuntimeError('USB permission failed · check system password')
        self.usb_process=await asyncio.create_subprocess_exec('sudo','-n','--',sys.executable,'-I',helper,'hold',
            stdin=asyncio.subprocess.PIPE,stdout=asyncio.subprocess.PIPE,stderr=asyncio.subprocess.DEVNULL,start_new_session=True)
        line=await asyncio.wait_for(self.usb_process.stdout.readline(),35)
        if line!=b'enabled\n':raise RuntimeError('USB permission failed · check system password')
        self.usb_ready=True
    async def enable(self,password=''):
        async with self.lock:
            if self.active:return
            try:
                if self.usb_permission_needed():await self.start_usb(password)
                password=''
                self.process=await self.spawn('hold')
                line=await asyncio.wait_for(self.process.stdout.readline(),35)
                if line!=b'enabled\n':raise RuntimeError('Wi-Fi control unavailable · mode not enabled')
                self.active=True
            except BaseException:
                await self._close()
                raise
    async def _close(self):
        usb_error=None
        if self.usb_process:
            if self.usb_process.stdin:self.usb_process.stdin.close()
            try:
                await asyncio.wait_for(self.usb_process.wait(),35)
                if self.usb_ready and self.usb_process.returncode:usb_error='USB restoration failed · recovery record retained'
            except asyncio.TimeoutError:usb_error='USB restoration pending'
            self.usb_process=None;self.usb_ready=False
        if self.process:
            if self.process.stdin:self.process.stdin.close()
            try:await asyncio.wait_for(self.process.wait(),35)
            except asyncio.TimeoutError:
                # Keep guard alive to finish recovery; never kill it mid-restore.
                raise RuntimeError('Wi-Fi restoration still pending · check system settings') from None
            result=self.process.returncode;self.process=None;self.active=False
            if result:
                await self.recover()  # Retry durable recovery once.
        else:self.active=False
        if usb_error:raise RuntimeError(usb_error)
    async def check(self):
        async with self.lock:
            if self.active and ((self.process and self.process.returncode is not None) or (self.usb_ready and self.usb_process and self.usb_process.returncode is not None)):
                await self._close()
                return True
        return False
    async def close(self):
        async with self.lock:await self._close()


class LowPowerUI:
    def __init__(self,ui):self.ui=ui;self.control=LowPower();self.state='confirm';self.choice=0;self.error='';self.password=''
    def open(self):self.state='confirm';self.choice=0;self.error='';self.password='';self.ui.screen='low_power'
    def revision(self):return self.state,self.choice,self.error,self.control.active,len(self.password)
    def start(self, enable):
        self.state='busy'
        async def work():
            try:
                if enable:
                    sound=getattr(self.ui,'sound',None)
                    if sound:await sound.close()
                    await self.ui.web.close()
                    try:
                        password,self.password=self.password,''
                        await self.control.enable(password)
                        password=''
                    except BaseException:
                        await self.ui.web.apply();raise
                else:
                    await self.control.close();await self.ui.web.apply()
                self.state='confirm'
                self.ui.settings_ui.focus('low_power')
                self.ui.notice('Low power on · Wi-Fi off' if enable else 'Low power off · Wi-Fi restored')
            except Exception as exc:self.error=str(exc);self.state='error'
        task=asyncio.create_task(work());self.ui.tasks.add(task);task.add_done_callback(self.ui.tasks.discard)
    async def key(self,key):
        if self.state=='busy':return
        if self.state=='password':
            if key=='escape':self.password='';self.state='confirm';return
            if key=='backspace':self.password=self.password[:-1]
            elif key=='enter':self.start(True)
            elif len(key)==1 and key.isprintable() and len(self.password)<128:self.password+=key
            return
        if key=='escape' or self.state=='error' and key=='enter':self.ui.settings_ui.focus('low_power');return
        if self.state=='error':return
        if key in ('tab','up','down','left','right'):self.choice=1-self.choice
        elif key=='enter':
            if self.choice==0:self.ui.settings_ui.focus('low_power')
            elif not self.control.active and self.control.usb_permission_needed():self.password='';self.state='password'
            else:self.start(not self.control.active)
    def draw(self):
        from PIL import Image,ImageDraw
        from .ui import BG,TEXT,MUTED,ACCENT,SELECT,PANEL
        u=self.ui;img=Image.new('RGB',(320,170),BG);d=ImageDraw.Draw(img);u.draw_tabs(img)
        def text(x,y,s,color=TEXT,size=11):u.text.draw(img,(x,y),s,color,size,width=300)
        text(10,26,'Low power mode',size=14)
        if self.state=='busy':text(10,64,'Restoring Wi-Fi…' if self.control.active else 'Turning Wi-Fi off…');return img
        if self.state=='password':
            text(10,54,'System password for USB autosuspend',MUTED,11)
            text(10,78,'•'*len(self.password)+'|',ACCENT,12)
            text(10,110,'Used once by sudo; never saved.',MUTED,10)
            text(10,145,'Enter enable   Esc cancel',MUTED,10);return img
        if self.state=='error':text(10,58,self.error,MUTED);text(10,145,'Enter / Esc back',MUTED,10);return img
        if self.control.active:
            text(10,52,'Turn low power mode off?');text(10,74,'Restore previous Wi-Fi and web settings.',MUTED)
        else:
            text(10,49,'Wi-Fi will be disabled. LoRa stays active.')
            text(10,65,'USB autosuspend on; sound/chimes off.',MUTED,10)
            text(10,80,'Web client, SSH and updates unavailable.',MUTED,10)
            text(10,95,'Previous Wi-Fi / web state is restored',MUTED,10)
            text(10,110,'when you turn this off or exit the app.',MUTED,10)
        for i,(x,label) in enumerate(((8,'Cancel'),(164,'Turn off' if self.control.active else 'Enable'))):
            d.rounded_rectangle((x,125,x+148,149),4,fill=SELECT if i==self.choice else PANEL);text(x+38,130,label,ACCENT if i==self.choice else TEXT)
        text(10,156,'Arrows choose   Enter confirm   Esc cancel',MUTED,9)
        return img
