{
  lib,
  std,
  ...
}: let
  inherit (std) mkPins pin2pin pinsFor;
  canPins = mkPins [ "CAN_H" "CAN_L" ];
in {
  connectors.powertrain.ecu = { pinCount = 2; pins = canPins; };
  connectors.cockpit.dash   = { pinCount = 2; pins = canPins; };

  cables.canBus.cores = pin2pin "ecu" "dash" {
    pins = canPins;
    colors = [ "WH:GN" "GN" ];
  };
}
