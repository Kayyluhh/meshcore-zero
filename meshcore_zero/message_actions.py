"""Local message selection, portable text replies, and observed route details."""
import json
import re


def valid_route(raw):
    try:
        data=json.loads(raw)
        if not isinstance(data,dict) or set(data)!={'kind','size','hops','rssi','snr'}:return False
        if data['kind'] not in ('flood','direct') or type(data['size']) is not int or data['size'] not in (1,2,3):return False
        if not isinstance(data['hops'],list) or len(data['hops'])>63:return False
        if any(not isinstance(h,str) or not re.fullmatch('[0-9a-f]{'+str(data['size']*2)+'}',h) for h in data['hops']):return False
        import math
        return all(v is None or (type(v) in (int,float) and math.isfinite(v) and a<=v<=b)
            for v,a,b in ((data['rssi'],-200,0),(data['snr'],-50,50)))
    except (ValueError,TypeError,KeyError):return False


def capture_route(packet,rssi,snr):
    import math
    def signal(value,low,high):
        return value if type(value) in (int,float) and math.isfinite(value) and low<=value<=high else None
    flood=packet.get_route_type() in (0,1)
    data={'kind':'flood' if flood else 'direct','size':packet.get_path_hash_size(),
        'hops':[h.hex() for h in packet.get_path_hashes()] if flood else [],
        'rssi':signal(rssi,-200,-1),'snr':signal(snr,-50,50)}
    raw=json.dumps(data,separators=(',',':'))
    return raw if valid_route(raw) else None


def clipped(text,limit):
    return text.encode()[:max(0,limit)].decode('utf-8','ignore')


