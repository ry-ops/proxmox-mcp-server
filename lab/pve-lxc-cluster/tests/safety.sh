#!/usr/bin/env bash
# Checks pvelab's ownership guard against a fake pct: it must only ever claim containers that
# carry its own tag. Needs bash 4 or later (as pvelab does; macOS's /bin/bash 3.2 can't source
# <(...)), but no Proxmox: bash tests/safety.sh. CI runs it in tests.yml.
set -euo pipefail
here=$(cd "$(dirname "$0")/.." && pwd)
fake=$(mktemp -d)
trap 'rm -rf "$fake"' EXIT

# Fake pct: `pct config <id>` prints $fake/<id>.conf if it exists.
cat >"$fake/pct" <<'PCT'
#!/bin/bash
[[ $1 == config && -f $FAKE/$2.conf ]] && cat "$FAKE/$2.conf" && exit 0
exit 2
PCT
chmod +x "$fake/pct"
export FAKE=$fake PATH="$fake:$PATH" LAB_NAME=lab LAB_IP_BASE=10.0.0.10 LAB_GW=10.0.0.1 LAB_VMID_BASE=9900

printf 'hostname: lab-1\ntags: pvelab-lab\n' >"$fake/9901.conf"
printf 'hostname: lab-2\ntags: keep;pvelab-lab;x\n' >"$fake/9902.conf"
printf 'hostname: lab-2-x\ntags: pvelab-lab-2\n' >"$fake/9903.conf"   # another lab's tag
printf 'hostname: router\ntags: prod\n' >"$fake/9904.conf"
printf 'hostname: dns\n' >"$fake/9905.conf"                      # no tags at all

# shellcheck source=/dev/null
source <(sed '$d' "$here/pvelab")   # everything but the final `main "$@"`
load_config

fail=0
check() { if "${@:2}"; then r=yes; else r=no; fi; [[ $r == "$1" ]] || { echo "FAIL: expected $1: ${*:2}"; fail=1; }; }
check yes is_ours 9901
check yes is_ours 9902
check no is_ours 9903
check no is_ours 9904
check no is_ours 9905
check no is_ours 9906
[[ "$(nodes_present | tr '\n' ' ')" == "1 2 " ]] || { echo "FAIL: nodes_present = $(nodes_present)"; fail=1; }
( claim_vmid 9904 ) 2>/dev/null && { echo "FAIL: claimed a foreign VMID"; fail=1; }
( claim_vmid 9901 ) || { echo "FAIL: refused its own VMID"; fail=1; }
( claim_vmid 9906 ) || { echo "FAIL: refused a free VMID"; fail=1; }
( LAB_NAME=Bad_Name; load_config ) 2>/dev/null && { echo "FAIL: accepted a bad LAB_NAME"; fail=1; }
( LAB_NAME=waytoolongname-16; load_config ) 2>/dev/null && { echo "FAIL: accepted a 16-char name"; fail=1; }
[[ $(ip_of 3) == 10.0.0.13 && $(vmid_of 3) == 9903 ]] || { echo "FAIL: addressing"; fail=1; }

[[ $fail == 0 ]] && echo "ok: ownership guard and config checks pass"
exit $fail
