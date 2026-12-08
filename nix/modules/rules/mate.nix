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

  explicitNums = data: data |> resolved |> rule.where (m: m.num2num != null);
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
  
  (mkAssert "mate-num2num-duplicates" "error" "resolve" {
    select = explicitNums;
    check  = m: let dups = net.duplicates m.num2num; in
      failIf (dups != []) "duplicate target positions in num2num: ${lib.concatStringsSep ", " dups}";
  })
  (mkAssert "mate-num2num-length" "error" "resolve" {
    select = explicitNums;
    check  = m: require (length m.num2num == m.pinCountA)
      "num2num length (${toString (length m.num2num)}) must match '${m.a}' pinCount (${toString m.pinCountA})";
  })
  (mkAssert "mate-num2num-bounds" "error" "resolve" {
    select = data: data |> explicitNums |> rule.into "slots" |> rule.each;
    check  = s: failIf (!s.validNum)
      "position ${toString s.numA} maps to out-of-range position ${toString s.numB}";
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
    select = data: data |> resolved |> rule.where (m: m.num2num == null);
    check  = m: require (m.pinCountA == m.pinCountB)
      "1:1 mate requires equal pinCounts ('${m.a}' has ${toString m.pinCountA}, '${m.b}' has ${toString m.pinCountB})";
  })

  # m <= p: every physically touching pair of named pins must agree logically
  (mkAssert "mate-pin-mismatch" "error" "validate" {
    select = data: data |> slots |> rule.where (s: s.validNum && s.pinA != null && s.pinB != null);
    check  = s: failIf (s.expectedB != s.pinB)
      "position ${toString s.numA} (${s.pinA}) mates with position ${toString s.numB} (${s.pinB}), expected '${s.expectedB}'";
  })

  # p <= m: pinA faces an empty slot while its expected partner sits elsewhere on B.
  (mkAssert "mate-pin-misaligned" "error" "validate" {
    select = data: data |> slots |> rule.where (s: s.validNum && s.pinA != null && s.pinB == null);
    check  = s: failIf (s.expectedNumB != null && s.expectedNumB != s.numB)
      "position ${toString s.numA} (${s.pinA}) mates with empty position ${toString s.numB}, but '${s.expectedB}' is at position ${toString s.expectedNumB}";
  })

  # 3-state NC check: named signal driven into an intentional N/C slot
  (mkAssert "mate-pin-to-nc" "error" "validate" {
    select = data: data |> slots |> rule.where (s: s.validNum);
    check  = s: failIf ((s.pinA != null && s.ncB) || (s.pinB != null && s.ncA))
      "named pin at position ${toString s.numA}/${toString s.numB} mates to a N/C slot";
  })
]; }
