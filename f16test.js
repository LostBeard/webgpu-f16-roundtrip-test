// WebGPU f16 round-trip test. Plain WebGPU, no libraries; shared by index.html (browser) and node/probe.mjs (Node + Dawn).
//
// WGSL requires a conversion to f16 to produce an f16 value (WGSL 15.7.6, "Floating Point Conversion": when X is not
// exactly representable in T, "XOut is one of those two values"). So f32(f16(x)) must equal x rounded to f16.
// Each case runs over the same inputs and is compared with the exact f16 rounding computed on the host.

const CASES = [
  ['A_convertRoundTrip', 'f32(f16(x))', 'out[i] = f32(f16(x));'],
  ['B_roundTripThroughAdd', 'f32(f16(x) + 0.0h)', 'out[i] = f32(f16(x) + f16(0.0));'],
  ['C_roundTripThroughLet', 'let h = f16(x); f32(h)', 'let h = f16(x); out[i] = f32(h);'],
  ['D_f16Division', 'f32(f16(x) / f16(y))', 'out[i] = f32(f16(x) / f16(y));'],
  ['E_quantizeToF16', 'quantizeToF16(x)', 'out[i] = quantizeToF16(x);'],
  ['F_storedAsF16', 'outh[i] = f16(x) (read on the host)', 'outh[i] = f16(x);'],
]

// Exact f32 -> f16 (round to nearest even) -> number, for the host reference. Math.f16round where available.
const f16round = Math.f16round ?? (x => {
  const f = new Float32Array([x]), u = new Uint32Array(f.buffer)[0]
  const sign = u >>> 31, e = (u >>> 23) & 255, m = u & 0x7fffff
  if (e === 255) return x
  let v = Math.abs(f[0])
  if (v >= 65520) return sign ? -Infinity : Infinity
  const ulp = v < 2 ** -14 ? 2 ** -24 : 2 ** (Math.floor(Math.log2(v)) - 10)
  let q = v / ulp, r = Math.round(q)
  if (Math.abs(q - Math.trunc(q) - 0.5) === 0) r = Math.trunc(q) % 2 === 0 ? Math.trunc(q) : Math.trunc(q) + 1
  v = r * ulp
  return sign ? -v : v
})
const half = u => { const s = u >> 15, e = (u >> 10) & 31, m = u & 1023; const v = e === 31 ? (m ? NaN : Infinity) : e ? (1 + m / 1024) * 2 ** (e - 15) : m * 2 ** -24; return s ? -v : v }

export function inputs(n = 4096) {
  // deterministic f32 values that are NOT f16 values, across the f16 normal range (both signs)
  const x = new Float32Array(n), y = new Float32Array(n)
  let s = 12345
  const rnd = () => (s = (Math.imul(s, 1103515245) + 12345) >>> 0) / 4294967296
  for (let i = 0; i < n; i++) {
    x[i] = (rnd() < 0.5 ? -1 : 1) * 2 ** (rnd() * 24 - 12) * (1 + rnd())
    y[i] = (rnd() < 0.5 ? -1 : 1) * 2 ** (rnd() * 8 - 4) * (1 + rnd())
  }
  return { x, y }
}

