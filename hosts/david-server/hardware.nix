# 2012 MacBook Pro: i5-3210M, HD 4000, Broadcom BCM4331, 500 GB HDD
{ ... }: {
  boot.loader.systemd-boot = { enable = true; configurationLimit = 10; };
  boot.loader.efi.canTouchEfiVariables = true;
  boot.initrd.availableKernelModules = [ "xhci_pci" "ehci_pci" "ahci" "usbhid" "usb_storage" "sd_mod" "sr_mod" ];
  boot.kernelModules = [ "kvm-intel" "wl" ];
  boot.blacklistedKernelModules = [ "b43" "bcma" "ssb" "brcmsmac" "brcmfmac" ];

  services.mbpfan.enable = true;

  swapDevices = [ ];
  zramSwap.enable = true;
}
