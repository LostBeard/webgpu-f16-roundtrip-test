# Minimal Vulkan compute runner, Python stdlib only (ctypes on libvulkan.so.1). No numpy / pip on this box: the f16
# reference is struct 'e' (IEEE binary16, round-to-nearest-even), checked below against hand-computed values.
#   VK_ICD_FILENAMES=/usr/share/vulkan/icd.d/lvp_icd.json python3 vkrun.py [--fc2] shader.spv [shader.spv ...]
# Each shader: binding 0 = xs (f32, read), binding 1 = out (f32). Reports how many out[i] equal the exact f16 rounding
# of xs[i] and how many equal xs[i] unrounded.
import ctypes as C, struct, sys

vk = C.CDLL('libvulkan.so.1')
u32, u64, i32, ptr, f32 = C.c_uint32, C.c_uint64, C.c_int32, C.c_void_p, C.c_float


def S(name, fields):
    return type(name, (C.Structure,), {'_fields_': fields})


AppInfo = S('AppInfo', [('sType', u32), ('pNext', ptr), ('pApplicationName', C.c_char_p), ('applicationVersion', u32),
                        ('pEngineName', C.c_char_p), ('engineVersion', u32), ('apiVersion', u32)])
InstanceCI = S('InstanceCI', [('sType', u32), ('pNext', ptr), ('flags', u32), ('pApplicationInfo', ptr),
                              ('enabledLayerCount', u32), ('ppEnabledLayerNames', ptr),
                              ('enabledExtensionCount', u32), ('ppEnabledExtensionNames', ptr)])
QueueCI = S('QueueCI', [('sType', u32), ('pNext', ptr), ('flags', u32), ('queueFamilyIndex', u32), ('queueCount', u32),
                        ('pQueuePriorities', ptr)])
DeviceCI = S('DeviceCI', [('sType', u32), ('pNext', ptr), ('flags', u32), ('queueCreateInfoCount', u32),
                          ('pQueueCreateInfos', ptr), ('enabledLayerCount', u32), ('ppEnabledLayerNames', ptr),
                          ('enabledExtensionCount', u32), ('ppEnabledExtensionNames', ptr), ('pEnabledFeatures', ptr)])
QFProps = S('QFProps', [('queueFlags', u32), ('queueCount', u32), ('timestampValidBits', u32), ('gran', u32 * 3)])
Feat11 = S('Feat11', [('sType', u32), ('pNext', ptr), ('f', u32 * 12)])
Feat12 = S('Feat12', [('sType', u32), ('pNext', ptr), ('f', u32 * 47)])
FeatFC2 = S('FeatFC2', [('sType', u32), ('pNext', ptr), ('shaderFloatControls2', u32)])
Features2 = S('Features2', [('sType', u32), ('pNext', ptr), ('features', u32 * 55)])
DriverProps = S('DriverProps', [('sType', u32), ('pNext', ptr), ('driverID', u32), ('driverName', C.c_char * 256),
                                ('driverInfo', C.c_char * 256), ('conformance', u32)])
Props2 = S('Props2', [('sType', u32), ('pNext', ptr), ('apiVersion', u32), ('driverVersion', u32), ('vendorID', u32),
                      ('deviceID', u32), ('deviceType', u32), ('deviceName', C.c_char * 256), ('rest', C.c_ubyte * 4096)])
ExtProps = S('ExtProps', [('extensionName', C.c_char * 256), ('specVersion', u32)])
BufferCI = S('BufferCI', [('sType', u32), ('pNext', ptr), ('flags', u32), ('size', u64), ('usage', u32),
                          ('sharingMode', u32), ('qfiCount', u32), ('pQfi', ptr)])
MemReq = S('MemReq', [('size', u64), ('alignment', u64), ('memoryTypeBits', u32)])
MemType = S('MemType', [('propertyFlags', u32), ('heapIndex', u32)])
MemHeap = S('MemHeap', [('size', u64), ('flags', u32)])
MemProps = S('MemProps', [('memoryTypeCount', u32), ('memoryTypes', MemType * 32), ('memoryHeapCount', u32),
                          ('memoryHeaps', MemHeap * 16)])
