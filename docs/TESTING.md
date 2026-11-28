# Testing a D3S firmware build

This is the procedure used to bring up the patch on a real D3S. It is worth repeating if you change the patch.
Build the test files with `tools/patch_d3s.py` (see the README). Flash them in this order and don't go on until the
current step passes.

| Step | Build | Version shown | Goal |
|---|---|---|---|
| T1 | `--mode version --version 1.04` | A 1.04 | The camera accepts and runs a repacked, modified A firmware |
| T1R | Nikon's `D3SUpdate/D3S_0103.bin` | A 1.03 | You can return to stock (recommended before T2) |
| T2 | `--mode probe --version 1.05` | A 1.05 | The patch point sees every release; release-mode numbering |
| T3 | `--mode trap --version 1.06` | A 1.06 | Trap focus |

Every step uses the flashing procedure in the README. The file on the card is always named `D3S_0103.bin`.

## Settings used

| Setting | Where | Values |
|---|---|---|
| a2 AF-S priority selection | MENU → Custom Settings → a Autofocus → a2 | **Focus** = patch active, **Release** = normal camera |
| Release mode | Release-mode dial, top left (hold the lock button) | S, CL, CH, Q, self-timer, MUP |
| Focus mode selector | Front of the camera, next to the lens mount | S / C / M |
| AF-area mode | Back of the camera | Single point; the focus dot reads from the selected point |

## T1: version-only build

- **Pass:** Firmware version shows **A 1.04, B 1.02**, and the camera behaves exactly as stock.
- If it still shows A 1.03, the update did not take.

## T2: probe

The probe refuses **every** release in release modes 0-2 while a2 = Focus, whatever the lens and focus.

1. **Baseline:** with a2 = Release, take one shot in each dial position. All should fire.
2. **Probe:** with a2 = Focus and a lens in focus, half-press, then press fully and hold for about 3 s in each dial
   position.

| Dial position | Expected with a2 = Release | Expected with a2 = Focus |
|---|---|---|
| S | fires | **does not fire** |
| CL | fires | **does not fire** |
| CH | fires | **does not fire** |
| Q | fires | fires |
| Self-timer | fires | fires |
| MUP | fires | fires |

- While a release is blocked, metering, AF, the viewfinder display and AF-ON all still work. Only the shutter is
  blocked.
- If S/CL/CH fire with a2 = Focus, the hook is not on that release path. Don't flash T3.
- If a different set of modes is blocked, the release-mode numbering differs, and the `cmp #2` test must change.

**Result on the test camera: exactly as expected.**

## T3: trap focus

Settings: a2 = Focus, a non-CPU manual lens (f/5.6 or faster), release mode S, single-point AF with the point on
the subject.

| # | Action | Expected |
|---|---|---|
| 1 | Defocus the lens, then press and hold the release | No shot; the viewfinder shows the arrows |
| 2 | Still holding, turn the focus ring through focus | Fires the moment the focus dot lights |
| 3 | Pre-focus on a spot, hold the release, let the subject reach that distance | Fires when the subject is sharp |
| 4 | CH / CL, hold through focus | Fires continuously while the dot is lit, stops when focus is lost |
| 5 | a2 = Release | Fires immediately (stock) |
| 6 | AF lens, selector on S or C | Normal Nikon AF behaviour |
| 7 | AF lens, selector or lens switch on M | Trap focus works |
| 8 | Q, self-timer, MUP | Stock |

**Result on the test camera: all 8 behaved as expected.**

## If something goes wrong

| Symptom | Action |
|---|---|
| Version unchanged after the update | File name or location wrong. Reformat the card and retry once. |
| The camera won't fire | Set a2 = Release, then revert to stock if needed. |
| Errors, lock-up, odd displays | Remove the battery for 10 s, restart, flash Nikon's stock package. |
| Fires immediately with a2 = Focus (T3) | The focus-mode or focus-indicator address doesn't match. A NEF taken at that moment helps diagnose it. |
