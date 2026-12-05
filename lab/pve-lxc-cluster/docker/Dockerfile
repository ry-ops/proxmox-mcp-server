# A Proxmox VE node as a systemd container, for pvelab-docker. Not for production: no kernel,
# no KVM, no watchdog. Build context is this directory.
# Pinned by digest (multi-arch index); Dependabot keeps it current.
FROM debian:trixie@sha256:3cda3ca472ce45507a5109c6a3907093e24d9ae67d55954c9a07a45665dafba2

ARG PVE_REPO=pve-no-subscription
# sha512 of proxmox-archive-keyring-trixie.gpg. Empty: print it and go on (first build only).
ARG PVE_KEYRING_SHA512=
ENV container=docker DEBIAN_FRONTEND=noninteractive

RUN apt-get update \
 && apt-get install -y --no-install-recommends ca-certificates curl systemd systemd-sysv dbus \
      openssh-server iproute2 iputils-ping procps \
 && curl -fsSL -o /usr/share/keyrings/proxmox-archive-keyring.gpg \
      https://enterprise.proxmox.com/debian/proxmox-archive-keyring-trixie.gpg \
 && sha=$(sha512sum /usr/share/keyrings/proxmox-archive-keyring.gpg | cut -d' ' -f1) \
 && echo "proxmox-archive-keyring sha512: $sha" \
 && if [ -n "$PVE_KEYRING_SHA512" ] && [ "$sha" != "$PVE_KEYRING_SHA512" ]; then \
      echo "keyring checksum mismatch: expected $PVE_KEYRING_SHA512" >&2; exit 1; fi \
 && printf 'Types: deb\nURIs: http://download.proxmox.com/debian/pve\nSuites: trixie\nComponents: %s\nSigned-By: /usr/share/keyrings/proxmox-archive-keyring.gpg\n' \
      "$PVE_REPO" > /etc/apt/sources.list.d/pve.sources \
 && echo 'postfix postfix/main_mailer_type select Local only' | debconf-set-selections \
 && echo 'postfix postfix/mailname string pvelab.invalid' | debconf-set-selections \
 && apt-get update \
 && apt-get install -y --no-install-recommends pve-manager \
 && apt-get clean && rm -rf /var/lib/apt/lists/*

COPY firstboot.sh /usr/local/sbin/pvelab-firstboot
COPY pvelab-firstboot.service /etc/systemd/system/pvelab-firstboot.service

# watchdog-mux: HA fencing would arm the host's watchdog. networking: Docker owns eth0.
# udev, getty: nothing for them to do in a container.
RUN chmod 0755 /usr/local/sbin/pvelab-firstboot \
 && systemctl enable pvelab-firstboot.service \
 && systemctl mask watchdog-mux.service networking.service systemd-udevd.service \
      systemd-udevd-control.socket systemd-udevd-kernel.socket getty@tty1.service console-getty.service \
 && rm -f /var/lib/pve-cluster/config.db* /etc/ssh/ssh_host_* \
 && truncate -s 0 /etc/machine-id

STOPSIGNAL SIGRTMIN+3
CMD ["/sbin/init"]
