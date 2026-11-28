# D3S Manual Focus Trap

Custom firmware patch for the **Nikon D3S** (firmware A 1.03 / B 1.02), for shooting with manual-focus lenses.
It adds **trap focus**: hold the shutter release and the camera fires only once the viewfinder focus dot (●)
lights.

This is a port of **[marcuslow/D3-Manual-focus-Epic](https://github.com/marcuslow/D3-Manual-focus-Epic)**, the
trap-focus patch for the original Nikon D3. All the credit for the idea, the reverse engineering of the release
logic and the patch design goes to that project. This repository finds the same code in the D3S firmware, adapts
the patch to its addresses, and handles the D3S's encrypted firmware package. The port was done mainly by Claude,
Anthropic's AI model (see [Authors](#authors)).

> [!WARNING]
> **Disclaimer: use at your own risk. This could brick your camera.**
>
> - This is unofficial, reverse-engineered firmware. It is not affiliated with, endorsed by or supported by Nikon.
>   Flashing modified firmware may void any remaining warranty or service support.
> - A bad flash, a power loss during an update, or a bug in the patch **can leave your camera unusable**. The
>   authors take no responsibility for any damage, data loss or bricked cameras.
> - Nikon's original firmware is provided in [`D3SUpdate/`](D3SUpdate/) so you can go back to stock. **Reverting
>   only works while the camera can still start and run the firmware updater from the Setup menu.**
> - The software is provided "as is", with no warranty of any kind.
>
> Read the whole README before you flash.

## Downloads

| File | Version shown on camera | Contents | Status |
|---|---|---|---|
| [`release/A-1.06-trap-focus/D3S_0103.bin`](release/A-1.06-trap-focus/D3S_0103.bin) | **A 1.06** / B 1.02 | Trap focus for manual focus | ✅ Tested on a D3S |
| [`D3SUpdate/D3S_0103.bin`](D3SUpdate/D3S_0103.bin) | A 1.03 / B 1.02 | Original Nikon firmware package | Stock, for reverting |

The D3S has two firmware chips. **A** is the sub-CPU, which handles the shutter release, AF, metering and the
top/rear LCDs. **B** is the main CPU, which handles menus, image processing and EXIF. Nikon ships both in one
encrypted file, `D3S_0103.bin`. The patched package changes **only A**; the B firmware inside it is byte-identical
to Nikon's 1.02.

### SHA-256

```
8088de4aa0775585acc9f16c01f7c97da356f34551329c20e11a4f983520119a  release/A-1.06-trap-focus/D3S_0103.bin
fb8d538043628c95bbcca18fc73ff1fb841879ebd8b02f981425fe9ea034cd30  D3SUpdate/D3S_0103.bin   (stock)
```

Check your download before you copy it to the card: `shasum -a 256 D3S_0103.bin` on macOS/Linux, or
`Get-FileHash D3S_0103.bin` in Windows PowerShell.

## Feature: trap focus (A 1.06)

When **all** of these are true, holding the shutter release does **not** fire until the focus dot (●) lights in
the viewfinder. Then it fires.

- The effective focus mode is Manual: a non-CPU lens (AI/AI-S/Series E…) with the selector in any position, or any
  lens with the focus-mode selector (or the lens's own switch) on **M**.
- Custom setting **a2 (AF-S priority selection) = Focus**.
- Release mode is **S, CL or CH**.

Set **a2 = Release** to turn it off and get normal behaviour. As on the D3, a2 is the switch because the camera
can't read the focus-mode selector when a non-CPU lens is mounted.

To use it: select single-point AF and put the focus point on the spot where the subject will be, pre-focus there,
hold the release fully down and wait. The camera fires the moment the electronic rangefinder says it's in focus.
In CL/CH it keeps firing while the dot is lit.

Everything else is stock: AF lenses in S or C behave normally, and Q, self-timer and MUP are not affected.

> [!NOTE]
> With a2 = Focus and a manual lens, the camera will not fire unless the dot lights. That includes dark or
> low-contrast scenes and lenses slower than f/5.6. Switch a2 to Release if you need to shoot anyway.

## How to flash

1. Fully charge an EN-EL4a/EN-EL4 battery. The updater refuses to run on a low battery.
2. Format a CF card in the camera.
3. Copy **one** `D3S_0103.bin` into the **root** of the card. It must keep that exact name.
4. Put the card in slot 1, then go to **Setup menu → Firmware version → Update** and follow the prompts. Don't turn
   the camera off or open the card door during the update.
5. When it finishes, switch off, switch on, and check **Firmware version**. For the trap-focus build it must say
   **A 1.06, B 1.02**.

## How to revert to stock

Flash Nikon's original [`D3SUpdate/D3S_0103.bin`](D3SUpdate/D3S_0103.bin) the same way. It brings back **A 1.03**.
You can also download it from Nikon's download centre ("D3S Firmware A 1.03 / B 1.02", `F-D3S-V103W.exe` or
`F-D3S-V103M.dmg`).

## Testing done

The patch was brought up on a real D3S in three steps, following the same approach as the D3 project. All three
passed. See [`docs/TESTING.md`](docs/TESTING.md) for the full procedure.

| Build | Purpose | Result |
|---|---|---|
| A 1.04, version byte only | Does the D3S accept a repacked, modified A firmware? | ✅ Shows A 1.04, camera normal |
| A 1.05, probe | Does the patch point see every release? Which release modes are 0-2? | ✅ S/CL/CH blocked with a2 = Focus; Q, self-timer and MUP never blocked |
| A 1.06, trap focus | The feature | ✅ Works as described above |

## Building from source

Requires Python 3 and no other packages. You need two inputs that aren't stored in this repository's tools:

- Nikon's `D3S_0103.bin`: use [`D3SUpdate/D3S_0103.bin`](D3SUpdate/D3S_0103.bin), or extract it from Nikon's
  `F-D3S-V103W.exe` (a self-extracting RAR, opens with 7-Zip) or `.dmg`.
- `FirmwareUtils.java` from Simeon Pilgrim's
  [nikon-firmware-tools](https://github.com/simeonpilgrim/nikon-firmware-tools/blob/master/Java/Emulator/src/main/com/nikonhacker/encoding/FirmwareUtils.java).
  It holds Nikon's XOR key tables, which the tools read at run time.

```sh
# trap focus, reported as A 1.06 (matches the release file)
python3 tools/patch_d3s.py --tables FirmwareUtils.java --stock D3SUpdate/D3S_0103.bin --out build --mode trap --version 1.06

# the two test builds
python3 tools/patch_d3s.py --tables FirmwareUtils.java --stock D3SUpdate/D3S_0103.bin --out build-probe --mode probe --version 1.05
python3 tools/patch_d3s.py --tables FirmwareUtils.java --stock D3SUpdate/D3S_0103.bin --out build-ver --mode version --version 1.04

# decrypt a package and check every CRC
python3 tools/nikon_pkg.py unpack FirmwareUtils.java D3SUpdate/D3S_0103.bin unpacked
```

The builder refuses any input that isn't Nikon's exact stock file (SHA-256 checked). Builds are reproducible: the
trap build must match the SHA-256 above.

## How it works (short version)

`D3S_0103.bin` is XOR-encrypted with three 256-byte key tables, indexed by bits 0-7, 8-15 and 16-23 of the byte
offset. Inside are `ad3s010300.bin` (A, 512 KiB, Fujitsu FR code at 0x80000) and `bd3s102a.bin` (B, 7 MiB). Each
file ends in a CRC16-XMODEM, followed by a package CRC.

The D3S A firmware contains the same release-decision code as the D3, with RAM variables moved and two registers
swapped. The patch:

- **Hook:** replaces 6 bytes at `0x9D6F6`, the only entry point into Nikon's focus-priority "hold" block, with a
  jump to new code at `0xF3DA0` (an unused `0xFF` gap below the boot validity marker at `0xF3FF8`).
- **Hold:** if release mode is S/CL/CH, focus mode is manual, a2 = Focus and the viewfinder focus indicator isn't
  "in focus", the new code jumps to Nikon's own hold exit at `0x9D872`. That exit refuses the release for this tick,
  and the camera asks again on the next tick while the button is held.
- **Otherwise:** it runs the 6 displaced bytes and returns.

The D3 → D3S address mapping and how each address was found are in [`NOTES.md`](NOTES.md).

## Repository layout

| Path | Contents |
|---|---|
| `release/` | Ready-to-flash patched firmware package |
| `D3SUpdate/` | Nikon's original D3S firmware package (A 1.03 / B 1.02), for reverting |
| `tools/patch_d3s.py` | One-step builder: stock package → patched, re-encrypted package |
| `tools/nikon_pkg.py` | Decrypt/unpack and repack/encrypt Nikon firmware packages, with CRC checks |
| `tools/frdis.py` | Small Fujitsu FR disassembler for the A firmware |
| `tools/xref.py` | Cross-reference search (who loads an address / branches to it) |
| `NOTES.md` | Reverse-engineering notes: addresses, D3 → D3S mapping, patch listing |
| `docs/TESTING.md` | Step-by-step test procedure (version build → probe → trap focus) |

## Authors

- **Claude (Anthropic's AI model, Claude Opus 5.5), main contributor:** downloaded and decrypted the D3S
  firmware, wrote the FR disassembler and tools, found the D3S patch points, wrote the patch and builder, and wrote
  the documentation.
- **The repository owner:** project lead. Tested every build on a real Nikon D3S and published the work.

## Credits and legal

- **[marcuslow/D3-Manual-focus-Epic](https://github.com/marcuslow/D3-Manual-focus-Epic):** the original D3
  trap-focus patch and the reverse-engineering notes this port is based on.
- **Simeon Pilgrim and the NikonHacker team
  ([nikon-firmware-tools](https://github.com/simeonpilgrim/nikon-firmware-tools)):** the Nikon firmware package
  format and encryption.
- The original firmware is © Nikon Corporation. It is included unmodified so people can revert, and it remains
  Nikon's property. The patched package contains Nikon's firmware with the changes described above.
- The scripts and notes in this repository are released under the [MIT License](LICENSE).
