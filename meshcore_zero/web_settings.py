"""Allowlisted browser preferences. Never expose identity material or credentials."""
from .preset_catalog import catalog,selected_profile,select_profile,supported,experimental
from .regions import protocol_config,normalize_scope,DEFAULT_SCOPES
from .store import radio_config
from . import __version__

CHOICES={'auto_dim':('30','60','300','0'),'battery_display':('icon','percent'),
         'message_sound':('on','off'),'wake_current_channel':('on','off'),'gps_broadcast':('on','off')}

class WebSettings:
    def __init__(self,ui):self.ui=ui;self.restarting=False;self.result=''
    def snapshot(self):
        s=self.ui.store;region=s.get('region','US');scope,size=protocol_config(s)
        backend=self.ui.backend;engine=backend.engine
        live=getattr(backend,'config',None)
        pending=bool(engine and (getattr(backend,'region',region)!=region or live!=radio_config(s) or
            getattr(getattr(engine,'prefs',None),'path_hash_mode',size-1)!=size-1 or
            (engine.get_default_flood_scope()[0] if callable(getattr(engine,'get_default_flood_scope',None)) and engine.get_default_flood_scope() else '')!=scope))
        return {'version':__version__,'name':s.get('name',self.ui.local_name()),'region':region,
            'scope':scope,'path_bytes':size,'coding_rate':radio_config(s)['coding_rate'],
            'radio':radio_config(s),'options':[{  'id':p['id'],'title':p['title'],'radio':p['radio'],
                'path_bytes':int(s.get('path_bytes_'+p['id'],p['path_bytes'])),'scope':s.get('scope_'+p['id'],DEFAULT_SCOPES.get(p['id'],'')),
                'available':supported(p) or experimental(p),'experimental':experimental(p) or p['id']=='JP'}
                for p in {**catalog(s),region:selected_profile(s,region)}.values()],
            **{k:s.get(k,{'auto_dim':'30','battery_display':'icon'}.get(k,'off' if k=='gps_broadcast' else 'on')) for k in CHOICES},
            'restart_required':pending,'restarting':self.restarting,'result':self.result}
    async def save(self,body):
        s=self.ui.store;allowed={'name','region','coding_rate','scope','path_bytes',*CHOICES}
        values=body.get('values')
        if not isinstance(values,dict) or not values or set(values)-allowed:raise ValueError('Unknown or missing setting')
        if self.restarting or self.ui.backend.send_lock.locked():raise ValueError('Radio busy · try again shortly')
        if 'name' in values:
            name=values['name']
            if not isinstance(name,str) or not name.strip() or len(name.strip().encode())>31 or not name.isprintable():raise ValueError('Use a node name of 1–31 UTF-8 bytes')
        for k,choices in CHOICES.items():
            if k in values and (not isinstance(values[k],str) or values[k] not in choices):raise ValueError('Invalid '+k)
        if values.get('gps_broadcast')=='on' and s.get('gps_broadcast','off')!='on' and body.get('confirm_location') is not True:
            raise ValueError('Confirm broadcasting precise GPS location to nearby nodes and repeaters')
        region=values.get('region',s.get('region','US'));profiles=catalog(s)
        if not isinstance(region,str) or region not in profiles:raise ValueError('Unknown region')
        entry=selected_profile(s,region) if region==s.get('region','US') else profiles[region]
        if not supported(entry) and not experimental(entry):raise ValueError('This preset needs a different radio CAP')
        if 'path_bytes' in values and (type(values['path_bytes']) is not int or values['path_bytes'] not in (1,2,3)):raise ValueError('Choose 1, 2 or 3 bytes')
        if 'coding_rate' in values and (type(values['coding_rate']) is not int or values['coding_rate'] not in (5,6,7,8)):raise ValueError('Choose coding rate 4/5 to 4/8')
        if 'scope' in values:
            if not isinstance(values['scope'],str):raise ValueError('Scope must be text')
            scope=normalize_scope(values['scope'])
        if 'region' in values and region!=s.get('region','US'):
            if (experimental(entry) or region=='JP') and body.get('confirm_experimental') is not True:raise ValueError('Confirm the experimental preset warning')
            select_profile(s,entry,allow_experimental=body.get('confirm_experimental') is True)
        with s.db:
            for k,v in values.items():
                if k=='region':continue
                key={'coding_rate':'coding_rate_'+region,'path_bytes':'path_bytes_'+region,'scope':'scope_'+region}.get(k,k)
                value=scope if k=='scope' else v.strip() if k=='name' else str(v)
                s.db.execute('INSERT OR REPLACE INTO settings VALUES(?,?)',(key,value))
        engine=self.ui.backend.engine
        if engine and 'name' in values:engine.prefs.node_name=values['name'].strip()
        idle=getattr(self.ui,'screen_idle',None)
        if idle and 'auto_dim' in values:await idle.set_timeout(int(values['auto_dim']))
        self.ui.backend.update_location_policy() if callable(getattr(self.ui.backend,'update_location_policy',None)) else None
        self.result='Saved';return self.snapshot()
    def restart(self,body):
        if body.get('confirm') is not True:raise ValueError('Confirm restarting the radio')
        b=self.ui.backend
        if not b.engine or not b.engine.is_running:raise ValueError('Radio not ready · finish startup checks on the device')
        if self.restarting or b.send_lock.locked():raise ValueError('Radio busy · try again shortly')
        self.restarting=True;self.result='Applying radio settings…'
        async def work():
            try:
                async with b.send_lock:
                    await b.close();await b.start()
                self.result='Radio settings applied' if b.engine else 'Radio offline · '+b.error
            except Exception:self.result='Radio restart failed · check the device'
            finally:self.restarting=False
        import asyncio
        task=asyncio.create_task(work());self.ui.tasks.add(task);task.add_done_callback(self.ui.tasks.discard)
        return {'restarting':True}
