{
  lib,
  net,
  config,
  ...
}: let
  inherit (lib) mkOption types;
  inherit (builtins) attrValues mapAttrs;
in {
  options.netlist = mkOption { type = types.attrs; readOnly = true; };

  config.netlist = let
    res = config.resolved;
    endpoints = net.endpoints res;
    pins = net.pins res endpoints;
    mates = net.mates res;

    coresByCable = res.cores
      |> attrValues
      |> lib.groupBy (c: c.cable);

    matesByConn = res.mates
      |> attrValues
      |> lib.concatMap (m: if m.a == m.b then 
        [{ conn = m.a; id = m.id; peer = m.b; }]
      else [
        { conn = m.a; id = m.id; peer = m.b; }
        { conn = m.b; id = m.id; peer = m.a; }
      ]) |> lib.groupBy (x: x.conn);
  in {
    connectors = mapAttrs (name: c: c // {
      pins = pins.${name} or [];
      mates = map (x: { inherit (x) id peer; }) (matesByConn.${name} or []);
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
