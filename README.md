<p align="center">
  <img src="packaging/icon.png" alt="MeshCore Zero app icon" width="96">
</p>

<h1 align="center">MeshCore for Cardputer Zero</h1>

<p align="center">
  Standalone LoRa messaging. Your keyboard, your radio, your mesh.
</p>

<p align="center">
  <a href="https://cardputer.cc/#/apps/MCZR">Get the app · MCZR</a> ·
  <a href="https://github.com/unagisan69/meshcore-zero/releases">Releases</a> ·
  <a href="docs/user-guide.md">User guide</a> ·
  <a href="https://github.com/unagisan69/meshcore-zero/issues">Get help</a> ·
  <a href="#support-the-project">Donate</a>
</p>

MeshCore turns an M5Stack Cardputer Zero and SX1262 LoRa CAP into a standalone
MeshCore client. Send channel messages and DMs without a phone, companion radio,
or internet connection.

**Jump to:** [Screenshots](#screenshots) · [Install](#install) ·
[Getting started](#getting-started) · [Controls](#controls) ·
[Features](#features) · [Help](#help) · [Donate](#support-the-project)

> **Version 1.0:** US operation has been tested. Regional presets are included,
> but field testing outside the US is still pending. This README follows `main`;
> see the [release notes](https://github.com/unagisan69/meshcore-zero/releases)
> for features available in your installed version.

## Screenshots

Current app screens rendered with fictional conversations, nodes, and locations.

| One inbox for channels and DMs | Compact conversations with emoji |
| :---: | :---: |
| ![Chats showing Public, hashtag, private and direct conversations](screenshots/inbox.png) | ![Channel conversation with inline names and radio confirmation dots](screenshots/chat.png) |
| **Offline radar map** | **Join encrypted private channels** |
| ![North-up radar with fictional positioned nodes](screenshots/map.png) | ![Private channel form with channel name and shared-key input](screenshots/join.png) |
| **Saved repeaters first** | **Remote repeater settings** |
| ![Nodes list with a saved repeater at the top](screenshots/nodes.png) | ![Repeater settings menu with name, owner info, advert interval and path hash size](screenshots/repeater-settings.png) |

### Web client

Manage conversations, choose emojis, and adjust the Cardputer’s settings from a
paired desktop or phone browser. Screenshots below use fictional data.

| Chat with searchable emoji | Radio and device settings |
| :---: | :---: |
| ![Web chat with the common emoji picker](screenshots/web-chat.jpg) | ![Web settings for presets, coding rate, scope and path hashes](screenshots/web-settings.jpg) |

<p align="center"><img src="screenshots/web-mobile.jpg" width="280" alt="Mobile web client with compact toolbar and emoji picker"></p>

[Set up browser access and pairing →](docs/user-guide.md#browser-client)

## Install

### From the Cardputer app store

1. Open **Store** on your Cardputer Zero.
2. Search for **MeshCore**, or enter share code **`MCZR`**.
3. Install it, then open **MeshCore** from APPLaunch.

[View the app-store listing →](https://cardputer.cc/#/apps/MCZR)

You’ll need a **Cardputer Zero**, either supported **SX1262 LoRa CAP** (current
Cap LoRa-1262 or legacy Cap LoRa868), a suitable antenna, and the
**Debian 13 / ARM64 image with Python 3.13 and APPLaunch**.

### From a GitHub release

SSH into **your Cardputer Zero**, then run:

```sh
mkdir -p "$HOME/.cache/meshcore-zero"
curl -fL https://github.com/unagisan69/meshcore-zero/releases/latest/download/meshcore-zero_arm64.deb \
  -o "$HOME/.cache/meshcore-zero/meshcore-zero.deb"
sudo apt install "$HOME/.cache/meshcore-zero/meshcore-zero.deb"
```

<details>
<summary>Prefer wget?</summary>

```sh
mkdir -p "$HOME/.cache/meshcore-zero"
wget -O "$HOME/.cache/meshcore-zero/meshcore-zero.deb" \
  https://github.com/unagisan69/meshcore-zero/releases/latest/download/meshcore-zero_arm64.deb
sudo apt install "$HOME/.cache/meshcore-zero/meshcore-zero.deb"
```

</details>

Open **MeshCore** from APPLaunch. Refresh or restart the launcher if its icon
hasn’t appeared. Updates preserve your identity, channels, and message history.

## Getting started

1. **Match your local mesh.** Choose **Settings → Radio & GPS → Region**, then restart to apply.
   Your radio settings must match the nodes you want to reach.
2. **Set your name** in **Settings → Identity & backups → Node name**.
3. **Join a conversation.** Open **Join** for a hashtag channel, a private channel
   with a shared key, or Public. Hashtag is the default type.
4. **Start chatting.** Select a conversation, type your message, and press
   **Enter**. For a DM, select a chat node in **Nodes**.

The app sends one flood advert after its startup checks. Public uses a globe,
hashtag channels use **#**, private channels use a lock, and DMs use **@**.

## Controls

| Key | Action |
| --- | --- |
| **Tab** | Switch immediately between Chats, Join, Nodes, Map, and Settings |
| **F / X** or **Fn arrows** | Move up / down outside text fields |
| **Z / C** or **Fn arrows** | Move left / right outside text fields |
| **Enter** | Open, select, confirm, or send a typed message |
| **Backspace** on a channel in Chats | Open channel options |
| **/** in Nodes | Search node names or public keys |
| **Up**, then **Enter** in a channel | Select a message and open Reply / View route |
| **S** on a successful repeater status page | Open repeater settings |
| **Esc** | Go back; from Chats, exit to the launcher |

The device’s top row uses the same chat, plus, people, map and gear icons as the web toolbar, with the active page highlighted. Desktop web buttons show icons alongside their labels; mobile keeps the full-width icons-only toolbar.

Letters type normally in focused text fields. **Settings → Display & sound → Auto-dim** offers **30s** (default), **60s**, **300s**, or **Never**,
independent of system DarkTime. The first keypress after display sleep wakes the
screen without activating anything. Updates keep the display awake throughout checking, downloading, verification, and password entry; your normal auto-dim interval resumes afterward.

**Settings → Display & sound → Wake on message** is **On by default**. A new
incoming message in the currently open channel wakes a dimmed display for
**10 seconds**, then it dims again. Each new message in that channel restarts
the 10-second window. Pressing a key resumes your normal Auto-dim interval;
messages do not shorten the timeout while you are actively using the screen.
Other conversations, duplicate packets, and your own echoed messages leave it
asleep. Turn this setting **Off** to keep the display dark until a keypress.

**Low power mode** is available in **Settings → Display & sound**. After a
confirmation warning, it disables Wi-Fi and pauses the web client while keeping
LoRa reception active. It also enables autosuspend for the internal USB Ethernet chip when present,
parks launcher audio, suppresses chimes, and reduces UI work while the display is dark.
USB permission may require your system password, used once and never saved.
Turn the mode off or exit MeshCore to restore the previous Wi-Fi state and
USB/audio state and normal app behavior. Wi-Fi that was already off stays off. This is a session-only
choice, off by default; it is not enabled automatically on the next launch.

[Full controls and everyday use →](docs/user-guide.md#everyday-use)

## Features

| Feature | What you can do |
| --- | --- |
| **Channels and DMs** | One inbox with message previews, unread counts, saved history, and offline color emoji |
| **Private channels** | Join with a shared Hex or Base64 key; channel keys stay masked on entry |
| **Channel options** | Mute notifications, set a scope override, clear history, or leave a channel |
| **Nodes and repeaters** | Search nodes, start DMs, prioritize saved passwords, request repeater status, and edit supported settings |
| **Map and GPS** | See advertised node positions on an offline radar; share local GPSD or use direct GPS/UART or a manual centre; optionally broadcast fresh fixes |
| **Regional presets** | Automatically detect either supported CAP; choose community presets including Scotland, Slovakia, Hungary, and experimental Japan |
| **Identity and backups** | Import/export firmware-compatible identities; create and restore password-encrypted full backups |
| **Browser client** | Searchable emoji picker; paired radio, GPS, name, display and sound settings; compact chat with inline replies, observed hops and sender-to-DM navigation; public-key contact entry, node type sorting/filtering, encrypted repeater password saving, mobile toolbar icons, channel dialogs, repeater tools, signal charts and a wide desktop map with device GPS centering; off by default |
| **Everyday convenience** | Battery icon or percentage, message chimes, adjustable auto-dim, startup update checks, and in-app update progress |

### Settings at a glance

| Menu | Includes |
| --- | --- |
| **Donate** | Optional Bitcoin donation QR and full address |
| **Display & sound** | Auto-dim, wake on message (default On, 10-second wake), low power mode, battery icon/percentage, message sound |
| **Radio & GPS** | Region, coding rate, scope/path hashes, GPS broadcasting, announcement |
| **Identity & backups** | Node name, identity import/export, encrypted backup/restore |
| **Web interface** | Optional browser access and pairing |
| **Update app** | Check, download and install a GitHub release |

### Find the details

- [Private channels](docs/user-guide.md#private-channels) and [message confirmation dots](docs/user-guide.md#message-indicators)
- [Radio presets, scopes, path hashes, and airtime](docs/user-guide.md#radio-settings-and-caps) · [CAP compatibility details](docs/radio.md)
- [Map controls and GPS broadcasting](docs/user-guide.md#map-and-gps) — broadcasting is off by default
- [Browser access and pairing](docs/user-guide.md#browser-client) — Wi-Fi mode uses plain HTTP; use a trusted network or an SSH tunnel
- [Identity transfer](docs/user-guide.md#identity-import-and-export) · [Encrypted backup and restore](docs/user-guide.md#encrypted-backup-and-restore) · [Your data](docs/user-guide.md#your-data)
- [Updating and update logs](docs/user-guide.md#updating-and-update-logs)

In channel history, new messages return the view to the bottom. Scroll down to
the newest message to resume following incoming messages. [Message actions and route details →](docs/user-guide.md#message-actions-and-routes)

A green message dot means a matching radio echo or DM acknowledgement returned.
A muted grey dot means no confirmation has returned; it does **not** necessarily
mean the message failed. Channel echoes do not confirm delivery to every member.

## Support the project

If MeshCore Zero is useful to you, optional Bitcoin donations help support its development.
Open **Settings → Donate** on the Cardputer, or scan this QR with your Bitcoin wallet.

<p align="center">
  <img src="docs/images/donate-bitcoin.png" alt="Bitcoin donation QR code" width="185">
</p>

**Bitcoin · mainnet**

```text
bc1qfza9fgyrp7pe8kule4g690mhz7gavat8chqdu5
```

Donating is optional; all app features remain available without a donation.

## Help

**App freezes or can’t use the CAP?** Exit other radio apps first. Recent MeshZero
versions disable background operation by default; you do **not** normally need
to uninstall MeshZero. If its service still triggers MeshCore’s warning, follow
[the radio-conflict troubleshooting guide](docs/user-guide.md#troubleshooting-radio-conflicts).

For a bug report, include your **app version, OS image, CAP model/revision,
steps to reproduce, and relevant error logs**. Never post your identity database,
private keys, passwords, or unredacted backups.

[Report an issue](https://github.com/unagisan69/meshcore-zero/issues) ·
[Read the changelog](CHANGELOG.md) ·
[Browse releases](https://github.com/unagisan69/meshcore-zero/releases)

The app focuses on text messaging. Attachments, room-server login, and a custom
frequency editor are not currently included.

---

Independent client using [openHop Core](https://github.com/openhop-dev/openhop_core)
and the [MeshCore protocol](https://github.com/meshcore-dev/meshcore).
[MIT license](LICENSE) · [Third-party notices](THIRD_PARTY_NOTICES.md)