MemAI = S('MemAI', [('sType', u32), ('pNext', ptr), ('allocationSize', u64), ('memoryTypeIndex', u32)])
ShaderCI = S('ShaderCI', [('sType', u32), ('pNext', ptr), ('flags', u32), ('codeSize', C.c_size_t), ('pCode', ptr)])
DSLBinding = S('DSLBinding', [('binding', u32), ('descriptorType', u32), ('descriptorCount', u32), ('stageFlags', u32),
                              ('pImmutableSamplers', ptr)])
DSLCI = S('DSLCI', [('sType', u32), ('pNext', ptr), ('flags', u32), ('bindingCount', u32), ('pBindings', ptr)])
PLCI = S('PLCI', [('sType', u32), ('pNext', ptr), ('flags', u32), ('setLayoutCount', u32), ('pSetLayouts', ptr),
                  ('pcrCount', u32), ('pPcr', ptr)])
StageCI = S('StageCI', [('sType', u32), ('pNext', ptr), ('flags', u32), ('stage', u32), ('module', u64),
                        ('pName', C.c_char_p), ('pSpec', ptr)])
CompCI = S('CompCI', [('sType', u32), ('pNext', ptr), ('flags', u32), ('stage', StageCI), ('layout', u64),
                      ('basePipelineHandle', u64), ('basePipelineIndex', i32)])
PoolSize = S('PoolSize', [('type', u32), ('descriptorCount', u32)])
DPCI = S('DPCI', [('sType', u32), ('pNext', ptr), ('flags', u32), ('maxSets', u32), ('poolSizeCount', u32),
                  ('pPoolSizes', ptr)])
DSAI = S('DSAI', [('sType', u32), ('pNext', ptr), ('descriptorPool', u64), ('descriptorSetCount', u32),
                  ('pSetLayouts', ptr)])
DBI = S('DBI', [('buffer', u64), ('offset', u64), ('range', u64)])
WDS = S('WDS', [('sType', u32), ('pNext', ptr), ('dstSet', u64), ('dstBinding', u32), ('dstArrayElement', u32),
                ('descriptorCount', u32), ('descriptorType', u32), ('pImageInfo', ptr), ('pBufferInfo', ptr),
                ('pTexelBufferView', ptr)])
CPCI = S('CPCI', [('sType', u32), ('pNext', ptr), ('flags', u32), ('queueFamilyIndex', u32)])
CBAI = S('CBAI', [('sType', u32), ('pNext', ptr), ('commandPool', u64), ('level', u32), ('commandBufferCount', u32)])
CBBI = S('CBBI', [('sType', u32), ('pNext', ptr), ('flags', u32), ('pInheritanceInfo', ptr)])
MemBarrier = S('MemBarrier', [('sType', u32), ('pNext', ptr), ('srcAccessMask', u32), ('dstAccessMask', u32)])
SubmitInfo = S('SubmitInfo', [('sType', u32), ('pNext', ptr), ('waitCount', u32), ('pWait', ptr), ('pWaitMask', ptr),
                              ('commandBufferCount', u32), ('pCommandBuffers', ptr), ('signalCount', u32),
                              ('pSignal', ptr)])


def ck(r, what):
    if r != 0:
        raise SystemExit('%s failed: VkResult %d' % (what, r))


def P(x):
    return C.cast(C.pointer(x), ptr)


def f16round(x):
    return struct.unpack('<e', struct.pack('<e', x))[0]


def f32(x):
    return struct.unpack('<f', struct.pack('<f', x))[0]


# reference self-check against hand-computed f16 values (ulp in [16,32) is 2^-6; in [1,2) is 2^-10; ties to even)
assert f16round(f32(23.19112205505371)) == 23.1875
assert f16round(1 + 2 ** -12) == 1.0
assert f16round(1 + 2 ** -11) == 1.0                    # exact tie -> even (1.0)
assert f16round(1 + 3 * 2 ** -11) == 1 + 2 ** -9        # exact tie -> even (1 + 2 ulp)


def make_inputs(n=4096):
    # Same LCG and formula as f16test.js inputs(), then four hand-picked values at the front.
    s = 12345
    def rnd():
        nonlocal s
        s = (s * 1103515245 + 12345) & 0xFFFFFFFF
        return s / 4294967296
    xs = []
    for _ in range(n):
        sign = -1 if rnd() < 0.5 else 1
        e = rnd() * 24 - 12
        m = 1 + rnd()
        xs.append(f32(sign * 2 ** e * m))
        rnd(); rnd(); rnd()  # y (unused here), keeps the sequence identical to the JS generator
    xs[:4] = [f32(23.19112205505371), f32(1 + 2 ** -12), f32(1 + 2 ** -11), f32(1 + 3 * 2 ** -11)]
    return xs


