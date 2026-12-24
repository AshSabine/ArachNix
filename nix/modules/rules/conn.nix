{
  lib,
  net,
  rule,
  ...
}: let
  inherit (rule) mkAssert failIf;
  inherit (builtins) filter length toString;
  inherit (lib) concatStringsSep;

  conns = rule.all "connectors";
  pins  = data: data |> conns |> rule.into "pins" |> rule.each;
in { config.asserts = [
  ############ Resolve ############
  (mkAssert "conn-name-collision" "error" "resolve" {
    select = conns;
    check  = c: failIf (length c.paths > 1)
      "connector name '${c.name}' is declared more than once: ${concatStringsSep ", " c.paths}";
  })

  (mkAssert "conn-pin-unnamed" "error" "resolve" {
    select = pins;
    check  = p: failIf (p.name == null && !p.nc) "pin request has no name and is not marked N/C";
  })
  (mkAssert "conn-pin-duplicate" "error" "resolve" {
    select = conns;
    check  = c: let
      dups = c.pins |> map (q: q.name) |> lib.filter (n: n != null) |> net.duplicates;
    in failIf (dups != []) "duplicate pin request(s): ${concatStringsSep ", " dups}";
  })
  (mkAssert "conn-pin-overflow" "error" "resolve" {
    select = conns;
    check  = c: let n = length c.pins; in failIf (n > c.pinCount)
      "${toString n} pins declared on a ${toString c.pinCount}-pin connector";
  })
  (mkAssert "conn-cav-oob" "error" "resolve" {
    select = conns;
    check = c: let
      oob = c.pins
        |> filter (p: p.cav < 1 || p.cav > c.pinCount)
        |> map (p: toString p.cav);
    in failIf (oob != []) "cavity assignment(s) out of range [1, ${toString c.pinCount}]: ${concatStringsSep ", " oob}";
  })
  (mkAssert "conn-cav-duplicate" "error" "resolve" {
    select = conns;
    check = c: let dups = c.pins |> map (p: p.cav) |> net.duplicates;
      in failIf (dups != []) "duplicate cavity assignment(s): ${concatStringsSep ", " dups}";
  })

  ############ Validate ############
  (mkAssert "conn-pin-unspecified" "warning" "validate" {
    select = conns;
    check  = c: let n = c.pinCount - length c.pins; in
      failIf (n > 0) "${toString n} pin(s) neither requested nor marked N/C";
  })

  (mkAssert "pin-unsatisfied" "warning" "validate" {
    select = pins;
    check  = p: failIf (!p.nc && p.name != null && p.supply == 0)
      "pin '${p.name}' is unsatisfied (no core connected)";
  })
  (mkAssert "pin-oversatisfied" "error" "validate" {
    select = pins;
    check  = p: failIf (!p.nc && p.name != null && p.supply > 1)
      "pin '${p.name}' is oversatisfied (${toString p.supply} cores connected)";
  })
  (mkAssert "pin-nc-connected" "error" "validate" {
    select = pins;
    check  = p: failIf (p.nc && p.supply > 0)
      "pin '${p.name or "<unnamed>"}' is marked N/C but has ${toString p.supply} core(s) connected";
  })

  (mkAssert "conn-unmatable-mated" "error" "validate" {
    select = data: data |> conns |> rule.where (c: c.mateType == "none");
    check  = c: failIf (c.mates != [])
      "connector '${c.name}' has mateType 'none' but is mated via: ${concatStringsSep ", " (map (m: m.id) c.mates)}";
  })
  (mkAssert "conn-unmated" "warning" "validate" {
    select = data: data |> conns
      |> rule.where (c: lib.elem c.mateType [ "male" "female" "herm" ]);
    check  = c: failIf (c.mates == [])
      "connector '${c.name}' (${c.mateType}) is not mated";
  })
  (mkAssert "conn-overmated" "error" "validate" {
    select = conns;
    check  = c: failIf (length c.mates > 1)
      "connector '${c.name}' is mated more than once: ${concatStringsSep ", " (map (m: m.id) c.mates)}";
   }) 
]; }
