#!/bin/bash
# heap-helper (Fedora edition): the only HeapOS program that changes the system. Runs as root
# (sudo or pkexec). Prints progress lines; exit status says whether the change was applied.
# Before an update the system is snapshotted, which is what "rollback" goes back to.
set -euo pipefail
dir=/etc/heap
list="$dir/packages.json"
machine="$dir/local/machine.json"
hold="$dir/local/hold-updates"
keys=${HEAP_KEYS:-/var/lib/heap-update}
snapshots=/var/lib/heap-snapshots
catalog=/usr/share/heapos/apps/settings/drivers.json

die() { echo "$1" >&2; exit "${2:-1}"; }
usage() { die "usage: heap-helper install NAME... | remove NAME... | update | rebuild | rollback | connect | set KEY VALUE" 2; }
[ "$(id -u)" = 0 ] || die "heap-helper must run as root"
exec 9>/run/lock/heap.lock
if ! flock -n 9; then echo "Waiting for another HeapOS change to finish..."; flock 9; fi

valid() { [[ "$1" =~ ^[A-Za-z0-9_][A-Za-z0-9_.+-]*$ ]] || die "Not a package name: $1" 2; }

write_json() { # file jq-filter [jq options...]
  local file=$1 filter=$2 new
  shift 2
  new=$(jq "$@" "$filter" "$file")
  printf '%s\n' "$new" > "$file"
}

# new apps and updates get the same short names as the rest
rename_apps() { /usr/libexec/heapos/names || true; }

# the package names are positional arguments to the filter, so the list comes in on standard input
change_list() { # jq-filter names...
  local filter=$1 new
  shift
  new=$(jq "$filter" --args "$@" < "$list")
  printf '%s\n' "$new" > "$list"
}

root_device() { findmnt -n -o SOURCE / | sed 's/\[.*//'; }

made=""
snapshot() {
  findmnt -n -t btrfs / >/dev/null || return 0
  mkdir -p "$snapshots"
  local name
  name="$snapshots/$(date +%Y%m%d-%H%M%S)"
  btrfs -q subvolume snapshot / "$name" || return 0
  made=$name
}

# keep the last three
prune() {
  find "$snapshots" -mindepth 1 -maxdepth 1 2>/dev/null | sort -r | tail -n +4 | while read -r old; do
    btrfs -q subvolume delete "$old" || true
  done
}

# what an update can change: the packages and HeapOS's own files
system_state() {
  rpm -qa --qf '%{NEVRA}\n' | sort | cksum
  git -C "$keys/src" rev-parse HEAD 2>/dev/null || true
}

# Updates are looked for every hour. A snapshot after which nothing changed is thrown away, so that
# it never pushes out the one from before the last real update.
keep_snapshot_if_changed() { # state from before
  if [ -n "$made" ] && [ "$(system_state)" = "$1" ]; then btrfs -q subvolume delete "$made" || true; fi
  made=""
  prune
}

fetch_code() {
  local repo=${HEAP_REPO:-}
  [ -n "$repo" ] || { [ -f "$keys/repo" ] && repo=$(<"$keys/repo"); } || true
  if [ -z "$repo" ] || [ ! -f "$keys/id_ed25519" ]; then
    echo "HeapOS's own updates are not set up on this computer (run: heap connect). Updating packages only."
    return 1
  fi
  export GIT_SSH_COMMAND="ssh -i $keys/id_ed25519 -o IdentitiesOnly=yes -o UserKnownHostsFile=$keys/known_hosts -o StrictHostKeyChecking=yes -o BatchMode=yes -o ConnectTimeout=15"
  if [ -d "$keys/src/.git" ]; then
    git -C "$keys/src" fetch -q --no-tags "$repo" main && git -C "$keys/src" reset -q --hard FETCH_HEAD
  else
    git clone -q --branch main "$repo" "$keys/src"
  fi || { echo "Could not read the HeapOS repository (is this computer's key added to it? heap connect shows it). Updating packages only."; return 1; }
}

connect() {
  local url=${1:-}
  [ -n "$url" ] || { [ -f "$keys/repo" ] && url=$(<"$keys/repo"); } || true
  [[ "$url" =~ ^git@github\.com:[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$ ]] || die "Usage: heap connect git@github.com:OWNER/NAME.git" 2
  mkdir -p "$keys"
  chmod 755 "$keys"
  echo "$url" > "$keys/repo"
  [ -f "$keys/id_ed25519" ] || ssh-keygen -q -t ed25519 -N "" -C "heap@$(uname -n)" -f "$keys/id_ed25519"
  echo "github.com ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIOMqqnkVzrm0SdG6UOoqKLsabgH5C9okWi0dh2l9GKJl" > "$keys/known_hosts"
  echo "Add this key to that repository on GitHub (Settings > Deploy keys, without write access):"
  echo
  cat "$keys/id_ed25519.pub"
}

apply_files() {
  [ -f "$keys/src/fedora/install-files.sh" ] || return 0
  /bin/bash "$keys/src/fedora/install-files.sh" /
  systemctl daemon-reload
}

rollback() {
  local latest device top kver undone
  latest=$(find "$snapshots" -mindepth 1 -maxdepth 1 2>/dev/null | sort | tail -1)
  [ -n "$latest" ] || die "There is no earlier state to go back to."
  device=$(root_device)
  top=$(mktemp -d)
  mount -o subvolid=5 "$device" "$top"
  undone="$top/root.undone-$(date +%Y%m%d-%H%M%S)"
  mv "$top/root" "$undone"
  btrfs -q subvolume snapshot "$undone$latest" "$top/root" || { mv "$undone" "$top/root"; die "Could not go back. Nothing was changed."; }
  umount "$top" && rmdir "$top"
  # start-up entries must match the kernels that the restored system has
  mount -o "subvol=root" "$device" /mnt
  mount --bind /boot /mnt/boot
  mount --bind /boot/efi /mnt/boot/efi
  mount --rbind /dev /mnt/dev && mount --make-rslave /mnt/dev
  mount --rbind /sys /mnt/sys && mount --make-rslave /mnt/sys
  mount -t proc proc /mnt/proc
  rm -rf /mnt/boot/loader/entries/*
  for kver in /mnt/usr/lib/modules/*; do
    kver=${kver##*/}
    [ -f "/mnt/usr/lib/modules/$kver/vmlinuz" ] && chroot /mnt kernel-install add "$kver" "/usr/lib/modules/$kver/vmlinuz"
  done
  echo "Rolled back. Automatic updates are paused until you update by hand." > /mnt/etc/heap/local/hold-updates
  umount -R /mnt
  echo "Rolled back to ${latest##*/}. Restart the computer to use it. Your own files were not touched."
}

