# Blox Fruits overlay

A small compass panel that sits on top of Sober (Linux) or Roblox (Windows) and shows your level, EXP speed and what to do next.

![All 16 themes](previews/themes.png)

## On Windows

Install 64-bit Python 3.11 or newer from python.org, copy this folder to the PC and double-click `run-windows.bat`. The first start
downloads what it needs. `build-windows.bat` makes a folder in `dist` that runs without Python. Use borderless or windowed
mode if the panel does not show over the game. **Not yet tried on a real Windows PC.** Your data is in `%LOCALAPPDATA%\blox-fruits-overlay`.

## Start and close on Linux

- **Start:** open the Applications menu and pick **Blox Fruits Overlay** (under Games), or run `~/.local/bin/blox-overlay`. Not installed? In this folder, run
  `python3 -m venv .venv`, `.venv/bin/pip install -r requirements.txt PySide6-WebEngine`, then `.venv/bin/python overlay.py`.
- **Close:** right-click the panel or the compass icon near the clock, then **Quit**.

Start it before or after the game, either works. Your progress is saved every 30 seconds.

## Using it

| Do this | To |
|---|---|
| Drag the panel | Move it |
| Double-click it, or click the compass icon near the clock | Open the logbook |
| **F7** | Hide or show it |
| **F8** | Turn click-through on or off (a padlock on the panel, or a green edge in the Compass theme = clicks go to the game) |

While click-through is on, the panel ignores the mouse completely: press F8 first, or use the compass icon near the clock.
The game does not receive F7 and F8 while the overlay runs. You can pick other keys in Settings; they work after a restart.

The logbook has your quest route, all 40 Island Secrets with tick boxes, stat point advice, setup comparison, history by day,
and settings (target level, see-through, size, keys).

## Timers and Triple Katana

- **Timers page:** the fruit stock, Mirage stock and Christmas timers run by themselves. The others depend on your server:
  pick one and press **It started just now**, or press **Brand new server** right after opening a private server.
  That one sets the sword dealer, fruit, full moon and Cursed Captain. For Elite pirate, press **I just beat it**.
- **Sword dealer:** ask the Manager in the Cafe, pick his answer in the list and press **Set dealer timer**. Ask again later
  to narrow the time down. He only gives hints after Bartilo's quest (level 850). On a private server under 30 minutes old,
  ignore it when he says the dealer just left.
- **I changed server** clears the timers that belonged to the old server.
- The panel shows three: the sword dealer first while you still need swords, then the nearest. Untick the ones you do not want. You get a message five minutes before and at the start.
- **Triple Katana page:** tick the swords you have and type their mastery; it says what to do next and what is left to pay.
- Event times come from guides, except free fruit and the end of Christmas, which come from Roblox's event list. We timed none
  of them in the game. `gamedata.toml` names the sources.

There are 16 themes. Pick one in Settings (pictures: `previews/themes.png`).

On Windows, Do Not Disturb may hold back the messages while you play. The panel still marks the event in colour.

## Guides

The Guides page shows 17 pages of the Blox Fruits wiki for hard content, each in a border that suits it. It needs Qt's web part:
`sudo pacman -S qt6-webengine` on Arch or CachyOS; `run-windows.bat` installs it by itself. Without it, **Open in my browser** works.
The web part starts when you first open the Guides page and uses a few hundred MB of memory. About half
of that is given back once the page has been out of sight for five minutes; it then loads again when you return. Links to
other sites open in your own browser, and only when you click them. Add or change guides at the end of `gamedata.toml`.

## What it reads and what you type

- **Read from the screen:** EXP, EXP needed, your 2x timer. Your level is worked out from the EXP needed.
- **You type:** stat points, combo damage, sword mastery and when server events start. Ticking off secrets is also up to you.
- **It cannot tell:** which island you are on, or which quest you have taken.

The EXP text is found at any window size and shape, with or without the 2x timer. Tested with real pictures at 1920x1080, 1920x1200 and
1728x1080, and with drawn ones from 1280x720 to 3840x2160. In windows under about 900 pixels tall the small 2x text is read less often.

Keep the panel and other windows off the EXP text in the bottom left, or it pauses. If it cannot read your EXP at all, type
it in under Settings.

## Good to know

- Speed needs one minute of play before it appears. Times are hours of actual play at the speed of your last ten minutes, and allow for the 2x running out.
- Time to a far-away level is a rough guide, because stronger enemies and quests pay more later.
- Kills are counted from your EXP going up. When several enemies die at once it works out
  how many from the EXP, so the count is close but not exact.

## When the game updates

Edit `gamedata.toml` in this folder (in a built Windows copy: in `_internal`) and restart the overlay. It lists every quest and secret with its source, and marks
what could not be confirmed.

## If Sober crashes

Open Sober from the apps menu and join Blox Fruits in there. Joining straight from the Roblox website kept crashing, also
before this overlay existed. Sober's last messages are kept in `~/.cache/sober-output`.

## Is it safe for my account?

It only looks at the screen, as a screenshot would. It does not touch Sober or Roblox, and it never presses keys or clicks.
Roblox's public Community Standards ban exploits and disruptive bots and do not mention overlays. Their Terms of Use page
could not be opened to check, so nobody can promise zero risk. Sober itself is unofficial and not supported by Roblox.

The overlay sends nothing about you anywhere. Only the Guides page goes online: it is the real wiki, so Fandom
sees your IP address and keeps cookies, as in any browser (in the `wiki` folder of your overlay data). Adverts and trackers from
other companies are blocked. In there, sound and pop-ups are off and links
cannot start programs.

## Undo

Quit it, then delete this folder, `~/.local/bin/blox-overlay`, `~/.local/share/applications/blox-fruits-overlay.desktop`
and `~/.local/share/blox-fruits-overlay` (your history).
On Windows, delete this folder and `%LOCALAPPDATA%\blox-fruits-overlay`.