class MessageActions:
    def __init__(self,ui):
        self.ui=ui;self.selected=None;self.target=None;self.choice=0;self.offset=0
        self._line_key=None;self._lines=[];self.latest=None
    def reset(self):self.selected=None;self.target=None;self.choice=0;self.offset=0;self.latest=None
    def render_key(self):return self.selected,self.target['id'] if self.target else None,self.choice,self.offset
    def lines(self,history):
        key=(self.ui.local_name(),tuple((m['id'],m['sender'],m['text'],m['status'],m.get('heard_at'),m.get('heard_hops')) for m in history))
        if key!=self._line_key:
            self._lines=self.ui.chat_lines(history,marked=True);self._line_key=key
        return self._lines
    def observe(self,history):
        latest=history[-1]['id'] if history else None
        if self.latest is not None and self.latest!=latest:
            self.selected=None;self.ui.scroll=0
        self.latest=latest
    def move(self,key):
        u=self.ui;history=u.store.history(u.chat['id'])
        self.observe(history)
        if not history:return
        ids=[m['id'] for m in history];flat=self.lines(history);total=len(flat)
        if self.selected not in ids:
            if key=='up':self.selected=ids[-1];u.scroll=0
            return
        index=ids.index(self.selected);positions=[i for i,(mid,_) in enumerate(flat) if mid==self.selected]
        end=total-u.scroll;start=max(0,end-7)
        if key=='up' and positions[0]<start:u.scroll+=1;return
        if key=='down' and positions[-1]>=end:u.scroll=max(0,u.scroll-1);return
        if key=='down' and index==len(ids)-1:self.selected=None;u.scroll=0;return
        index=max(0,min(len(ids)-1,index+(-1 if key=='up' else 1)))
        if key=='down' and index==len(ids)-1:self.selected=None;u.scroll=0;return
        self.selected=ids[index]
        positions=[i for i,(mid,_) in enumerate(flat) if mid==self.selected]
        end=min(end,positions[-1]+1) if key=='up' else max(end,min(total,positions[0]+7))
        u.scroll=max(0,total-max(7,end))
    def visible(self,history):
        self.observe(history)
        u=self.ui;flat=self.lines(history);total=len(flat)
        positions=[i for i,(mid,_) in enumerate(flat) if mid==self.selected]
        if self.selected is not None and not positions:self.selected=None;u.scroll=0
        u.scroll=min(u.scroll,max(0,total-7));end=total-u.scroll
        if positions and (positions[-1]<end-7 or positions[0]>=end):
            end=max(7,min(total,positions[-1]+1));u.scroll=total-end
        return flat[max(0,end-7):end]
    def open(self):
        u=self.ui
        self.target=next((m for m in u.store.history(u.chat['id']) if m['id']==self.selected),None)
        if self.target:self.choice=0;self.offset=0;u.screen='message_actions'
    def reply(self):
        u=self.ui;m=self.target
        name=u.local_name() if m['status']!='received' and m['sender']=='You' else m['sender']
        overhead=len((u.local_name()+': ').encode())
        budget=(16 if getattr(u.backend,'region',u.store.get('region','US'))=='JP' else 150)-overhead
        if budget<32:raise ValueError('Radio limit too short for a reply quote')
        name=clipped(' '.join(name.split()),24)
        excerpt=clipped(' '.join(m['text'].split()),min(36,budget-32))
        prefix=clipped('> '+name+': '+excerpt,min(72,budget-16))+' | '
        if len((prefix+u.draft).encode())>budget:raise ValueError('Shorten your draft before replying')
        u.draft=prefix+u.draft;u.drafts[u.chat['id']]=u.draft
        self.selected=None;u.scroll=0;u.screen='chat';u.notice('Reply draft · edit before sending')
    def route_lines(self):
        m=self.target
        row=self.ui.store.db.execute('SELECT * FROM messages WHERE id=?',(m.get('id'),)).fetchone()
        if row:m=dict(row)
        raw=m.get('route')
        if not raw or not valid_route(raw):
            lines=['Route not saved for this message.']
            if m.get('heard_hops') is not None:lines+=['Echo heard after '+str(m['heard_hops'])+' hop(s).','Hop hashes were not saved.']
            return lines
        route=json.loads(raw)
        if route['kind']=='direct':return ['Direct packet received.','Complete route is not carried in this packet.']
        title='Heard echo path' if m['status']!='received' else 'Received path'
        lines=[title+' · '+str(len(route['hops']))+' hop(s)',str(route['size'])+'-byte hashes · observed, not verified']
        if not route['hops']:lines+=['No repeater hops recorded.']
        nodes=self.ui.nodes()
        for i,hop in enumerate(route['hops'],1):
            matches=[n.get('name','Unknown') for n in nodes if n['public_key'].lower().startswith(hop)]
            label=matches[0]+' ?' if len(matches)==1 else str(len(matches))+' possible nodes' if matches else 'Unknown'
            lines.append(f'{i}. {hop.upper()} · {label}')
        for key,label,unit in (('rssi','Last RX',' dBm'),('snr','SNR',' dB')):
            if route[key] is not None:lines.append(label+f': {route[key]:g}'+unit)
        lines+=['Signal describes the last radio leg.']
        return lines
    async def key(self,key):
        u=self.ui
        if key=='escape':
            u.screen='message_actions' if u.screen=='message_route' else 'chat'
        elif u.screen=='message_route':
            if key in ('up','down'):self.offset=max(0,min(max(0,len(self.route_lines())-5),self.offset+(1 if key=='down' else -1)))
            elif key=='enter':u.screen='message_actions'
        elif key in ('up','down','tab'):self.choice=1-self.choice
        elif key=='enter':
            if self.choice==0:
                try:self.reply()
                except ValueError as exc:u.notice(str(exc))
            else:u.screen='message_route';self.offset=0
    def draw(self):
        from PIL import Image,ImageDraw
        from .ui import BG,TEXT,MUTED,SELECT,PANEL,ACCENT
        u=self.ui;img=Image.new('RGB',(320,170),BG);d=ImageDraw.Draw(img);u.draw_tabs(img)
        def text(x,y,s,color=TEXT,size=11,bold=False,width=300):u.text.draw(img,(x,y),s,color,size,bold,width)
        text(10,26,'Message route' if u.screen=='message_route' else 'Message actions',size=13,bold=True)
        if u.screen=='message_route':
            for i,line in enumerate(self.route_lines()[self.offset:self.offset+5]):text(10,50+i*20,line,size=10,width=300)
            text(8,157,'↑↓ scroll    Enter / Esc back',MUTED,9)
        else:
            text(10,49,self.target['sender'],ACCENT,11,True)
            text(10,66,' '.join(self.target['text'].split()),MUTED,10,width=300)
            for i,label in enumerate(('Reply','View route')):
                y=91+i*29;d.rounded_rectangle((7,y,312,y+25),4,fill=SELECT if self.choice==i else PANEL)
                text(14,y+5,label,ACCENT if self.choice==i else TEXT,11)
            text(8,157,'↑↓ select    Enter open    Esc chat',MUTED,9)
        u.draw_notice(img);return img
