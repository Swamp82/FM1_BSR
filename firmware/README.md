# FM1_BSR Transporter firmware (`fm1bsr-2`)

`vendor/MvaveFM1Unbricker/transporter/fm1_transporter-a632d92-fm1bsr2-placeholder.uf2` is
[kurogedelic/FM-1-transporter](https://github.com/kurogedelic/FM-1-transporter) at commit
`a632d923203170e3a08565f4056dbb3fd3d65ca5` with [`fm1bsr-2.patch`](fm1bsr-2.patch):

- write limit `JL_WRITE_END` 0x93000 -> 0xA9000 (the official V16 firmware ends at 0xA8FFF);
  from 0xA9000 up (settings, Bluetooth data, voices) stays refused;
- a `whead ADDR CRC32` command that writes one boot-head sector (0x0000..0x3FFF), **only** if
  that sector is byte-for-byte the stock V15 or V16 head's (its CRC32 must be in a table built
  into the firmware). It puts the stock boot code back over a foreign one such as
  M-Flasher's m-bootloader. `wsec` still refuses everything below 0x4000;
- a `limits` command (`OK wmin=4000 wend=A9000 tag=fm1bsr-2 head=stock`), so the app can tell
  this build from v1.2.0's `fm1bsr-v16-1` (no `head=`) and the original (`ERR unknown`).

The host tool writes past 0x92FFF only for the hash-verified official V16, and only to a unit
whose own boot head is the stock V16 one. It writes the boot head only with `restore
--verify-v15 --restore-head` (the verified official V15), only over a head that is neither
stock V15 nor V16, after the application sectors, sector 0x0 last, and checks every sector
and a final full read. The Transporter reaches the chip's mask-ROM boot mode without running
the head, so an interrupted head write can be repeated.

Stock head sector CRC32s (zlib), from the official packages:

| | 0x0000 | 0x1000 | 0x2000 | 0x3000 |
|---|---|---|---|---|
| V15 (head sha256 `d9f43191…`) | `0F786DBA` | `AD33C114` | `AA160F5E` | `82E6A86B` |
| V16 (head sha256 `8f5228c2…`) | `BD2B68C1` | `6A58F2BE` | `46272421` | `C56B1292` |

As upstream, it is built with a placeholder where JieLi's `wl82loader.bin` goes; the app's
Prepare step downloads the loader (sha256-checked) and splices it in on your PC.

Build (Windows; same toolchain as upstream):

- pico-sdk 2.2.0 (with `lib/tinyusb`), Arm GNU Toolchain 14.2.Rel1,
  pico-sdk-tools 2.2.0 (pioasm) and picotool 2.2.0-a4 prebuilt for Windows, CMake, Ninja
- `git submodule update --init` in FM-1-transporter, `git apply fm1bsr-2.patch`
- `cmake -G Ninja -DPICO_BOARD=seeed_xiao_rp2040 -DFM1T_LOADER_BIN=<placeholder_loader.pattern> ...`
  (CMake 4 needs `CMAKE_POLICY_VERSION_MINIMUM=3.5`)

| File | sha256 |
|---|---|
| placeholder build | `e2bbf9b06775dc7675731071a492b03b07192928bcea61ee85ae52dfa2e44f77` |
| after splicing the loader (what is flashed) | `dd6a58d3913e1f42234bfc5b033e4f6dc6f7eadf87f372efb45526876459b0fe` |

A rebuild of the unmodified a632d92 with this toolchain differs from upstream's prebuilt
placeholder only in the build date and one 4-byte C library stub, so the Transporter code
itself is the same.
