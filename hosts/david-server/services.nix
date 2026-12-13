# Services carried over from Ubuntu. Those that live in /home stay off until home is restored
# (ConditionPathExists), so a fresh install boots cleanly.
{ lib, ... }:
let
  home = "/home/david";
  userService = { exec, dir ? null, env ? null, path ? null }: {
    wantedBy = [ "default.target" ];
    unitConfig = { ConditionUser = "david"; ConditionPathExists = builtins.head (lib.splitString " " exec); };
    serviceConfig = { ExecStart = exec; Restart = "on-failure"; RestartSec = 5; }
      // lib.optionalAttrs (dir != null) { WorkingDirectory = dir; }
      // lib.optionalAttrs (env != null) { EnvironmentFile = env; };
  };
in {
  services.plex = { enable = true; openFirewall = true; };
  services.jackett.enable = true;
  services.flaresolverr.enable = true;

  systemd.user.services = {
    alex = userService { exec = "${home}/ai-gateway/alex/alex daemon"; };
    cliproxyapi = userService {
      exec = "${home}/ai-gateway/cliproxyapi/cli-proxy-api -config ${home}/ai-gateway/cliproxyapi/config.yaml";
      dir = "${home}/ai-gateway/cliproxyapi";
    };
    freellmapi = userService {
      exec = "${home}/ai-gateway/node/bin/node dist/index.js";
      dir = "${home}/ai-gateway/freellmapi/server";
      env = "${home}/ai-gateway/freellmapi/.env";
    };
    # playit's secret is kept out of git: PLAYIT_SECRET=... in ~/.config/cache/playit.env
    playit = userService {
      exec = "${home}/playit/playit --secret \${PLAYIT_SECRET} --socket-path ${home}/.config/playit_gg/playit.sock -l ${home}/playit/playitd.log";
      env = "${home}/.config/cache/playit.env";
    };
  };
}
