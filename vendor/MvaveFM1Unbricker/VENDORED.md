These files are copied unchanged from [Quixotic7/MvaveFM1Unbricker](https://github.com/Quixotic7/MvaveFM1Unbricker)
at commit `331f848c96842bd7e3d4ab4bcdc05604fe64f9a2` (MIT, see LICENSE in this folder):

- `fm1_transporter_recover.py`, `fm1_unbrick.py`
- `transporter/fm1_transporter-a632d92-placeholder.uf2`, `transporter/placeholder_loader.pattern`

The placeholder firmware contains no JieLi code: the app's **Prepare** step downloads
JieLi's `wl82loader.bin` from kagaimiq/jl-uboot-tool (pinned commit, sha256-checked) and
splices it in on your PC, exactly like the tool's own `setup` command.

**Local patch (FM1_BSR):** `ensure_uboot()` keeps polling `status` for up to 45 s when the
first reply arrives at the ACK, before the PULSE/hand-off has finished (seen on real
hardware: `uboot=0 loader=1` followed by `PULSE ... handing off`). Upstream gave up at once.
