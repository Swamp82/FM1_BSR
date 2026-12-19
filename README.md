# FM1_BSR — M-VAVE FM-1 Black Screen Rescue

[![Sponsor](https://img.shields.io/badge/Sponsor-%E2%9D%A4-db61a2?logo=githubsponsors&logoColor=white)](https://github.com/sponsors/Swamp82)

Bring a completely dead (black screen, no USB) **M-VAVE FM-1** back to life with a
**Raspberry Pi Pico** (or another RP2040 board) and three wires, from a Windows PC. No
soldering inside the FM-1, no opening the case.

**Why this app?** The rescue method exists thanks to great reverse-engineering work (see
[Credits](#credits)), but doing it by hand means several repos, Python, command lines,
firmware and loader files, COM ports and timing tricks. FM-1 Unbrick puts all of it in one
window with one button per step: no Python, no command line.

> **Is this for you?** Use it when the FM-1 is **completely dead**: black screen and no USB
> device at all. If it still boots, shows up over USB, or reaches m-bootloader (hold PLAY at
> power-on) or Download Mode (hold REC), try those routes first: see the
> [r/MVaveFM1 recovery guide](https://www.reddit.com/r/MVaveFM1/comments/1xzt2xq/read_this_before_flashing_custom_firmware_or_if/).

## ⬇ Download

**[FM1-Unbrick-Setup.exe](https://github.com/Swamp82/FM1_BSR/releases/latest/download/FM1-Unbrick-Setup.exe)**
(Windows 10/11, ~11 MB, no admin rights needed)

All versions: [Releases](https://github.com/Swamp82/FM1_BSR/releases)

> Windows SmartScreen may say "Windows protected your PC" because the installer is not
> code-signed. Click **More info → Run anyway**. The SHA-256 of each installer is listed on
> its release page.

## What you need

- An **RP2040** board and a USB cable to your PC: Raspberry Pi Pico / Pico W (about $4),
  Seeed XIAO RP2040 or Waveshare RP2040-Zero. **Not** a Pico 2 (RP2350)
- A USB-C cable you can cut open (or a USB-C breakout / pigtail)
- The FM-1 with a **charged battery** — it runs on its own battery during the rescue

## Wiring (Raspberry Pi Pico)

![Wiring: FM-1 USB-C D+ to Pico pin 1, D- to pin 2, GND to pin 3, 5 V not connected](docs/wiring.png)

| Pico pin | Pico GPIO | FM-1 USB-C | Usual wire colour |
|---|---|---|---|
| **1** | GP0 | **D+** (A6) | green |
| **2** | GP1 | **D-** (A7) | white |
| **3** | GND | **GND** | black |
| — | — | VBUS 5 V | red — **not connected, tape it off** |

Only this polarity works: D+ on pin 1, D- on pin 2. Pin 1 is the corner pin next to the
Pico's USB connector.

### Other boards

Any **RP2040** board works: the app has a **Board** picker that redraws the wiring for it.

| Board | Status | D+ (green) | D- (white) | GND (black) |
|---|---|---|---|---|
| Raspberry Pi Pico / Pico W | tested | pin 1 (GP0) | pin 2 (GP1) | pin 3 |
| Seeed XIAO RP2040 | the original tool's board | D6 (GP0) | D7 (GP1) | GND (2nd pin, 5V side) |
| Waveshare RP2040-Zero | should work, untested | GP0 | GP1 | GND (2nd pin, 5V side) |
| Raspberry Pi **Pico 2** / any **RP2350** | ❌ not supported | | | |

The RP2350 can't run the Transporter firmware; the app refuses it when you try to flash one.

## Steps (the app walks you through them)

0. **Prepare** (first time, needs internet): downloads the official V15 and V16 firmware
   and JieLi's loader, checks their fingerprints and builds the Pico firmware.
1. **Flash the board**: pick your board in the app, hold its BOOT/BOOTSEL button while
   plugging it in (a drive `RPI-RP2` appears), click the button. Only needed once.
2. **Wire it** as the app's picture shows for your board, FM-1 switched **off**.
3. **Connect FM-1**: click, *then* switch the FM-1 on. It should report chip key `980F`.
   No answer? Switch the FM-1 off and on again while it waits.
4. **Back up**: reads the whole 1 MB flash twice and checks both reads match. Keep it.
5. **Dry run**: shows exactly what would be written; writes nothing. The backup tells the
   app which boot code the FM-1 has, and it picks the matching firmware (see below).
6. **Write V15 / V16**: type `WRITE` to confirm. Writes only the firmware sectors
   (V15: `0x4000–0x92FFF`, V16: `0x4000–0xA8FFF`), verifies each one, then reads
   everything back.
7. Switch off, remove the wires, switch on: the FM-1 boots stock firmware. Update
   afterwards the normal way, **on a full battery**.

### V15 or V16?

The first 16 KB of the flash is the boot code, and it differs between V15 and V16. An FM-1
that was ever updated to V16 has the **V16 boot code**, and V15 firmware does not start on
it: the screen stays black. Since v1.2.0 the app reads the boot code from your backup and
writes the official firmware that matches it:

| Boot code in the backup | Firmware written |
|---|---|
| stock V15 (`d9f43191…`) | official V15 |
| stock V16 (`8f5228c2…`) | official V16 (needs the v1.2.0 Pico firmware) |
| anything else (e.g. m-bootloader from M-Flasher) | official V15, and, if you agree, the stock V15 boot code (v1.3.0+) |

**Foreign boot code (v1.3.0+).** If the boot code is neither stock one, the app asks after
the backup whether to put the stock V15 boot code back. If you agree, steps 5 and 6 write
the V15 firmware where it differs and then the 4 boot code sectors (sector 0 last), each
checked, then a full read-back. The board firmware writes boot code only if it is
byte-for-byte the stock V15 or V16 one. The FM-1 then starts like a factory unit; an
m-bootloader that was there is gone (M-Flasher can install it again). Your backup keeps the
old boot code. If the FM-1 still reaches m-bootloader (hold PLAY at power-on), try that
first.

**Updated from an older version of the app?** Nothing to do by hand. On start the app
prepares the new files by itself (internet once). If the backup shows V16 or foreign boot code
and the board runs older firmware, the app offers to update the board: switch the FM-1
off, click **Yes**, and the board restarts into the new firmware by itself (no BOOT button,
wires can stay). Your backup stays valid; continue with **Dry run**.

The app's Pico firmware is the FM-1 Transporter build with three changes: its hard write
limit is `0xA8FFF` (the end of V16) instead of `0x92FFF`; a separate command that writes
the boot code only when it is the stock V15 or V16 boot code; and a `limits` command so the
app can check which firmware the board runs. Everything above `0xA8FFF` (Bluetooth data,
voices, settings) still can't be written. Source patch and build notes:
[firmware/](firmware/).

Backups and logs are saved in `Documents\FM-1 Unbrick`.

A step-by-step illustrated guide is in [docs/guide.html](docs/guide.html).

## Don't brick it again

- Install **m-bootloader** before trying custom firmware: it gives you a recovery menu.
- Update **on a full battery**, keep the installer tab in the foreground, don't let the PC
  sleep, and **don't close the tab mid-upload** (that's how this project started 😅).
- Make a backup first.

## Troubleshooting

| Symptom | Fix |
|---|---|
| No answer at all | Charge the FM-1; check D+ → pin 1 and D- → pin 2 with a meter; switch the FM-1 off/on while *Connect* waits |
| Stuck after it answered | Click **Re-key**, switch the FM-1 off and on, try *Connect* again |
| "Reset" under *Other devices* in Device Manager | Harmless: an extra interface of the board's firmware |
| "Pico 2 / RP2350 not supported" | Use an RP2040 board (Pico, Pico W, XIAO RP2040, RP2040-Zero) |
| "Already open" message | Only one app window at a time: two copies would fight over the board |
| "cannot write V16" | The board runs firmware from an older app version: accept the app's offer to update it (or click **Flash board**) |
| "V15 firmware does not start with it" | The FM-1 has V16 boot code: the app uses V16 automatically after a fresh backup |
| Black screen, firmware already V15, "head is not a known stock boot head" | Foreign boot code (often m-bootloader): accept the app's offer to restore the stock boot code (v1.3.0+) |
| "cannot write the boot head" | The board runs firmware from an older app version: accept the app's offer to update it |

## Build from source

```powershell
pip install pyserial pyinstaller
winget install JRSoftware.InnoSetup
.\build.ps1 -Version 1.3.0     # -> dist\FM1-Unbrick-Setup.exe
```

Or run the app directly: `python app\fm1_unbrick_app.pyw`.

## ❤ Support

FM-1 Unbrick is free and stays free. If it saved your FM-1 (or your weekend), you can
[**sponsor me on GitHub**](https://github.com/sponsors/Swamp82): it buys
test hardware and keeps the app updated. Thank you!

## Credits

This is a Windows front end. All the hard work is by:

- **Quixotic7** — [MvaveFM1Unbricker](https://github.com/Quixotic7/MvaveFM1Unbricker) (MIT), the
  recovery tool and Transporter firmware used here, vendored in `vendor/`
- **kurogedelic** — [FM-1 Transporter](https://github.com/kurogedelic/FM-1-transporter), the
  RP2040 USB-host idea
- **kagaimiq** — [jl-uboot-tool](https://github.com/kagaimiq/jl-uboot-tool) (MIT), the JieLi
  UBOOT protocol and loader

## Licence and disclaimer

MIT, see [LICENSE](LICENSE). The vendored tool keeps its own MIT licence.

The official FM-1 firmware belongs to M-VAVE and JieLi's loader to JieLi; neither is
included in this repository or the installer. The app downloads them on your PC and checks
their SHA-256 before use.

Not affiliated with M-VAVE. Use at your own risk: always keep the backup the app makes.
