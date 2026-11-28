// The same test under Node with Google Dawn (npm `webgpu`).
//   npm install            (in this folder)
//   node probe.mjs                              # the platform's default backend
//   DAWN_OPTIONS=backend=vulkan node probe.mjs  # e.g. Vulkan (Mesa lavapipe on a Linux machine without a GPU)
import { create, globals } from 'webgpu'
import { run } from '../f16test.js'
Object.assign(globalThis, globals)
const gpu = create((process.env.DAWN_OPTIONS || '').split(/\s+/).filter(Boolean))
console.log(`Node ${process.version}, Dawn (npm webgpu)${process.env.DAWN_OPTIONS ? `, ${process.env.DAWN_OPTIONS}` : ''}`)
await run(gpu, s => console.log(s))
process.exit(0)
