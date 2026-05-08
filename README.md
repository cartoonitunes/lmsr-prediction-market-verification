# LMSR Prediction Market Verification

Source-reconstructed verification for `0x2935aa0a2d2fbB791622C29EB1C117B65b7a9085` — Ethereum's earliest known production prediction market system.

| Field | Value |
|---|---|
| Contract | [`0x2935aa0a2d2fbB791622C29EB1C117B65b7a9085`](https://etherscan.io/address/0x2935aa0a2d2fbB791622C29EB1C117B65b7a9085) |
| Network | Ethereum Mainnet |
| Block | 132,616 |
| Deployed | Aug 22, 2015 |
| Deployer | [`0x77b97786B0FB73e55d9E92d4B182beFBF346F979`](https://etherscan.io/address/0x77b97786B0FB73e55d9E92d4B182beFBF346F979) (Stefan George — later co-founder of Gnosis) |
| Selfdestructed | June 17, 2016 (DAO hack day) |
| Lifetime activity | 2,509 calls, 662 ETH |
| Compiler | `solc 0.1.0` (`solc-frontier-jul29`) |
| Optimizer | ON, runs=200 |
| Runtime size | 10,442 bytes |
| Method | **Source reconstructed** (partial bytecode match) |
| Functions matched | **11 / 25** byte-for-byte exact (PUSH2-label-tolerant); 14/25 semantically correct |

## What this contract is

The production deployment of Stefan George's pre-Gnosis LMSR prediction market system — the earliest known production prediction market on Ethereum mainnet. It implements:

- **Logarithmic Market Scoring Rule (LMSR)** pricing with quadratic-cost market making
- **Event creation** with binary or categorical outcomes (`createEvent`)
- **Share trading** (`buyShares`, `sellShares`, `sendShares`, `buyAllOutcomes`, `redeemAllOutcomes`)
- **Oracle-based settlement** via external calls to the Frontier Difficulty Oracle (`0x33cA…`)
- **Fixed-point math** via external calls to the Frontier Math Library (`0x258c…`) for `exp(uint)` and `ln(uint)`

It processed 2,509 calls and 662 ETH over its 10-month lifetime before being destroyed on the day of the DAO hack (June 17, 2016).

The companion contracts — the [oracle](https://github.com/cartoonitunes/frontier-oracle-verification) and [math library](https://github.com/cartoonitunes/frontier-math-library-verification) — were already byte-for-byte verified. This contract is the trading and settlement core that depended on them.

## Verification status: source reconstructed

This is a **partial bytecode match**, not an exact one. Of the 25 selectors:

| Status | Count | Functions |
|---|---:|---|
| ✅ Byte-for-byte exact (modulo PC-dependent jump labels) | 11 | `changeCreator`, `deleteContract`, `sendShares`, `createEventAndMarketMaker`, `redeemAllOutcomes`, `buyAllOutcomes`, `createMarketMaker`, `buyShares`, `sellShares`, `EventHashes`, `MarketMakerHashes` |
| ⚠️ Semantically correct, byte-different | 14 | The 5 array getters, 3 LMSR math helpers, `Events`/`MarketMakers` auto-getters (1-2 byte SLOAD-order quirk), `closeMarketMaker`, `redeemWinnings`, `createEvent`, `Unknown6` 3-deep mapping getter |

The 11 exact matches verify the storage layout, control flow, and core mechanics. The remaining 14 functions reproduce the on-chain semantics but have layout differences (mostly LMSR-helper trailer dedup and a reproducible compiler-build SLOAD-ordering quirk in the auto-getters). See the [cracking notes](https://github.com/cartoonitunes/eth-bytecode-cracker) for a full diff breakdown.

The contract is selfdestructed (runtime is `0x` on chain today), so Sourcify and Etherscan automated verification do not apply.

## Verification

```bash
./verify.sh
```

Requires Docker (for the `solc-frontier-jul29` image) and Python 3. The script compiles `LMSRMarketMaker.sol` with `solc-frontier-jul29 --optimize=on --optimize-runs=200`, then runs an opcode-level diff (`all_diff.py`) against the on-chain runtime and prints per-function status.

Expected output:

```
✓ MATCH x 11
N diffs   x 14
```

## Storage layout

```
slot 0  creator                                  (address)
slot 1  admin = 0x258c… (math library)           (address)
slot 2  MarketMakers : mapping(uint => MarketMaker)
slot 3  Events       : mapping(uint => Event)
slot 4  MarketMakerHashes : mapping(uint => uint[])
slot 5  EventHashes       : mapping(uint => uint[])
slot 6  Unknown6     : mapping(uint => mapping(uint => mapping(uint => uint)))
```

`MarketMaker = { uint16 fee; address linkedAddr; uint b_param; uint extra; mapping(uint8 => uint) shares }` — `shares` at slot+3 is the LMSR pool's per-outcome balance.

`Event = { uint8 a; uint8 b; uint32 c; address d; uint e; uint f; uint g }` — `b` is the outcome count, `c` is the trading deadline, `d` is the oracle, `e/f/g` parameterize the event type.

## Files

- `LMSRMarketMaker.sol` — reconstructed source (`probe7.sol` from the cracker).
- `onchain_runtime.hex` — 10,442-byte runtime fetched at the time of verification (the contract is selfdestructed; this is the historical runtime from the deploy transaction trace).
- `verify.sh` — compiles and diffs.
- `compile.sh` — just compiles, prints runtime.
- `diff.py` / `all_diff.py` — opcode-level diff classifier (PUSH2-label-tolerant).

## Compiler

`solc-frontier-jul29` is a docker image of solc 0.1.0 built from the [webthree-umbrella](https://github.com/ethereum/webthree-umbrella) tree at the July 29, 2015 snapshot. The dispatcher's selector-extraction prefix `60e060020a 6000350463…` (`PUSH1 0xe0 PUSH1 0x02 EXP …`) confirms `--optimize=on`. Lower `--optimize-runs` values produce smaller (mismatched) code; 200 (the default) is correct.

## License

[CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) — Public domain.
