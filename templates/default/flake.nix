{
  description = "Starter ArachNix harness template";

  outputs = { self, nixpkgs, arachnix, ... }@inputs: let
    pkgsFor = system:
      nixpkgs.legacyPackages.${system}.extend
      arachnix.overlays.default;
   
    forSystems = fn: nixpkgs.lib.genAttrs [
      "x86_64-linux"
    ] (s: fn (pkgsFor s));
  in {
    # `arachnix` evaluates harnesses via the project flake's `lib`.
    lib = arachnix.lib;

    devShells = forSystems (pkgs: { default = pkgs.mkShell {
      packages = [ pkgs.arachnix pkgs.arachnix-tools ];
    }; });

    templates.default = {
      path = ./templates/starter;
      description = "Starter ArachNix project.";
      welcomeText = ''
        Run `git init && git add -A` then `nix develop` and `arachnix check harness.nix`.
      '';
    };
  };

  inputs = {
    arachnix.url = "github:AshSabine/ArachNix";
    nixpkgs.follows = "arachnix/nixpkgs";
  };
}
