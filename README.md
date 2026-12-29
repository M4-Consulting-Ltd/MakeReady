# <img src="docs/icon.svg" alt="" width="32" height="32" align="top"> MakeReady

Gets each printer in a [Watchtower](https://watchtower3d.com) 3D-printer farm **ready
for its next job**, so Watchtower can send it one.

"Makeready" is the commercial printing trade's word for everything done to a press
between one job and the next. (This project was called Watchtower-SetReady until
November 2026. The old repository address redirects here; the Docker image is now
published only as `makeready`.)

Watchtower runs the queue: it decides which job goes to which printer and sends it.
It can only do that once a printer has been cleared and marked ready, and has the
filament the job needs. That is the part done by a person at the machine, and the part
this project is for. It tells you, printer by printer:

- when the plate needs clearing, with a **Set Ready** button to press once it is clear
  (and **Not ready** to take that back);
- which filament to load so a waiting job can run there;
- whether the spool has enough left for the job Set Ready would pick up.

It doesn't queue, slice or dispatch anything itself.

It started as virtual Set Ready buttons, doing the job of the
[ClearCue](https://github.com/ThePrintBench/ClearCue) hardware buttons without buying or
building any. Open it on a phone, a tablet or a wall-mounted display.

With just a Watchtower API key, it shows for each printer:

- its state, progress, time left and finish time;
- a **Set Ready** button when the plate is waiting to be cleared;
- **pause**, **stop** and **resume** buttons, each with a confirmation.

Add a Watchtower username and password in Settings and it also shows:

- a camera snapshot of each printer;
- the filament loaded in each printer's slots, with a ring around the one in use, and
  what to load for the waiting jobs;
- when Watchtower is sending a printer a job, with progress;
- the layer a print is on, beside its percentage (`Printing 64% · Layer 127/312`);
- a note under a printer's name when the maker has [released newer
  firmware](#printer-firmware) than it is running;
- a **Not ready** button, to take a Set Ready back;
- a **Waiting jobs** list under the printers: what each queued job needs and which
  printer could run it, or what would have to be loaded where. A job made from a shop
  order has the order number in brackets before its name.

Those need the login because Watchtower's API key doesn't cover cameras, the queue or
loaded filament; see [Cameras and queue](#cameras-and-queue-optional).

It can also drive a small **touch screen on the front of each printer**, showing that
printer's progress and what to load next, with its own Set Ready button. The page lists
the displays, shows which are connected and can update their firmware. See
[Printer displays](#printer-displays).

![The page showing six printers with camera pictures, loaded filament and buttons, above a list of waiting jobs](docs/screenshot.png)

*Mock-up with sample data.*

It is one small Python server and one HTML page, with no dependencies. Not affiliated
with or endorsed by Watchtower.

## Contents

- [Quick start](#quick-start)
- [Settings](#settings)
- [Using the page](#using-the-page)
- [Printer firmware](#printer-firmware)
- [Printer displays](#printer-displays)
- [Running it permanently](#running-it-permanently)
- [Building on your own runner](#building-on-your-own-runner)
- [Security](#security)
- [How it works](#how-it-works)
- [Limitations](#limitations)
- [Licence](#licence)

## Quick start

Needs Python 3.8 or later and nothing else: no packages to install. It runs the same on
Linux, macOS and Windows. To keep it running, as a service or in Docker, see
[below](#running-it-permanently).

1. In Watchtower, create an API key (starts with `wt_`) with the `control` scope,
   allowed to send `set_ready` and, for the other buttons, `resume`, `pause` and `cancel`.
2. Run `python3 server.py` and open `http://localhost:8080`.
3. The **Settings** dialog opens on first use. Enter the Watchtower address and the API
   key, then **Save**.

To use the page from other devices, start it with `HOST=0.0.0.0` and
[set a page password](#page-password).

## Settings

Everything is set from the **Settings** button in the page header and saved to
`config.json` next to `server.py` (or in `/config` in the Docker image). Secrets are
never sent back to the browser once saved.

### Watchtower connection

- **Watchtower address:** the IP address or name of the Watchtower computer, e.g.
  `192.168.1.50`. `https://` and `/api/public/v1` are added for you; type `http://…` or
  a `:port` if yours needs one.
- **API key:** the key from step 1. It has to be re-entered whenever the address
  changes, so a saved key can't be redirected to another machine.
- **Skip the certificate check:** tick this for `https://` unless you have set
  `WATCHTOWER_CA` (see [Other options](#other-options)). Watchtower signs its
  certificate with its own local CA, which Python doesn't trust by default.

### Cameras and queue (optional)

Camera pictures, the waiting-jobs list and loaded filament aren't part of Watchtower's
public API, so the API key can't fetch them. Enter a **Watchtower username and
password** and the server logs in to Watchtower's own web interface for them. Leave the
username blank to do without.

Two consequences of using that login:

- The password is stored in `config.json`, and it grants much more than the API key
  does. Use a dedicated Watchtower user with as few rights as possible if you can.
- That interface is undocumented and can change with a Watchtower update. If it does,
  pictures and the queue stop; the buttons keep working.

### Page password

Without a password, **anyone who can open the page can press the buttons, stop prints
and change the settings.** To lock it, enter a **Page password** of at least 8
characters. From then on every device has to log in once before it can see or do
anything; it stays logged in for a year, across restarts and updates.

- Changing the password logs out every other device.
- **Remove the password** opens the page up again; **Log out** logs out just this device.
- Five wrong passwords from one address block further tries from it for a minute.
- The password is stored as a salted hash, never in plain text.
- Forgotten it? Set `PAGE_PASSWORD_HASH` to `""` in `config.json` and restart.

### Other options

These go in `config.json` (see `config.example.json`) or in environment variables of the
same name. Environment variables win.

| Option | Purpose |
|---|---|
| `HOST` | `127.0.0.1` (default) serves the page only on this computer; `0.0.0.0` makes it reachable from the network |
| `PORT` | Port to listen on, default `8080` |
| `WATCHTOWER_CA` | Path to Watchtower's CA certificate (PEM), to verify `https://` properly instead of skipping the check |
| `PAGE_PASSWORD` | The page password, in plain text; takes precedence over one set in Settings. Set only this way, devices may have to log in again after a restart |
| `CONFIG_DIR` | Folder holding `config.json` (environment only) |
| `REREAD_GAP` | Seconds to wait between AMS slots when re-reading tags, default `15` (environment only) |
| `PRINTER_CAMERA_FPS` | Pictures a second taken from a camera that sends video, 1 to 15, default `5`; see [Cameras](#cameras) (environment only) |
| `WATCHTOWER_URL`, `WATCHTOWER_API_KEY`, `WATCHTOWER_USERNAME`, `WATCHTOWER_PASSWORD` | The same values as the Settings dialog |

## Using the page

### Printer cards

The cards are in name order. The menu beside **Settings** switches to **By time left**:
printers with a plate to clear or sitting ready come first, then those printing or
paused with the least time left, and offline ones last. The choice is remembered in
that browser.

| Card | Meaning | Buttons |
|---|---|---|
| Green | Ready for the next job | **Not ready**: takes a Set Ready back, until a job is sent (needs the Watchtower login) |
| Red dot, solid green button | Plate waiting to be cleared | **Plate cleared – Set Ready**: press once the plate is clear |
| Red, slow pulse | Printing: time left and finish time in large type, and a bar that fills with the progress | Small **pause** and **stop** buttons |
| Red, fast blink | Paused or error, with time left | **Resume print** and a small **stop** button |
| Amber | Watchtower reports the printer offline | None |

Confirmations, so a stray touch on a wall tablet can't move a machine or lose a print:

- **Pause** and **Stop** open a dialog first. Stop cancels the job; it can't be resumed.
- With the Watchtower login set, the Stop dialog asks whether the job should go back
  in the queue. **Stop, don't re-queue** cancels it for good. **Stop and re-queue** cancels
  the print and puts its job back in Watchtower's queue, to be printed again from the
  beginning (the same as stopping it and pressing Retry on it in Watchtower's queue
  history). The card says how it went. It only works for a job Watchtower started: a
  print begun from the printer's screen or the slicer has nothing to put back, and is
  left running.
- **Resume** needs a second tap within 4 seconds.
- **Set Ready** is a single tap. **Not ready** undoes it if it was pressed by mistake.

If Watchtower refuses a command, the reason appears under the button.

With the Watchtower login set, a card also says **Receiving a job** with the job's name
and a progress bar while Watchtower is sending that printer a job.

The printers refresh every 5 seconds, and the waiting jobs and loaded filament every 15. The browser tab title shows how many plates are
waiting, e.g. `(2) MakeReady`.

### Cameras

With the Watchtower login set, each card shows the printer's camera. By default that is a
snapshot from Watchtower every 5 seconds; read straight from the camera it is live (see
below). Printers with no online camera show no picture.

**Second cameras.** When a printer has another camera in Watchtower (added there as type
*External*, a Tapo for example), that one is shown in place of the printer's own. If it is
switched off or disabled in Watchtower, or can't be reached, the printer's own camera is
used until it is back. With several, one that is online is shown. A camera set to
*Rotate* in Watchtower is turned the right way up here too.

**Live pictures.** MakeReady reads a camera directly when it can, and the page then shows
it as it moves:

- **A second camera** that sends RTSP or HTTP video, using the address it has in
  Watchtower. Most need a login. If it is part of that address in Watchtower
  (`user:password@192.168.1.50`) and Watchtower passes it on, there is nothing to do;
  otherwise use **Settings → Second cameras → Set login**. It is tried on the camera
  first and only kept if the camera takes it. For a Tapo it is the *camera account* made in
  the Tapo app (the camera's settings, Advanced Settings, Camera Account), not your Tapo
  login.
- **A Bambu P1, A1 or A2L** sends about one picture a second (port 6000), which is as fast as
  those cameras go. Like the next, it needs its access code (**Settings → Printer
  firmware → Set access code**).
- **Any other Bambu printer** (X1, X2, H2, P2 and newer) sends video (port 322). On an X1
  the printer's own **LAN Mode Liveview** setting has to be on.

Video is read with ffmpeg, which is in the Docker image, at five pictures a second. Set
`PRINTER_CAMERA_FPS` (1 to 15) for more or fewer: more is smoother and costs the server
more processor time for each camera being watched. Run outside Docker without ffmpeg
installed, cameras that send video stay with Watchtower.

**Hover over a picture** to see which camera it is and, if it isn't live, why not; second
cameras are also listed in Settings. After a failure Watchtower's picture is used and the
camera is tried again a minute later. A second camera that refuses its login is left for
half an hour, or until the login is changed: some lock everybody out for a while after
repeated wrong ones. The server must be able to reach the cameras on their ports.

A camera is only read while a page is showing it, over one connection, and let go 20
seconds after the last look. Watchtower's documentation says the video cameras built into
Bambu printers accept **one viewer at a time**. So while a page shows such a camera live,
Watchtower may not get its picture, which its spaghetti detection and Auto-Ready also use.
To leave a printer's own camera to Watchtower, clear its access code here (sending
firmware needs the code too). A second camera isn't affected, and while one is shown the
printer's own is left alone.

### Loaded filament and waiting jobs

With the Watchtower login set:

- **On each card:** a row of colour swatches for the filament loaded in its slots. Hover
  or tap a swatch for the name, type, grams left and slot. While the printer isn't
  printing, a small button beside the swatches asks the printer to **re-read the tags**
  of the AMS slots Watchtower shows as empty, for when you have put a spool in during a
  print and it hasn't been picked up. Each slot takes several seconds, and the swatches
  update as it is read. Slots that already have a reading are left alone. The button is on Bambu printers only, and only Bambu
  spools with a tag can be read this way. Below the swatches is advice about the queue:
  - *Idle printer* (plate waiting, or ready): either **Set Ready can pick up a waiting
    job**, naming the job highest in Watchtower's queue that its loaded filament can
    run, or **No waiting job can run here yet**, with exactly what to load for the next
    job: one for a shop order if there is one, otherwise the job highest in the queue.
    Reorder the queue in Watchtower and the advice follows.
    If the job needs more of a filament than is left on the loaded spool, the card says
    **Not enough filament loaded**, and pressing Set Ready asks first; you can carry on
    anyway.
  - *Busy printer:* a red **Load for waiting jobs** list, only when a job can't run
    anywhere and this printer is the closest fit.
- **Under the cards:** the **Waiting jobs** list. Each job shows the filaments it needs
  and the weight of each, e.g. "Gold PLA Basic (15g)", with missing ones outlined in
  red, and a verdict, one of:
  - which printers can run it now;
  - that its assigned printer has everything, or what that printer is missing;
  - that no printer has everything, with the closest printer and what to load into it.

Each job has a **Print this next** button, which moves it to the top of Watchtower's
queue after a confirmation. Watchtower sends jobs out in queue order, so that job goes
to the next suitable printer that is ready with its filament loaded. The plate you
chose goes first, with the other plates of its file straight after it. If Watchtower is
holding the job (plates it releases one at a time, for instance), it says so: moving a
held job up doesn't release it. It changes the order only: it doesn't pick the printer or start
anything by itself.

Jobs for shop orders are listed first, then the rest; within each group, jobs that can't
run anywhere yet lead, followed by Watchtower's own order. Jobs with everything loaded
have a green edge, the others a red one. **Hide jobs with
filament loaded** leaves only the ones that need attention; the choice is remembered per
device.

Colours are shown as swatches with a name. The name comes from, in order: a matching
spool loaded on the farm, a matching spool in Watchtower's inventory, Bambu Lab's colour
chart, or failing those a plain description such as "Orange" or "Dark grey".

The matching is this page's own estimate, not Watchtower's scheduler:

- material must match, and variant (Basic, Matte) when both are known;
- colour must be the same for jobs in "exact" mode, and close for jobs in "closest" mode;
- only printers of the job's model are considered;
- empty slots count as nothing loaded;
- grams left is an estimate: the percentage the printer reports, applied to the spool's
  full weight. It is used for the low-filament warning, not for matching.

Watchtower makes the final decision, so treat "load X into Y" as a guide.

### Layout

The cards arrange themselves from the screen size and the number of printers:

- rows are evened out, so no printer sits alone on a row;
- when every printer fits without scrolling, the cards grow to fill the screen, which
  suits a wall display;
- on smaller screens the cards keep a readable size and the page scrolls;
- phones get one column.

Light and dark themes follow the device setting.

The foot of the page shows which version of MakeReady is running, as the date and short
hash of its commit (for example `2026.11.25-b0e4fd4`). The Docker image has it built
in; a copy run from a git checkout reads it from git when it starts. A copy downloaded
without git shows no version.

### On a phone or tablet's home screen

Add the page to the home screen to open it like an app, full screen, with its own icon:
in Safari use **Share → Add to Home Screen**; in Chrome use the menu's **Add to Home
screen** (or **Install app**). Handy for a tablet on the wall.

## Printer firmware

**Settings → Printer firmware → Send firmware to printers** copies an offline firmware
file to the SD cards of the printers you choose, so nobody has to carry a card from
printer to printer. It needs the Watchtower username and password, and works with Bambu
printers.

1. Download the offline update for your printer model from the maker's site and upload it
   as it is: don't unzip or rename it. MakeReady keeps one file at a time, in a
   `firmware` folder beside `config.json`.
2. Tick the printers (each shows the firmware version it is running now) and press
   **Send to selected printers**. Each one shows its progress,
   then **Copied** or the reason it failed. Printers that are printing or offline can't be
   chosen.
3. On each printer's own screen, start the update (Settings, then Firmware) and leave the
   printer switched on until it finishes.

**Newer firmware.** Once a day MakeReady reads the newest released version for each
printer model on the farm from a place the maker publishes it. A printer running
something older says so under its name on its card:
`Firmware 01.08.00.00 01.10.00.00 available`. A printer that is up to date shows nothing
there; the dialog lists every printer's version. The note is a link to where that maker
offers the download.

| Maker | Models | Version read from | The link goes to |
| --- | --- | --- | --- |
| Bambu Lab | P1, X1, X1E, A1, A1 mini, P2S, H2D, H2S, H2C, X2D | the release-history pages of `wiki.bambulab.com` | Bambu's firmware download page |
| Prusa | MK4/MK3.9/MK3.5 (and S), XL, MINI, CORE One; MK3/MK2.5 | releases on GitHub (`api.github.com`) | that release's page, with the files |
| Qidi | Plus4, Q1 Pro, X-Plus 3, X-Max 3 | releases on GitHub | that release's page |
| Snapmaker | U1 | the release notes on `wiki.snapmaker.com` | those release notes |

Creality, Elegoo, Anycubic and other makers' printers show their installed version in
the dialog but no note: their sites either turn programs away or mix firmware with
other software, so there is nothing reliable to read. Betas and release candidates are
passed over. The server must be able to reach the sites above; nothing about your farm
is sent, only the sources for your models are fetched. Set `PRINTER_FIRMWARE_CHECK` to
`off` (environment variable or `config.json`) to turn it off. The newest release is not
always one you want straight away: read the maker's notes before updating.

What to know:

- **MakeReady only copies the file.** It can't start the update, and it can't tell which
  model a file is for: choose only printers the file is meant for.
- **How it reaches the printers:** over each printer's own file service (FTPS, port 990),
  logging in with the printer's access code. The server running MakeReady has to be able
  to reach the printers on that port. The addresses are read from Watchtower when
  needed.
- **Access codes are entered once per printer.** Watchtower keeps the codes it holds to
  itself, so each row in the dialog has **Set access code**: type the code from the
  printer's screen (its network settings). MakeReady saves it in `config.json` on the
  server and never sends it back to the browser. If a printer's code changes, use
  **Change access code**.
- **Offline updates need a recent firmware already on the printer** (see the maker's
  notes for your model), and a card with room for the file.
- **Not yet tried on a real printer:** see [Limitations](#limitations).

## Printer displays

A small touch screen for the front of each printer, one per printer, so whoever is
standing at the machine can see what it needs without opening the page.

![Nine display screens: starting up, Wi-Fi setup with a QR code, printing with time left and a progress bar, finished with a filament to load, finished with a job to pick up, ready with a Not ready button, receiving a job, the job list, and one job's filaments](docs/display-screens.png)

*Mock-up of the screens with sample data.*

### What it shows

- **While printing:** estimated time left and estimated completion time in large type,
  and a bar that fills as the print goes on, with the percentage and, when the
  Watchtower login is set, the layer. With the login set, a small picture of what is
  printing sits at the right: the thumbnail Watchtower shows for the job.
- **When paused:** the time left, still large, and a **Resume print** button.
- **When the print is done:** either **Set Ready picks up:** with the next job, or
  **Load for next job:** with the filament to fetch, by colour name and weight. A warning
  appears if a loaded spool has less than the job needs.
- **Set Ready:** a button on the screen, held for most of a second so a brush against it does
  nothing. Once the printer is ready the same button becomes **Not ready**, to take it
  back until a job is sent.
- **Re-read the AMS:** a small **AMS** button beside it on an idle printer: one tap asks
  the printer to re-read the filament in its empty slots, as the page's button does.
- **Receiving a job:** the job's name and a bar that fills as Watchtower sends it.
- **A job list:** swipe sideways, or tap the top bar, for the waiting jobs that could
  come to that printer, jobs for orders first and then in Watchtower's order, each
  marked queued, assigned here or
  soft-assigned to another printer. Tap a job to see the filaments it needs and which
  of them this printer has loaded, with a **Print this next** button (held for most of a second)
  that moves it to the top of Watchtower's queue, and also sets the printer ready when
  it is waiting for that with the job's filament loaded.
  The job's picture from Watchtower's Library is shown beside the filaments.
- **Dimming:** the screen dims after five minutes without a touch, and a touch brings
  it back. Whether it dims, and how far, is [set for all displays](#settings-for-all-displays).

### The hardware

| | |
|---|---|
| Board | ESP32-2432S028, sold as the "Cheap Yellow Display": an ESP32 with a 2.8" 320×240 colour touch screen on one board |
| Cost | Roughly £10–15 each |
| Power | USB, about 0.6–0.75 W (120–150 mA at 5 V); any USB port or phone charger. Can be powered from the USB port on a Bambu printer's AP board |
| Network | Wi-Fi, 2.4 GHz only |
| Screen types | Three look-alike variants (ILI9341, ST7789, ILI9342). There is a firmware file for each; boards with both a micro-USB and a USB-C socket have so far needed the ST7789 one. The orange LCDWiki 2.8inch ESP32-32E board (E32R28T) also works, with the ILI9341 file |

The same boards are often sold pre-loaded as desktop crypto "lottery miner" gadgets;
those work too, once reflashed.

### Setting one up

No software to install and nothing to edit; every board runs the same firmware.

1. **Flash it once** from a browser: download the firmware from the
   [display-latest release](https://github.com/M4-Consulting-Ltd/MakeReady/releases/tag/display-latest)
   and install it with <https://web.esphome.io> over USB.
2. **Scan the QR code** on the screen with a phone to join the board's own Wi-Fi, and
   choose your network.
3. **Create a token** for the printer under **Settings → Printer displays** on the
   MakeReady page.
4. **Scan the second QR code** to open the board's settings page, enter the MakeReady
   address and the token, and press **Save**.

Each board has its own settings page on your network, where you can also:

- move it to another Wi-Fi network, picked from a list of those nearby;
- give it a name you will recognise on your network;
- see which firmware version it is running;
- check for a newer version, and install it over Wi-Fi, by hand or automatically;
- upload a firmware file directly;
- turn the picture upside down, for mounting either way round;
- dim the screen.

<img src="docs/display-settings.png" alt="The board's settings page on a phone: sections for the MakeReady connection, screen, Wi-Fi and firmware" width="300">

*Mock-up of a board's settings page.*

Full instructions, troubleshooting and how to build the firmware yourself are in
[display/README.md](display/README.md). There is a printable case for the ESP32-32E
board in [display/case](display/case/README.md).

### Keeping track of many displays

**Settings → Printer displays** lists every display with a token: whether it is
connected (each one calls the server every 10 seconds), when it was last seen, its name
and address (a link to its own settings page), and its firmware version. The list also
names the latest firmware. When a display is behind, its row says so and has an
**Update** button; **Update all** does every outdated display, three at a time so the
whole farm isn't dark at once. The server looks for new firmware whenever Settings is
opened, and **Check for new firmware** looks on demand. The server
doesn't send the firmware: it asks the display, in its next reply, to fetch and install
the latest version itself, so displays still need to reach github.com.

Displays on firmware from before this feature show as connected, without a version, and
have to be updated once from their own page (or by themselves, if automatic updates are
on). The list is kept in memory, so it starts empty when the server restarts and fills
again within seconds.

### Settings for all displays

Under the list, **Settings for all displays** holds the choices every display shares.
They are sent to each display with its next update, so a change reaches the whole farm
within about 10 seconds, and they are kept in `config.json`.

- **Dim the screens after 5 minutes without a touch**, and how far: a percentage of the
  brightness set on each display's own page (5 to 90). Untick it to keep the screens at
  full brightness.
- **MakeReady address the displays call.** For when this server moves to another
  address: enter the new one and press **Send to displays**, and every connected display
  switches to it, so nobody has to visit each board. The server first checks that it can
  reach itself at that address and asks before sending one it can't confirm. A display
  that gets no answer at the new address within 45 seconds goes back to the one it had.
  Do this while the server still answers at the old address, since that is how the
  displays hear about the new one.

### What a display can do

Each token is tied to one printer. With it, a board can read that printer's summary,
send Set Ready for it or take it back, resume a paused print, and move a job from its
own list to the top of the queue. It can do nothing else: no other printers, no cameras, no settings, no pause or stop. Tokens are stored hashed and can be revoked in Settings. The board's own
settings page has no login, so anyone on your Wi-Fi can change a board's server address,
token or firmware.

### Status

Running on real boards: two-socket ESP32-2432S028 boards with the ST7789 screen, and an
LCDWiki ESP32-32E board with the ILI9341 screen. Confirmed on those: flashing, on-screen
setup, the printer screens, live data, the "receiving a job" bar, renaming a board, and
updating over Wi-Fi; touch has been confirmed on the ESP32-32E board. Built but not yet confirmed one by one on hardware: Not
ready, Resume, the shared dimming setting, moving displays to a new server address, and
updating displays from the MakeReady page.

## Running it permanently

Either way works; pick whichever suits the machine. Both keep their settings in one
`config.json`.

### Without Docker

Copy `server.py` and `index.html` to a folder on any always-on machine with Python 3.8
or later, and start `server.py` when the machine starts. On Linux with systemd, save
this as `/etc/systemd/system/makeready.service` (adjust the folder and user):

```ini
[Unit]
Description=MakeReady
After=network-online.target
Wants=network-online.target

[Service]
WorkingDirectory=/opt/makeready
ExecStart=/usr/bin/python3 /opt/makeready/server.py
Environment=HOST=0.0.0.0
Environment=PORT=8080
User=makeready
Restart=on-failure

[Install]
WantedBy=multi-user.target
```

Then `sudo systemctl enable --now makeready`. The user needs to be able to
write to the folder, since `config.json` is saved there (or set `CONFIG_DIR` to another
folder). To update, replace the two files and `sudo systemctl restart makeready`.

On Windows, run `python server.py` from Task Scheduler with the trigger "At startup";
on macOS, from a launchd agent.

### Docker

The image listens on port 8080 and keeps `config.json` in `/config`.

```bash
docker run -d --name makeready --restart unless-stopped \
  -p 8090:8080 -v /path/to/settings:/config \
  ghcr.io/m4-consulting-ltd/makeready:latest
```

Or with Docker Compose:

```yaml
services:
  makeready:
    image: ghcr.io/m4-consulting-ltd/makeready:latest
    restart: unless-stopped
    ports:
      - "8090:8080"
    volumes:
      - ./settings:/config
```

The page is then at `http://<host>:8090`. Open it, fill in Settings and set a page
password. To update, pull the new image and recreate the container
(`docker compose pull && docker compose up -d`); settings are kept, since they live in
the mounted folder.

The image is built and pushed to GitHub's container registry by
`.github/workflows/docker.yml` on every change to `main`. To build it yourself instead,
run `docker build -t makeready .` in this folder.

## Building on your own runner

The Docker image and the display firmware are built by GitHub Actions, on GitHub's
machines by default. To build on your own hardware instead:

1. Register a runner: on GitHub, **Settings → Actions → Runners → New self-hosted
   runner**, and follow the commands it gives on a Linux machine. That machine needs
   Docker (for the image) and can build the firmware as it is.
2. Name it to the workflows: **Settings → Secrets and variables → Actions → Variables →
   New repository variable**, name `RUNNER`, value the runner's label (`self-hosted`,
   or a label of your own if you have several runners).

Both workflows then run there. Delete the variable to go back to GitHub's machines. If
the variable is set while no runner is online, builds wait in the queue until one is.

Pull requests from forks always build on GitHub's machines whatever the variable says:
this repository is public, and a stranger's pull request must not run on your hardware.
For the same reason, under **Settings → Actions → General**, keep "Require approval for
all external contributors" on.

## Security

- **Set a page password** before making the page reachable from the network. Without
  one the page is open to anyone who can reach it.
- **Plain HTTP:** the page password and session travel unencrypted on your network. That
  is fine on a trusted home or workshop network. Do not expose the page to the internet;
  for outside access use a VPN or a reverse proxy that adds HTTPS.
- **Secrets stay on the server:** the API key and Watchtower password are held in
  `config.json` (written readable only by its owner) and never sent to the browser.
- **Limited commands:** the only things the server will ask Watchtower to do are
  `set_ready`, `resume`, `pause` and `cancel`, taking a Set Ready back, re-reading the
  tags of empty AMS slots, and moving a waiting job to the top of the queue, and only
  at the Watchtower address in Settings.
- **Printer access codes:** the codes entered in the firmware dialog are kept in
  `config.json` on the server (readable only by the account MakeReady runs as) and used
  only to copy firmware to that printer and to read its camera; the page can set them
  but never read them. The printer's certificate can't be checked against its address, so
  the access code is what identifies it. Logins for second cameras are kept the same way
  and used only for that camera, at the address Watchtower has for it. RTSP and plain
  HTTP aren't encrypted, here or in Watchtower: keep cameras on a network you trust.
- **Open without the password:** the home-screen icons and the page's name, and the
  calls made by displays, which carry their own tokens.
- **Other websites can't drive it:** cross-origin requests are refused and the page
  can't be embedded in a frame.

## How it works

`server.py` serves `index.html` and forwards a fixed list of calls to Watchtower. The
page talks to this small server rather than straight to Watchtower so the API key never
reaches the browser, and so the browser doesn't have to trust Watchtower's certificate
or be allowed by its cross-origin rules.

Public API, using the API key:

| Page calls | Watchtower call |
|---|---|
| `GET /api/printers` | `GET {base}/printers` |
| `POST /api/printers/{name}/set-ready` | `POST {base}/printers/{name}/commands` with `{"command":"set_ready"}` |
| `POST /api/printers/{name}/resume` | the same call with `{"command":"resume"}` |
| `POST /api/printers/{name}/pause` | the same call with `{"command":"pause"}` |
| `POST /api/printers/{name}/stop` | the same call with `{"command":"cancel","confirm":true}` |

Private web API, using the Watchtower login:

| Page calls | Watchtower call |
|---|---|
| `GET /api/cameras`, `GET /api/camera/{name}` | `GET /api/system/streams`, `GET /api/printers`, `GET /api/go2rtc/frame.jpeg?src=…`, or the camera itself |
| `POST /api/cameras/login` | nothing: the login is tried on the camera itself |
| `GET /api/queue` | `GET /api/queue` (waiting jobs, and those being sent), `GET /api/filament/assignments`, `GET /api/printers`, and `GET /api/orders/{id}` once per order for its number. Colour names also use `GET {base}/spools` from the public API |
| `POST /api/printers/{name}/reread-filament` | Socket.IO event `printer_command` with `{"command":"read_slot_rfid","args":{"ams_index","tray_index"}}`, once per AMS slot |
| `POST /api/queue/{id}/next` | `GET /api/auth/csrf-token`, then `POST /api/queue/reorder` with `{"job_order":[…]}`: every waiting job's id, the chosen one first |
| `POST /api/printers/{name}/not-ready` | Socket.IO event `printer_set_ready` with `{"printer_name","ready":false}`, the way Watchtower's own page does it |

The server's own calls:

- `GET`/`POST /api/config` (settings);
- `GET /api/session`, `POST /api/login` and `POST /api/logout` (page password);
- `GET`/`POST /api/displays` and `POST /api/displays/revoke` (display tokens),
  `POST /api/displays/update` (firmware) and `POST /api/displays/settings` (settings for
  all displays);
- for the displays themselves, authorised by a display token: `GET /api/display`,
  `POST /api/display/set-ready`, `POST /api/display/not-ready`,
  `POST /api/display/resume` and `POST /api/display/next`;
- the home-screen icons and `manifest.webmanifest`.

The state rules come from ClearCue: offline when `online` is false; printing when
`busy` (paused or error if a status string says so); ready when `ready`; otherwise the
plate is waiting and the Set Ready button is live.

## Limitations

- **Unofficial API use:** Watchtower's API documentation wasn't available when this was
  written. The printer list, the `pause`, `resume` and `cancel` commands and everything
  on the private web API were worked out from ClearCue, a third-party client and real
  responses from one Watchtower install. Another Watchtower version may differ.
- **Paused or error:** the page can't tell the two apart, so **Resume print** also shows
  on a printer in an error state, where Watchtower is expected to reject it.
- **Filament matching is an estimate**, as described
  [above](#loaded-filament-and-waiting-jobs).
- **Jobs being sent** are read from a part of Watchtower's queue reply that has only
  been seen working on one install; the job's name may be missing.
- **Not ready** uses the message Watchtower's own page sends, not a documented command.
- **Order numbers** in front of job names come from the job's linked order. That has
  been seen working on one install only, so they may not appear on every one.
- **Sending printer firmware has only been tested against a stand-in**, not a real
  printer. Where each printer model expects the file on its card (the top folder is
  used) and whether its file service accepts the copy still need confirming on real
  hardware. Try one printer first.
- **Newer-firmware notes** depend on the layout of the makers' pages and release names.
  If those change, the note simply stops appearing until MakeReady is updated. Only the
  Bambu ones have been seen working on a real farm; the Prusa, Qidi and Snapmaker ones
  were built without such a printer to try, so how Watchtower names their models may
  need adjusting.
- **Other makers' printers** get everything Watchtower's API offers for any printer:
  status, Set Ready, loaded filament, the queue, displays. Two things are Bambu-only:
  re-reading filament tags (the button is left off other printers) and sending a
  firmware file to the printer. Slots are named after the printer's own filament
  system where Watchtower gives one ("CFS 2"), otherwise "Slot 2".
- **Snapshots, not video.**

## Licence

Copyright (C) 2026 M4 Consulting Ltd.

This program is free software: you can redistribute it and/or modify it under the terms
of the GNU General Public License, version 3, as published by the Free Software
Foundation. It is distributed in the hope that it will be useful, but WITHOUT ANY
WARRANTY; without even the implied warranty of MERCHANTABILITY or FITNESS FOR A
PARTICULAR PURPOSE. See [LICENSE](LICENSE) for the full text.

The printer-state rules and the `set_ready` call are derived from
[ClearCue](https://github.com/ThePrintBench/ClearCue), which is distributed under the
GPLv3; this project uses the same licence.
