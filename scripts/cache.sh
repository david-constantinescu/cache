# cache: the command line. Anything that changes the system goes through cache-helper.
case "${1:-help}" in
  install|remove) : "${2:?usage: cache $1 NAME}"; sudo cache-helper "$@" ;;
  update|upgrade) sudo cache-helper update ;;
  rebuild|rollback|connect) sudo cache-helper "$1" ;;
  set) sudo cache-helper set "${2:?}" "${3:?}" ;;
  search) nix search --inputs-from /etc/cache nixpkgs "${2:?usage: cache search WORD}" ;;
  info) nix eval --inputs-from /etc/cache --json "nixpkgs#${2:?}.meta.description" ;;
  list) jq -r '.[]' /etc/cache/packages.json ;;
  *) echo "cache install|remove|search|info|list|update|rebuild|rollback|set|connect" ;;
esac
