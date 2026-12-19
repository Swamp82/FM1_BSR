These files are copied unchanged from [Quixotic7/MvaveFM1Unbricker](https://github.com/Quixotic7/MvaveFM1Unbricker)
at commit `331f848c96842bd7e3d4ab4bcdc05604fe64f9a2` (MIT, see LICENSE in this folder):

- `fm1_transporter_recover.py`, `fm1_unbrick.py`
- `transporter/placeholder_loader.pattern`

(The upstream `fm1_transporter-a632d92-placeholder.uf2` is replaced by the FM1_BSR build
`fm1_transporter-a632d92-fm1bsr2-placeholder.uf2` (V16 and stock boot code): see
`firmware/README.md`.)

The placeholder firmware contains no JieLi code: the app's **Prepare** step downloads
JieLi's `wl82loader.bin` from kagaimiq/jl-uboot-tool (pinned commit, sha256-checked) and
splices it in on your PC, exactly like the tool's own `setup` command.

**Local patch (FM1_BSR):** `ensure_uboot()` keeps polling `status` for up to 45 s when the
first reply arrives at the ACK, before the PULSE/hand-off has finished (seen on real
hardware: `uboot=0 loader=1` followed by `PULSE ... handing off`). Upstream gave up at once.

**Local patch (FM1_BSR v1.2.0): V16.** `restore` writes the hash-verified official V16
(0x4000..0xA8FFF) when the unit's own boot head (from `--ref`) is the stock V16 one, and
refuses V15 on such a unit (V16 boot head + V15 firmware = black screen). Before a V16 write
it asks the board's firmware for its `limits` and refuses the original V15-only build. New
`--verify-v16`; the dump analysis names the boot head (stock V15 / V16 / unknown).

**Local patch (FM1_BSR v1.3.0): stock boot head.** `restore --verify-v15 --restore-head`
also puts the stock V15 boot head back over one that is neither stock V15 nor V16 (for
example m-bootloader): after the application sectors, sector 0x0 last, through the board
firmware's `whead` command (fm1bsr-2, which accepts only stock V15/V16 head sectors), then a
full read-back. `info` reports whether the board can do it.
