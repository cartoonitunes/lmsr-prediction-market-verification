#!/usr/bin/env python3
"""Run diff for all selectors, show structural diff count per function."""
import sys, subprocess
sys.path.insert(0, '.')
from diff import selector_trampolines, trampoline_bounds, diff_bodies, body_ops

with open(sys.argv[1]) as f: target = bytes.fromhex(f.read().strip())
with open(sys.argv[2]) as f: probe  = bytes.fromhex(f.read().strip())

t_tramps = selector_trampolines(target)
p_tramps = selector_trampolines(probe)
t_bounds = trampoline_bounds(t_tramps, len(target))
p_bounds = trampoline_bounds(p_tramps, len(probe))

NAMES = {
  0x0bb57dfd:'Events', 0x1335ff36:'createEventAndMarketMaker',
  0x154af6b1:'sendShares', 0x34b88204:'calcC', 0x3f887fad:'buyShares',
  0x4757f1d2:'redeemAllOutcomes', 0x550dd006:'calcCostsBuying',
  0x590528a9:'sellShares', 0x5a58cd4c:'deleteContract',
  0x6111dd02:'calcCostsSelling', 0x74580e2f:'changeCreator',
  0x76abc03b:'getShareDistribution', 0x7a29332d:'buyAllOutcomes',
  0x7ef1925b:'getShareRange', 0x90e3c278:'getShares',
  0x968908a3:'createMarketMaker', 0xa5b70192:'EventHashes',
  0xad33e07a:'MarketMakerHashes', 0xb2c652f3:'getMarkets',
  0xc7489441:'closeMarketMaker', 0xcdd13701:'getEventHashes',
  0xd5d902e8:'MarketMakers', 0xd7ed7453:'redeemWinnings',
  0xee3f06e8:'Unknown6', 0xff49b26e:'createEvent',
}

print(f'{"selector":<12} {"name":<28} {"t_size":>7} {"p_size":>7} {"t_ops":>6} {"p_ops":>6} {"struct":>7} {"status"}')
for sel in sorted(t_bounds):
    t_s, t_e = t_bounds[sel]
    if sel not in p_bounds:
        print(f'{sel:#010x}  {NAMES.get(sel,"?"):<28} {t_e-t_s:>7} {"-":>7} {"-":>6} {"-":>6} {"-":>7} MISSING')
        continue
    p_s, p_e = p_bounds[sel]
    diffs, t_ops, p_ops = diff_bodies(target, t_s, t_e, probe, p_s, p_e)
    structural = sum(1 for d in diffs if d[0] in ('OP','IMM','LEN'))
    label_diffs = sum(1 for d in diffs if d[0] == 'PUSH2_LABEL')
    if structural == 0 and len(t_ops) == len(p_ops):
        status = f'✓ MATCH (+{label_diffs} labels)' if label_diffs else '✓ MATCH'
    else:
        status = f'{structural} diffs'
    print(f'{sel:#010x}  {NAMES.get(sel,"?"):<28} {t_e-t_s:>7} {p_e-p_s:>7} {len(t_ops):>6} {len(p_ops):>6} {structural:>7} {status}')
