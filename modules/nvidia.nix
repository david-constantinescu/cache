{ config, lib, ... }: {
  # GTX 16xx / RTX and newer
  config = lib.mkIf config.cache.nvidia {
    services.xserver.videoDrivers = [ "nvidia" ];
    hardware.nvidia = { open = true; modesetting.enable = true; };
  };
}
