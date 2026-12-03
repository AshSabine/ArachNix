{
  lib,
  std,
  ...
}: let
  inherit (std) mkPins pin2pin pinsFor;
  t = import ./template.nix { inherit lib std; };

  board = {
    pinCount = 6;
    pins = t.pins.lv ++ t.pins.can ++ t.pins.intlk;
  };
in {
  connectors.powertrain.ecu = board;
  connectors.cockpit.dash   = board;

  cables.can       = t.mkSTP2 "ecu" "dash";
  cables.interlock = t.mkCable "Interlock loop" (t.mkInterlock [ "ecu" "dash" ]);
  cables.supply    = t.mkCable "Supply" [ (t.pwr "ecu" "dash") ];
}
