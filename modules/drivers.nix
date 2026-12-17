# As much hardware support as one image can carry, non-free firmware included
{ config, lib, pkgs, modulesPath, ... }:
let
  # Broadcom chips that only work well with the proprietary "wl" driver (PCI ids)
  needsWl = "4311|4312|4315|4327|4328|4329|432a|432b|432c|432d|4331|4353|4357|4358|4359|4360|4365|43a0|43b1|4727";
in {
  imports = [ (modulesPath + "/profiles/all-hardware.nix") ./extra-drivers.nix ];

  nixpkgs.config.allowUnfree = true;
  # heap.nonfree is the switch in the installer and in Settings, Drivers. The ordinary
  # redistributable firmware stays either way: without it most Wi-Fi and graphics chips do nothing.
  hardware.enableAllFirmware = config.heap.nonfree;
  hardware.enableRedistributableFirmware = true;
  hardware.firmware = [ pkgs.sof-firmware ];
  hardware.cpu.intel.updateMicrocode = true;
  hardware.cpu.amd.updateMicrocode = true;

  # wl is marked insecure (flaws reachable over Wi-Fi). It is shipped everywhere but only
  # loaded on machines that have one of the chips above; all others use kernel drivers.
  boot.extraModulePackages = [ config.boot.kernelPackages.broadcom_sta ];
  boot.blacklistedKernelModules = lib.mkIf (!config.heap.broadcomStatic) [ "wl" ];
  nixpkgs.config.allowInsecurePredicate = pkg: lib.getName pkg == "broadcom-sta";
  systemd.services.broadcom-wl = {
    description = "Use the Broadcom wl driver on chips that need it";
    wantedBy = [ "multi-user.target" ];
    before = [ "NetworkManager.service" ];
    # after the kernel has loaded its own drivers, or it may load one over the top of wl
    after = [ "systemd-udev-settle.service" ];
    wants = [ "systemd-udev-settle.service" ];
    path = [ pkgs.pciutils pkgs.kmod ];
    serviceConfig.Type = "oneshot";
    script = ''
      if lspci -n | grep -qiE '14e4:(${needsWl})'; then
        # one at a time: modprobe -r gives up on the whole list if one of them is busy or absent
        for m in b43 b43legacy brcmsmac brcmfmac bcma ssb; do modprobe -r "$m" 2>/dev/null || true; done
        modprobe wl
      fi
    '';
  };

  # the wl driver itself is always on the system, so switching it on never needs a download
  systemd.services.broadcom-wl.enable = config.heap.nonfree && !config.heap.broadcomStatic;

  # MacBooks: without this the fans barely react to heat
  services.mbpfan.enable = true;
  systemd.services.mbpfan.unitConfig.ConditionPathExists = "/sys/devices/platform/applesmc.768";

  hardware.bluetooth.enable = true;
  hardware.usb-modeswitch.enable = true;   # USB 4G and Wi-Fi sticks
  hardware.sensor.iio.enable = true;       # rotation and light sensors
  services.hardware.bolt.enable = true;    # Thunderbolt
  services.fwupd.enable = true;            # firmware updates
  services.libinput.enable = true;

  # A phone on a USB cable is an internet connection, also while installing. Android works as
  # soon as USB tethering is on; an iPhone also has to be told to trust the computer.
  services.usbmuxd.enable = true;
  services.udev.extraRules = ''
    ACTION=="add", SUBSYSTEM=="usb", ENV{DEVTYPE}=="usb_device", ATTR{idVendor}=="05ac", ATTR{idProduct}=="12[9a]?", TAG+="systemd", ENV{SYSTEMD_WANTS}+="heap-iphone-pair.service"
    # keyboard backlight: users may set it
    ACTION=="add", SUBSYSTEM=="leds", KERNEL=="*kbd_backlight*", RUN+="${pkgs.coreutils}/bin/chgrp users /sys/class/leds/%k/brightness", RUN+="${pkgs.coreutils}/bin/chmod g+w /sys/class/leds/%k/brightness"
  '';
  systemd.services.heap-iphone-pair = {
    description = "Ask a connected iPhone to trust this computer";
    after = [ "usbmuxd.service" ];
    path = [ pkgs.libimobiledevice ];
    serviceConfig.Type = "simple";
    # the question only appears on an unlocked phone, and the answer takes a moment
    script = ''
      for attempt in $(seq 40); do
        sleep 3
        idevicepair validate && exit 0
        idevicepair pair && exit 0
      done
    '';
  };

  environment.systemPackages = with pkgs; [ pciutils usbutils lm_sensors libimobiledevice ];
}
