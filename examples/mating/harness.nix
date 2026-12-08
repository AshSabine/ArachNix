{
  std,
  ...
}: {
  connectors = {
    # Fixed board headers (mateType = "none" -> unmated by design)
    mcuHeader = {
      mateType = "none";
      pinCount = 4;
      pins = std.mkPins [ "VCC" "GND" "TX" "RX" ];
    };

    sensorHeader = {
      mateType = "none";
      pinCount = 4;
      pins = std.mkPins [ "VCC" "GND" "TX" "RX" ];
    };

    # Inline disconnect pair (male <-> female, crossover housing + TX/RX swap)
    inline.ecuPlug = {
      mateType = "male";
      pinCount = 4;
      pins = std.mkPins [ "VCC" "GND" "TX" "RX" ];
    };

    inline.sensorPlug = {
      mateType = "female";
      pinCount = 4;
      pins = std.mkPins [ "VCC" "GND" "TX" "RX" ];
    };

    # Bulkhead pass-through (androgynous <-> androgynous, 1:1, out-of-order num + N/C)
    bulkheadA = {
      mateType = "herm";
      pinCount = 3;
      pins = std.mkPins [
        { name = "CAN_H"; num = 1; }
        null # cavity 2 -> N/C
        { name = "CAN_L"; num = 3; }
      ];
    };

    bulkheadB = {
      mateType = "herm";
      pinCount = 3;
      pins = std.mkPins [
        { name = "CAN_L"; num = 3; }
        { name = "CAN_H"; num = 1; }
        { nc = true;      num = 2; }
      ];
    };
  };

  mates = {
    # Cavities 3 & 4 swap mechanically ([1 2 4 3]) AND logically (TX <-> RX),
    #   ecuPlug.TX (cav 3) --cav2cav--> cav 4 (sensorPlug.RX) == pin2pin.TX
    inlineDisconnect = {
      a = "ecuPlug";
      b = "sensorPlug";
      num2num = [ 1 2 4 3 ];
      pin2pin = {
        TX = "RX";
        RX = "TX";
      };
    };

    # Default cav2cav = null (1:1) and pin2pin = {} (exact name:name)
    bulkheadPass = {
      a = "bulkheadA";
      b = "bulkheadB";
    };
  };

  cables = {
    ecuHarness.cores = [
      { name = "VCC"; color = "RD"; conns = [ "mcuHeader#VCC" "ecuPlug#VCC" ]; }
      { name = "GND"; color = "BK"; conns = [ "mcuHeader#GND" "ecuPlug#GND" ]; }
      { name = "TX";  color = "YE"; conns = [ "mcuHeader#TX"  "ecuPlug#TX"  ]; }
      { name = "RX";  color = "GN"; conns = [ "mcuHeader#RX"  "ecuPlug#RX"  ]; }
    ];

    sensorHarness.cores = [
      { name = "VCC"; color = "RD"; conns = [ "sensorPlug#VCC" "sensorHeader#VCC" ]; }
      { name = "GND"; color = "BK"; conns = [ "sensorPlug#GND" "sensorHeader#GND" ]; }
      { name = "TX";  color = "YE"; conns = [ "sensorPlug#TX"  "sensorHeader#TX"  ]; }
      { name = "RX";  color = "GN"; conns = [ "sensorPlug#RX"  "sensorHeader#RX"  ]; }
    ];

    canTrunk.cores = [
      { name = "CAN_H"; color = "BU"; conns = [ "bulkheadA#CAN_H" "bulkheadB#CAN_H" ]; }
      { name = "CAN_L"; color = "WH"; conns = [ "bulkheadA#CAN_L" "bulkheadB#CAN_L" ]; }
    ];
  };
}
