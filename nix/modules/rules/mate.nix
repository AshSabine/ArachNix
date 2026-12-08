{
  lib,
  net,
  rule,
  ...
}: let
  inherit (rule) mkAssert failIf require;
  inherit (builtins) length;

  overrides = data: data |> resolved |> rule.into "overrides" |> rule.each;
  numSlots  = data: data |> resolved |> data.into "cavities"  |> rule.each;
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
  
  (mkAssert "mate-num2num-duplicates" "error" "resolve" {
    select = explicitCavs;
    check  = m: let dups = net.duplicates m.num2num; in
      failIf (dups != []) "duplicate target cavities in num2num: ${lib.concatStringsSep ", " dups}";
  })
  (mkAssert "mate-num2num-length" "error" "resolve" {
    select = explicitCavs;
    check  = m: require (length m.num2num == m.pinCountA)
      "num2num length (${toString (length m.num2num)}) must match '${m.a}' pinCount (${toString m.pinCountA})";
  })
  (mkAssert "mate-num2num-bounds" "error" "resolve" {
    select = numSlots;
    check  = s: failIf (!s.validCav)
      "cavity ${toString s.numA} maps to out-of-range cavity ${toString s.numB}";
  })

  (mkAssert "mate-pin2pin-unknown-a" "error" "resolve" {
    select = data: data |> logicalPairs |> rule.where (p: p.explicit);
    check  = p: failIf (p.numA == null) "pin '${p.from}' is not declared on connector A";
  })
  (mkAssert "mate-pin2pin-unknown-b" "error" "resolve" {
    select = data: data |> logicalPairs |> rule.where (p: p.explicit);
    check  = p: failIf (p.numB == null) "pin '${p.to}' is not declared on connector B";
  })
  (mkAssert "mate-logical-duplicate-target" "error" "resolve" {
    select = resolved;
    check  = m: let dups = m.logical |> map (p: p.to) |> net.duplicates; in
      failIf (dups != []) "multiple pins map to '${lib.concatStringsSep ", " dups}' on '${m.b}'";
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
    select = data: data |> resolved |> rule.where (m: m.num2num == null);
    check  = m: require (m.pinCountA == m.pinCountB)
      "1:1 mate requires equal pinCounts ('${m.a}' has ${toString m.pinCountA}, '${m.b}' has ${toString m.pinCountB})";
  })

  # m <= p: every physically touching pair of named pins must agree logically
  (mkAssert "mate-pin-mismatch" "error" "validate" {
    select = data: data |> numSlots |> rule.where (s: s.validCav && s.pinA != null && s.pinB != null);
    check  = s: failIf (s.expectedB != s.pinB)
      "cavity ${toString s.numA} (${s.pinA}) mates with cavity ${toString s.numB} (${s.pinB}), expected '${s.expectedB}'";
  })

  # p <= m: every explicit pin2pin override and shared pin name must align mechanically
  (mkAssert "mate-logical-misaligned" "error" "validate" {
    select = data: data |> logicalPairs |> rule.where (p: p.numA != null && p.numB != null);
    check  = p: failIf (p.mechCavB != p.numB)
      "${if p.explicit then "pin2pin '${p.from}' -> '${p.to}'" else "shared pin '${p.from}'"} maps cavity ${toString p.numA} to ${toString p.numB}, but mechanically mates to ${toString p.mechCavB}";
  })

  # 3-state NC check: named signal driven into an intentional N/C slot
  (mkAssert "mate-pin-to-nc" "error" "validate" {
    select = data: data |> numSlots |> rule.where (s: s.validCav);
    check  = s: failIf ((s.pinA != null && s.ncB) || (s.pinB != null && s.ncA))
      "named pin at cavity ${toString s.numA}/${toString s.numB} mates into an N/C slot";
  })
]; }
