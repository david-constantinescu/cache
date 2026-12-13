#!/bin/bash
# run on the Mac after the install: ./restore.sh david@HOST [backup-dir]
# puts back your services' files. Run once, on a fresh machine.
set -euo pipefail
H=${1:?usage: restore.sh david@host [backup-dir]}
B=${2:-$HOME/Downloads/david-server-backup}
items=(ai-gateway playit cd-spinner java flaresolverr .alex .cli-proxy-api .config/Jackett .config/mozilla .config/playit_gg bin opendisplay-linux-receiver)
paths=(); for i in "${items[@]}"; do paths+=("home/david/$i"); done
ssh -t "$H" 'mkdir -p ~/restore && chmod 700 ~/restore'
scp "$B/home-no-trash.tar.gz" "$B/system.tar.gz" "$H:restore/"
ssh -t "$H" "set -e; cd ~/restore
sudo tar --numeric-owner -xzf home-no-trash.tar.gz -C / ${paths[*]}
mkdir -p sys; sudo tar --numeric-owner -xzf system.tar.gz -C sys var/lib/plexmediaserver opt/subs
sudo systemctl stop plex jackett
sudo rm -rf '/var/lib/plex/Plex Media Server'
sudo cp -a 'sys/var/lib/plexmediaserver/Library/Application Support/Plex Media Server' /var/lib/plex/
sudo chown -R plex:plex /var/lib/plex
sudo mkdir -p /opt && sudo cp -a sys/opt/subs /opt/
sudo systemctl start plex jackett
tar -xzf home-no-trash.tar.gz home/david/.config/systemd/user/playit.service
mkdir -p ~/.config/cache && (umask 077; sed -n 's/.*--secret \\([^ ]*\\).*/PLAYIT_SECRET=\\1/p' home/david/.config/systemd/user/playit.service > ~/.config/cache/playit.env)
echo 'Restored. Delete ~/restore once you have checked everything.'"
