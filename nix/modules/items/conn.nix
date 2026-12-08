{
  lib,
  spec,
  config,
  ...
}: let
  inherit (lib) mkOption nameValuePair types;
  inherit (builtins) listToAttrs;

  ############ Declaration ###############
  pinDeclaration = types.submodule { options = {
    name  = mkOption { type = types.nullOr types.str; default = null; };
    num   = mkOption { type = types.nullOr types.int; default = null; };
    nc    = mkOption { type = types.bool; default = false; };
  }; };

  connDeclaration = types.submodule { options = {
    bom      = spec.bom.option;
    props    = mkOption { type = types.attrsOf types.anything; default = {}; };
    mateType = spec.conn.mateType;

    pinCount = mkOption { type = types.int; }; # maximum pins for this connector
    pins = mkOption { type = types.listOf pinDeclaration; default = []; };
  }; };

  ############ Resolution ################
  pinResolution = types.submodule { options = {
    name = mkOption { type = types.nullOr types.str; };
    num  = mkOption { type = types.nullOr types.int; };
    nc   = mkOption { type = types.bool; default = false; };
  }; };
  
  connResolution = types.submodule { options = {
    # Exists for enforced disambiguation during validation step
    name  = mkOption { type = types.str; };
    paths = mkOption { type = types.listOf types.str; };
    groups    = mkOption { type = types.listOf types.str; };
    
    # Reflected properties
    bom       = spec.bom.option;
    props     = mkOption { type = types.attrsOf types.anything; default = {}; };
    mateType  = spec.conn.mateType;

    pinCount  = mkOption { type = types.int; }; # maximum pin count
    pins  = mkOption { type = types.listOf pinResolution; };

    # Lookups: pin <-> cavity number
    byPin = mkOption { type = types.attrsOf types.int; };
    byNum = mkOption { type = types.attrsOf pinResolution; };
  }; };
  
  # Resolution helper.
  resolveConn = name: leaves: let
    paths = leaves |> map (l:
      lib.concatStringsSep "."
      (l.groups ++ [ l.name ])
    );
    
    first = lib.head leaves;
    pins = lib.imap1 (i: r: r // {
      num = if r.num != null 
    }) first.value.pins;
  in {
    inherit (first.value) bom props mateType pinCount;
    inherit (first) groups;
    inherit name paths pins;

    byPin = pins
      |> builtins.filter (r: r.name != null)
      |> map (r: nameValuePair r.name r.num)
      |> listToAttrs;

    byNum = pins
      |> map (r: nameValuePair (builtins.toString r.name) r.num)
      |> listToAttrs;
  };
in {
  ############ Declaration ###############
  options.connectors = mkOption {
    type = spec.conn.mkTree {
      leaf = connDeclaration;
      isLeaf = spec.conn.isLeaf;
      leafName = "connector";
    };
    default = {};
    description = "Hierarchical declaration of connectors.";
  };

  ############ Resolution ################
  options.resolved.connectors = mkOption {
    type = types.attrsOf connResolution;
    readOnly = true;
  };

  config.resolved.connectors = config.connectors
    |> spec.conn.denest []
    |> lib.groupBy (l: l.name)
    |> lib.mapAttrs resolveConn;
}
