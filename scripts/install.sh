# run as root on the CACHE installer: cache-install [david-server|cache-desktop|cache-server]
set -euo pipefail
host=${1:-david-server}
lsblk -o NAME,SIZE,MODEL,FSTYPE
read -rp "This ERASES the disk listed for $host. Type the host name to continue: " ok
[ "$ok" = "$host" ] || { echo "Stopped."; exit 1; }
work=$(mktemp -d)
cp -rL /etc/cache/. "$work"; chmod -R u+w "$work"
if [ "$host" != david-server ]; then
  read -rp "Disk to erase (for example /dev/nvme0n1): " disk
  [ -b "$disk" ] || { echo "No such disk."; exit 1; }
  echo "\"$disk\"" > "$work/hosts/disk-device.nix"
fi
disko --mode destroy,format,mount --flake "path:$work#$host"
nixos-install --flake "path:$work#$host" --no-root-passwd
mkdir -p /mnt/etc/cache; cp -r "$work/." /mnt/etc/cache/
nixos-enter --root /mnt -c 'git -C /etc/cache init -q -b main; git -C /etc/cache add -A; chown -R david:users /etc/cache'
echo "Set the password for david:"
nixos-enter --root /mnt -c 'passwd david'
echo "Done. Remove the USB stick and reboot."
