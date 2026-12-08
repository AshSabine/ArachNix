{
  lib,
  ...
}: let
  inherit (lib) mkOption types;
  inherit (builtins) attrNames filter length mapAttrs;
  
  # Helpers
  duplicates = xs: xs
    |> lib.groupBy builtins.toString #TODO: check this works
    |> lib.filterAttrs (_: group: length group > 1)
    |> attrNames;
in {
  inherit duplicates;

  ########### Core Properties ###########
  # TODO: RFC 145 docstring
  # Maps each core ID to its ordered list of inspected endpoints.
  endpoints = resolved: let
    # Maps a connector (name-value pair) to an attrSet of its request names. Each
    # request is mapped to `{ <name> = true; }`, which is used later to eval-
    # uate pin request satisfaction by checking attrSet membership.
    reqs = mapAttrs (_: c: c.pins
      |> lib.filter (r: r.name != null)
      |> map (r: lib.nameValuePair r.name true)
      |> lib.listToAttrs
    ) resolved.connectors;

    # 
    inspect = e: {
      inherit (e) raw conn pin;

      status = if e.conn == null              then "NULL"
        else if !(reqs ? ${e.conn})           then "NO CONN"
        else if !(reqs.${e.conn} ? ${e.pin})  then "NO PIN"
        else "SUCCESS";
    };
  in mapAttrs (_: c: map inspect c.conns) resolved.cores;
  
  # TODO: RFC 145 docstring
  pins = resolved: eps: let
    pinSet = list: list
      |> filter (e: e.status == "SUCCESS")
      |> map (e: lib.nameValuePair "${e.conn}#${e.pin}" true)
      |> builtins.listToAttrs;

    counts = eps
      |> builtins.attrValues
      |> map pinSet
      |> builtins.zipAttrsWith (_: length);

    toRow = conn: r: {
      inherit (r) name nc;
      inherit conn;
     
      supply = if r.name == null then 0
        else counts."${conn}#${r.name}" or 0;
    };
  in mapAttrs (conn: c: map (toRow conn) c.pins) resolved.connectors;
}
