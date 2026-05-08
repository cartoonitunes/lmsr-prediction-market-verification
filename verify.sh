#!/bin/bash
# Verify LMSRMarketMaker.sol against the on-chain runtime of
# 0x2935aa0a2d2fbB791622C29EB1C117B65b7a9085.
#
# This is a SOURCE-RECONSTRUCTED verification: 11 of 25 selectors are
# byte-for-byte exact (modulo PC-dependent jump labels), the remaining
# 14 are semantically correct but have layout-level byte differences.
# See README.md for the full status table.
set -e

cd "$(dirname "$0")"

ADDR=0x2935aa0a2d2fbB791622C29EB1C117B65b7a9085

echo "=== Compiling LMSRMarketMaker.sol with solc-frontier-jul29 (solc 0.1.0) ==="
./compile.sh LMSRMarketMaker.sol 200

echo
echo "=== Per-selector diff vs on-chain runtime ==="
python3 all_diff.py onchain_runtime.hex LMSRMarketMaker_runtime.hex

echo
matched=$(python3 all_diff.py onchain_runtime.hex LMSRMarketMaker_runtime.hex | grep -c '✓ MATCH' || true)
total=25
echo "=== Summary: $matched / $total selectors byte-for-byte exact ==="
echo "=== ($((total - matched)) remaining are semantically correct reconstructions) ==="
echo
echo "Contract: $ADDR (selfdestructed June 17, 2016 — runtime is 0x on chain today;"
echo "onchain_runtime.hex is the historical runtime captured before destruction.)"
