# webgpu-f16-roundtrip-test

**Test your browser: https://lostbeard.github.io/webgpu-f16-roundtrip-test/**

**Reported:** Chromium issue [591244206](https://issues.chromium.org/issues/591244206) (Dawn / Tint) and
[gfx-rs/wgpu#11161](https://github.com/gfx-rs/wgpu/issues/11161) (naga): Firefox fails the same way on the same GPUs.

In WGSL, `f32(f16(x))` must give `x` rounded to f16. Through Dawn's Vulkan backend on Mesa it gives `x` itself: the f16
rounding is gone. Measured in Chromium on Intel GPU hardware (Mesa ANV) and in Dawn on Mesa llvmpipe. `quantizeToF16(x)`, the WGSL builtin for the same round trip, and a value stored
to an `array<f16>` are both rounded correctly on the same device. On D3D12 (an RTX 4070) every case is correct.

| Case | WGSL | Intel HD Graphics 620 (Mesa 25.0.7 ANV), Chromium 158 Vulkan, Linux | Mesa llvmpipe 25.2.8, Dawn Vulkan | RTX 4070, Dawn D3D12 |
|---|---|---|---|---|
| `A_convertRoundTrip` | `f32(f16(x))` | **WRONG: 4096 of 4096** | **WRONG: 4096 of 4096** not f16 values | OK |
| `B_roundTripThroughAdd` | `f32(f16(x) + 0.0h)` | **WRONG: 4096 of 4096** | **WRONG: 4096 of 4096** | OK |
| `C_roundTripThroughLet` | `let h = f16(x); f32(h)` | **WRONG: 4096 of 4096** | **WRONG: 4096 of 4096** | OK |
| `D_f16Division` | `f32(f16(x) / f16(y))` | OK (the 54 subnormal quotients flushed to zero, which WGSL allows) | OK | OK |
| `E_quantizeToF16` | `quantizeToF16(x)` | OK | OK | OK |
| `F_storedAsF16` | `outh[i] = f16(x)`, read on the host | OK | OK | OK |

For example `x = 23.19112205505371`: `f32(f16(x))` returned `23.19112205505371`; the f16 value is `23.1875`.

Measured 2026-11-27 with Node 24 and Google Dawn (npm `webgpu` 0.6.2): `DAWN_OPTIONS=backend=vulkan` on Ubuntu 24.04 (WSL2)
with Mesa 25.2.8 llvmpipe (LLVM 20.1.2), and the default D3D12 backend on Windows 11 with an NVIDIA GeForce RTX 4070
(driver 32.0.16.2114). 4,096 inputs per case: f32 values that are not f16 values, across the f16 normal range. The page,
in Chrome 159 on the same Windows machine (D3D12): all six cases OK.

Measured 2026-11-28 on real GPU hardware with the live page: Chromium 158.0.8127.88 on Linux Mint 22.3 (booted from USB,
kernel 6.14.0-37), a laptop's Intel HD Graphics 620 (Kaby Lake GT2, adapter `intel / gen-9`) on Mesa's ANV Vulkan driver,
Mesa 25.0.7-0ubuntu0.24.04.2 (Vulkan 1.4.305), WebGPU on Vulkan through `chrome://flags` (`#enable-unsafe-webgpu`,
`#enable-vulkan`, `#force-enable-webgpu-interop`). Same result as llvmpipe for A, B and C, so two Mesa releases (25.0.7
ANV, 25.2.8 llvmpipe) and two drivers show it. Dawn directly on the same Intel GPU (Node v22, npm `webgpu` 0.6.2,
`DAWN_OPTIONS=backend=vulkan`): the same six results, so it is not Chromium-specific.

Firefox 160 (WebGPU through wgpu/naga, not Dawn/Tint) on the Windows RTX 4070 machine: all six cases OK
([results/firefox160-windows-rtx4070.txt](results/firefox160-windows-rtx4070.txt)). That is D3D12, where Chrome is also
correct.

**Firefox on the Linux Intel laptop reproduces it**: Firefox 146.0.1, same Intel HD 620 / Mesa 25.0.7, only
`dom.webgpu.enabled` set: A, B and C wrong 4096 of 4096, D, E and F OK
([results/firefox146-linux-mint-intel-hd620.txt](results/firefox146-linux-mint-intel-hd620.txt)). Firefox's WebGPU uses
wgpu/naga, not Dawn/Tint, so two independent WGSL compilers give the same unrounded result on Vulkan + Mesa: neither
marks the conversions so that the driver must keep the rounding.

**Not only Mesa: the same Intel GPU on Windows, with Intel's own driver (31.0.101.2145), does not round either**, on
Vulkan and on D3D12, in Chrome 158, Edge 158, Dawn directly and Firefox 161 (wgpu/naga), and there even native f16 division is unrounded (case D
wrong 4096 of 4096: `f16(x) / f16(y)` for x = 23.19112205505371, y = -5.2134928703308105 gives -4.448288917541504; the
f16 value is -4.4453125). `quantizeToF16` and a stored f16 are correct on every device measured so far
([results/windows10-intel-hd620-and-geforce-940mx.txt](results/windows10-intel-hd620-and-geforce-940mx.txt)). This is
Chrome's default configuration on Windows.

AMD Radeon RX 590 (Polaris, Windows 10, driver 31.0.21925.1001): no `shader-f16` on D3D12 or Vulkan, so not testable
([results/windows10-amd-rx590.txt](results/windows10-amd-rx590.txt)).

`D_f16Division` there returned 0 for exactly the 54 inputs whose f16 quotient is subnormal (the first:
`x = -0.0005075327935628593`, `y = 8.550524711608887`, f16 quotient `-0.00005936622619628906`). That is allowed: WGSL lets
the inputs and outputs of the operations listed under floating point accuracy, division among them, be flushed to zero
([Differences from IEEE-754](https://www.w3.org/TR/WGSL/#differences-from-ieee754)). The page now counts such a zero as
an f16 value and reports how many there were, so the table shows only the conversion bug. Rerun on the same laptop with
the updated page: A, B and C wrong 4096 of 4096, D OK with 54 subnormal results flushed to zero, E and F OK (full log:
[results/intel-gen9-anv-chromium158-linux-mint.txt](results/intel-gen9-anv-chromium158-linux-mint.txt)).

## Why it happens

- **WGSL requires the rounding.** [WGSL 15.7.6, Floating Point Conversion](https://www.w3.org/TR/WGSL/#floating-point-conversion):
  when X is not exactly representable in the destination type T and lies between two adjacent finite values of T, "XOut is
  one of those two values". So `f32(f16(x))` is an f16 value; `x` itself is not a permitted result.
- **Vulkan allows the driver to drop it, unless the SPIR-V says otherwise.** The Vulkan SPIR-V environment
  ([Precision and Operation of SPIR-V Instructions](https://registry.khronos.org/vulkan/specs/latest/html/vkspec.html#spirvenv-precision-operation)):
  "If the operation is not decorated NoContraction then the flags AllowContract, AllowReassoc, AllowRecip, and
  AllowTransform are assumed", and [SPV_KHR_float_controls2](https://github.com/KhronosGroup/SPIRV-Registry/blob/main/extensions/KHR/SPV_KHR_float_controls2.asciidoc)
  defines AllowContract as "Rounding steps may be eliminated or may preserve higher bit-depth than the specified types."
- **Mesa does drop it.** NIR's algebraic optimizer has a fast-math rule `~f2f32(f2f(a)) -> f2f32(a)`, which applies to an
  inexact (not NoContraction) conversion pair.

So the SPIR-V that Dawn (and wgpu/naga) generates for an f32 -> f16 -> f32 round trip has to carry the WGSL requirement (for example
`NoContraction` on the conversions, or `OpQuantizeToF16`, which the same driver rounds correctly: case E). As emitted now,
a conforming Vulkan driver may return the unrounded value.

Who it affects: WebGPU code that relies on f16 rounding (emulating .NET `Half` / numpy `float16` / PyTorch fp16 results
exactly, mixed-precision inference that expects fp16 intermediates) on Chrome or Dawn over Vulkan with a Mesa driver.
Measured on Intel (ANV) hardware in Chromium and on llvmpipe; the NIR rule is shared by Mesa's drivers, so results from AMD
(RADV) hardware on Linux are especially welcome.

Found by [SpawnDev.ILGPU](https://github.com/LostBeard/SpawnDev.ILGPU)'s headless WebGPU test job (Node + Dawn on Mesa
llvmpipe): `(float)(Half)x` came back unrounded.

## Does `NoContraction` fix it? Yes (measured on Mesa)

[`nocontraction-test/`](nocontraction-test/) runs the same shader as raw SPIR-V on lavapipe (Mesa 25.2.8, LLVM 20.1.2,
Ubuntu 24.04 in WSL) with a real Vulkan compute dispatch: `out[i] = f32(f16(xs[i]))`, 4,096 inputs that are not
f16-representable, read from a storage buffer (the output buffer is pre-filled with garbage, so an inert dispatch cannot pass).
The SPIR-V is naga 29.0.3's output; each variant differs from it only by the decoration lines shown.

| Variant | Rounded to f16 | Unrounded (`== x`) |
|---|---|---|
| naga's output, undecorated | **0 / 4096** | 4096 |
| `OpDecorate %conv NoContraction` on the f32 -> f16 `OpFConvert` | 4096 / 4096 | 0 |
| `NoContraction` on the f16 -> f32 `OpFConvert` | 4096 / 4096 | 0 |
| `NoContraction` on both | 4096 / 4096 | 0 |
| `FPFastMathMode None` (SPV_KHR_float_controls2) on either or both | 4096 / 4096 | 0 |
| `quantizeToF16` (control) | 4096 / 4096 | 0 |

For example, 23.19112205505371 comes back unchanged undecorated and as 23.1875 (its f16 value) decorated. The reference is
IEEE binary16 round-to-nearest-even (Python's `struct` `'e'` format). So one `NoContraction` decoration on the narrowing
conversion is enough for Mesa to keep the rounding WGSL requires.

To reproduce: on any OS, `naga roundtrip.wgsl roundtrip.spv`, `naga quantize.wgsl quantize.spv`, `python patch_spv.py
roundtrip.spv` (writes the `v_*.spv` variants and a text dump of each); then on Linux with `mesa-vulkan-drivers`,
`bash run.sh`. Both Python scripts use only the standard library (`vkrun.py` calls `libvulkan.so.1` through `ctypes`). The
recorded run is [`nocontraction-test/run-output.txt`](nocontraction-test/run-output.txt).

## Run it

- **Browser:** open https://lostbeard.github.io/webgpu-f16-roundtrip-test/ and press *Run the test* (needs WebGPU with
  `shader-f16`). The page prints the adapter and each case.
- **Node (Dawn directly):** `cd node && npm install && node probe.mjs` (Node 20 or later; the repo root's `package.json`
  marks the shared `f16test.js` as an ES module). On Linux without a GPU, Mesa's lavapipe through Dawn's Vulkan backend:
  `DAWN_OPTIONS=backend=vulkan node probe.mjs` (package `mesa-vulkan-drivers`). Pick a GPU by name with
  `DAWN_OPTIONS="backend=vulkan adapter=Intel"`. On Windows, if Dawn's Vulkan backend fails with
  `vulkan-1.dll Windows Error: 87`, copying `C:\Windows\System32\vulkan-1.dll` next to
  `node_modules\webgpu\dist\win32-x64\dawn.node` fixed it on two machines.

Results from other browsers, GPUs and drivers are welcome: open an issue with the printed output.

## License

MIT, see [LICENSE](LICENSE).
