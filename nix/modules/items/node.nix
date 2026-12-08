{
  lib,
  spec,
  ...
}: let
  inherit (lib) mkOption types;
  
  ############# Declaration #############
  nodeDeclaration = types.submodule { options = {
    name = mkOption { type = types.str; };
  }; };
  
  ############# Resolution ##############
  nodeDeclaration = types.submodule { options = {

    # Reflected properties
    name = mkOption { type = types.str; };
  }; };
in {

  ############# Declaration #############
  

  ############# Resolution ##############
}