action=${1:-}
[ $# -gt 0 ] && shift
case "$action" in
  install)
    [ $# -ge 1 ] || usage
    for pkg in "$@"; do valid "$pkg"; done
    dnf -y install "$@" || die "Could not install $*"
    change_list '. + $ARGS.positional | unique' "$@"
    rename_apps ;;
  remove)
    [ $# -ge 1 ] || usage
    for pkg in "$@"; do valid "$pkg"; done
    dnf -y remove "$@" || die "Could not remove $*"
    change_list '. - $ARGS.positional' "$@"
    rename_apps ;;
  update)
    echo "Checking for updates..."
    before=$(system_state)
    snapshot
    fetch_code && apply_files
    dnf -y upgrade --refresh || { keep_snapshot_if_changed "$before"; die "Update failed, keeping the current versions."; }
    keep_snapshot_if_changed "$before"
    rm -f "$hold"
    if command -v flatpak >/dev/null; then flatpak update --system -y --noninteractive || true; fi
    rename_apps ;;
  rebuild) apply_files; rename_apps ;;
  rollback) rollback ;;
  connect) connect "${1:-}" ;;
  set)
    [ $# -eq 2 ] || usage
    key=$1 value=$2
    [ -f "$machine" ] || { mkdir -p "${machine%/*}"; echo '{}' > "$machine"; }
    case "$key" in
      autoUpdate|autoLogin|nvidia|nonfree)
        [[ "$value" =~ ^(true|false)$ ]] || die "$key must be true or false." 2
        json=$value ;;
      timeZone|keyboard)
        [[ "$value" =~ ^[A-Za-z0-9_+,/-]+$ ]] || die "That is not a valid $key." 2
        json=$(jq -n --arg v "$value" '$v') ;;
      drivers)
        [[ "$value" =~ ^([a-z0-9-]+(,[a-z0-9-]+)*)?$ ]] || die "drivers must be a list of names separated by commas." 2
        json=$(jq -cn --arg v "$value" '$v | split(",")') ;;
      *) die "Unknown setting: $key" 2 ;;
    esac
    case "$key" in
      autoUpdate)
        if [ "$value" = true ]; then systemctl enable --now heap-update.timer; else systemctl disable --now heap-update.timer; fi ;;
      autoLogin)
        sed -i '/^\[initial_session\]/,$d' /etc/greetd/config.toml
        if [ "$value" = true ]; then
          printf '[initial_session]\ncommand = "uwsm start -e -D Hyprland hyprland-uwsm.desktop"\nuser = "%s"\n' \
            "$(jq -r .user "$machine")" >> /etc/greetd/config.toml
        fi ;;
      nvidia)
        snapshot; prune
        if [ "$value" = true ]; then dnf -y install akmod-nvidia && akmods --force && dracut --regenerate-all --force
        else dnf -y remove 'akmod-nvidia*' 'kmod-nvidia*' 'xorg-x11-drv-nvidia*'; fi
        rm -f "$dir/want-nvidia" ;;
      nonfree)
        snapshot; prune
        if [ "$value" = true ]; then rm -f "$dir/no-nonfree"; dnf -y install broadcom-wl akmod-wl && akmods --force
        else : > "$dir/no-nonfree"; dnf -y remove broadcom-wl akmod-wl 'kmod-wl*'; fi ;;
      timeZone) timedatectl set-timezone "$value" ;;
      keyboard) echo "$value" > /etc/heap-keyboard; localectl set-x11-keymap "$value" ;;
      drivers)
        wanted=$(jq -r --arg v "$value" '.drivers[] | select(.id as $id | ($v | split(",")) | index($id)) | .fedora // [] | .[]' "$catalog")
        unwanted=$(jq -r --arg v "$value" '.drivers[] | select(.id as $id | ($v | split(",")) | index($id) | not) | .fedora // [] | .[]' "$catalog")
        previous=$(jq -r --argjson c "$(cat "$catalog")" '(.drivers // []) as $had | $c.drivers[] | select(.id as $id | $had | index($id)) | .fedora // [] | .[]' "$machine")
        # shellcheck disable=SC2086
        [ -z "$wanted" ] || dnf -y install $wanted || die "Those drivers could not be installed."
        for pkg in $previous; do
          if grep -qx "$pkg" <<<"$unwanted" && ! grep -qx "$pkg" <<<"$wanted"; then dnf -y remove "$pkg" || true; fi
        done ;;
    esac
    write_json "$machine" '.[$k] = $v' --arg k "$key" --argjson v "$json" ;;
  *) usage ;;
esac
