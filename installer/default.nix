{ pkgs, modulesPath, self, disko, ... }: {
  imports = [ "${modulesPath}/installer/cd-dvd/installation-cd-minimal.nix" ../modules/drivers.nix ];
  nix.settings.experimental-features = [ "nix-command" "flakes" ];
  users.users.root.openssh.authorizedKeys.keys = self.nixosConfigurations.david-server.config.users.users.david.openssh.authorizedKeys.keys;
  environment.etc."cache".source = self;
  environment.systemPackages = [
    pkgs.git
    disko.packages.x86_64-linux.disko
    (pkgs.writeShellScriptBin "cache-install" (builtins.readFile ../scripts/install.sh))
  ];
}
