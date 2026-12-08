{
  lib,
  #topo,
  config,
  ...
}: let

in {
  options.topology = mkOption { type = types.attrs; readOnly = true; };

  config.topology = let
  in {
  };
}
