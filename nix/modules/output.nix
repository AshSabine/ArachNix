{
  lib,
  spec,
  config,
  ...
}: let
  inherit (lib) mkOption types;
  inherit (builtins) attrNames filter length mapAttrs;
 
  # Issues raised before this phase, grouped by owner object.
  issues = (config.results.resolve ++ config.results.validate)
    |> filter (x: !x.ignored)
    |> lib.groupBy (x: x.path);

  issuesOf = owner: map (x: {
    inherit (x) id path severity stage msg;
  }) (issues.${owner} or []);

  ########### Color Validation ##########
  neutral     = "#9E9E9E";
  placeholder = "#FF00FF";

  invalid  = col: col != null && lib.any (t: t.ty == "ERR") col.tokens;
  hexCodes = col: 
    if col == null then [ neutral ]
    else if invalid col then [ placeholder ]
    else map (t: t.hex) col.tokens;

  ######### Connector Validation ########
  pinState = pin: if pin.nc then "nc"
    else if pin.supply > 1  then "oversatisfied"
    else if pin.supply == 1 then "satisfied"
    else "unsatisfied";

  ########## Cable Validation ############
  allConns = attrNames config.resolved.connectors;
in {
  options.output = mkOption { type = types.attrs; readOnly = true; };

  config.output = {
    mates = mapAttrs (name: m: {
      inherit (m) a b;
      slots = if m.slots == null then null
        else map (s: s.cavB) m.slots;
    }) config.netlist.mates;

    connectors = mapAttrs (name: c: {
      inherit (c) name mateType bom pinCount groups;

      pins = c.pins |> map (p: {
        inherit (p) cav name nc supply;
        state = pinState p;
      }) |> builtins.sort (a: b: a.cav < b.cav);
    }) config.netlist.connectors;
    
    cables = mapAttrs (id: cb: {
      inherit (cb) bom;

      conns = cb.cores 
        |> lib.concatMap (x: x.conns)
        |> lib.catAttrs "conn"
        |> (cs: lib.intersectLists cs allConns);

      cores = map (x: x.id) cb.cores;
      coreCount = length cb.cores;

      #segments = {};
      #length = {};
    }) config.netlist.cables;

    cores = mapAttrs (id: c: {
      inherit (c) cable root;
    
      endpoints = map (e: {
        inherit (e) conn pin status;
      }) c.endpoints;

      color = hexCodes c.color;
      colorFallback = invalid c.color;

      dangling = length c.endpoints < 2
        || lib.any (e: e.status != "SUCCESS") c.endpoints;
    }) config.netlist.cores;

    # Recursively fetch the already-evaluated bool
    dangling = config.output.cores
      |> lib.filterAttrs (_: c: c.dangling)
      |> attrNames;
  };

  config.phases.output = config.output;
}
