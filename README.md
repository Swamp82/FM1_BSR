# FM1_BSR — M-VAVE FM-1 Black Screen Rescue

[![Sponsor](https://img.shields.io/badge/Sponsor-%E2%9D%A4-db61a2?logo=githubsponsors&logoColor=white)](https://github.com/sponsors/Swamp82)

Bring a completely dead (black screen, no USB) **M-VAVE FM-1** back to life with a
**Raspberry Pi Pico** and three wires, from a Windows PC. No soldering inside the FM-1, no
opening the case.

## ⬇ Download

**[FM1-Unbrick-Setup.exe](https://github.com/Swamp82/FM1_BSR/releases/latest/download/FM1-Unbrick-Setup.exe)**
(Windows 10/11, ~11 MB, no admin rights needed)

All versions: [Releases](https://github.com/Swamp82/FM1_BSR/releases)

> Windows SmartScreen may say "Windows protected your PC" because the installer is not
> code-signed. Click **More info → Run anyway**. The SHA-256 of each installer is listed on
> its release page.

## What you need

- A Raspberry Pi Pico (RP2040) and a micro-USB cable to your PC
- A USB-C cable you can cut open (or a USB-C breakout / pigtail)
- The FM-1 with a **charged battery** — it runs on its own battery during the rescue

## Wiring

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

0. **Prepare** (first time, needs internet): downloads the official V15 firmware and
   JieLi's loader, checks their fingerprints and builds the Pico firmware.
1. **Flash the Pico**: hold BOOTSEL while plugging the Pico in, click the button.
2. **Wire it** as above, FM-1 switched **off**.
3. **Connect FM-1**: click, *then* switch the FM-1 on. It should report chip key `980F`.
   No answer? Switch the FM-1 off and on again while it waits.
4. **Back up**: reads the whole 1 MB flash twice and checks both reads match. Keep it.
5. **Dry run**: shows exactly what would be written; writes nothing.
6. **Write V15**: type `WRITE` to confirm. Writes only the 143 firmware sectors
   (`0x4000–0x92FFF`), verifies each one, then reads everything back.
7. Switch off, remove the wires, switch on: the FM-1 boots stock V15. Update to newer
   firmware afterwards the normal way, **on a full battery**.

Backups and logs are saved in `Documents\FM-1 Unbrick`.

A step-by-step illustrated guide is in [docs/guide.html](docs/guide.html).

## Troubleshooting

| Symptom | Fix |
|---|---|
| No answer at all | Charge the FM-1; check D+ → pin 1 and D- → pin 2 with a meter; switch the FM-1 off/on while *Connect* waits |
| Stuck after it answered | Click **Re-key**, switch the FM-1 off and on, try *Connect* again |
| "Reset" under *Other devices* in Device Manager | Harmless: an extra interface of the Pico firmware |
| V16 refused | Expected: V16 doesn't fit the area this method can write. Restore V15, then update normally |

## Build from source

```powershell
pip install pyserial pyinstaller
winget install JRSoftware.InnoSetup
.\build.ps1 -Version 1.0.0     # -> dist\FM1-Unbrick-Setup.exe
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
