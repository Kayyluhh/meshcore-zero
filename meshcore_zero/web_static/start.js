'use strict';
const panels = {
  settings: {title:'Settings', load:loadSettings, every:3},
  nodes: {title: 'Nodes', load: loadNodes, every: 10},
  signal: {title: 'Signal', load: loadSignal, every: 1},
  map: {title: 'Map', load: loadMap, every: 5},
};
let turn = 0;
async function loadPanel() {
  const panel = panels[view];
  if (!panel) return;
  try { await panel.load(); }
  catch (error) { if (panels[view] === panel) $('notice').textContent = error.message; }
}
for (const button of document.querySelectorAll('#views button[data-view]')) button.onclick = () => {
  leaveView();
  view = button.dataset.view;
  signalShown = mapShown = '';
  if (view === 'chat') {
    document.body.classList.remove('open'); refresh(); return;
  }
  $('title').textContent = panels[view].title;
  $('compose').hidden = true;
  if (state) draw();
  loadPanel();
};
setInterval(() => {
  if (document.hidden || !$('pair').hidden) return;
  if (!pending) refresh();  // A slow link must not discard every reply.
  turn++;
  if (panels[view] && turn % panels[view].every === 0) loadPanel();
}, 2000);
refresh();

// Text labels stay available to assistive technology; narrow screens show icons.
const toolbarIcons = {
  chat:'M3 4h18v12H8l-5 4Z', nodes:'M8 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8Zm-6 10v-3a6 6 0 0 1 12 0v3m3-10a3 3 0 1 0 0-6m1 10a5 5 0 0 1 4 5',
  signal:'M3 20h2V14H3Zm5 0h2V10H8Zm5 0h2V6h-2Zm5 0h2V2h-2Z',
  map:'m2 5 6-3 8 3 6-3v17l-6 3-8-3-6 3Zm6-3v17m8-14v17',
  settings:'M12 8a4 4 0 1 0 0 8 4 4 0 0 0 0-8Zm-2-6h4l1 4 3 1 3-1 2 4-3 3v3l1 3-4 2-3-2h-3l-3 2-4-2 1-3v-3l-3-3 2-4 3 1 3-1Z',
  add:'M12 3v18M3 12h18', logout:'M9 3H3v18h6m5-15 7 6-7 6m-6-6h13'
};
for (const button of document.querySelectorAll('#views button')) {
  const key=button.dataset.view || (button.id==='add-channel'?'add':'logout');
  const label=button.textContent; const text=element('span','toolbar-label',label);
  const icon=document.createElementNS('http://www.w3.org/2000/svg','svg'); icon.setAttribute('viewBox','0 0 24 24'); icon.setAttribute('aria-hidden','true');
  const path=document.createElementNS('http://www.w3.org/2000/svg','path'); path.setAttribute('d',toolbarIcons[key]); icon.append(path);
  button.replaceChildren(icon,text); button.setAttribute('aria-label',label); button.title=label;
}
