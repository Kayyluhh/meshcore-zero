'use strict';
const panels = {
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
