# FM1_BSR Transporter firmware (V16-capable)

`vendor/MvaveFM1Unbricker/transporter/fm1_transporter-a632d92-v16-placeholder.uf2` is
[kurogedelic/FM-1-transporter](https://github.com/kurogedelic/FM-1-transporter) at commit
`a632d923203170e3a08565f4056dbb3fd3d65ca5` with [`fm1bsr-v16.patch`](fm1bsr-v16.patch):

- write limit `JL_WRITE_END` 0x93000 -> 0xA9000 (the official V16 firmware ends at 0xA8FFF);
  below 0x4000 (boot head) and from 0xA9000 up (settings, Bluetooth data, voices) stay refused;
- a `limits` command (`OK wmin=4000 wend=A9000 tag=fm1bsr-v16-1`), so the app can tell this
  build from the original one (which answers `ERR unknown`).

The host tool writes past 0x92FFF only for the hash-verified official V16, and only to a unit
whose own boot head is the stock V16 one.

As upstream, it is built with a placeholder where JieLi's `wl82loader.bin` goes; the app's
Prepare step downloads the loader (sha256-checked) and splices it in on your PC.

Build (Windows; same toolchain as upstream):

- pico-sdk 2.2.0 (with `lib/tinyusb`), Arm GNU Toolchain 14.2.Rel1,
  pico-sdk-tools 2.2.0 (pioasm) and picotool 2.2.0-a4 prebuilt for Windows, CMake, Ninja
- `git submodule update --init` in FM-1-transporter, `git apply fm1bsr-v16.patch`
- `cmake -G Ninja -DPICO_BOARD=seeed_xiao_rp2040 -DFM1T_LOADER_BIN=<placeholder_loader.pattern> ...`
  (CMake 4 needs `CMAKE_POLICY_VERSION_MINIMUM=3.5`)

| File | sha256 |
|---|---|
| placeholder build | `d52f358ee4146a3fb3b44d65cca3bdb7269492d2305d433c8d8d7ea8a1189f56` |
| after splicing the loader (what is flashed) | `de830b8eb91eef9b1ec903ae538fb10ae5ac5415c345b619a651a7f0adb46368` |

A rebuild of the unmodified a632d92 with this toolchain differs from upstream's prebuilt
placeholder only in the build date and one 4-byte C library stub, so the Transporter code
itself is the same.
