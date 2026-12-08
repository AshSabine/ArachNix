{
  lib,
  spec,
  config,
  ...
}: let
  inherit (lib) mkOption types;
  
  ############ Declaration ###############
  mateDeclaration = types.submodule { options = {
    # Mating parity / sidedness is recovered during the resolution step.
    a = mkOption { type = types.str; };
    b = mkOption { type = types.str; };

    # Names specified in this map's key/value not guaranteed to be children of
    # the parent connectors (`parent.pins`). Error for mismatched names.
    pin2pin = spec.mate.pin2pin;
    num2num = spec.mate.num2num;
  }; };
  
  ############ Resolution ################
  # Mates get passed in essentially identically
  mateResolution = types.submodule { options = {
    id = mkOption { type = types.str; };

    # Reflected properties
    a = mkOption { type = types.str; };
    b = mkOption { type = types.str; };

    pin2pin = spec.mate.pin2pin;
    num2num = spec.mate.num2num;
  }; };
in {
  ############ Declaration ###############
  options.mates = mkOption {
    type = types.attrsOf mateDeclaration;
    default = {};
    description = "Description of extant connector-to-connector mates.";
  };

  ############ Resolution ################
  options.resolved.mates = mkOption {
    type = types.attrsOf mateResolution;
    readOnly = true;
  };

  config.resolved.mates = builtins.mapAttrs (id: mate: {
    inherit (mate) a b pin2pin num2num;
    inherit id;
  }) config.mates;
}
