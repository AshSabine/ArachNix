{
  lib,
  spec,
  ...
}: let
  inherit (lib) mkOption types;

  ############# Declaration #############
  edgeDeclaration = types.submodule { options = {
    name = mkOption { type = types.str; };

    length = mkOption { type = spec.unit.length; };
    area   = mkOption { type = spec.unit.area; };
  }; };

  ############# Resolution ##############
  edgeResolution = types.submodule { options = {
    nodeA = mkOption { type = types.nullOr types.str; default = null; };
    nodeB = mkOption { type = types.nullOr types.str; default = null; };

    # Reflected properties
    name = mkOption { type = types.str; };

    length = mkOption { type = spec.unit.length; };
    area   = mkOption { type = spec.unit.area; };
  }; };
in {
  ############# Declaration #############
  options.edges = mkOption {
    type = types.attrsOf edgeDeclaration;
    default = {};
  };

  ############# Resolution ##############
  options.resolved.edges = mkOption {
    type = types.attrsOf edgeResolution;
  };
}
