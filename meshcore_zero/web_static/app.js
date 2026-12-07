'use strict';
const $ = id => document.getElementById(id);
const drafts = {};
let state = null, selected = '', view = 'chat', busy = false, request = 0, pending = 0, shown = '', shownChat = '', shownChats = '';

function element(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;  // Mesh text is untrusted.
  return node;
}
async function api(path, body) {
  const options = body ? {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)} : {};
  const response = await fetch(path, options);
  const result = await response.json();
  if (response.status === 401) showPairing();
  if (!response.ok) throw new Error(result.error || 'Request failed');
  return result;
}
function lockPage(locked) {
  for (const part of document.querySelectorAll('aside, main')) part.inert = locked;
}
function showPairing() {
  if (!$('pair').hidden) return;
  request++;  // Ignore any refresh still in flight.
  // Leave nothing private on screen behind the pairing form.
  state = null; selected = ''; view = 'chat'; shown = shownChat = shownChats = '';
  for (const key of Object.keys(drafts)) delete drafts[key];
  $('chats').replaceChildren(); $('content').replaceChildren();
  $('text').value = $('notice').textContent = ''; $('name').textContent = 'MeshCore Zero';
  $('title').textContent = 'Choose a conversation';
  $('compose').hidden = true;
  $('pair').hidden = false;
  lockPage(true);
  $('code').focus();
}
$('pair-form').onsubmit = async event => {
  event.preventDefault();
  try {
    await api('/api/pair', {code: $('code').value.replace(/\s/g, '')});
    $('pair').hidden = true;
    lockPage(false);
    $('pair-error').textContent = '';
    refresh();
  } catch (error) { $('pair-error').textContent = error.message; }
  $('code').value = '';
};
$('logout').onclick = async () => {
  try { await api('/api/logout', {}); } catch (error) { /* Already signed out. */ }
  showPairing();
};
const time = seconds => seconds ? new Date(seconds * 1000).toLocaleString([], {dateStyle: 'short', timeStyle: 'short'}) : '';
const current = () => state && state.chats.find(chat => chat.id === selected);

