"""Grouped settings with stable action IDs and predictable return navigation."""
from PIL import Image,ImageDraw

ROOT=(('donate','Donate'),('display','Display & sound'),('radio','Radio & GPS'),
      ('identity_group','Identity & backups'),('web','Web interface'),('update','Update app'))
GROUPS={
 'display':(('auto_dim','Auto-dim'),('wake','Wake on message'),('battery','Battery display'),('sound','Message sound'),('low_power','Low power mode')),
 'radio':(('region','Region'),('coding','Coding rate'),('protocol','Scope / path hash'),('gps','GPS broadcasting'),('announce','Announce this node')),
 'identity_group':(('name','Node name'),('identity','Identity: import / export'),('backup','Backup / restore')),
}

class SettingsUI:
    def __init__(self,ui):self.ui=ui;self.group=None
    def entries(self):return GROUPS[self.group] if self.group else ROOT
    def focus(self,action):
        self.group=next((g for g,items in GROUPS.items() if any(key==action for key,_ in items)),None)
        self.ui.screen='settings';self.ui.selected=next(i for i,(key,_) in enumerate(self.entries()) if key==action)
    def reset(self):self.group=None;self.ui.selected=0
    def render_key(self):return self.group
    def label(self,key,label):
        u=self.ui
        if key=='low_power':return label+': '+('On' if u.low_power_ui.control.active else 'Off')
        if key=='auto_dim':
            from .screen_idle import auto_dim,dim_label
            return label+': '+dim_label(auto_dim(u.store))
        if key=='battery':return label+': '+('Percentage' if u.store.get('battery_display','icon')=='percent' else 'Icon')
        if key=='wake':return label+': '+u.store.get('wake_current_channel','on').title()
        if key=='sound':return label+': '+u.store.get('message_sound','on').title()
        if key=='gps':return label+': '+u.store.get('gps_broadcast','off').title()
        if key=='name':return label+': '+u.store.get('name','MeshCore Zero')
        if key=='coding':
            from .store import radio_config
            return label+': 4/'+str(radio_config(u.store)['coding_rate'])+' · restart to apply'
        if key=='region':
            from .preset_catalog import selected_profile
            return label+': '+selected_profile(u.store,u.store.get('region','US'))['title']+' · restart to apply'
        if key=='web':return label+': '+('On' if u.store.get('web_enabled','off')=='on' else 'Off')
        return label
    async def key(self,key):
        u=self.ui;items=self.entries();u.selected=max(0,min(len(items)-1,u.selected))
        if key=='tab':u.switch_tab(0)
        elif key=='escape':
            if self.group:
                group=self.group;self.group=None;u.selected=next(i for i,(k,_) in enumerate(ROOT) if k==group)
            else:u.switch_tab(0)
        elif key in ('up','down'):u.selected=max(0,min(len(items)-1,u.selected+(1 if key=='down' else -1)))
        elif key=='enter':
            action=items[u.selected][0]
            if action in GROUPS:self.group=action;u.selected=0
            elif action=='donate':u.screen='donate'
            else:await u.activate_setting(action)
    def draw(self):
        from .ui import BG,TEXT,MUTED,SELECT,PANEL,ACCENT
        u=self.ui;img=Image.new('RGB',(320,170),BG);d=ImageDraw.Draw(img);u.draw_tabs(img)
        title=next(label for key,label in ROOT if key==self.group) if self.group else 'Settings'
        u.text.draw(img,(10,24),title,TEXT,12,True,300)
        if self.group in (None,'radio'):
            status=(getattr(u.backend,'error','') or getattr(u.backend,'state','')) if u.backend else 'Preview · no radio'
            u.text.draw(img,(105,27),status,MUTED,8,width=207)
        items=self.entries();u.selected=max(0,min(len(items)-1,u.selected));start=max(0,u.selected-4)
        for i,(key,label) in enumerate(items[start:start+5],start):
            y=44+(i-start)*21;selected=i==u.selected
            d.rounded_rectangle((6,y,313,y+19),3,fill=SELECT if selected else PANEL)
            u.text.draw(img,(12,y+3),self.label(key,label),ACCENT if selected else TEXT,10,selected,294)
        if self.group=='display' and items[u.selected][0]=='wake':
            u.text.draw(img,(12,139),'New messages in the open channel only',MUTED,9,width=294)
        if len(items)>5:
            d.rectangle((316,44,318,147),fill=PANEL)
            height=round(104*5/len(items));top=44+round((104-height)*start/(len(items)-5))
            d.rectangle((316,top,318,top+height-1),fill=MUTED)
        u.text.draw(img,(8,157),'F/X select   Enter open / change   Esc back',MUTED,8,width=304)
        u.draw_notice(img);return img
