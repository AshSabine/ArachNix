{
  lib,
  net,
  rule,
  ...
}: let
  inherit (rule) mkAssert failIf require;
  inherit (builtins) length;
 
  mates = rule.all "mates";
  resolved = data: data |> mates
    |> rule.where (m: !(builtins.elem m.status [ 
      "NO CONN A" "NO CONN B" "SELF MATE" ])
  );

  explicitCavs = data: data |> resolved |> rule.where (m: m.cav2cav != null);
  overrides = data: data |> resolved |> rule.into "overrides" |> rule.each;
  slots     = data: data |> resolved |> rule.into "slots"     |> rule.each;
in { config.asserts = [
  ############### Resolve ###############
  (mkAssert "mate-unknown-conn-a" "error" "resolve" {
    select = mates;
    check  = m: failIf (m.status == "NO CONN A") "unknown connector '${m.a}'";
  })
  (mkAssert "mate-unknown-conn-b" "error" "resolve" {
    select = mates;
    check  = m: failIf (m.status == "NO CONN B") "unknown connector '${m.b}'";
  })
  (mkAssert "mate-self" "error" "resolve" {
    select = mates;
    check  = m: failIf (m.status == "SELF MATE") "connector '${m.a}' cannot mate with itself";
  })
  
  (mkAssert "mate-cav2cav-duplicates" "error" "resolve" {
    select = explicitCavs;
    check  = m: let dups = net.duplicates m.cav2cav; in
      failIf (dups != []) "duplicate target cavities in cav2cav: ${lib.concatStringsSep ", " dups}";
  })
  (mkAssert "mate-cav2cav-length" "error" "resolve" {
    select = explicitCavs;
    check  = m: require (length m.cav2cav == m.pinCountA)
      "cav2cav length (${toString (length m.cav2cav)}) must match '${m.a}' pinCount (${toString m.pinCountA})";
  })
  (mkAssert "mate-cav2cav-bounds" "error" "resolve" {
    select = data: data |> explicitCavs |> rule.into "slots" |> rule.each;
    check  = s: failIf (!s.validCav)
      "cavity ${toString s.cavA} maps to out-of-range cavity ${toString s.cavB}";
  })

  (mkAssert "mate-pin2pin-unknown-a" "error" "resolve" {
    select = overrides;
    check  = o: failIf (!o.hasA) "pin '${o.from}' is not declared on connector A";
  })
  (mkAssert "mate-pin2pin-unknown-b" "error" "resolve" {
    select = overrides;
    check  = o: failIf (!o.hasB) "pin '${o.to}' is not declared on connector B";
  })
  (mkAssert "mate-pin2pin-duplicate-target" "error" "resolve" {
    select = resolved;
    check  = m: let dups = m.pin2pin |> builtins.attrValues |> net.duplicates; in
      failIf (dups != []) "multiple pin2pin entries map to '${lib.concatStringsSep ", " dups}' on '${m.b}'";
  })
  (mkAssert "mate-pin2pin-shadow" "error" "resolve" {
    select = overrides;
    check = o: failIf o.shadowsA "pin2pin '${o.from}' -> '${o.to}' collides with unoverridden pin '${o.to}'";
  })

  ############## Validate ###############
  (mkAssert "mate-unmatable" "error" "validate" {
    select = resolved;
    check  = m: failIf (m.status == "UNMATABLE")
      "cannot mate '${m.a}' and '${m.b}': at least one connector has mateType 'none'";
  })
  (mkAssert "mate-parity-mismatch" "error" "validate" {
    select = resolved;
    check  = m: failIf (m.status == "MISMATCH")
      "incompatible mateTypes between '${m.a}' and '${m.b}'";
  })
  (mkAssert "mate-parity-unspecified" "warning" "validate" {
    select = resolved;
    check  = m: failIf (m.status == "UNSPECIFIED")
      "mateType is unspecified on '${m.a}' or '${m.b}'";
  })
  (mkAssert "mate-pincount-mismatch" "error" "validate" {
    select = data: data |> resolved |> rule.where (m: m.cav2cav == null);
    check  = m: require (m.pinCountA == m.pinCountB)
      "1:1 mate requires equal pinCounts ('${m.a}' has ${toString m.pinCountA}, '${m.b}' has ${toString m.pinCountB})";
  })

  # m <= p: every physically touching pair of named pins must agree logically
  (mkAssert "mate-pin-mismatch" "error" "validate" {
    select = data: data |> slots |> rule.where (s: s.validCav && s.pinA != null && s.pinB != null);
    check  = s: failIf (s.expectedB != s.pinB)
      "cavity ${toString s.cavA} (${s.pinA}) mates with cavity ${toString s.cavB} (${s.pinB}), expected '${s.expectedB}'";
  })

  # p <= m: pinA faces an empty slot while its expected partner sits elsewhere on B.
  (mkAssert "mate-pin-misaligned" "error" "validate" {
    select = data: data |> slots |> rule.where (s: s.validCav && s.pinA != null && s.pinB == null);
    check  = s: failIf (s.expectedCavB != null && s.expectedCavB != s.cavB)
      "cavity ${toString s.cavA} (${s.pinA}) mates with empty cavity ${toString s.cavB}, but '${s.expectedB}' is at cavity ${toString s.expectedCavB}";
  })

  # 3-state NC check: named signal driven into an intentional N/C slot
  (mkAssert "mate-pin-to-nc" "error" "validate" {
    select = data: data |> slots |> rule.where (s: s.validCav);
    check  = s: failIf ((s.pinA != null && s.ncB) || (s.pinB != null && s.ncA))
      "named pin at cavity ${toString s.cavA}/${toString s.cavB} mates into an N/C slot";
  })
]; }
