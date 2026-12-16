#!/bin/bash
# run on the Mac after the install: ./restore.sh david@HOST [backup-dir]
# puts back your services' files. Run once, on a fresh machine.
set -euo pipefail
H=${1:?usage: restore.sh david@host [backup-dir]}
B=${2:-$HOME/Downloads/david-server-backup}
items=(ai-gateway playit cd-spinner java flaresolverr .alex .cli-proxy-api .config/Jackett .config/mozilla .config/playit_gg bin opendisplay-linux-receiver)
paths=(); for i in "${items[@]}"; do paths+=("home/david/$i"); done
ssh -t "$H" 'mkdir -p ~/restore && chmod 700 ~/restore'
deltas=("$B"/delta-*.tar.gz); [ -e "${deltas[0]}" ] || deltas=()
scp "$B/home-no-trash.tar.gz" "$B/system.tar.gz" ${deltas[@]+"${deltas[@]}"} "$H:restore/"
ssh -t "$H" "set -e; cd ~/restore
sudo tar --numeric-owner -xzf home-no-trash.tar.gz -C / ${paths[*]}
mkdir -p sys; sudo tar --numeric-owner -xzf system.tar.gz -C sys var/lib/plexmediaserver opt/subs
# files that changed after the first copy (final-sync.py), oldest first
mkdir -p delta
for d in delta-*.tar.gz; do [ -e \$d ] && sudo tar --numeric-owner -xzf \$d -C delta; done
sudo test -d delta/var/lib/plexmediaserver && sudo cp -a delta/var/lib/plexmediaserver/. sys/var/lib/plexmediaserver/
sudo test -d delta/opt/subs && sudo cp -a delta/opt/subs/. sys/opt/subs/
for i in ${items[*]}; do sudo test -d delta/home/david/\$i && sudo cp -a delta/home/david/\$i/. /home/david/\$i/; done
sudo test -d delta/media && sudo mkdir -p /media && sudo cp -a delta/media/. /media/
# databases that were in use while being copied: use the consistent snapshots
sudo python3 -I - <<'PY'
import glob, os, shutil
for snap in glob.glob('delta/sqlite/*'):
    rel = os.path.basename(snap).replace('__', '/')
    for target in ('/' + rel, 'sys/' + rel):
        if rel.startswith(('home/', 'var/lib/plexmediaserver/', 'opt/subs/')) and os.path.isfile(target):
            st = os.stat(target); shutil.copyfile(snap, target); os.chown(target, st.st_uid, st.st_gid)
            for extra in ('-wal', '-shm'):
                if os.path.exists(target + extra): os.remove(target + extra)
PY
sudo systemctl stop plex jackett
sudo rm -rf '/var/lib/plex/Plex Media Server'
sudo cp -a 'sys/var/lib/plexmediaserver/Library/Application Support/Plex Media Server' /var/lib/plex/
sudo chown -R plex:plex /var/lib/plex
sudo mkdir -p /opt && sudo cp -a sys/opt/subs /opt/
sudo systemctl start plex jackett
tar -xzf home-no-trash.tar.gz home/david/.config/systemd/user/playit.service
mkdir -p ~/.config/cache && (umask 077; sed -n 's/.*--secret \\([^ ]*\\).*/PLAYIT_SECRET=\\1/p' home/david/.config/systemd/user/playit.service > ~/.config/cache/playit.env)
echo 'Restored. Delete ~/restore once you have checked everything.'"
