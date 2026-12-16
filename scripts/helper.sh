# cache-helper: the only program that changes the system. Runs as root (sudo or pkexec).
# Prints progress lines; exit status says whether the change was applied.
# Every applied change is committed in /etc/cache, which is what "rollback" goes back through.
dir=/etc/cache
list="$dir/packages.json"
machine="$dir/local/machine.json"
hold="$dir/local/hold-updates"

die() { echo "$1" >&2; exit "${2:-1}"; }
usage() { die "usage: cache-helper install NAME... | remove NAME... | update | rebuild | rollback | set KEY VALUE" 2; }

[ "$(id -u)" = 0 ] || die "cache-helper must run as root"
name=$(cat "$dir/local/config-name" 2>/dev/null) ||
  die "$dir/local/config-name is missing, so CACHE does not know which system to build."

exec 9>/run/lock/cache.lock
if ! flock -n 9; then echo "Waiting for another CACHE change to finish..."; flock 9; fi

saved=$(mktemp -d)
trap 'rm -rf "$saved"' EXIT

track() { if [ -d "$dir/.git" ]; then git -C "$dir" add -A; fi; }
commit() {
  track
  [ -d "$dir/.git" ] || return 0
  git -C "$dir" diff --cached --quiet && return 0
  git -C "$dir" -c user.name=CACHE -c user.email=cache@localhost commit -qm "$1"
}
current() { readlink -f /run/current-system; }

# Build what /etc/cache says now and switch to it. Fails only if nothing was switched.
apply() {
  local out
  track
  out=$(nix build --no-link --print-out-paths "$dir#nixosConfigurations.$name.config.system.build.toplevel") || return 1
  if nixos-rebuild switch --flake "$dir#$name"; then return 0; fi
  [ "$(current)" = "$(readlink -f "$out")" ] || return 1
  echo "The change is in place, but part of the system did not restart cleanly. Restart the computer."
}

restore() { # file-in-saved destination
  cp "$saved/$1" "$2"
  track
}

valid() { [[ "$1" =~ ^[A-Za-z0-9_][A-Za-z0-9_.+-]*$ ]] || die "Not a package name: $1" 2; }

# the filters passed to change_list are jq, not shell
# shellcheck disable=SC2016
change_list() { # jq-filter message names...
  local filter=$1 message=$2
  shift 2
  cp "$list" "$saved/list"
  jq "$filter" --args "$@" < "$saved/list" > "$saved/new"
  cp "$saved/new" "$list"
  apply || { restore list "$list"; exit 1; }
  commit "$message $*"
}

action=${1:-}
[ $# -gt 0 ] && shift

# shellcheck disable=SC2016
case "$action" in
  install)
    [ $# -ge 1 ] || usage
    for pkg in "$@"; do
      valid "$pkg"
      nix eval --raw --inputs-from "$dir" "nixpkgs#$pkg.name" >/dev/null 2>&1 || die "No package called $pkg" 2
    done
    change_list '. + $ARGS.positional | unique' Install "$@" ;;
  remove)
    [ $# -ge 1 ] || usage
    for pkg in "$@"; do valid "$pkg"; done
    change_list '. - $ARGS.positional' Remove "$@" ;;
  update)
    had_lock=0
    if [ -f "$dir/flake.lock" ]; then cp "$dir/flake.lock" "$saved/lock"; had_lock=1; fi
    echo "Checking for updates..."
    nix flake update --flake "$dir"
    if ! apply; then
      echo "Update failed, keeping the current versions." >&2
      if [ "$had_lock" = 1 ]; then restore lock "$dir/flake.lock"; fi
      exit 1
    fi
    rm -f "$hold"
    commit "Update"
    if command -v flatpak >/dev/null; then flatpak update --system -y --noninteractive || true; fi ;;
  rebuild)
    apply || exit 1
    commit "Rebuild" ;;
  rollback)
    # undo the last change CACHE made: versions, added apps and settings
    files=()
    for f in flake.lock packages.json local/machine.json; do
      if git -C "$dir" cat-file -e "HEAD~1:$f" 2>/dev/null && ! git -C "$dir" diff --quiet HEAD~1 HEAD -- "$f"; then
        files+=("$f")
      fi
    done
    if [ "${#files[@]}" -gt 0 ]; then
      git -C "$dir" checkout -q HEAD~1 -- "${files[@]}"
      if ! apply; then
        git -C "$dir" checkout -q HEAD -- "${files[@]}"
        die "Could not go back. Nothing was changed."
      fi
    else
      nixos-rebuild switch --rollback
    fi
    # otherwise tonight's automatic update would put back what was just undone
    echo "Rolled back. Automatic updates are paused until you update by hand." > "$hold"
    cat "$hold"
    commit "Roll back" ;;
  set)
    [ $# -eq 2 ] || usage
    key=$1 value=$2
    mkdir -p "$dir/local"
    [ -f "$machine" ] || echo '{}' > "$machine"
    case "$key" in
      autoUpdate|autoLogin|nvidia)
        [[ "$value" =~ ^(true|false)$ ]] || die "$key must be true or false." 2
        json=$value ;;
      timeZone|keyboard)
        [[ "$value" =~ ^[A-Za-z0-9_+,/-]+$ ]] || die "That is not a valid $key." 2
        json=$(jq -n --arg v "$value" '$v') ;;
      *) die "Unknown setting: $key" 2 ;;
    esac
    cp "$machine" "$saved/machine"
    jq --arg k "$key" --argjson v "$json" '.[$k] = $v' "$saved/machine" > "$saved/new"
    cp "$saved/new" "$machine"
    apply || { restore machine "$machine"; exit 1; }
    commit "Set $key to $value" ;;
  *) usage ;;
esac
