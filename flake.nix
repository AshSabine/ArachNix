{
  description = "ArachNix: Declarative automotive wire harnessing tool";

  outputs = { self, nixpkgs, ... }@inputs: let
    pkgsFor = system: nixpkgs.legacyPackages.${system}.extend self.overlays.default;
   
    forSystems = fn: nixpkgs.lib.genAttrs [
      "x86_64-linux"
    ] (s: fn (pkgsFor s));
  in {
    lib = import ./nix { lib = nixpkgs.lib; };

    overlays.default = final: _prev: {
      arachnix       = final.callPackage ./cli {};
      arachnix-tools = final.callPackage ./tools {};
    };

    packages = forSystems (pkgs: {
      inherit (pkgs) arachnix arachnix-tools;
      default = pkgs.arachnix;
    });

    # TODO: Introduce packages as necessary.
    devShells = forSystems (pkgs: let
      pytest = pkgs.python3.withPackages (ps: [ ps.pytest ]);
    in { default = pkgs.mkShell {
      packages = [ pkgs.arachnix pkgs.wireviz pkgs.jq pytest ];
      shellHook = ''
        export ARACHNIX_ROOT="$PWD"
        export PYTHONPATH="$PWD/tools/src''${PYTHONPATH:+:$PYTHONPATH}"
        echo "arachnix: eval | check | viz (arachnix help)"
      '';
    }; }); 

    templates = {
      default = {
        path = ./templates/default;
        description = "Starter ArachNix project.";
        welcomeText = ''
          Run `git init && git add -A` then `nix develop .` and `arachnix check harness.nix`;
        '';
      };
      ritfsae = {
        path = ./templates/ritfsae;
        description = "Starter ArachNix project with template lambdas for RIT FSAE.";
        welcomeText = ''
          Run `git init && git add -A` then `nix develop .` and `arachnix check harness.nix`;
        '';
      };
    };

  };

  inputs = {
    nixpkgs.url = "github:NixOS/nixpkgs/nixos-unstable";
  };

  nixConfig = {
    extra-substituters = [ "https://arachnix.cachix.org" ];
    extra-trusted-public-keys = [ "arachnix.cachix.org-1:kRZMh4Zle1oOII8r6cHhc+dyyF4u/zUR8LpAntxxuy8=" ];
  };
}
