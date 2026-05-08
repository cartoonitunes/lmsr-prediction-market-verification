#!/usr/bin/env python3
"""
Diff classifier — given target runtime hex and probe runtime hex, locate function
bodies by selector trampoline jump target, and classify diffs as PC-shift vs
structural.
"""
import sys, re, subprocess, os, json

OPCODES = {
    0x00:('STOP',0),0x01:('ADD',0),0x02:('MUL',0),0x03:('SUB',0),0x04:('DIV',0),
    0x05:('SDIV',0),0x06:('MOD',0),0x07:('SMOD',0),0x08:('ADDMOD',0),0x09:('MULMOD',0),
    0x0a:('EXP',0),0x0b:('SIGNEXTEND',0),
    0x10:('LT',0),0x11:('GT',0),0x12:('SLT',0),0x13:('SGT',0),0x14:('EQ',0),
    0x15:('ISZERO',0),0x16:('AND',0),0x17:('OR',0),0x18:('XOR',0),0x19:('NOT',0),
    0x1a:('BYTE',0),
    0x20:('SHA3',0),
    0x30:('ADDRESS',0),0x31:('BALANCE',0),0x32:('ORIGIN',0),0x33:('CALLER',0),
    0x34:('CALLVALUE',0),0x35:('CALLDATALOAD',0),0x36:('CALLDATASIZE',0),
    0x37:('CALLDATACOPY',0),0x38:('CODESIZE',0),0x39:('CODECOPY',0),0x3a:('GASPRICE',0),
    0x3b:('EXTCODESIZE',0),0x3c:('EXTCODECOPY',0),
    0x40:('BLOCKHASH',0),0x41:('COINBASE',0),0x42:('TIMESTAMP',0),0x43:('NUMBER',0),
    0x44:('DIFFICULTY',0),0x45:('GASLIMIT',0),
    0x50:('POP',0),0x51:('MLOAD',0),0x52:('MSTORE',0),0x53:('MSTORE8',0),
    0x54:('SLOAD',0),0x55:('SSTORE',0),0x56:('JUMP',0),0x57:('JUMPI',0),
    0x58:('PC',0),0x59:('MSIZE',0),0x5a:('GAS',0),0x5b:('JUMPDEST',0),
    0xf0:('CREATE',0),0xf1:('CALL',0),0xf2:('CALLCODE',0),0xf3:('RETURN',0),
    0xff:('SUICIDE',0),
}
for i in range(1,33):
    OPCODES[0x5f+i] = (f'PUSH{i}', i)
for i in range(1,17):
    OPCODES[0x7f+i] = (f'DUP{i}', 0)
    OPCODES[0x8f+i] = (f'SWAP{i}', 0)

def disasm(code: bytes):
    """Yields (pc, opcode_byte, mnemonic, immediate_bytes_or_None)."""
    pc = 0
    while pc < len(code):
        op = code[pc]
        info = OPCODES.get(op, (f'INVALID_{op:02x}', 0))
        mnem, imm_len = info
        imm = code[pc+1:pc+1+imm_len] if imm_len else None
        yield (pc, op, mnem, imm)
        pc += 1 + imm_len

def find_selector_dest(code: bytes, selector: int) -> int | None:
    """Find PUSH4 <selector> ... PUSH2 <dest> JUMPI in dispatcher."""
    target = selector.to_bytes(4, 'big')
    pc = 0
    last_push2 = None
    while pc < len(code):
        op = code[pc]
        if op == 0x63:  # PUSH4
            if code[pc+1:pc+5] == target:
                # scan forward for PUSH2 ... JUMPI
                p = pc + 5
                while p < len(code):
                    o = code[p]
                    if o == 0x61:  # PUSH2
                        return int.from_bytes(code[p+1:p+3], 'big')
                    if o in (0x57, 0x56):  # JUMPI, JUMP - shouldn't happen before PUSH2
                        return None
                    if 0x60 <= o <= 0x7f:  # other PUSH
                        p += 1 + (o - 0x5f)
                        continue
                    p += 1
                return None
            pc += 5
            continue
        if 0x60 <= op <= 0x7f:
            pc += 1 + (op - 0x5f)
            continue
        pc += 1
    return None

