# OBS Buttons

**[⬇ Download OBS-Buttons.zip (0.0.1)](https://github.com/Habbo420/obs-buttons/releases/download/v0.0.1/OBS-Buttons.zip)**

A [Decky Loader](https://decky.xyz/) plugin for the Steam Deck. It lets you start
and stop OBS recording and streaming from the **⋯** menu in Game Mode, so you can
launch your game first and press record when you are ready.

- Start and stop recording
- Start and stop streaming
- Status and timer for each

> **Status:** early version (0.0.1). Tested against a stand-in for OBS, not yet
> with real OBS on a Steam Deck.

## Setup

### 1. Install Decky Loader

Follow the instructions at [decky.xyz](https://decky.xyz/). In short:

1. On the Deck, press **Steam**, open **Power** and choose **Switch to Desktop**.
2. Open [decky.xyz](https://decky.xyz/) in a browser and download the installer.
3. Double-click the downloaded file and follow the prompts.
4. Use the **Return to Gaming Mode** shortcut on the desktop.

The full, up-to-date steps are in the
[Decky Loader installation guide](https://github.com/SteamDeckHomebrew/decky-loader#-installation).

### 2. Turn on OBS remote control

OBS 28 or newer is needed.

1. Open OBS and go to **Tools → WebSocket Server Settings**.
2. Tick **Enable WebSocket server**, leave authentication on and click **Apply**.

You do not need to copy the password. The plugin reads it from OBS's settings on
the same device.

### 3. Install the plugin

1. On the Deck, download `OBS-Buttons.zip` from the
   [Releases page](https://github.com/Habbo420/obs-buttons/releases) into
   **Downloads**. Do not unzip it.
2. In Game Mode, press **⋯**, open the Decky tab (plug icon) and then its
   settings (gear icon).
3. Under **General**, turn on **Developer mode**.
4. Under **Developer**, choose **Install plugin from ZIP file** and pick the file.

## Using it

1. Open OBS.
2. Launch your game.
3. Press **⋯**, open Decky and choose **OBS Buttons**.
4. Tap **Start Recording** or **Start Stream**.

**Start Stream goes live immediately.** Set up your streaming account in OBS
first.

## Building

You need Linux with [Podman](https://podman.io/). The JavaScript tools run inside
a temporary container.

```bash
./build.sh
```

The result is `out/OBS-Buttons.zip`.

## Files

| File | What it does |
| --- | --- |
| `main.py` | Talks to OBS through its WebSocket server |
| `src/index.tsx` | Draws the buttons in the Decky menu |
| `plugin.json` | The plugin's name and settings for Decky |
| `build.sh` | Builds the installable zip |

## License

BSD 3-Clause, based on the
[Decky plugin template](https://github.com/SteamDeckHomebrew/decky-plugin-template).
See [LICENSE](LICENSE).