def main(argv):
    fc2 = '--fc2' in argv
    shaders = [a for a in argv if not a.startswith('--')]
    app = AppInfo(0, None, b'f16-nocontraction', 1, b'none', 1, (1 << 22) | (3 << 12))
    ici = InstanceCI(1, None, 0, P(app), 0, None, 0, None)
    inst = ptr()
    vk.vkCreateInstance.argtypes = [ptr, ptr, ptr]
    ck(vk.vkCreateInstance(P(ici), None, C.byref(inst)), 'vkCreateInstance')
    cnt = u32()
    vk.vkEnumeratePhysicalDevices.argtypes = [ptr, ptr, ptr]
    vk.vkEnumeratePhysicalDevices(inst, C.byref(cnt), None)
    pds = (ptr * cnt.value)()
    vk.vkEnumeratePhysicalDevices(inst, C.byref(cnt), pds)
    pd = ptr(pds[0])
    drv = DriverProps(1000196000, None)
    props = Props2(1000059001, P(drv))
    vk.vkGetPhysicalDeviceProperties2.argtypes = [ptr, ptr]
    vk.vkGetPhysicalDeviceProperties2(pd, P(props))
    print('physical devices: %d; using: %s | driver: %s | %s' % (cnt.value, props.deviceName.decode(),
          drv.driverName.decode(), drv.driverInfo.decode()))
    # device extensions
    vk.vkEnumerateDeviceExtensionProperties.argtypes = [ptr, ptr, ptr, ptr]
    ec = u32()
    vk.vkEnumerateDeviceExtensionProperties(pd, None, C.byref(ec), None)
    exts = (ExtProps * ec.value)()
    vk.vkEnumerateDeviceExtensionProperties(pd, None, C.byref(ec), exts)
    extnames = {e.extensionName.decode() for e in exts}
    has_fc2_ext = 'VK_KHR_shader_float_controls2' in extnames
    # supported features
    qfc2 = FeatFC2(1000528000, None)
    q12 = Feat12(51, P(qfc2) if has_fc2_ext else None)
    q11 = Feat11(49, P(q12))
    qf = Features2(1000059000, P(q11))
    vk.vkGetPhysicalDeviceFeatures2.argtypes = [ptr, ptr]
    vk.vkGetPhysicalDeviceFeatures2(pd, P(qf))
    print('supported: shaderFloat16=%d storageBuffer16BitAccess=%d uniformAndStorageBuffer16BitAccess=%d '
          'storageInputOutput16=%d VK_KHR_shader_float_controls2=%s shaderFloatControls2=%d' %
          (q12.f[7], q11.f[0], q11.f[1], q11.f[3], has_fc2_ext, qfc2.shaderFloatControls2 if has_fc2_ext else 0))
    if fc2 and not (has_fc2_ext and qfc2.shaderFloatControls2):
        raise SystemExit('--fc2 requested but VK_KHR_shader_float_controls2 / shaderFloatControls2 not supported')
    # enable only what naga's module declares (Float16, StorageBuffer16BitAccess, UniformAndStorageBuffer16BitAccess,
    # StorageInputOutput16), plus shaderFloatControls2 with --fc2
    efc2 = FeatFC2(1000528000, None, 1)
    e12 = Feat12(51, P(efc2) if fc2 else None)
    e12.f[7] = 1
    e11 = Feat11(49, P(e12))
    e11.f[0] = e11.f[1] = 1
    e11.f[3] = q11.f[3]
    ef = Features2(1000059000, P(e11))
    # compute queue family
    vk.vkGetPhysicalDeviceQueueFamilyProperties.argtypes = [ptr, ptr, ptr]
    qc = u32()
    vk.vkGetPhysicalDeviceQueueFamilyProperties(pd, C.byref(qc), None)
    qfs = (QFProps * qc.value)()
    vk.vkGetPhysicalDeviceQueueFamilyProperties(pd, C.byref(qc), qfs)
    qfi = next(k for k in range(qc.value) if qfs[k].queueFlags & 2)
    prio = f32(1.0)
    prio_c = C.c_float(prio)
    qci = QueueCI(2, None, 0, qfi, 1, C.cast(C.pointer(prio_c), ptr))
    extlist = (C.c_char_p * 1)(b'VK_KHR_shader_float_controls2')
    dci = DeviceCI(3, P(ef), 0, 1, P(qci), 0, None, 1 if fc2 else 0, C.cast(extlist, ptr) if fc2 else None, None)
    dev = ptr()
    vk.vkCreateDevice.argtypes = [ptr, ptr, ptr, ptr]
    ck(vk.vkCreateDevice(pd, P(dci), None, C.byref(dev)), 'vkCreateDevice')
    print('device created; extensions enabled: %s' % ('VK_KHR_shader_float_controls2' if fc2 else '(none)'))
    queue = ptr()
    vk.vkGetDeviceQueue.argtypes = [ptr, u32, u32, ptr]
    vk.vkGetDeviceQueue(dev, qfi, 0, C.byref(queue))

    xs = make_inputs()
    n = len(xs)
    mp = MemProps()
    vk.vkGetPhysicalDeviceMemoryProperties.argtypes = [ptr, ptr]
    vk.vkGetPhysicalDeviceMemoryProperties(pd, P(mp))

    for fn in ('vkCreateBuffer', 'vkAllocateMemory', 'vkCreateShaderModule', 'vkCreateDescriptorSetLayout',
               'vkCreatePipelineLayout', 'vkCreateDescriptorPool', 'vkCreateCommandPool'):
        getattr(vk, fn).argtypes = [ptr, ptr, ptr, ptr]
    vk.vkGetBufferMemoryRequirements.argtypes = [ptr, u64, ptr]
    vk.vkBindBufferMemory.argtypes = [ptr, u64, u64, u64]
    vk.vkMapMemory.argtypes = [ptr, u64, u64, u64, u32, ptr]
    vk.vkCreateComputePipelines.argtypes = [ptr, u64, u32, ptr, ptr, ptr]
    vk.vkAllocateDescriptorSets.argtypes = [ptr, ptr, ptr]
    vk.vkUpdateDescriptorSets.argtypes = [ptr, u32, ptr, u32, ptr]
    vk.vkAllocateCommandBuffers.argtypes = [ptr, ptr, ptr]
    vk.vkBeginCommandBuffer.argtypes = [ptr, ptr]
    vk.vkEndCommandBuffer.argtypes = [ptr]
    vk.vkCmdBindPipeline.argtypes = [ptr, u32, u64]
    vk.vkCmdBindDescriptorSets.argtypes = [ptr, u32, u64, u32, u32, ptr, u32, ptr]
    vk.vkCmdDispatch.argtypes = [ptr, u32, u32, u32]
    vk.vkCmdPipelineBarrier.argtypes = [ptr, u32, u32, u32, u32, ptr, u32, ptr, u32, ptr]
    vk.vkQueueSubmit.argtypes = [ptr, u32, ptr, u64]
    vk.vkQueueWaitIdle.argtypes = [ptr]

    def buffer(nbytes):
        b = u64()
        ck(vk.vkCreateBuffer(dev, P(BufferCI(12, None, 0, nbytes, 0x20, 0, 0, None)), None, C.byref(b)), 'buffer')
        req = MemReq()
        vk.vkGetBufferMemoryRequirements(dev, b, P(req))
        want = 2 | 4  # HOST_VISIBLE | HOST_COHERENT
        mti = next(k for k in range(mp.memoryTypeCount)
                   if req.memoryTypeBits & (1 << k) and mp.memoryTypes[k].propertyFlags & want == want)
        m = u64()
        ck(vk.vkAllocateMemory(dev, P(MemAI(5, None, req.size, mti)), None, C.byref(m)), 'alloc')
        ck(vk.vkBindBufferMemory(dev, b, m, 0), 'bind')
        p = ptr()
        ck(vk.vkMapMemory(dev, m, 0, nbytes, 0, C.byref(p)), 'map')
        return b, p

    bx, px = buffer(4 * n)
    bo, po = buffer(4 * n)
    C.memmove(px, struct.pack('<%df' % n, *xs), 4 * n)

    binds = (DSLBinding * 2)(DSLBinding(0, 7, 1, 0x20, None), DSLBinding(1, 7, 1, 0x20, None))
    dsl = u64()
    ck(vk.vkCreateDescriptorSetLayout(dev, P(DSLCI(32, None, 0, 2, C.cast(binds, ptr))), None, C.byref(dsl)), 'dsl')
    pl = u64()
    ck(vk.vkCreatePipelineLayout(dev, P(PLCI(30, None, 0, 1, C.cast(C.pointer(dsl), ptr), 0, None)), None,
                                 C.byref(pl)), 'pipeline layout')
    ps = PoolSize(7, 2 * len(shaders))
    pool = u64()
    ck(vk.vkCreateDescriptorPool(dev, P(DPCI(33, None, 0, len(shaders), 1, P(ps))), None, C.byref(pool)), 'pool')
    cpool = u64()
    ck(vk.vkCreateCommandPool(dev, P(CPCI(39, None, 0, qfi)), None, C.byref(cpool)), 'command pool')

    for path in shaders:
        code = open(path, 'rb').read()
        cbuf = C.create_string_buffer(code, len(code))
        sm = u64()
        ck(vk.vkCreateShaderModule(dev, P(ShaderCI(16, None, 0, len(code), C.cast(cbuf, ptr))), None, C.byref(sm)),
           'shader module ' + path)
        cci = CompCI(29, None, 0, StageCI(18, None, 0, 0x20, sm.value, b'main', None), pl.value, 0, -1)
        pipe = u64()
        ck(vk.vkCreateComputePipelines(dev, 0, 1, P(cci), None, C.byref(pipe)), 'compute pipeline ' + path)
        ds = u64()
        ck(vk.vkAllocateDescriptorSets(dev, P(DSAI(34, None, pool.value, 1, C.cast(C.pointer(dsl), ptr))),
                                       C.byref(ds)), 'descriptor set')
        dbi = (DBI * 2)(DBI(bx.value, 0, 4 * n), DBI(bo.value, 0, 4 * n))
        wds = (WDS * 2)(WDS(35, None, ds.value, 0, 0, 1, 7, None, C.cast(C.pointer(dbi[0]), ptr), None),
                        WDS(35, None, ds.value, 1, 0, 1, 7, None, C.cast(C.pointer(dbi[1]), ptr), None))
        vk.vkUpdateDescriptorSets(dev, 2, C.cast(wds, ptr), 0, None)
        C.memset(po, 0x7F, 4 * n)  # poison the output so a no-op dispatch cannot pass
        cb = ptr()
        ck(vk.vkAllocateCommandBuffers(dev, P(CBAI(40, None, cpool.value, 0, 1)), C.byref(cb)), 'command buffer')
        ck(vk.vkBeginCommandBuffer(cb, P(CBBI(42, None, 1, None))), 'begin')
        vk.vkCmdBindPipeline(cb, 1, pipe.value)
        vk.vkCmdBindDescriptorSets(cb, 1, pl.value, 0, 1, C.cast(C.pointer(ds), ptr), 0, None)
        vk.vkCmdDispatch(cb, (n + 63) // 64, 1, 1)
        mb = MemBarrier(46, None, 0x40, 0x2000)  # SHADER_WRITE -> HOST_READ
        vk.vkCmdPipelineBarrier(cb, 0x800, 0x4000, 0, 1, P(mb), 0, None, 0, None)
        ck(vk.vkEndCommandBuffer(cb), 'end')
        cbs = (ptr * 1)(cb)
        ck(vk.vkQueueSubmit(queue, 1, P(SubmitInfo(4, None, 0, None, None, 1, C.cast(cbs, ptr), 0, None)), 0),
           'submit')
        ck(vk.vkQueueWaitIdle(queue), 'wait')
        out = struct.unpack('<%df' % n, C.string_at(po, 4 * n))
        rounded = sum(1 for x, o in zip(xs, out) if o == f16round(x))
        unrounded = sum(1 for x, o in zip(xs, out) if o == x and f16round(x) != x)
        other = n - rounded - sum(1 for x, o in zip(xs, out) if o == x and f16round(x) != x)
        exact_in = sum(1 for x in xs if f16round(x) == x)
        sample = ', '.join('x=%r -> %r (f16 %r)' % (xs[k], out[k], f16round(xs[k])) for k in range(4))
        print('%-28s rounded-to-f16 %4d/%d | unrounded (==x) %4d | other %d | inputs already f16: %d' %
              (path.split('/')[-1], rounded, n, unrounded, other, exact_in))
        print('    ' + sample)


if __name__ == '__main__':
    main(sys.argv[1:])