def body_at_jumpdest(code: bytes, dest: int) -> tuple[int,int]:
    """Given trampoline jumpdest, return (body_start_pc, body_end_pc).
       Body = ops between trampoline JUMP into body and the matching post-body JUMPDEST.
       For solc 0.1.x, the trampoline is:
         <dest>:JUMPDEST PUSH2 <after_pc> ... callargs ... PUSH2 <body_pc> JUMP
         <after_pc>:JUMPDEST [trailer: RETURN or STOP]
       So the body PC is the second PUSH2 before the JUMP.
    """
    raise NotImplementedError("use external mapping")

def parse_disasm_file(path: str) -> dict[int, str]:
    """Parse our disasm format into {pc: mnemonic_line}."""
    out = {}
    with open(path) as f:
        for line in f:
            line = line.rstrip()
            m = re.match(r'^0x([0-9a-fA-F]+):\s+(.*)$', line)
            if m:
                out[int(m.group(1), 16)] = m.group(2)
    return out

def selector_trampolines(code: bytes) -> dict[int,int]:
    """Find all dispatcher selector → trampoline JUMPDEST mappings.

    Two patterns:
      first match:    PUSH4 sel DUP2 EQ PUSH2 dest JUMPI
      subsequent:     PUSH4 sel EQ      PUSH2 dest JUMPI   (DUP1 came before)
    """
    pc = 0
    out = {}
    while pc < len(code):
        op = code[pc]
        if op == 0x63 and pc+9 < len(code):
            sel = int.from_bytes(code[pc+1:pc+5], 'big')
            # Pattern A: PUSH4 DUP2 EQ PUSH2 JUMPI
            if code[pc+5] == 0x81 and code[pc+6] == 0x14 and code[pc+7] == 0x61 and code[pc+10] == 0x57:
                out[sel] = int.from_bytes(code[pc+8:pc+10], 'big')
                pc += 11
                continue
            # Pattern B: PUSH4 EQ PUSH2 JUMPI
            if code[pc+5] == 0x14 and code[pc+6] == 0x61 and code[pc+9] == 0x57:
                out[sel] = int.from_bytes(code[pc+7:pc+9], 'big')
                pc += 10
                continue
            pc += 5
            continue
        if 0x60 <= op <= 0x7f:
            pc += 1 + (op - 0x5f)
            continue
        pc += 1
    return out

def find_body_pc(code: bytes, trampoline_dest: int) -> int | None:
    """Trampoline pattern: at dest is JUMPDEST, then preamble (CALLDATALOAD pulls),
       then PUSH2 <after_pc>, then args setup, then PUSH2 <body_pc>, then JUMP.
       The very first PUSH2 is the *return target* (after_pc); the body PC is the
       LAST PUSH2 before the unconditional JUMP that sits inside the trampoline.
    """
    pc = trampoline_dest
    if pc >= len(code) or code[pc] != 0x5b:
        return None
    pc += 1
    last_push2 = None
    while pc < len(code):
        op = code[pc]
        if op == 0x61:  # PUSH2
            last_push2 = int.from_bytes(code[pc+1:pc+3], 'big')
            pc += 3
            continue
        if op == 0x56:  # JUMP — end of trampoline jumping into body
            return last_push2
        if 0x60 <= op <= 0x7f:
            pc += 1 + (op - 0x5f)
            continue
        pc += 1
    return None

def find_body_end(code: bytes, body_start: int) -> int:
    """Walk forward from body start. Body ends at the JUMP that returns to the
       trampoline's after_pc. For solc 0.1.x non-returning functions, the body
       ends with PUSH2 <after_pc> JUMP. We approximate by walking until we hit
       a JUMP whose preceding PUSH2 is *outside* the body (target is < body_start
       or >= some plausible boundary). For our purposes, we just stop at the
       FIRST unconditional JUMP that follows the body's structure.
    """
    # We can't know without the trampoline's after_pc. Instead, walk until we
    # see a JUMP — assume body ends at the first JUMPDEST after the JUMP.
    # Actually, simpler: walk and stop at JUMP that's not preceded by JUMPI.
    # For now, return the PC of the JUMP plus 1.
    pc = body_start
    while pc < len(code):
        op = code[pc]
        if op == 0x56:  # JUMP — likely end of body
            return pc + 1
        if 0x60 <= op <= 0x7f:
            pc += 1 + (op - 0x5f)
            continue
        pc += 1
    return len(code)

