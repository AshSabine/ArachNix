{
  writeShellApplication,
  nix,
  jq,
  git,
  arachnix-tools,
}:
writeShellApplication {
  name = "arachnix";
  runtimeInputs = [ nix jq git arachnix-tools ];
  text = builtins.readFile ./arachnix.sh;
}
