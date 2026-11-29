{
  lib,
  wireviz,
  python3Packages,
  ...
}: python3Packages.buildPythonApplication {
  pname = "arachnix-tools";
  version = "0.1.0";
  pyproject = true;

  src = ./.;

  build-system = [ python3Packages.setuptools ];

  makeWrapperArgs = [
    "--prefix" "PATH" ":" (lib.makeBinPath [ wireviz ])
  ];

  nativeCheckInputs = [ python3Packages.pytestCheckHook ];
  #doCheck = false;
}
