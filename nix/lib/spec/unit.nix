{
  lib,
  data,
}: let
  inherit (builtins) mapAttrs;
  inherit (lib) mkOption types;

  ########### External Data #############
  # These should all be grabbed from external JSON


  ########### Type Factories ############
  mkDimTypes = dim: units: let
    validUnits = units 
      |> builtins.attrNames
      |> lib.concatStringsSep ", ";
  in lib.mkOptionType {
    name = dim;
    description = "${dim} (${validUnits})";

    check = x: builtins.isAttrs x
      && types.number.check (x.value or null)
      && builtins.isString  (x.unit or null)
      && units ? ${x.unit};

    merge = lib.mergeEqualOption;
  };

  mkDimUnits = let
    mkUnit = unit: value: { inherit value unit; };
  in units: mapAttrs (unit: _: mkUnit unit) units;

  ############# Submodules ##############
  dimTypes = mapAttrs mkDimTypes data.dimensions;
  dimUnits = lib.concatMapAttrs (_: mkDimUnits) data.dimensions;

  units = lib.concatMapAttrs (_: 
    mapAttrs (unit: _: value: { inherit value unit; })
  ) data.dimensions;
in dimTypes // dimUnits
