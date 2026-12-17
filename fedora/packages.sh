#!/bin/bash
# Runs inside the image being built: installs Fedora and the apps from packages.txt. Kept apart from
# system.sh so that changing HeapOS does not download everything again.
set -euo pipefail

section() { sed -n "/^\[$1\]/,/^\[/p" /tmp/build/packages.txt | grep -vE '^(\[|#|$)'; }

release=$(rpm -E %fedora)
dnf -y install "https://mirrors.rpmfusion.org/free/fedora/rpmfusion-free-release-$release.noarch.rpm" \
               "https://mirrors.rpmfusion.org/nonfree/fedora/rpmfusion-nonfree-release-$release.noarch.rpm"
# tuned-ppd would take the place of power-profiles-daemon, whose command the control center uses
# shellcheck disable=SC2046
dnf -y --exclude=tuned-ppd --setopt=keepcache=True install $(section base) $(section desktop)
mkdir -p /usr/share/heapos
section desktop > /usr/share/heapos/desktop-packages.txt
