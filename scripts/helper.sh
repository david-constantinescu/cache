# cache-helper: the only program that changes the system. Runs as root (sudo or pkexec).
# Prints progress lines; exit status says whether the change was applied.
dir=/etc/cache
[ "$(id -u)" = 0 ] || { echo "cache-helper must run as root" >&2; exit 1; }
name=$(cat "$dir/local/config-name" 2>/dev/null || hostname)
list="$dir/packages.json"

exec 9>/run/lock/cache.lock
if ! flock -n 9; then echo "Waiting for another CACHE change to finish..."; flock 9; fi

track() { if [ -d "$dir/.git" ]; then git -C "$dir" add -A; fi; }
rebuild() { track; nixos-rebuild "$@" --flake "$dir#$name"; }
edit_list() { jq "$@" "$list" > "$list.new" && mv "$list.new" "$list"; }
valid() { [[ "$1" =~ ^[A-Za-z0-9_][A-Za-z0-9_.+-]*$ ]] || { echo "Not a package name: $1" >&2; exit 2; }; }

update_system() {
  cp "$dir/flake.lock" /run/cache-flake.lock.bak 2>/dev/null || true
  echo "Checking for updates..."
  nix flake update --flake "$dir"
  if ! rebuild switch; then
    echo "Update failed, keeping the current versions." >&2
    if [ -f /run/cache-flake.lock.bak ]; then cp /run/cache-flake.lock.bak "$dir/flake.lock"; track; fi
    return 1
  fi
  if command -v flatpak >/dev/null; then flatpak update --system -y --noninteractive || true; fi
}

case "${1:-}" in
  install)
    pkg=${2:?}; valid "$pkg"
    nix eval --raw --inputs-from "$dir" "nixpkgs#$pkg.name" >/dev/null 2>&1 || { echo "No package called $pkg" >&2; exit 2; }
    cp "$list" "$list.bak"; edit_list --arg n "$pkg" '. + [$n] | unique'
    rebuild switch || { mv "$list.bak" "$list"; track; exit 1; }
    rm -f "$list.bak"; track ;;
  remove)
    pkg=${2:?}; valid "$pkg"
    cp "$list" "$list.bak"; edit_list --arg n "$pkg" 'map(select(. != $n))'
    rebuild switch || { mv "$list.bak" "$list"; track; exit 1; }
    rm -f "$list.bak"; track ;;
  update) update_system ;;
  rebuild) rebuild switch ;;
  rollback) nixos-rebuild switch --rollback ;;
  set)
    key=${2:?}; value=${3:?}
    f="$dir/local/machine.json"; mkdir -p "$dir/local"; [ -f "$f" ] || echo '{}' > "$f"
    case "$key" in
      autoUpdate|autoLogin|nvidia) [[ "$value" =~ ^(true|false)$ ]] || exit 2; json=$value ;;
      timeZone|keyboard) [[ "$value" =~ ^[A-Za-z0-9_+,/-]+$ ]] || exit 2; json=$(jq -n --arg v "$value" '$v') ;;
      *) echo "Unknown setting: $key" >&2; exit 2 ;;
    esac
    cp "$f" "$f.bak"
    jq --arg k "$key" --argjson v "$json" '.[$k] = $v' "$f.bak" > "$f"
    rebuild switch || { mv "$f.bak" "$f"; track; exit 1; }
    rm -f "$f.bak"; track ;;
  *) echo "usage: cache-helper install|remove NAME | update | rebuild | rollback | set KEY VALUE" >&2; exit 2 ;;
esac