function drawChats() {
  const key = JSON.stringify([state.chats, selected, view]);
  if (key === shownChats) return;
  shownChats = key;
  const list = $('chats'), focused = document.activeElement && document.activeElement.dataset.chat;
  list.replaceChildren(...state.chats.map(chat => {
    const button = element('button');
    button.type = 'button';
    button.dataset.chat = chat.id;
    button.setAttribute('aria-current', String(view === 'chat' && chat.id === selected));
    button.append(element('strong', '', chat.name));
    if (chat.unread) button.append(element('span', 'unread', String(chat.unread)));
    button.append(element('small', '', chat.preview || (chat.kind === 'dm' ? 'Direct message' : 'Channel')));
    button.onclick = () => open(chat.id);
    return button;
  }));
  const again = focused && [...list.children].find(button => button.dataset.chat === focused);
  if (again) again.focus();
}
function drawMessages() {
  const key = JSON.stringify(state.history);
  if (key === shown && selected === shownChat) return;
  const box = $('content');
  const bottom = selected !== shownChat || box.scrollHeight - box.scrollTop - box.clientHeight < 60;
  shown = key; shownChat = selected;
  box.replaceChildren(...state.history.map(message => {
    const bubble = element('div', message.outgoing ? 'message out' : 'message');
    const bad = ['failed', 'unconfirmed', 'interrupted'].includes(message.status);
    let detail = message.sender + ' · ' + time(message.timestamp);
    if (message.outgoing) detail += ' · ' + message.status;
    if (message.heard_hops !== null) detail += ' · repeated';
    bubble.append(element('small', bad ? 'bad' : '', detail), element('p', '', message.text));
    const reply = element('button', 'reply plain', 'Reply');
    reply.type = 'button';
    reply.onclick = async () => {
      const chat = selected, draft = $('text').value;
      try {
        const result = await api('/api/reply', {chat, message: message.id, draft});
        if (selected === chat && view === 'chat' && $('text').value === draft) {
          $('text').value = result.text; drafts[chat] = result.text;
          drawCount(); $('text').focus();
        }
      } catch (error) { $('notice').textContent = error.message; }
    };
    bubble.append(reply);
    return bubble;
  }));
  if (!state.history.length) box.append(element('p', 'empty', 'No messages yet.'));
  if (bottom) box.scrollTop = box.scrollHeight;
}
function drawCount() {
  const chat = current();
  if (!chat) return;
  const left = state.limit - (chat.kind === 'channel' ? state.prefix : 0) - new TextEncoder().encode($('text').value).length;
  $('count').textContent = String(left);
  $('count').className = left < 0 ? 'over' : '';
  $('send').disabled = busy || !state.online || left < 0 || !$('text').value.trim();
}
function draw() {
  $('name').textContent = state.name;
  $('logout').hidden = !state.paired;
  $('radio').textContent = state.online ? state.radio : (state.error || state.radio);
  $('radio').className = state.online ? '' : 'off';
  drawChats();
  for (const button of document.querySelectorAll('#views button')) button.setAttribute('aria-pressed', String(button.dataset.view === view));
  if (view !== 'chat') return;
  const chat = current();
  $('compose').hidden = !chat;
  if (chat) { $('title').textContent = chat.name; drawMessages(); drawCount(); }
  else if (selected) { $('title').textContent = 'Conversation removed'; $('content').replaceChildren(); }
}
async function refresh() {
  const mine = ++request;
  pending++;
  try {
    const next = await api('/api/state?chat=' + encodeURIComponent(selected));
    if (mine !== request) return;
    state = next;
    draw();
    const chat = current();
    if (chat && chat.unread && view === 'chat' && !document.hidden && document.hasFocus())
      await api('/api/read', {chat: chat.id});
  } catch (error) {
    if (mine !== request) return;
    $('radio').textContent = $('pair').hidden ? 'Disconnected · is MeshCore open?' : 'Not paired';
    $('radio').className = 'off';
    $('send').disabled = true;
    if (state) state.online = false;
  } finally { pending--; }
}
function leaveView() {
  drafts[selected] = $('text').value;
  $('notice').textContent = '';
  shownChat = '';
  $('content').replaceChildren();
  document.body.classList.add('open');
}
function open(id) {
  leaveView();
  selected = id; view = 'chat';
  $('text').value = drafts[id] || '';
  refresh();
}
async function loadNodes() {
  const {nodes} = await api('/api/nodes');
  if (view !== 'nodes') return;
  if (!$('node-list')) {
    const search = element('input'), list = element('div');
    search.id = 'node-search'; search.placeholder = 'Search nodes'; search.setAttribute('aria-label', 'Search nodes');
    list.id = 'node-list';
    search.oninput = () => filterNodes();
    $('content').replaceChildren(search, list);
  }
  nodes.sort((a, b) => (b.map_heard_at || 0) - (a.map_heard_at || 0));
  const key = JSON.stringify(nodes);
  if (key === $('node-list').dataset.key) return;
  $('node-list').dataset.key = key;
  $('node-list').replaceChildren(...nodes.map(node => {
    const button = element('button', 'node');
    button.type = 'button';
    button.disabled = ![1, 2].includes(node.adv_type);
    const kind = {2: 'Repeater', 3: 'Room', 4: 'Sensor'}[node.adv_type] || '';
    const signal = node.map_rssi != null ? Math.round(node.map_rssi) + ' dBm' : '';
    button.append(element('strong', '', node.name || node.public_key.slice(0, 8)), element('small', '', [kind, signal].filter(Boolean).join(' · ')),
      element('small', '', node.map_heard_at ? 'Heard ' + time(node.map_heard_at) : node.public_key.slice(0, 16)));
    button.onclick = async () => {
      if (node.adv_type === 2) { openRepeater(node); return; }
      try { open((await api('/api/dm', {key: node.public_key})).chat); }
      catch (error) { $('notice').textContent = error.message; }
    };
    return button;
  }));
  if (!nodes.length) $('node-list').append(element('p', 'empty', 'No nodes heard yet.'));
  filterNodes();
}
function filterNodes() {
  const wanted = $('node-search').value.trim().toLowerCase();
  for (const row of $('node-list').querySelectorAll('.node')) row.hidden = !row.textContent.toLowerCase().includes(wanted);
}
$('back').onclick = () => document.body.classList.remove('open');
$('text').oninput = drawCount;
$('text').onkeydown = event => {
  if (event.key === 'Enter' && !event.shiftKey && !event.isComposing) { event.preventDefault(); $('compose').requestSubmit(); }
};
$('compose').onsubmit = async event => {
  event.preventDefault();
  if ($('send').disabled) return;
  const chat = selected, text = $('text').value;
  busy = true; $('notice').textContent = ''; drawCount();
  try {
    await api('/api/send', {chat, text});
    if (drafts[chat] === text) drafts[chat] = '';
    if (selected === chat && $('text').value === text) $('text').value = '';
  } catch (error) { $('notice').textContent = error.message; }
  busy = false;
  refresh();
};
$('join').onsubmit = async event => {
  event.preventDefault();
  try { const {chat} = await api('/api/join', {name: $('channel').value}); $('channel').value = ''; open(chat); }
  catch (error) { $('notice').textContent = error.message; document.body.classList.add('open'); }
};
document.addEventListener('visibilitychange', () => { if (!document.hidden) refresh(); });
