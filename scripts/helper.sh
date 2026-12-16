# cache-helper: the only program that changes the system. Runs as root (sudo or pkexec).
# Prints progress lines; exit status says whether the change was applied.
# Every applied change is committed in /etc/cache, which is what "rollback" goes back through.
dir=/etc/cache
list="$dir/packages.json"
machine="$dir/local/machine.json"
hold="$dir/local/hold-updates"

die() { echo "$1" >&2; exit "${2:-1}"; }
usage() { die "usage: cache-helper install NAME... | remove NAME... | update | rebuild | rollback | connect | set KEY VALUE" 2; }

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

# CACHE itself comes from its private GitHub repository, read with a key that never leaves this
# computer. These are the parts an update may replace; local/ and packages.json are never touched.
repo=${CACHE_REPO:-git@github.com:david-constantinescu/cache.git}
keys=${CACHE_KEYS:-/var/lib/cache-update}
code=(apps desktop docs hosts installer lib modules scripts flake.nix README.md)

fetch_code() {
  if [ ! -f "$keys/id_ed25519" ]; then
    echo "CACHE's own updates are not set up on this computer (run: cache connect). Updating packages only."
    return 1
  fi
  GIT_SSH_COMMAND="ssh -i $keys/id_ed25519 -o IdentitiesOnly=yes -o UserKnownHostsFile=$keys/known_hosts -o StrictHostKeyChecking=yes -o BatchMode=yes -o ConnectTimeout=15" \
    git -C "$dir" fetch -q --no-tags "$repo" main || {
    echo "Could not read the CACHE repository (is this computer's key added to it? cache connect shows it). Updating packages only."
    return 1
  }
}

connect() {
  mkdir -p "$keys"
  chmod 755 "$keys"
  [ -f "$keys/id_ed25519" ] || ssh-keygen -q -t ed25519 -N "" -C "cache@$(uname -n)" -f "$keys/id_ed25519"
  echo "github.com ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIOMqqnkVzrm0SdG6UOoqKLsabgH5C9okWi0dh2l9GKJl" > "$keys/known_hosts"
  echo "Add this key to the CACHE repository on GitHub (Settings > Deploy keys, without write access):"
  echo
  cat "$keys/id_ed25519.pub"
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
    got_code=0
    if fetch_code; then
      # take the new files, dropping the ones that no longer exist upstream
      present=()
      for f in "${code[@]}"; do
        if git -C "$dir" cat-file -e "FETCH_HEAD:$f" 2>/dev/null; then present+=("$f"); fi
      done
      git -C "$dir" restore --source=FETCH_HEAD --staged --worktree -- "${present[@]}"
      got_code=1
    fi
    nix flake update --flake "$dir"
    if ! apply; then
      echo "Update failed, keeping the current versions." >&2
      if [ "$got_code" = 1 ]; then git -C "$dir" restore --source=HEAD --staged --worktree -- "${present[@]}"; fi
      if [ "$had_lock" = 1 ]; then restore lock "$dir/flake.lock"; fi
      exit 1
    fi
    rm -f "$hold"
    commit "Update"
    if command -v flatpak >/dev/null; then flatpak update --system -y --noninteractive || true; fi ;;
  connect)
    connect ;;
  rebuild)
    apply || exit 1
    commit "Rebuild" ;;
  rollback)
    # undo the last change CACHE made: versions, added apps and settings
    files=()
    for f in flake.lock packages.json local/machine.json "${code[@]}"; do
      if git -C "$dir" cat-file -e "HEAD~1:$f" 2>/dev/null && ! git -C "$dir" diff --quiet HEAD~1 HEAD -- "$f"; then
        files+=("$f")
      fi
    done
    if [ "${#files[@]}" -gt 0 ]; then
      git -C "$dir" restore --source=HEAD~1 --staged --worktree -- "${files[@]}"
      if ! apply; then
        git -C "$dir" restore --source=HEAD --staged --worktree -- "${files[@]}"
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
