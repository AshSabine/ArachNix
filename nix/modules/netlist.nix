{
  lib,
  net,
  config,
  ...
}: let
  inherit (lib) mkOption types;
  inherit (builtins) mapAttrs;
in {
  options.netlist = mkOption { type = types.attrs; readOnly = true; };

  config.netlist = let
    res = config.resolved;
    endpoints = net.endpoints res;
    pins = net.pins res endpoints;
    mates = net.mates res;
    coresByCable = res.cores
      |> builtins.attrValues
      |> lib.groupBy (c: c.cable);
  in {
    connectors = mapAttrs (name: c: c // {
      pins = pins.${name} or [];
    }) res.connectors;
    
    cables = mapAttrs (id: cb: cb // {
      cores = coresByCable.${id} or []
        |> lib.sort (a: b: a.index < b.index);
    }) res.cables;
    
    cores = mapAttrs (id: c: c // {
      endpoints = endpoints.${id} or [];
    }) res.cores;

    mates = mapAttrs (id: m: m // mates.${id}) res.mates;
  };

  config.phases.resolve  = config.resolved // config.netlist;
  config.phases.validate = config.resolved // config.netlist;
}
