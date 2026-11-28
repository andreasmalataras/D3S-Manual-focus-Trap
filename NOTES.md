# Nikon D3S firmware A 1.03: reverse-engineering notes

These notes cover the port of the D3 trap-focus patch
([marcuslow/D3-Manual-focus-Epic](https://github.com/marcuslow/D3-Manual-focus-Epic), see its NOTES.md section 9)
to the D3S. Every D3 address below comes from that project's notes; the D3S addresses were found by matching code.

## 1. Files

- Nikon package `D3S_0103.bin` (7,864,450 B), from `F-D3S-V103W.exe` (a RAR self-extractor; 7-Zip opens it
  without running it). SHA-256 `fb8d5380…cd30`.
- Encryption: `plain[i] = enc[i] ^ T1[i & 0xff] ^ T2[(i >> 8) & 0xff] ^ T3[(i >> 16) & 0xff]`. The tables are in
  nikon-firmware-tools `FirmwareUtils.java` (the "standard" set). The decrypted package starts with a fixed 32-byte
  header, then u32 count = 2, u32 header length = 0x70, and one 32-byte entry per file (16-byte name, offset,
  length).
- Contents:
  - `ad3s010300.bin`: A, 0x80002 B, base 0x80000, Fujitsu FR big-endian. SHA-256 `d4cd0208…24e0`.
  - `bd3s102a.bin`: B, 0x700000 B. SHA-256 `01212a17…1819`.
- Each file ends in CRC16-CCITT/XMODEM (poly 0x1021, init 0), big-endian. After the last file comes a package CRC
  (same polynomial, init 0xCD18, over everything before it), then 14 zero bytes. Repacking the decrypted stock files
  reproduces Nikon's file byte for byte.
  - Side effect: because each file carries its own CRC, the package CRC doesn't depend on the file contents, so it
    stays 0x1BF4 for every build.

## 2. D3 → D3S mapping (A firmware)

| Item | D3 A 2.03 | D3S A 1.03 | How the D3S address was found |
|---|---|---|---|
| Release decision routine (runs every tick while the release is held) | `0x9aa8c` | `0x9cda4` | `stm1`, then r8 = 0x3fec7, r9 = 0x3f718, r10 = 0x3fec4 (reason), r11 = 0x3f114 (S2/S1) |
| Focus-priority hold block | `0x9b3aa`-`0x9b4e8` | `0x9d6f6`-`0x9d886` | Same code; registers r10/r11 swapped |
| Hold exit (reason 0x3e) | `0x9b4d6` | `0x9d872` | Unique byte pattern `8b80 a420 80e0 a448 9028 c3e0` |
| Patch hook | `0x9b3d8` | `0x9d6f6` | Only entry into the block: 6 conditional branches, none into its middle |
| Release mode (0 S, 1 CL, 2 CH) | `0x3f6ba` | `0x3f6cc` | Same `cmp #0..#5` usage pattern; confirmed on camera with the probe |
| Effective focus mode (bits 1:0, 0 = M) | `0x3f6bd` | `0x3f6cf` | Hold block `&0xf == 1` (AF-S) / `== 2` (AF-C) |
| a2 AF-S priority (bit 5, 0 = Focus) | `0x3f874` | `0x3f889` | Hold block `btsth #2` |
| a1 AF-C priority (bits 7:6) | `0x3f874` | `0x3f889` | Hold block `btsth #0xc` |
| AF "OK to release" | `0x3fa16` | `0x3fa3c` | Hold block; the D3S adds a compare with `0x3fa06` |
| Viewfinder focus indicator (1 dot, 2/4 arrows, 0xe can't focus) | `0x3fa21` | `0x3fa47` | Identical routine: D3 `0xce860`, D3S `0xce5bc` |
| AF state bits | `0x3fa23` | `0x3fa49` | Same routine |
| Boot validity marker (8 B, compared with `0xffbf8` by `0xf8060`) | `0xf2ff8` | `0xf3ff8` | Same boot check |
| Code cave (unused 0xff, unreferenced) | `0xf2d04`-`0xf2ff8` | `0xf3d94`-`0xf3ff8` | `ff` scan + no cross-references |
| Version header (A version bytes) | `0x80000/1` = `02 03` | `0x80000/1` = `01 03` | Read at `0x9f734` into item 2 (`0x3f867`..) |
| Runtime data sector / boot + flash writer (don't use) | `0xf4000`-`0xf7fff` / `0xf8000`-`0xfbfff` | same | |

The D3S release-mode dial adds **Q**. The probe build showed that Q is **not** one of values 0-2, so the condition
"release mode ≤ 2" means S/CL/CH on the D3S, as on the D3.

## 3. Hold block (D3S, excerpt)

```
09d6f6: 9b3cf6c6  ldi:20 #0x3f6c6,r12     <- hook replaces these 6 bytes
09d6fa: 06c0      ldub   @r12,r0
09d6fc: a810      cmp    #1,r0            ; reason 0x3d check (stock)
...
09d7a0: 9b3cf6cf  ldi:20 #0x3f6cf,r12     ; focus mode
09d7a6: c0f1 8210 and    #0xf
09d7aa: a810      cmp    #1,r0            ; AF-S?
...
09d7b6: 9b3cfa3c  ldi:20 #0x3fa3c,r12     ; AF OK to release?
09d7bc: a800      cmp    #0,r0
09d7be: e259      beq    0x9d872          ; -> hold
...
09d872: 8b80      mov    r8,r0            ; hold exit
09d874: a420      add    #2,r0
09d876: 80e0      bandl  #0xe,@r0
09d878: a448      add    #4,r8
09d87a: 9028      borl   #0x2,@r8
09d87c: c3e0      ldi:8  #0x3e,r0         ; reason 0x3e
09d87e: 16a0      stb    r0,@r10
09d880: 9b9cdba0  ldi:20 #0x9dba0,r12
09d884: 9f0c      jmp:d  @r12
09d886: c014      ldi:8  #0x1,r4
```

## 4. Patch (A 1.06)

```
hook  09d6f6: 9bfc3da0  ldi:20 #0xf3da0,r12
      09d6fa: 970c      jmp    @r12

cave  0f3da0: 9b3cf6cc  ldi:20 #0x3f6cc,r12   ; release mode
      0f3da4: 06c0      ldub   @r12,r0
      0f3da6: a820      cmp    #2,r0
      0f3da8: ef10      bhi    stock          ; not S/CL/CH
      0f3daa: 9b3cf6cf  ldi:20 #0x3f6cf,r12   ; effective focus mode
      0f3dae: 883c      btstl  #0x3,@r12
      0f3db0: e30c      bne    stock          ; AF active: Nikon's own logic
      0f3db2: 9b3cf889  ldi:20 #0x3f889,r12   ; a2
      0f3db6: 892c      btsth  #0x2,@r12
      0f3db8: e308      bne    stock          ; a2 = Release
      0f3dba: 9b3cfa47  ldi:20 #0x3fa47,r12   ; focus indicator
      0f3dbe: 06c0      ldub   @r12,r0
      0f3dc0: a810      cmp    #1,r0
      0f3dc2: e203      beq    stock          ; dot lit: fire
      0f3dc4: 9b9cd872  ldi:20 #0x9d872,r12
      0f3dc8: 970c      jmp    @r12           ; hold this tick
stock 0f3dca: 9b3cf6c6  ldi:20 #0x3f6c6,r12   ; displaced instructions
      0f3dce: 06c0      ldub   @r12,r0
      0f3dd0: 9b9cd6fc  ldi:20 #0x9d6fc,r12
      0f3dd4: 970c      jmp    @r12
```

- Only r0 and r12 are used. The displaced instructions overwrite both anyway, so no state leaks. The D3 version
  also used r1.
- The probe build (A 1.05) is the same code without the focus-mode and focus-indicator tests.
- Bytes changed in A versus stock: trap build 62 (version byte, hook, 54-byte cave, CRC). B is unchanged.

## 5. Differences from the D3 patch

- **Hook position:** the D3 hook sat on a `release mode == 3` test that the D3S restructured. On the D3S the hook is
  one block earlier, at the single entry of the hold block, before the reason-0x3d check. When the trap holds, it
  jumps straight to the reason-0x3e exit; otherwise the stock code runs unchanged from `0x9d6fc`.
- **Hold exit:** the D3S exit stores the reason code before the `jmp:d` and sets r4 = 1 in its delay slot. The cave
  jumps to the start of the exit, so this is handled by Nikon's code.

## 6. Tools

- `tools/frdis.py IMAGE 80000 START END` disassembles the A image (encodings from nikon-firmware-tools
  `FrInstructionSet.java`; checked against the D3 notes' listings).
- `tools/xref.py IMAGE ADDR` lists ldi/branch references to ADDR. `--into LO HI` lists branches into a range from
  outside it; `--ctx ADDR` shows ldi references with the following instructions.
