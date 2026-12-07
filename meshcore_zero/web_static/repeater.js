'use strict';
let repeater = null, repeaterPending = false;
const repeaterFields = [
  ['Name', 31, 'Up to 31 UTF-8 bytes'],
  ['Owner info', 80, 'Up to 80 UTF-8 bytes; | starts a new line'],
  ['Flood advert interval', 3, '0 (off) or 3–168 hours'],
  ['Path hash size', 1, '1, 2 or 3 bytes; firmware 1.14+'],
];
function openRepeater(node) {
  leaveView(); view = 'repeater'; repeater = node;
  $('compose').hidden = true; $('title').textContent = node.name || node.public_key.slice(0, 8);
  if (state) draw();
  const back = element('button', 'plain', '‹ Nodes'); back.onclick = () => {
    leaveView(); view = 'nodes'; $('title').textContent = 'Nodes'; loadNodes();
  };
  const password = element('input'); password.type = 'password'; password.autocomplete = 'off';
  password.placeholder = 'Repeater password'; password.setAttribute('aria-label', 'Repeater password');
  const saved = element('input'); saved.id='repeater-use-saved'; saved.type = 'checkbox'; saved.checked = !!node.saved_password; saved.disabled = !node.saved_password;
  const save = element('input'); save.id='repeater-save'; save.type = 'checkbox';
  const saveLabel = element('label', '', 'Save password on this device after successful status'); saveLabel.prepend(save);
  const forget = element('button','plain','Forget saved password'); forget.id='repeater-forget'; forget.type = 'button'; forget.hidden = !node.saved_password;
  forget.onclick = () => { if (confirm('Forget the password saved for this repeater?')) requestRepeater({action:'forget',confirm:true}); };
  saved.onchange = () => { password.disabled=saved.checked; save.disabled=saved.checked; if (saved.checked) { save.checked=false; password.value=''; } };
  saved.onchange();
  const savedLabel = element('label', '', 'Use password saved on device'); savedLabel.prepend(saved);
  const status = element('button', '', 'Request status'); status.type = 'submit';
  const form = element('form', 'inline'); form.append(password, status);
  form.onsubmit = event => {
    event.preventDefault(); const secret = password.value; password.value = '';
    requestRepeater({action: 'status', password: secret, use_saved: saved.checked, save_password: save.checked && !saved.checked});
  };
  const progress = element('p'); progress.id = 'repeater-progress'; progress.setAttribute('role', 'status');
  const summary = element('div', 'tiles'); summary.id = 'repeater-summary';
  const stats = element('div'); stats.id = 'repeater-stats';
  const telemetry = element('button', 'plain', 'Fetch telemetry'); telemetry.id = 'repeater-telemetry';
  telemetry.disabled = true; telemetry.onclick = () => requestRepeater({action: 'telemetry'});
  const telemetryData = element('div'); telemetryData.id = 'repeater-telemetry-data';
  const settings = element('section'); settings.id = 'repeater-settings'; settings.hidden = true;
  settings.append(element('h3', '', 'Repeater settings'), element('p', 'empty', 'Changes require repeater admin permission. Read a setting before editing; Apply asks for confirmation.'));
  repeaterFields.forEach(([label, limit, hint], field) => {
    const row = element('form', 'inline repeater-field');
    const input = element('input'); input.id = 'repeater-field-' + field; input.maxLength = limit;
    input.setAttribute('aria-label', label); input.disabled = true;
    const read = element('button', 'plain', 'Read'); read.type = 'button';
    read.onclick = () => requestRepeater({action: 'read', field});
    const apply = element('button', '', 'Apply'); apply.type = 'submit'; apply.disabled = true;
    input.oninput = () => { apply.disabled = input.disabled; };
    row.onsubmit = event => {
      event.preventDefault();
      if (confirm('Change ' + label + ' on ' + (node.name || node.public_key.slice(0, 8)) + ' to “' + input.value + '”?'))
        requestRepeater({action: 'write', field, value: input.value, confirm: true});
    };
    const group = element('div', 'setting'); group.append(element('h3', '', label), element('p', 'empty', hint));
    row.append(input, read, apply); group.append(row); settings.append(group);
  });
  $('content').append(back, element('p', 'empty', 'Requests transmit over LoRa. Status authenticates this repeater for management; telemetry availability depends on its firmware and permissions.'), form, savedLabel, saveLabel, forget, progress, summary,
    element('h3', '', 'Status / stats'), stats, telemetry, telemetryData, settings);
}
async function requestRepeater(body) {
  if (repeaterPending || view !== 'repeater') return;
  const key = repeater.public_key;
  repeaterPending = true;
  const progress = $('repeater-progress'); progress.textContent = 'Waiting for repeater reply…';
  try {
    const started = await api('/api/repeater', {key, ...body});
    for (;;) {
      await new Promise(resolve => setTimeout(resolve, 1000));
      if (view !== 'repeater' || repeater.public_key !== key) return;
      const result = await api('/api/repeater');
      if (result.key !== key || result.job !== started.job) throw new Error('Another repeater request replaced this result');
      if (result.state === 'busy') continue;
      if (result.state === 'error') throw new Error(result.error);
      progress.textContent = 'Received ' + time(result.received_at);
      if (result.action === 'forget') {
        repeater.saved_password=false; openRepeater(repeater); break;
      }
      if (result.action === 'status') {
        if (body.save_password) { repeater.saved_password=true; $('repeater-use-saved').disabled=false; $('repeater-use-saved').checked=true; $('repeater-use-saved').onchange(); $('repeater-forget').hidden=false; progress.textContent += ' · password saved on device'; }

        $('repeater-summary').replaceChildren(...result.summary.map(([label, value]) => {
          const tile = element('div', 'tile'); tile.append(element('small', '', label), element('strong', '', value)); return tile;
        }));
        renderRepeaterData($('repeater-stats'), result.stats);
        $('repeater-telemetry').disabled = false; $('repeater-settings').hidden = false;
      } else if (result.action === 'telemetry') {
        renderRepeaterData($('repeater-telemetry-data'), result.telemetry);
      } else {
        const input = $('repeater-field-' + result.field); input.value = result.value; input.disabled = false;
        input.closest('form').querySelector('[type=submit]').disabled = false;
        if (result.action === 'write') progress.textContent = 'Repeater confirmed change · ' + time(result.received_at);
      }
      break;
    }
  } catch (error) { if (view === 'repeater' && repeater.public_key === key) progress.textContent = error.message; }
  finally { repeaterPending = false; }
}

function renderRepeaterData(container, data) {
  const table = element('table');
  function rows(value, path) {
    if (value && typeof value === 'object') {
      for (const [key, child] of Object.entries(value)) rows(child, [...path, key.replaceAll('_', ' ')]);
    } else {
      const row = element('tr'); row.append(element('th', '', path.join(' · ')), element('td', '', value == null ? 'Unavailable' : String(value))); table.append(row);
    }
  }
  rows(data, []); container.replaceChildren(table);
}
