#!/bin/bash
# Compile LMSRMarketMaker.sol with solc-frontier-jul29 (solc 0.1.0) and extract runtime hex.
set -e
src=${1:-LMSRMarketMaker.sol}
runs=${2:-200}
out=${src%.sol}_runtime.hex

docker run --rm -v "$PWD:/src" --entrypoint /umbrella/build/solc/solc \
  solc-frontier-jul29 --optimize=on --optimize-runs=$runs --binary stdout /src/$src 2>&1 \
  | awk '/^Binary:/{getline; print}' > /tmp/probe_full.bin

python3 -c "
with open('/tmp/probe_full.bin') as f: d = f.read().strip()
i = d.find('6000396000f3')
rt = d[i+len('6000396000f3'):] if i >= 0 else d
# solc 0.1.x emits a leading 00 separator byte before runtime; strip if present
if rt.startswith('00') and rt[2:6] == '6060':
    rt = rt[2:]
print(rt, end='')" > $out
echo "wrote $out ($(wc -c < $out) bytes)"
