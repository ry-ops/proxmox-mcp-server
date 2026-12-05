#!/bin/sh
# Runs on every boot, before pve-cluster and ssh.
set -eu
# A privileged container sees the host's devices. Nothing here may ever open a watchdog: if
# it did, the host would reboot when this container stopped.
rm -f /dev/watchdog /dev/watchdog[0-9]*
# Every node starts from the same image: give each its own SSH host keys.
[ -e /etc/ssh/ssh_host_ed25519_key ] || ssh-keygen -A
