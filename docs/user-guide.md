# MeshCore Zero user guide

[← Back to the README](../README.md)

Detailed controls, setup, and recovery instructions. This guide follows the current `main` branch; check the [release notes](https://github.com/unagisan69/meshcore-zero/releases) for your installed version.

- [Everyday use](#everyday-use)
- [Message actions and routes](#message-actions-and-routes)
- [Private channels](#private-channels)
- [Message indicators](#message-indicators)
- [Map and GPS](#map-and-gps)
- [Radio settings and CAPs](#radio-settings-and-caps)
- [Browser client](#browser-client)
- [Identity import and export](#identity-import-and-export)
- [Encrypted backup and restore](#encrypted-backup-and-restore)
- [Your data](#your-data)
- [Updating and update logs](#updating-and-update-logs)
- [Troubleshooting radio conflicts](#troubleshooting-radio-conflicts)

## Everyday use

Settings opens with **Donate**, followed by **Display & sound**, **Radio & GPS**, **Identity & backups**, **Web interface**, and **Update app**. Enter opens a group or action; Esc returns to the parent group. Donate shows an offline Bitcoin QR and full public address; it does not initiate a payment. [Donation information](../README.md#support-the-project).

- **Tab** cycles through Chats, Join, Nodes, Map, and Settings and immediately displays each page. **Enter** acts on the visible page.
- **Up/Down** selects a conversation or scrolls chat history. Use the keyboard's
  Fn arrow combinations where necessary.
- Outside focused text fields, launcher-style **F=Up, X=Down, Z=Left, C=Right**
  works across lists, menus, selectors, map controls and confirmations. Fn arrows
  continue to work. Uppercase letters work too. In focused text fields, the
  letters type normally; use Fn arrows where needed. Chat's message composer
  always keeps letter entry. On Join, focus the name/key field before typing
  (Enter or Down from Type); the Type selector and Join button use navigation.
- Type in a conversation and press **Enter** to send.
- **Escape** goes back through menus; from Chats, it exits to the launcher.
- **Join** lets you choose **Hashtag**, **Private**, or **Public**. Use **Left/Right**
  on Type and **Up/Down** between fields. Hashtag is selected every time Join
  opens, with any hashtag-name draft preserved. Hashtag names start with `#`; an extra
  leading `#` is harmless. For Private, enter a local name and the shared key,
  then select **Join private**. For Public, select **Join / open Public**.
- In **Chats**, highlight a channel and press **Backspace** for **Channel options**: mute/unmute notifications, Scope, clear history, or leave. Confirm **Leave** to remove that channel and its saved messages from this device; **Cancel** is selected by default. Muted channels keep receiving messages and unread counts, without chimes or notification toasts. Clearing history keeps the channel joined. Direct messages are unaffected. To rejoin Public, open **Join**, select **Public** with Left/Right on Type, then choose **Join / open Public**.
- **Nodes** lists discovered nodes. Select a chat node and press Enter to start
  a direct message. Repeaters and room servers remain visible in the list.
- Select a **Repeater** and press **Enter**, then confirm **Request Status** and enter its password. The password is masked. After entry, choose whether to save it (**No** is selected by default). A successful status request saves it encrypted on this device if you choose **Yes**; future requests reuse it for that repeater. Press **Backspace** on the repeater confirmation or status screen to forget it. Status shows battery voltage and an approximate single-cell Li-ion percentage, uptime, noise floor, last SNR and the repeater's UTC clock. Unsupported clock queries show **Unavailable**; other battery types may not have a meaningful percentage.
- Nodes with saved passwords appear first in **Nodes**. After a successful status request, press **S** for repeater settings: name, owner info, flood advert interval (hours), and path hash size (bytes). Select a setting to read its current value, edit it, then explicitly choose **Apply**. Requires administrator access; guest passwords may allow status but cannot change settings. Unsupported firmware commands and unanswered requests show an error; after a timeout, read the setting again before retrying because the change may already have reached the repeater. Path hash editing requires firmware 1.14 or newer. Name changes appear in node lists after the next advert.
- After startup checks and any update decision, MeshCore sends one flood advert to introduce your node. You can also use **Settings → Radio & GPS → Announce this node**.
- **Settings** controls region, coding rate, node name, announcements, message sound, identity import/export, encrypted backup/restore, GPS broadcasting, and app updates.
- **Settings → Display & sound → Auto-dim** cycles through **30s**, **60s**, **300s**, and **Never**; the default is **30s**. Changes apply immediately, reset the idle timer, and persist across restarts and encrypted backup/restore. This controls MeshCore only and leaves system **DarkTime** unchanged. The first keypress wakes the screen without activating anything. Messages continue arriving while the screen is dark.
- New channel messages and DMs play a short chime at the system volume. System mute silences it; **Settings → Display & sound → Message sound** switches it off for MeshCore. **Settings → Display & sound → Wake on message** is **On** by default. A genuinely new incoming message wakes the screen only when that channel is open in the chat view, restores its normal brightness for 10 seconds, then dims again. Another message restarts this 10-second window; pressing a key resumes the normal Auto-dim interval. Messages do not shorten the timeout while you are actively using the screen. This remains independent of the sound switch and channel mute while actively viewing that channel. Other channels, DMs, duplicates and your own echoed messages do not wake it. Turn this option Off to keep the screen dark until a keypress.

The inbox combines channels and direct messages, with message previews and
unread counts. A **globe** marks Public, **#** marks hashtag channels, a **lock** marks private
channels, and **@** marks direct messages. Names and messages support offline color Unicode emoji.

[Back to guide contents](#meshcore-zero-user-guide)

## Message actions and routes

**Node search:** in Nodes, press **/** and type a name or public-key fragment. Search is case-insensitive, and nodes with saved passwords remain first. Press **Enter** or Down to navigate the results. **Esc** clears the search. F/X/Z/C type normally in the search field.

**Message selection:** in a channel, press **Up** (Fn arrow) to highlight the newest message. While selecting messages, F/X or Up/Down navigate older/newer messages; long messages scroll within the highlight. **Enter** opens **Reply** and **View route**. **Esc** returns to typing. Scrolling down to the newest message also returns to the composer and resumes following the latest messages. A new message resets the channel view to the bottom; an already-open action/route menu keeps its original target.

**Reply** starts an editable draft with `@Display name: ` and preserves any existing draft after it. The original message text is not quoted. Edit it before pressing Enter to send. This is compatible channel text, not a separate threaded-message protocol. Nothing is sent by choosing Reply. If the name and draft exceed the radio budget, shorten the draft first; very short regional limits may leave insufficient room for the name.

**View route** shows the first received flood path, or the first observed echo path for your own message. It supports 1-, 2-, and 3-byte hop hashes. A matching node name is a hint, marked **?**; short hashes are not authenticated identities and can collide. Unknown hashes and multiple candidates are shown explicitly. Signal measurements describe only the last radio leg. Direct packets do not carry a complete history of their route. Messages received before this feature, or without captured metadata, show **Route not saved**.

Route metadata is included in new encrypted backups. Version 0.1.35 and later can restore older backups; backups containing the new route field require 0.1.35 or later.

**Battery display:** in Settings, select **Battery display** and press Enter to switch between **Icon** and **Percentage**. The icon remains the default. An unavailable charge reading shows an unknown indicator rather than an estimated percentage.

[Back to guide contents](#meshcore-zero-user-guide)

## Private channels

Choose **Join → Type: Private**. Enter a channel name (1–32 UTF-8 bytes, without
an initial `#`) and its shared **16-byte key**: either **32 hexadecimal
characters** or **Base64** (normally 24 characters, including padding). Standard
and URL-safe Base64 are accepted. This is a channel key, not a node's private
identity key or a passphrase. Obtain it securely from the private channel's owner
or create one in a compatible MeshCore client.

The name is a local label; the shared key determines which messages the devices
can decrypt. Keys are masked on entry and cleared from the form when you leave. Shared keys
are stored in the app's private local database; keep that directory private.
Known Public/zero keys and keys derived from that name as a hashtag are rejected.
Joining a key already present opens its existing conversation without replacing
its history. Private channels support the same mute, scope, clear and leave
options as other channels. No key is shown in chat titles, logs or notifications.

Private channel configuration and messages are included in encrypted `.mczb`
backups. Restoring a backup containing private channels requires v0.1.24 or
later; older backups remain supported. Anyone with the shared channel key can
read its traffic. Public and hashtag keys are publicly known or derivable and
are not private-channel access control.

[Back to guide contents](#meshcore-zero-user-guide)

## Message indicators

Small green circles mean a matching radio echo or DM acknowledgement returned.
Muted grey circles mean no confirmation has returned yet.

A transmitted channel message can be heard by another device without any
response returning. A heard indication appears only when MeshCore receives a
matching copy of the message back over the radio. It does not confirm delivery
to every channel member. No confirmation does not mean the transmission failed.
Direct messages can receive an explicit delivery acknowledgement.

Public and hashtag channels are shared channels: anyone with the same channel
name/key can read them. Channel display names are not authenticated identities.

[Back to guide contents](#meshcore-zero-user-guide)

## Map and GPS

**Map** is a simple offline, north-up radar inspired by MeshZero's clean small-screen
layout. It uses your CAP's GPS position and the coordinates other nodes advertise.
It does not download street maps or estimate distance from signal strength.

- **Up/Down** or **+/−** zooms; **0** fits all positioned nodes.
- **Left/Right** selects a node; **Enter** shows its distance, bearing, position
  age, last advert reception and available RSSI/SNR. **Escape** returns to Map.
- **M** sets a manual fallback as `latitude, longitude` in decimal degrees.
  Clear that field to remove it. A fresh GPS fix takes priority; a lost fix is
  labelled **Last GPS** and used for up to five minutes before falling back.
- Chat nodes use blue dots, repeaters orange triangles, and room servers purple
  diamonds. The centre marker is you. Older/unknown-age positions are hollow grey;
  out-of-range nodes sit at the rim. Labels are limited to reduce overlap.
- Nodes without valid advertised coordinates remain in **Nodes**. Advert RX
  signal measurements describe the last radio leg, which may be a relay, not a
  direct link to the mapped node. Positions older than 24 hours are marked older.

MeshCore first checks **local GPSD** at `127.0.0.1:2947`. If GPSD manages the CAP receiver, MeshCore shares its GPS stream rather than opening the UART itself. The map shows **GPSD fix** or **GPSD · waiting**. There is no need to stop or disable `gpsd.socket`/`gpsd.service`. This does not install GPSD, change its configuration, or stop other apps. Only the CAP receiver's reports are used; stale cached fixes are rejected. Keep the device clock correct so report freshness can be checked.

If GPSD is not installed/reachable, MeshCore retains direct UART input when the port is available. If GPSD is reachable but explicitly reports no CAP receiver, direct UART fallback also requires a successful check that no other process owns the port. An active console or a daemon whose ownership cannot be checked remains protected. **GPS service unavailable** means neither input path could safely be opened.

Both supported CAPs provide GPS NMEA over the Zero's `/dev/serial0` UART (fallback
`/dev/ttyS0`) at 115200 baud. GPS is read while viewing Map or while broadcasting
is enabled. No receiver configuration commands are sent. The app restores the
port settings when it closes and leaves active GPS services/serial consoles
alone. GPS reception may require a clear view of the sky. If the port is busy or
no fix is available, use a manual fallback. Live GPS coordinates stay in memory;
only a position you enter manually is saved in the app database.

**Settings → Radio & GPS → GPS broadcasting** is **Off** by default. Enabling it asks for
confirmation before sharing your precise GPS position. When enabled, fresh fixes
are included in startup/manual adverts, and a location advert is sent after a
fresh fix becomes available and at most every 15 minutes thereafter, subject to
regional airtime limits. A fix must be no more than 15 seconds old. No-fix/stale GPS and
manual fallback positions are never broadcast. Turning sharing off clears the
advert location and cancels queued own-location adverts before transmission.
Map use alone does not enable sharing; GPS broadcasting continues with the
screen asleep until the app exits. Restoring a full backup also restores its
saved manual position and GPS broadcasting preference.

[Back to guide contents](#meshcore-zero-user-guide)

## Radio settings and CAPs

Both the current **Cap LoRa-1262** and the legacy **Cap LoRa868** are detected
automatically. Settings shows the detected model. The legacy CAP does not need
the newer board’s antenna-switch expander.

**Settings → Radio & GPS → Region** includes the full MeshCore community preset catalog,
including **Hungary**, Brazil, Costa Rica, Australian variants, Netherlands
(Limburg), New Zealand (Gisborne), USA (Southern California), and legacy presets.
Hungary uses **869.618 MHz / SF7 / BW62.5 / CR4/5 / 2-byte paths**.
Japan (experimental), Scotland / ScotMesh, and the legacy EU profile remain
available alongside the API list.

Presets refresh quietly from the [MeshCore configuration API](https://api.meshcore.nz/api/v1/config)
at startup when the cache is over 24 hours old. Press **R** in the Region
picker to refresh immediately. A validated local cache and bundled snapshot
keep the list available offline; a failed refresh keeps the last good list.
No account or device identity is sent to that API.

Choose a preset with Up/Down and Enter, then restart to apply it. Refreshing
only updates the list: it never retunes your radio. The selected profile is
saved as a snapshot, including its path-size default, and remains unchanged
until you select it again. Existing identities, channels, legacy settings,
and per-profile coding-rate/scope/path overrides are preserved. Full encrypted
backups include downloaded and selected profiles for offline restoration.

Presets within the CAPs’ documented **868–923 MHz** range work as before.
Nearby upper-900 MHz presets, including **USA - Southern California (927.875 MHz)**,
can be selected experimentally after a **Cancel-first warning**. The complete
occupied bandwidth must stay at or below 928 MHz; 433 MHz and more distant
bands remain blocked. Select **Use experimentally**, then restart to apply.

Acceptance is remembered for that preset’s exact RF parameters and is included
in encrypted backups. If an upstream preset changes those parameters, selecting
it again requires fresh confirmation. This bypasses MeshCore-Zero’s previous
app-side limit; it does not establish the CAP’s RF performance outside its
published range. Operation, sensitivity and output quality at these frequencies
have not been verified, so reduced efficiency or reliable operation cannot be
promised. Match your local mesh, hardware and radio rules.

**Settings → Radio & GPS → Scope / path hash** lets you override the selected preset’s region
scope and choose **1, 2 or 3 bytes** for outgoing path hashes. Enter the scope
name used by your local mesh (for example `sco` or `eng-ne`); a leading `#` is
optional. Leave the field blank for unscoped floods. Overrides are saved per
regional preset; restart the app to apply them before the startup advert.
**Reset to region preset** restores that profile’s scope and path size without
changing its frequency or coding rate. Encrypted full backups include these
settings. Existing installations keep their preset defaults until changed.

For a single channel, highlight it in Chats, press **Backspace**, and select
**Scope**. A blank channel override inherits the active region-wide scope.
The channel menu and chat header show the running radio’s scope while saved
region-wide changes await a restart. Scopes control flood routing, not channel
encryption or radio frequency. Match your local mesh; older repeaters may not
forward multi-byte paths (see the [MeshCore firmware FAQ](https://github.com/meshcore-dev/MeshCore/blob/main/docs/faq.md)).

Japan uses 920.800 MHz / SF12 / BW125 / CR4/8 at 13 dBm, with energy-based
listen-before-talk and per-packet airtime limits. Text is limited to 16 UTF-8
bytes including a channel’s sender prefix. This is experimental and does not
establish Japanese equipment certification. Use an appropriately approved setup.

See [radio profiles and CAP compatibility](radio.md) for exact settings,
Japan limitations, hardware detection, and field-test coverage. A hashtag channel
changes its shared key, not the radio frequency.

### Scotland / ScotMesh

The **Scotland · ScotMesh** preset uses the UK/EU radio settings (869.618 MHz,
BW62.5, SF8, CR4/8), 3-byte path hashes, and default flood scope **sco**.
Restart to apply it. The default scope covers channel floods and startup/manual
flood adverts; joining a channel does not select a separate scope. In **Chats → Backspace →
Scope**, enter an override such as `edi`, `gla`, `ioi`, `wls` or `eng-ne`.
Clear the field to inherit the regional default. The effective scope appears in
the chat header. An override affects future outgoing channel floods, including
Public; it does not filter incoming messages or change adverts/other channels.
See the [ScotMesh setup guide](https://wiki.scotmesh.uk/en/MeshCore/getting-started).

[Back to guide contents](#meshcore-zero-user-guide)

### Airtime and short conversations

Messages no longer have a fixed cooldown. European presets allow bursts of
short messages within a 10% rolling-hour transmit budget (360 seconds).
Accounting uses each encoded packet’s calculated LoRa airtime, including
adverts, acknowledgements and retries. The private local ledger survives
restarts and is separate from identity backups. Only an exhausted budget
blocks transmission; reception continues. Other presets have no artificial
message cooldown; Japan retains its packet, channel-sensing and 50 ms spacing
guards. Use the appropriate regional preset and comply with local radio rules.

## Low power mode

Open **Settings → Display & sound → Low power mode** for off-grid use. It is
**Off** at each launch. The warning explains that Wi-Fi, the web client, SSH and
online updates become unavailable. **Cancel** is selected by default; choose
**Enable** to proceed. LoRa continues receiving normally, messages are saved,
and message wake and existing GPS behavior remain available. Chimes are
suppressed until Low power mode ends; your saved Message sound preference is unchanged.

While the screen is dark, MeshCore skips rendering and checks its visible UI
less often; keyboard events still wake it promptly. It does not change LoRa
receive timing, transmit power, regional settings or your Auto-dim preference.

Turn Low power mode off to restore the prior Wi-Fi state, USB power policy,
audio routing and web interface.
Exiting also restores Wi-Fi; reconnecting to the network can take a few seconds.
If Wi-Fi was already off, it stays off. Saved networks, passwords and pairing
sessions are unchanged. Update app asks you to leave Low power mode first.

A small unprivileged helper exists only for the active session. It restores
Wi-Fi when the app’s control pipe closes, including after an app crash, and
then exits. A private recovery record lets the next launch retry restoration
if the helper itself was interrupted or the device lost power. There is no
permanent background service. USB autosuspend uses a similarly short-lived,
allowlisted helper for the internal `0fe6:9900` Ethernet chip only. If that chip
needs a power-policy change, the app asks for your system password once; it is
passed to sudo and never saved. Existing autosuspend policies remain unchanged.

The launcher’s audio stream is temporarily parked on a private silent sink,
allowing the physical sound card to idle. Other apps’ audio is not rerouted.
Original routing is restored when the mode ends. A device with no matching USB
chip or no active launcher stream already avoids those loads. Hot-plug remains
available; the app never unbinds USB or changes boot rules.

If the system denies Wi-Fi control, the mode
reports an error rather than asking for or saving a password. If restoration
fails, use the system Wi-Fi settings; the recovery record is retained for retry.

The mode leaves Bluetooth, GPS power and CPU policy unchanged.
Battery-life improvements depend on the system and workload; no runtime gain
is promised without measurements.

## Browser client

Wi-Fi access accepts the Cardputer’s system hostname and its `.local` name,
for example `http://cardputer.local:8470`, as well as its numeric IP address.
Use your device’s actual hostname and configured port. The device shows its
hostname URL; if your network/browser cannot resolve `.local`, use the IP address
instead. Hostname and IP browser sessions each need pairing. This uses the
system’s existing DNS/mDNS setup; it does not rename the device or install a DNS service.

The top toolbar centers **MeshCore Zero**, with the node name and plain radio
status separated by a dash underneath. The right-hand navigation group contains
**Channels**, **Nodes**,
**Signal**, **Map**, **Add Channel**, and **Sign out** (when paired). The sidebar
lists conversations, with different symbols for Public, hashtags, private
channels and DMs.

Each message has a small inline **Reply** arrow at the end of its text: it inserts `@Display name: ` before your current
draft, without quoting the original message or sending. Edit the draft and press
Send when ready; normal radio byte limits still apply.

Message sender names and muted dates/times appear above the message text. The following
hop count uses recorded incoming routes or an outgoing message’s observed echo;
it is not delivery confirmation. **— hops** means no usable route was recorded.

Use the smile button beside the message input for common reactions and radio,
travel, outdoor and weather emojis. Search by words such as “wave”, “laugh” or
“battery”. Selection inserts at the cursor or replaces selected text. Appearance
uses your browser’s native emoji font (iOS uses its Apple emoji). Emoji count
toward the radio’s UTF-8 byte limit; over-limit drafts cannot be sent.

**Settings** in the toolbar controls the node name, radio region preset, coding
rate, region scope, path-hash size, GPS broadcasting, auto-dim, message wake,
battery display and chime. Settings are shared with the physical app. Save
changes, then choose **Apply radio settings** to restart the radio briefly while
keeping the web client connected. The page shows when radio changes are pending.
GPS broadcasting requires confirmation before sharing precise location, and
experimental presets retain their warnings and CAP restrictions. Identity keys,
encrypted backup/restore, app updates, network access and low power mode remain
in the Cardputer’s Settings menu.

In **Nodes**, sort by last heard, name or node type, or filter to people,
repeaters, rooms or sensors. Repeaters with saved passwords stay first.
The mobile toolbar uses icon buttons with accessible labels.

Use **Add contact** to enter a chat node’s name and full 64-character public key.
Verify the key with the recipient. Adding a contact opens a DM but sends nothing.
A missing radio contact is restored from a known DM key before sending, without
replacing a learned route. Both devices need the other device’s identity for
ordinary encrypted DMs; a channel display name alone does not provide that key.
If a DM remains unconfirmed, check the recipient’s contacts, firmware and radio
settings; it does not prove delivery or failure.

Click an incoming message’s sender name to open a **private/direct message**.
A channel sender with exactly one discovered chat-node name match opens directly;
multiple exact matches show a public-key recipient picker. Unknown names offer
Search Nodes or public-key contact entry instead of guessing a recipient. Channel display names are not
verified identities, so check the intended contact. Clicking a sender in an
existing DM uses that conversation’s known public key even if its name changed.
Outgoing names are not links. Opening a DM never sends automatically, and each
conversation keeps its own draft. DM sends use the existing encrypted direct
message path and wait for an acknowledgement; delivery status updates in history.

**Add Channel** opens a dialog with **Hashtag** selected and `#` prefilled.
Extra leading hashtags are normalized. **Private** takes a channel name and a
masked 16-byte shared key in 32-character Hex or Base64, matching the native
app. **Public** joins or opens the shared Public channel. Secret input is cleared
on submission, channel-type changes, cancellation and sign-out; keys are never
returned in the conversation API.

Open a channel and select **Leave channel**. The confirmation defaults to
**Cancel** and explains that leaving removes its saved history on this device.
Other channels remain joined. The app refuses to leave while a send is active;
DMs do not show this action.

The desktop map uses a wider landscape canvas; narrow screens retain a square
map. Zoom, panning and node selection use the same geographic scale.

On **Map**, choose **Use device GPS** to center on a fresh fix from the
Cardputer’s onboard/CAP receiver through GPSD or UART. This does not use your
phone/browser’s location and does not turn on GPS broadcasting. If there is no
fresh fix, the page says it is waiting rather than using an old fix as current.
While selected, the visible map renews a short local GPS-reading lease; it expires
about 30 seconds after the last request if the page closes or leaves Map.
Manual coordinates remain available and are not overwritten by GPS centering.

In **Nodes**, select a **Repeater** to request status with its password or choose
**Use password saved on device**. Passwords are never returned to the browser or
saved by this form. Successful status displays battery estimate/voltage, uptime,
noise floor, last SNR, clock and the decoded stats. **Fetch telemetry** explicitly
requests available sensor readings; support and permissions depend on repeater
firmware. Polling progress does not send more radio requests.

After successful status authentication, read/edit **Name**, **Owner info**,
**Flood advert interval**, or **Path hash size**. Read the setting first; Apply
asks for confirmation and shows whether the repeater confirmed the change.
Admin permission is required for changes; guest access may only allow reads.
Authentication for these actions expires after 10 minutes or when the web server
stops. A timeout can leave a write’s outcome unknown: read it again before retrying.


Open **Settings > Web interface** and turn it on. It is off by default. The same
screen sets the port (1024 to 65535, default 8470) and shows whether it is
running. Changes apply immediately and are kept across restarts.

**Over Wi-Fi:** set **Access** to Wi-Fi, accept the warning, then choose **Pair a
browser**. Browse to the address shown and enter the code. A code works once and
expires after 5 minutes or 5 wrong tries; a paired browser stays signed in for 30
days. **Sign out all browsers** removes every pairing. Traffic is plain HTTP:
anyone able to capture it could read messages or reuse a sign-in, so use it only
on a network you trust.

**This device only**, the default, runs while MeshCore is open and accepts
connections from the Cardputer only. From another computer, open an SSH tunnel
and browse to `http://localhost:8470`. The second port must match the one in
Settings:

```sh
ssh -N -L 8470:127.0.0.1:8470 YOUR_USER@CARDPUTER_IP
```

In this mode there is no login: any program on the Cardputer, or on the computer
holding the tunnel open, can read and send messages.

**Signal** charts each packet heard and compares named spots, so you can try the
device in different places. It records while MeshCore is open, keeps packet
statistics but no contents, and clears when the app closes. **Map** plots nodes
that share a location without contacting a map provider.

Restoring a backup turns the web interface off and removes every pairing.

[Back to guide contents](#meshcore-zero-user-guide)

## Identity import and export

Open **Settings → Identity & backups → Identity: import / export** to move an identity between MeshCore
firmware and this app. This uses the firmware's **64-byte expanded private key
(128 hexadecimal characters)**. Existing app identities are converted on export
without changing their public key. A 64-character public key or seed is not a
firmware private-key export and cannot be pasted here.

- **Import firmware key** accepts the 128-character key with masked entry.
- **Import from file** reads a plain-text key file. The default is
  `~/.local/share/meshcore-zero/identity-import.txt`; you can edit the path.
- Import previews the resulting **public key**, with **Cancel** selected by
  default. Confirming restarts the app with the new identity and keeps your
  channels, messages and saved repeater passwords. **Restore previous identity**
  lets you switch back to the last identity replaced through this menu.
- **Export firmware key** asks for confirmation, then writes
  `~/.local/share/meshcore-zero/identity-export.txt` with owner-only file access.
  It does not show the private key on screen. Exporting again replaces this file.

Paths follow your selected data directory if overridden. Keep key files and
backups private, and remove transfer files when finished. Avoid operating two
active devices with the same identity at once.

[Back to guide contents](#meshcore-zero-user-guide)

## Encrypted backup and restore

Open **Settings → Identity & backups → Backup / restore**. **Create encrypted backup** asks for a
password twice (8–128 characters) and writes a private `.mczb` file under
`~/.local/share/meshcore-zero/backups/`. It includes your identity, previous
identity backup, settings, channels and scopes/mute choices, DMs, all saved
messages, discovered nodes and saved repeater passwords. Copy the file off the
device with your preferred SSH/SFTP tool. Keep the password separately: the app
does not save it and cannot recover a forgotten password.

**Restore encrypted backup** lists local backup files, or accepts another file
path. Copy a backup onto the device first. Enter its password to validate it and
preview its public identity and conversation counts. **Cancel** is selected by
default. Restoring replaces the entire local dataset, including radio settings;
it does not merge histories. Before replacement, an encrypted `before-restore-…`
recovery backup is saved with the same password you just entered. The radio stops,
data is replaced transactionally, and the app restarts with a result screen.
Use the recovery file through the same menu to undo a successful restore.

Backup encryption uses Argon2id password derivation and XSalsa20-Poly1305
(SecretBox) authentication. Wrong passwords and damaged or unsupported files are
rejected before any local data is replaced. Files are owner-readable only.
The current backup safety limits are 16 MiB of unencrypted data and 100,000 rows
per table; larger datasets
require the manual directory backup below. `.mczb` is MeshCore Zero's full-backup
format, separate from the firmware-compatible identity import/export above.
Avoid using the same restored identity on two active devices simultaneously.

[Back to guide contents](#meshcore-zero-user-guide)

## Your data

Identity, settings, contacts, channels, and messages stay in
`~/.local/share/meshcore-zero/` (or the directory selected by `XDG_DATA_HOME`).
Back up that directory to retain your identity and history. It contains private
key material, so keep backups private. Unsent drafts are currently kept only
while the app is running.

Optional saved repeater passwords are encrypted with a device-local key in that
same directory. Back up the whole directory to retain both the passwords and
their key. They are not uploaded to GitHub or included in app packages.

[Back to guide contents](#meshcore-zero-user-guide)

## Updating and update logs

At startup, MeshCore checks GitHub for a newer stable release when the device has internet access. If one is available, **Update** is selected by default; press **Enter** to continue, or choose **Later** / press **Esc**. Offline checks are skipped quietly and do not block radio startup.

In **Settings → Update app**, check GitHub for a newer release, press Enter to
download it, then enter your device’s sudo password to install. The password is
used only for that installation and is never saved or sent to GitHub. Keep power
connected during installation; the app restarts when finished. Updates preserve
your local identity, channels, and messages. This checks GitHub releases and may
install a version newer than the app-store version.

The update screen separates downloading, verification and installation. It shows
received/total MiB and a percentage when the server provides a size, elapsed
time, and the package manager's installation progress. An activity bar is used
when a stage has no measurable percentage.

The in-app updater uses private on-disk caches for package downloads and staging
to reduce RAM use. Temporary package copies are removed when the operation ends.

If an update is slow, its stage timings and outcomes are recorded locally in
`~/.local/share/meshcore-zero/update.log` (under your selected data directory if
overridden). The log rotates after 256 KiB and keeps one previous copy. It
contains timing fields, not passwords or messages. For installer errors, inspect
`sudo tail -n 80 /var/log/meshcore-zero-update.log` over SSH.

[Back to guide contents](#meshcore-zero-user-guide)

## Troubleshooting radio conflicts

Recent **MeshZero** versions have **Run in background disabled by default**.
They stop the radio about **10 seconds after the app closes**, allowing other
apps to use the LoRa CAP and GPS. Background operation is now opt-in; having
MeshZero installed does not by itself mean it is causing a conflict. See
[MeshZero's current background-mode documentation](https://github.com/s0liton/MeshZero#running-in-the-background).

To switch apps, close MeshZero, wait about 10 seconds for it to release the
hardware, then open MeshCore. If you previously enabled **Setup → Run in
background**, switch it **Off** first. Older installations may retain their
existing preference, so check that setting after updating.

**MeshCore's current detection limitation:** MeshCore checks whether
`meshzero.service` is active, rather than whether its radio is actually in use.
The service can remain active even after MeshZero releases the CAP, so a warning
can still appear with background operation off. This warning does not prove the
newer MeshZero is still holding the radio. If it persists after waiting, stop the
service temporarily through SSH or the Cardputer CLI:

```sh
sudo systemctl stop meshzero.service
```

Then press **Okay** in MeshCore to check again, or **Esc** to exit. MeshCore does
not stop other services automatically. Exit MeshCore before opening MeshZero or
another radio app. You do **not** need to uninstall MeshZero for normal use.

For an older setup where you deliberately want to prevent service startup at
boot, this is optional:

```sh
sudo systemctl disable --now meshzero.service
```

This changes MeshZero's service startup, not just its background preference.
To restore it later, first exit MeshCore, then run:

```sh
sudo systemctl enable --now meshzero.service
```

Uninstalling is only necessary if you no longer want MeshZero installed. Back up
its identity/configuration first, then remove it through the app store or with
`sudo apt remove meshzero`. Removing MeshZero is not a required compatibility
step for its newer default behaviour.

If these steps do not resolve a freeze, report your MeshCore version, OS image,
CAP revision, and error log. A radio conflict is one possible cause, not a
diagnosis of every freeze. Never post your identity database or private keys in
an issue.

[Back to guide contents](#meshcore-zero-user-guide)

In the browser repeater status form, choose **Save password on this device after
successful status** to store it encrypted alongside passwords saved by the
Cardputer UI. Saving is optional and happens only after a successful reply.
Use **Forget saved password** to remove it; the password is never returned to
the browser. Wi-Fi browser access uses HTTP, so only enter passwords on a
trusted network or through an SSH tunnel.
