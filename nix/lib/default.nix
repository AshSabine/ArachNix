{
  lib,
}: let
  std  = import ./std.nix  { inherit lib; };
  data = import ./data.nix { inherit lib; };
  spec = import ./spec { inherit lib data; };
  rule = import ./rule.nix { inherit lib; };
in {
  net  = import ./net.nix  { inherit lib spec; };
  inherit std data spec rule;
}
