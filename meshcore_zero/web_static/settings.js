'use strict';
let settingsData=null,settingsDirty=false,settingsSaving=false,settingsShown='';
function settingControl(form,key,label,choices,value) {
 const group=element('div','setting-control'),caption=element('label','',label),input=element(choices?'select':'input');
 input.id='setting-'+key;input.name=key;caption.htmlFor=input.id;
 if(choices)for(const [v,text] of choices){const o=element('option','',text);o.value=v;input.append(o);}
 input.value=String(value);input.oninput=()=>{settingsDirty=true;};group.append(caption,input);form.append(group);return input;
}
async function loadSettings(force=false){
 const data=await api('/api/settings');if(view!=='settings')return;settingsData=data;
 if($('settings-state')&&!settingsDirty&&!settingsSaving)$('settings-state').textContent=data.restarting?'Applying radio settings…':data.restart_required?'Radio changes saved · apply them below':data.result||'Radio settings are active';
 const signature=JSON.stringify(Object.fromEntries(Object.entries(data).filter(([key])=>!['result','restarting','restart_required'].includes(key))));
 if($('settings-form')&&!force&&(settingsDirty||settingsSaving||signature===settingsShown))return;
 settingsShown=signature;
 settingsDirty=false;
 const form=element('form','settings-form');form.id='settings-form';
 const intro=element('p','empty','Preferences apply to the Cardputer too. Radio changes are saved first; Apply radio settings briefly pauses LoRa reception.');
 form.append(intro,element('h3','','Identity'));
 const name=settingControl(form,'name','Node name',null,data.name);name.maxLength=31;
 form.append(element('h3','','Radio & GPS'));
 const region=settingControl(form,'region','Region preset',data.options.map(p=>[p.id,p.title+(p.available?'':' · unsupported CAP')]),data.region);
 for(const option of region.options)option.disabled=!data.options.find(p=>p.id===option.value).available;
 const detail=element('p','empty');detail.id='settings-radio-detail';form.append(detail);
 const coding=settingControl(form,'coding_rate','Coding rate',[5,6,7,8].map(n=>[n,'4/'+n]),data.coding_rate);
 const scope=settingControl(form,'scope','Region scope · blank = unscoped',null,data.scope);scope.maxLength=31;
 const path=settingControl(form,'path_bytes','Path hash',[[1,'1 byte'],[2,'2 bytes'],[3,'3 bytes']],data.path_bytes);
 const gps=settingControl(form,'gps_broadcast','GPS broadcasting',[['off','Off · local only'],['on','On · share location']],data.gps_broadcast);
 function radioDetail(){const p=data.options.find(p=>p.id===region.value),r=p.radio;detail.textContent=`${(r.frequency/1e6).toFixed(3)} MHz · SF${r.spreading_factor} · BW${r.bandwidth/1000} kHz · ${r.tx_power} dBm`+(p.experimental?' · experimental':'');}
 radioDetail();region.onchange=()=>{settingsDirty=true;const p=data.options.find(p=>p.id===region.value);coding.value=String(p.radio.coding_rate);scope.value=p.scope||'';path.value=String(p.path_bytes||1);radioDetail();};
 form.append(element('h3','','Display & sound'));
 settingControl(form,'auto_dim','Auto-dim',[['30','30 seconds'],['60','60 seconds'],['300','5 minutes'],['0','Never']],data.auto_dim);
 settingControl(form,'wake_current_channel','Wake on message',[['on','On · 10 seconds'],['off','Off']],data.wake_current_channel);
 settingControl(form,'battery_display','Battery display',[['icon','Battery icon'],['percent','Percentage']],data.battery_display);
 settingControl(form,'message_sound','Message chime',[['on','On'],['off','Off']],data.message_sound);
 const actions=element('div','bar'),save=element('button','','Save settings');save.type='submit';
 const apply=element('button','plain','Apply radio settings');apply.type='button';
 apply.onclick=async()=>{if(settingsDirty){$('settings-state').textContent='Save your changes first';return;}if(!confirm('Restart the LoRa radio to apply saved settings? Reception pauses briefly.'))return;try{await api('/api/settings/restart',{confirm:true});await loadSettings();}catch(error){$('settings-state').textContent=error.message;}};
 const status=element('p');status.id='settings-state';status.setAttribute('role','status');status.textContent=data.restart_required?'Radio changes saved · apply them below':data.result||'Radio settings are active';
 actions.append(save,apply);form.append(actions,status,element('p','empty','Identity keys, encrypted backups, app updates, Wi-Fi access and low power mode remain on the device’s Settings screen.'));
 form.onsubmit=async event=>{
  event.preventDefault();if(settingsSaving)return;
  const values=Object.fromEntries(new FormData(form));values.coding_rate=Number(values.coding_rate);values.path_bytes=Number(values.path_bytes);
  const body={values},p=data.options.find(p=>p.id===values.region);
  if(values.gps_broadcast==='on'&&data.gps_broadcast!=='on'){if(!confirm('Broadcast this device’s precise GPS location over LoRa? Nearby nodes and repeaters may receive it.'))return;body.confirm_location=true;}
  if(p.experimental&&values.region!==data.region){if(!confirm(p.radio.frequency>923000000?'This preset is above the CAP’s documented 868–923 MHz band. It may fail to tune or have reduced performance. Check local requirements. Continue?':'Experimental preset: hardware certification and local suitability are not established. Continue?'))return;body.confirm_experimental=true;}
  settingsSaving=true;save.disabled=true;
  try{await api('/api/settings',body);settingsDirty=false;await loadSettings(true);await refresh();}
  catch(error){status.textContent=error.message;}finally{settingsSaving=false;save.disabled=false;}
 };
 $('content').replaceChildren(form);
}