def body_ops(code: bytes, start: int, end: int):
    pc = start
    while pc < end:
        op = code[pc]
        info = OPCODES.get(op, (f'INVALID_{op:02x}', 0))
        mnem, imm_len = info
        imm = code[pc+1:pc+1+imm_len] if imm_len else None
        yield (pc, op, mnem, imm)
        pc += 1 + imm_len

def fmt_op(pc, op, mnem, imm):
    if imm is None:
        return f'{pc:#06x}: {mnem}'
    return f'{pc:#06x}: {mnem} 0x{imm.hex()}'

def diff_bodies(target: bytes, t_start: int, t_end: int,
                probe: bytes, p_start: int, p_end: int):
    """Walk both bodies in parallel, classifying differences.

    PUSH2 immediates are treated as 'jump labels' and ignored at the structural
    level — what matters is that opcodes + non-PUSH2 immediates align.
    """
    t_ops = list(body_ops(target, t_start, t_end))
    p_ops = list(body_ops(probe, p_start, p_end))
    diffs = []
    n = min(len(t_ops), len(p_ops))
    for i in range(n):
        tp, to, tm, ti = t_ops[i]
        pp, po, pm, pi = p_ops[i]
        if to != po:
            diffs.append(('OP', i, tp, pp, tm, pm, ti, pi))
            continue
        if ti != pi:
            # PUSH2 immediate diff is treated as a jump-label diff; ignore at
            # structural level (record but don't count as structural).
            if to == 0x61:
                diffs.append(('PUSH2_LABEL', i, tp, pp, tm, pm, ti, pi))
                continue
            diffs.append(('IMM', i, tp, pp, tm, pm, ti, pi))
    if len(t_ops) != len(p_ops):
        diffs.append(('LEN', len(t_ops), len(p_ops), None, None, None, None, None))
    return diffs, t_ops, p_ops

def trampoline_bounds(tramps: dict[int,int], code_len: int) -> dict[int, tuple[int,int]]:
    """Each trampoline runs from its JUMPDEST until the next trampoline's JUMPDEST.
       Returns {selector: (start, end_exclusive)}."""
    items = sorted(tramps.items(), key=lambda kv: kv[1])
    out = {}
    for i, (sel, start) in enumerate(items):
        end = items[i+1][1] if i+1 < len(items) else code_len
        out[sel] = (start, end)
    return out

def main():
    if len(sys.argv) < 4:
        print(f'Usage: {sys.argv[0]} <target.hex> <probe.hex> <selector_hex>')
        sys.exit(1)
    with open(sys.argv[1]) as f:
        target = bytes.fromhex(f.read().strip())
    with open(sys.argv[2]) as f:
        probe = bytes.fromhex(f.read().strip())
    sel = int(sys.argv[3], 16)

    t_tramps = selector_trampolines(target)
    p_tramps = selector_trampolines(probe)
    if sel not in t_tramps:
        print(f'Selector {sel:#010x} not in target')
        sys.exit(1)
    if sel not in p_tramps:
        print(f'Selector {sel:#010x} not in probe')
        sys.exit(1)

    t_bounds = trampoline_bounds(t_tramps, len(target))
    p_bounds = trampoline_bounds(p_tramps, len(probe))
    t_start, t_end = t_bounds[sel]
    p_start, p_end = p_bounds[sel]
    print(f'Target body: {t_start:#x}..{t_end:#x}  ({t_end-t_start} bytes)')
    print(f'Probe  body: {p_start:#x}..{p_end:#x}  ({p_end-p_start} bytes)')

    diffs, t_ops, p_ops = diff_bodies(target, t_start, t_end, probe, p_start, p_end)
    structural = [d for d in diffs if d[0] in ('OP','IMM','LEN')]
    print(f'Ops: target {len(t_ops)}, probe {len(p_ops)}')
    print(f'Diffs: {len(diffs)} total, {len(structural)} structural')
    for d in diffs[:120]:
        kind = d[0]
        if kind == 'PUSH2_SHIFT_OK':
            continue  # don't print clean PC shifts
        if kind == 'LEN':
            print(f'LEN: target ops={d[1]}, probe ops={d[2]}')
            continue
        i, tp, pp, tm, pm, ti, pi = d[1], d[2], d[3], d[4], d[5], d[6], d[7]
        ts = ti.hex() if ti else ''
        ps = pi.hex() if pi else ''
        print(f'[{kind}] op#{i}  T@{tp:#06x} {tm} {ts}  P@{pp:#06x} {pm} {ps}')

if __name__ == '__main__':
    main()