export async function run(gpu, log, { n = 4096 } = {}) {
  const adapter = await gpu.requestAdapter()
  if (!adapter) { log('No WebGPU adapter.'); return null }
  const info = adapter.info || {}
  const desc = [info.vendor, info.architecture, info.device, info.description].filter(Boolean).join(' / ')
  log(`Adapter: ${desc || '(no info)'}`)
  if (!adapter.features.has('shader-f16')) { log('This adapter does not support shader-f16; nothing to test.'); return { adapter: desc, results: [] } }
  const device = await adapter.requestDevice({ requiredFeatures: ['shader-f16'] })
  const { x, y } = inputs(n)
  const mk = (size, usage) => device.createBuffer({ size, usage })
  const bx = mk(n * 4, GPUBufferUsage.STORAGE | GPUBufferUsage.COPY_DST); device.queue.writeBuffer(bx, 0, x)
  const by = mk(n * 4, GPUBufferUsage.STORAGE | GPUBufferUsage.COPY_DST); device.queue.writeBuffer(by, 0, y)
  const out = mk(n * 4, GPUBufferUsage.STORAGE | GPUBufferUsage.COPY_SRC)
  const outh = mk(n * 2, GPUBufferUsage.STORAGE | GPUBufferUsage.COPY_SRC)
  const read = mk(n * 4, GPUBufferUsage.MAP_READ | GPUBufferUsage.COPY_DST)
  const results = []
  for (const [name, expr, stmt] of CASES) {
    const code = `enable f16;
@group(0) @binding(0) var<storage, read> xs: array<f32>;
@group(0) @binding(1) var<storage, read> ys: array<f32>;
@group(0) @binding(2) var<storage, read_write> out: array<f32>;
@group(0) @binding(3) var<storage, read_write> outh: array<f16>;
@compute @workgroup_size(64) fn main(@builtin(global_invocation_id) gid: vec3<u32>) {
  let i = gid.x;
  if (i >= arrayLength(&xs)) { return; }
  let x = xs[i]; let y = ys[i];
  ${stmt}
  if (i == 0xFFFFFFFFu) { out[0] = y; outh[0] = f16(0.0); } // keep every binding in the layout
}`
    const module = device.createShaderModule({ code })
    const errors = (await module.getCompilationInfo()).messages.filter(m => m.type === 'error')
    if (errors.length) { log(`${name}: WGSL error: ${errors[0].message}`); continue }
    const pipeline = device.createComputePipeline({ layout: 'auto', compute: { module, entryPoint: 'main' } })
    const bg = device.createBindGroup({ layout: pipeline.getBindGroupLayout(0), entries: [bx, by, out, outh].map((buffer, binding) => ({ binding, resource: { buffer } })) })
    const enc = device.createCommandEncoder()
    const pass = enc.beginComputePass(); pass.setPipeline(pipeline); pass.setBindGroup(0, bg); pass.dispatchWorkgroups(Math.ceil(n / 64)); pass.end()
    const isHalf = name === 'F_storedAsF16'
    enc.copyBufferToBuffer(isHalf ? outh : out, 0, read, 0, isHalf ? n * 2 : n * 4)
    device.queue.submit([enc.finish()])
    await read.mapAsync(GPUMapMode.READ)
    const raw = read.getMappedRange().slice(0); read.unmap()
    const got = isHalf ? Array.from(new Uint16Array(raw, 0, n), half) : Array.from(new Float32Array(raw, 0, n))
    let wrong = 0, first = '', flushed = 0
    for (let i = 0; i < n; i++) {
      const want = name === 'D_f16Division' ? f16round(f16round(x[i]) / f16round(y[i])) : f16round(x[i])
      // A conversion may give either f16 neighbour of the exact value (WGSL 15.7.6); an f16 division may be off by 2.5 ULP
      // (WGSL 15.7.4.1). Either way the result must BE an f16 value.
      const ok = name === 'D_f16Division'
        ? got[i] === want || withinUlps(got[i], f16round(x[i]) / f16round(y[i]), 2.5)
        : got[i] === want || withinUlps(got[i], x[i], 1)
      // WGSL may flush subnormal inputs and outputs of a division to zero ("Differences from IEEE-754", flush to zero):
      // a zero where the f16 quotient or input is subnormal is allowed, counted apart so it never reads as the bug
      if (!ok && name === 'D_f16Division' && got[i] === 0 && (Math.abs(want) < 2 ** -14 || Math.abs(f16round(x[i])) < 2 ** -14)) { flushed++; continue }
      if (!ok) { if (wrong++ === 0) first = `x = ${x[i]}${name === 'D_f16Division' ? `, y = ${y[i]}` : ''}: got ${got[i]}, an f16 value is ${want}` }
    }
    results.push({ name, expr, wrong, n, first, flushed })
    log(`${wrong === 0 ? 'OK   ' : 'WRONG'} ${name.padEnd(22)} ${expr.padEnd(38)} ${wrong} of ${n} not an f16 value${first ? ` (first: ${first})` : ''}${flushed ? `; ${flushed} subnormal results flushed to zero (WGSL allows this)` : ''}`)
  }
  device.destroy()
  return { adapter: desc, results }
}

// true when v is an f16 value less than `ulps` f16 ULPs (of the exact value t) from t; ulps = 1 means one of the two
// f16 values adjacent to t
function withinUlps(v, t, ulps) {
  if (!(Math.abs(v) <= 65504)) return false
  if (f16round(v) !== v) return false      // v itself must be an f16 value
  const a = Math.abs(t), ulp = a < 2 ** -14 ? 2 ** -24 : 2 ** (Math.floor(Math.log2(a)) - 10)
  return ulps === 1 ? Math.abs(v - t) < ulp : Math.abs(v - t) <= ulps * ulp
}
