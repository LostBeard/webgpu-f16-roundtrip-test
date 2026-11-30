# Make SPIR-V variants of naga's f32(f16(x)) shader that differ only by a decoration on the OpFConvert(s).
# Pure stdlib (no spirv-tools on this box): parse the word stream, insert OpDecorate, write .spv + a text dump.
#   python3 patch_spv.py roundtrip.spv
# Writes: v_base.spv, v_nc_narrow.spv, v_nc_widen.spv, v_nc_both.spv, v_fm_narrow.spv, v_fm_widen.spv, v_fm_both.spv
# and a .txt dump of each (for diffing).
import struct, sys, os

OP_NAMES = {
    0: 'Nop', 3: 'Source', 5: 'Name', 6: 'MemberName', 10: 'Extension', 11: 'ExtInstImport', 14: 'MemoryModel',
    15: 'EntryPoint', 16: 'ExecutionMode', 17: 'Capability', 19: 'TypeVoid', 20: 'TypeBool', 21: 'TypeInt',
    22: 'TypeFloat', 23: 'TypeVector', 28: 'TypeArray', 29: 'TypeRuntimeArray', 30: 'TypeStruct', 32: 'TypePointer',
    33: 'TypeFunction', 43: 'Constant', 44: 'ConstantComposite', 54: 'Function', 56: 'FunctionEnd', 59: 'Variable',
    61: 'Load', 62: 'Store', 65: 'AccessChain', 68: 'ArrayLength', 71: 'Decorate', 72: 'MemberDecorate',
    81: 'CompositeExtract', 115: 'FConvert', 116: 'QuantizeToF16', 174: 'UGreaterThanEqual', 247: 'SelectionMerge',
    248: 'Label', 249: 'Branch', 250: 'BranchConditional', 253: 'Return', 245: 'Phi', 246: 'LoopMerge',
    331: 'ExecutionModeId', 332: 'DecorateId',
}
DECO = {0: 'RelaxedPrecision', 2: 'Block', 6: 'ArrayStride', 11: 'BuiltIn', 24: 'NonWritable', 33: 'Binding',
        34: 'DescriptorSet', 35: 'Offset', 40: 'FPFastMathMode', 42: 'NoContraction'}
NO_CONTRACTION, FP_FAST_MATH_MODE = 42, 40
CAP_FLOAT_CONTROLS2 = 6029
ANNOTATION_OPS = {71, 72, 73, 74, 75, 332, 5632, 5633}


def parse(words):
    assert words[0] == 0x07230203, 'not SPIR-V'
    insts, i = [], 5
    while i < len(words):
        wc, op = words[i] >> 16, words[i] & 0xFFFF
        assert wc > 0
        insts.append(words[i:i + wc])
        i += wc
    return words[:5], insts


def lit_string(s):
    b = s.encode() + b'\0'
    b += b'\0' * (-len(b) % 4)
    return list(struct.unpack('<%dI' % (len(b) // 4), b))


def inst(op, *operands):
    return [((1 + len(operands)) << 16) | op] + list(operands)


def dump(header, insts):
    lines = ['; SPIR-V version 0x%08x, bound %d' % (header[1], header[3])]
    for w in insts:
        op = w[0] & 0xFFFF
        name = 'Op' + OP_NAMES.get(op, str(op))
        if op in (5, 6, 10, 11):  # strings
            raw = struct.pack('<%dI' % (len(w) - 1), *w[1:])
            start = 4 if op == 5 else (8 if op == 6 else 0)
            head = ' '.join('%%%d' % x for x in w[1:1 + start // 4])
            s = raw[start:].split(b'\0')[0].decode(errors='replace')
            lines.append('%s %s "%s"' % (name, head, s) if head else '%s "%s"' % (name, s))
        elif op == 71:
            d = w[2]
            lines.append('OpDecorate %%%d %s%s' % (w[1], DECO.get(d, str(d)), ''.join(' %d' % x for x in w[3:])))
        elif op == 115:
            lines.append('%%%d = OpFConvert %%%d %%%d' % (w[2], w[1], w[3]))
        else:
            lines.append(name + ''.join(' %d' % x for x in w[1:]))
    return '\n'.join(lines) + '\n'


def main(src):
    words = list(struct.unpack('<%dI' % (os.path.getsize(src) // 4), open(src, 'rb').read()))
    header, insts = parse(words)
    # type id -> float width
    fwidth = {w[1]: w[2] for w in insts if w[0] & 0xFFFF == 22}
    convs = [w for w in insts if w[0] & 0xFFFF == 115]
    narrow = [w[2] for w in convs if fwidth.get(w[1]) == 16]
    widen = [w[2] for w in convs if fwidth.get(w[1]) == 32]
    print('OpFConvert to f16 (narrow):', narrow, ' to f32 (widen):', widen)
    assert len(narrow) == 1 and len(widen) == 1, 'expected exactly one narrowing and one widening OpFConvert'
    last_anno = max(k for k, w in enumerate(insts) if w[0] & 0xFFFF in ANNOTATION_OPS)
    last_cap = max(k for k, w in enumerate(insts) if w[0] & 0xFFFF == 17)

    def variant(ids, deco_words, fc2):
        out = [list(w) for w in insts]
        # decorations after the last existing annotation
        for n, rid in enumerate(ids):
            out.insert(last_anno + 1 + n, inst(71, rid, *deco_words))
        if fc2:  # OpCapability FloatControls2 + OpExtension "SPV_KHR_float_controls2"
            out.insert(last_cap + 1, inst(10, *lit_string('SPV_KHR_float_controls2')))
            out.insert(last_cap + 1, inst(17, CAP_FLOAT_CONTROLS2))
        return out

    variants = {
        'base': variant([], [], False),
        'nc_narrow': variant(narrow, [NO_CONTRACTION], False),
        'nc_widen': variant(widen, [NO_CONTRACTION], False),
        'nc_both': variant(narrow + widen, [NO_CONTRACTION], False),
        # FPFastMathMode None (mask 0): no AllowTransform/AllowContract/AllowReassoc/... for this instruction
        'fm_narrow': variant(narrow, [FP_FAST_MATH_MODE, 0], True),
        'fm_widen': variant(widen, [FP_FAST_MATH_MODE, 0], True),
        'fm_both': variant(narrow + widen, [FP_FAST_MATH_MODE, 0], True),
    }
    d = os.path.dirname(os.path.abspath(src))
    for name, ins in variants.items():
        flat = list(header) + [x for w in ins for x in w]
        open(os.path.join(d, 'v_%s.spv' % name), 'wb').write(struct.pack('<%dI' % len(flat), *flat))
        open(os.path.join(d, 'v_%s.txt' % name), 'w', newline='\n').write(dump(header, ins))
    # sanity: base must be byte-identical to the naga output
    assert open(os.path.join(d, 'v_base.spv'), 'rb').read() == open(src, 'rb').read()
    print('wrote', ', '.join('v_%s.spv' % n for n in variants))


if __name__ == '__main__':
    main(sys.argv[1])
