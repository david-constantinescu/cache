{
  description = "CACHE, NixOS edition";
  inputs.nixpkgs.url = "github:NixOS/nixpkgs/nixos-26.11";
  inputs.disko = { url = "github:nix-community/disko"; inputs.nixpkgs.follows = "nixpkgs"; };
  outputs = { self, nixpkgs, disko, ... }:
    let
      host = modules: nixpkgs.lib.nixosSystem { system = "x86_64-linux"; inherit modules; };
    in {
      nixosModules = {
        base = ./modules/base.nix;       # both editions of the machine
        server = ./modules/server.nix;   # no GUI
        desktop = ./modules/desktop.nix; # adds the GUI
      };
      nixosConfigurations = let
        common = [ disko.nixosModules.disko ./modules/base.nix ./modules/server.nix ];
        gui = [ ./modules/desktop.nix ./modules/apps.nix ./modules/agents.nix ];
      in {
        david-server = host (common ++ gui ++ [ ./hosts/david-server ]);  # this box
        cache-desktop = host (common ++ gui ++ [ ./hosts/generic { networking.hostName = nixpkgs.lib.mkDefault "cache-desktop"; } ]);
        cache-server = host (common ++ [ ./hosts/generic { networking.hostName = nixpkgs.lib.mkDefault "cache-server"; cache.neverSleep = true; } ]);
        # USB stick with all drivers, your SSH key and this repo
        installer = nixpkgs.lib.nixosSystem {
          system = "x86_64-linux";
          specialArgs = { inherit self disko; };
          modules = [ ./installer ];
        };
      };
    };
}
