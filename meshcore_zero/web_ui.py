"""On-device controls for the browser client. Changes apply immediately."""
from PIL import Image,ImageDraw
from .web import parse_port,web_enabled,web_port,web_wifi


class WebUI:
    def __init__(self,ui):self.ui=ui;self.selected=0;self.state='menu';self.input='';self.choice=0
    def open(self):self.selected=0;self.state='menu';self.input='';self.ui.screen='web'
    def settle(self):
        """Leave the pairing screen once its code is used, refused or expired."""
        auth=self.ui.web.auth
        if auth.code and (self.ui.screen!='web' or self.state!='pair'):auth.cancel()
        if self.state=='pair' and not auth.remaining():
            self.state='menu'
            if auth.outcome:self.ui.notice(auth.outcome)
    def render_key(self):
        self.settle()
        return self.selected,self.state,self.input,self.choice,self.ui.web.status(),self.ui.web.auth.code,self.ui.web.auth.remaining()
    async def key(self,key):
        u=self.ui
        self.settle()
        if self.state=='port':
            if key=='escape':self.state='menu';self.input=''
            elif key=='backspace':self.input=self.input[:-1]
            elif key=='enter':
                try:port=parse_port(self.input)
                except ValueError as exc:u.notice(str(exc));return
                u.store.set('web_port',port)
                self.state='menu';self.input=''
                await u.web.apply()
                u.notice('Web port saved' if not u.web.error else u.web.error)
            elif len(key)==1 and key in '0123456789' and len(self.input)<5:self.input+=key
            return
        if self.state=='confirm':
            if key in ('tab','left','right','up','down'):self.choice=1-self.choice
            elif key=='escape' or key=='enter' and self.choice==0:self.state='menu'
            elif key=='enter':
                self.state='menu'
                u.store.set('web_access','wifi')
                await u.web.apply()
                u.notice(u.web.status())
            return
        if self.state=='pair':
            if key in ('escape','backspace'):u.web.auth.cancel();self.state='menu'
            elif key=='tab':u.web.auth.cancel();self.state='menu';u.switch_tab(0)
            return
        if key in ('escape','backspace'):u.screen='settings';u.selected=10;return
        if key=='tab':u.switch_tab(0);return
        if key in ('up','down'):self.selected=max(0,min(4,self.selected+(1 if key=='down' else -1)))
        elif self.selected==0 and key in ('enter','left','right'):
            u.store.set('web_enabled','off' if web_enabled(u.store) else 'on')
            await u.web.apply()
            u.notice(u.web.status())
        elif self.selected==1 and key in ('enter','left','right'):
            if web_wifi(u.store):
                u.store.set('web_access','device')
                await u.web.apply()
                u.notice('Wi-Fi access off')
            else:self.state='confirm';self.choice=0
        elif key!='enter':return
        elif self.selected==2:
            if u.web.server and u.web.server.auth:u.web.auth.start();self.state='pair'
            else:u.notice('Turn on the interface and Wi-Fi access first')
        elif self.selected==3:
            u.web.auth.revoke_all();u.notice('All browsers signed out')
        elif self.selected==4:self.state='port';self.input=str(web_port(u.store))
    def draw(self):
        from .ui import BG,TEXT,MUTED,ACCENT,SELECT,PANEL
        u=self.ui;img=Image.new('RGB',(320,170),BG);d=ImageDraw.Draw(img);u.draw_tabs(img)
        def text(x,y,s,color=TEXT,size=11,bold=False):u.text.draw(img,(x,y),s,color,size,bold,width=300)
        self.settle()
        if self.state=='port':
            text(10,27,'Web interface',size=14,bold=True)
            text(10,52,'Port · 1024 to 65535',MUTED,11)
            d.rounded_rectangle((8,74,311,102),4,fill=SELECT)
            text(14,80,self.input+'|',ACCENT,12)
            hint='Enter save   Backspace edit   Esc cancel'
        elif self.state=='confirm':
            text(10,27,'Allow Wi-Fi access?',size=14,bold=True)
            text(10,51,'Paired browsers can read and send messages.',size=11)
            text(10,68,'The connection is not encrypted. Use only on',size=11)
            text(10,85,'a home network you trust, not public Wi-Fi.',size=11)
            for i,label in enumerate(('Cancel','Allow')):
                x=8+i*154;d.rounded_rectangle((x,110,x+148,134),4,fill=SELECT if i==self.choice else PANEL);text(x+12,115,label)
            hint='←→ choose   Enter confirm   Esc cancel'
        elif self.state=='pair':
            auth=u.web.auth
            text(10,27,'Pair a browser',size=14,bold=True)
            text(10,48,'Open '+u.web.status(),MUTED,11)
            code=auth.code or ''
            text(84,72,code[:3]+' '+code[3:],ACCENT,32,True)
            left=auth.remaining()
            text(10,122,f'Works once · expires in {left//60}:{left%60:02d}',MUTED,10)
            hint='Esc cancel'
        else:
            text(10,24,'Web interface',size=13,bold=True)
            text(10,42,u.web.status(),ACCENT if u.web.server else MUTED,10)
            labels=['Web interface: '+('On' if web_enabled(u.store) else 'Off'),
                'Access: '+('Wi-Fi with pairing' if web_wifi(u.store) else 'This device only (SSH tunnel)'),
                'Pair a browser',f'Sign out all browsers ({u.web.auth.count()} paired)',f'Port: {web_port(u.store)}']
            for i,label in enumerate(labels):
                y=59+i*19;d.rounded_rectangle((5,y,314,y+17),4,fill=SELECT if i==self.selected else PANEL);text(12,y+2,label,size=10)
            hint='↑↓ select   Enter change   Esc back'
        text(8,157,hint,MUTED,9);u.draw_notice(img);return img
