'use strict';
let leavingChat = null;
function closeChannelDialogs() {
  $('channel-key').value = ''; $('channel').value = '#'; leavingChat = null;
  $('channel-dialog').close(); $('leave-dialog').close();
  $('join-error').textContent = $('leave-error').textContent = '';
  $('leave-title').textContent = 'Leave channel?';
}
function channelTypeChanged() {
  const type = $('channel-type').value;
  $('channel-key').value = '';
  $('channel').hidden = $('channel-label').hidden = type === 'public';
  $('channel-key').hidden = $('channel-key-label').hidden = type !== 'private';
  $('channel-label').textContent = type === 'private' ? 'Channel name' : 'Hashtag name';
  $('channel').value = type === 'hashtag' ? '#' : '';
  $('channel').maxLength = type === 'private' ? 32 : 31;
  $('channel-hint').textContent = {
    hashtag:'A public topic: its key is derived from the hashtag name.',
    private:'Use the same 16-byte shared key as the other members. The key stays masked.',
    public:'The shared Public channel. Anyone on the mesh can read its messages.'
  }[type];
  $('join-submit').textContent = type === 'public' ? 'Join / open Public' : 'Join channel';
  $('join-error').textContent = '';
}
$('add-channel').onclick = () => {
  $('channel-type').value = 'hashtag'; channelTypeChanged();
  $('channel-dialog').showModal(); $('channel').focus();
};
$('channel-type').onchange = channelTypeChanged;
$('join-cancel').onclick = () => closeChannelDialogs();
$('channel-dialog').addEventListener('cancel', () => { $('channel-key').value = ''; });
$('channel-dialog').addEventListener('close', () => { $('channel-key').value = ''; });
$('channel').oninput = () => {
  if ($('channel-type').value === 'hashtag' && /^##/.test($('channel').value)) $('channel').value = '#' + $('channel').value.replace(/^#+/, '');
};
$('join').onsubmit = async event => {
  event.preventDefault(); $('join-submit').disabled = true;
  const body = {type:$('channel-type').value, name:$('channel').value};
  if (body.type === 'private') body.key = $('channel-key').value;
  $('channel-key').value = '';
  try {
    const {chat} = await api('/api/join', body);
    delete body.key; closeChannelDialogs(); open(chat);
  } catch (error) { delete body.key; $('join-error').textContent = error.message; }
  finally { $('join-submit').disabled = false; }
};
$('leave-channel').onclick = () => {
  const chat = current(); if (!chat || chat.kind !== 'channel') return;
  leavingChat = chat.id; $('leave-title').textContent = 'Leave ' + chat.name + '?';
  $('leave-error').textContent = ''; $('leave-dialog').showModal(); $('leave-cancel').focus();
};
$('leave-cancel').onclick = () => closeChannelDialogs();
$('leave-form').onsubmit = async event => {
  event.preventDefault(); const chat = leavingChat; if (!chat) return;
  $('leave-confirm').disabled = true;
  try {
    await api('/api/leave', {chat, confirm:true});
    delete drafts[chat]; closeChannelDialogs();
    if (selected === chat) { selected = ''; $('text').value = ''; shown = shownChat = ''; }
    await refresh();
  } catch (error) { $('leave-error').textContent = error.message; }
  finally { $('leave-confirm').disabled = false; }
};
