{
  lib,
}: let
  inherit (lib) mkOption types;
  inherit (builtins) toString;

  expand = pinCount: nums: if nums != null then nums
    else lib.genList (i: i+1) pinCount;

  # Mating parity
  parities = { male = "female"; female = "male"; herm = "herm"; };
in {
  inherit expand;
  
  matchParity = a: b:
    if a == "none" || b == "none" then
      { status = "UNMATABLE"; parity = a; } 
    else if a == null || b == null then 
      { status = "UNSPECIFIED"; parity = null; }
    else if (parities.${a} or null) == b then
      { status = "SUCCESS"; parity = a; }
    else { status = "MISMATCH"; parity = a; };

  # Naturality square check; pass over A's numities.
  slots = a: b: m: expand a.pinCount m.num2num 
    |> lib.imap1 (numA: numB: let
      slotA = a.byNum.${toString numA} or {};
      slotB = b.byNum.${toString numB} or {};

      pinA  = slotA.name or null;
      expectedB = if pinA == null then null
        else (m.pin2pin.${pinA} or pinA);
    in {
      inherit numA numB pinA expectedB;
      validNum = numB >= 1 && numB <= b.pinCount;
      
      ncA  = slotA.nc or false;
      ncB  = slotB.nc or false;

      pinB = slotB.name or null;
      expectedNumB = if expectedB == null then null
        else (b.byPin.${expectedB} or null);
    });

  # pin-to-pin override inspection (resolution-phase checks)
  overrides = a: b: m: lib.mapAttrsToList (from: to: {
    inherit from to;

    hasA = a.byPin ? ${from};
    hasB = b.byPin ? ${to};

    shadowsA = from != to
      && (a.byPin ? ${to})
      && (b.byPin ? ${to})
      && !(m.pin2pin ? ${to});
  }) m.pin2pin;

  ############### Options ################
  # Ideally, none of these are seen by the end user - pain to write manually.
  # Exists mostly to resolve logical vs mechanical placement mismatches. Pin
  # (logical) mapping overrides position (mech.) mismatches (throws error).
  pin2pin = mkOption {
    type = types.attrsOf types.str;
    default = {}; # Null entry indicates exact name:name mapping.
  };
  
  num2num = mkOption { 
    # Partial mates (like 12VHPWR) shouldn't happen, null spots -> don't care
    type = types.nullOr (types.listOf types.int); # Could be `nullOr int`
    default = null; # Default indicates 1:1 position enumeration.
  };
}
