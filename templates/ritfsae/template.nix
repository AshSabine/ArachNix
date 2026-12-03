{
  lib,
  std
}: let
  inherit (std) mkPins pinsFor pin2pin;
  
  at = conn: pin: "${conn}#${pin}";

  core = c: from: to: {
    conns = [ from to ];
    color = c;
  };

  link = c: pin: a: b: core c (at a pin) (at b pin);
  
  ############### Colours ###############
  # IEC 60757 codes (json/iec-60757.json).
  ritColors = {
    pwr   = "RD";
    gnd   = "GN";
    anlg  = "BU";
    digi  = "BN";
    intlk = "VT";
  };

  ############### Pins ##################
  # Pin groups to compose connectors from.
  pins = {
    lv    = mkPins [ "24V" "GND" ];
    can   = mkPins [ "CANH" "CANL" ];
    sig   = mkPins [ "SIG" ];
    intlk = mkPins [ "INTLK_IN" "INTLK_OUT" ];
  };

  ############## Cables #################
  mkCable = desc: cores: { bom.desc = desc; inherit cores; };

  # N-core STP wired pin-for-pin by name between two connectors. Note that this
  # does not contain any BOM information. BOM info ideally should be specified
  # in a seperate file.
  mkSTP2 = a: b: mkCable "2-Core Shielded Twisted Pair" (pin2pin a b {
    pins   = pins.can;
    colors = [ "WH" "WH:BU" ];
  });

  mkSTP3 = a: b: mkCable "3-Core Shielded Twisted Pair" (pin2pin a b {
    pins   = pins.lv ++ pins.sig;
    colors = [ "WH:OG" "WH:BU" "WH" ];
  });

  mkSTP4 = a: b: mkCable "4-Core Shielded Twisted Pair" (pin2pin a b {
    pins   = mkPins [ "24V" "CANH" "CANL" "GND" ];
    colors = [ "WH:OG" "WH" "WH:BU" "WH:GN" ];
  });

  ############# Single wires ############
  pwr  = link ritColors.pwr "24V";
  gnd = link ritColors.gnd "GND";

  # Pin name for 
  analog  = pin: link ritColors.anlg pin;
  digital = pin: link ritColors.digi pin;

  # This assumes that the interlock wire is daisy-chained between boards.
  mkInterlock = boards: lib.genList (i:
    core ritColors.intlk
      (at (builtins.elemAt boards i) "INTLK_OUT")
      (at (builtins.elemAt boards (i + 1)) "INTLK_IN")
  ) (builtins.length boards - 1);

in {
  inherit at core link ritColors pins
    mkCable mkSTP2 mkSTP3 mkSTP4 mkInterlock 
    pwr gnd analog digital;
}
