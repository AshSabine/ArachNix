{
  lib,
  spec,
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

  ########### Core Properties ############
  # TODO: RFC 145 docstring
  # Maps each core ID to its ordered list of inspected endpoints.
  endpoints = resolved: let
    conns = resolved.connectors;
    inspect = e: {
      inherit (e) raw conn pin;
      status = if e.conn == null                    then "NULL"
        else if !(conns ? ${e.conn})                then "NO CONN"
        else if !(conns.${e.conn}.byPin ? ${e.pin}) then "NO PIN"
        else "SUCCESS";
    };
  in mapAttrs (_: c: map inspect c.conns) resolved.cores;
  
  ######## Connector Properties ##########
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
      inherit (r) name num nc;
      inherit conn;
     
      supply = if r.name == null then 0
        else counts."${conn}#${r.name}" or 0;
    };
  in mapAttrs (conn: c: map (toRow conn) c.pins) resolved.connectors;

  # TODO: RFC 145 docstring
  mates = resolved: let
    conns = resolved.connectors;
    inspect = m: let 
      a = conns.${m.a} or null;
      b = conns.${m.b} or null;
      valid = a != null && b != null && m.a != m.b;

      base = if a == null then { status = "NO CONN A"; parity = null; }
        else if b == null then { status = "NO CONN B"; parity = null; }
        else if m.a == m.b then { status = "SELF MATE"; parity = a.mateType; }
        else spec.mate.matchParity a.mateType b.mateType;
    in base // {
      pinCountA = if a == null then null else a.pinCount;
      pinCountB = if b == null then null else b.pinCount;
      slots     = if valid then spec.mate.slots     a b m else null;
      overrides = if valid then spec.mate.overrides a b m else null;
    };
  in mapAttrs (_: inspect) resolved.mates;
}
