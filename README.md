# ArachNix
Nix-native automotive harness design tool.
Declare an automotive wiring harness with Nix, `eval` the Nix module to produce a lightweight intermediate representation, `check` it for mistakes and `viz`ualize the results with [WireViz](https://github.com/wireviz/WireViz). Currently supports declaration, validation, and visualization for connectors, cables and cores, with support for routing & space allocation in development. Limited BOM and pinout table generation support through WireViz, more comprehensive support on the horizon.

**Requirements:**
x86-64 Linux (on Windows, via WSL2) and Nix 2.24 or newer.


## Installation
### Windows (via WSL)
This guide assumes the following:
* WSL2 with Ubuntu. Run `wsl --install` in PowerShell (as administrator) if you don't have it yet.
* WSL installation has `systemd` enabled. Nix runs as a background service, requiring a service manager. For the configuration steps, see Microsoft's [systemd guide](https://learn.microsoft.com/en-us/windows/wsl/systemd).
  Add `systemd=true` under `[boot]` in `/etc/wsl.conf`, then run `wsl --shutdown` from PowerShell and reopen Ubuntu.
  Check it with `ps -p 1 -o comm=`, which should print `systemd`.
* WSL has `git` (`sudo apt install -y git`).

#### Installing Nix
Install Nix with the Determinate Nix Installer. Determinate Nix tracks upstream Nix, and enables flakes by default (a feature required by ArachNix):
```sh
curl --proto '=https' --tlsv1.2 -sSf -L https://install.determinate.systems/nix | sh -s -- install
```

Open a new terminal and check installation status with `nix --version`. Arachnix requires 2.24 or newer, as it uses the `|>` operator introduced in Nix 2.24.

#### Work in the Linux filesystem
Work under the WSL home folder (`~`), not under `/mnt/c/`. Nix, Flakes, and `git` (a dependency of Nix Flakes) are far slower on Windows drives.

### NixOS and existing Flakes
NixOS is built upon the Nix package manager and thus has Nix installed by default. Ensure Flakes and the `nix` command are enabled:
```nix
nix.settings.experimental-features = [ "nix-command" "flakes" ];
```

For existing systems built on Nix Flakes, add ArachNix as an input and re-export its `lib`. ArachNix evaluates harnesses using an overlay over `nixpkgs.lib`.
Add ArachNix as a flake input and expose its package in your shell or system configuration:
```nix
{
  inputs.arachnix.url = "github:AshSabine/ArachNix";
  # The following is just a suggestion, although helps ensure stability.
  inputs.nixpkgs.follows = "arachnix/nixpkgs";

  outputs = { self, arachnix, nixpkgs, ... }: {
    lib = arachnix.lib;

    devShells.x86_64-linux.default =
      nixpkgs.legacyPackages.x86_64-linux.mkShell {
        packages = [ arachnix.packages.x86_64-linux.arachnix ];
      };
  };
}
```

Update it later with `nix flake update arachnix`.

## Starting a project
With Nix installed, the easiest start is the starter template:

```sh
cd ~
nix flake new my-harness -t github:AshSabine/ArachNix
cd my-harness
git init && git add -A
nix develop
```

The command `nix develop` builds and caches individual tools (hereafter 'a derivation'), or retrieves a derivation if already cached to the Nix store. Initial developments of the flake will take awhile as the Nix package manager builds and formats the tools, but future derivations will be near-instantaneous. Inside the shell provided by the `arachnix` flake, use the `arachnix` command: 
```sh
arachnix help                           # print usage information
arachnix eval harness.nix -o eval.json  # evaluate and save as JSON
arachnix check harness.nix              # list problems found in the harness
arachnix viz harness.nix -o out/        # draw it: out/harness.[svg|png|html]
```

Every command also accepts a saved `eval.json` in place of `harness.nix`. Saved evaluations skip the nix evaluation step, so it may be easily reused or shared.

Nix only sees files that git tracks. If Nix can't find a file you've just created, run
`git add <file>`.

To pick up a newer ArachNix later, run `nix flake update arachnix`. 
# Troubleshooting

| Symptom | Fix |
| --- | --- |
| `nix: command not found` after installing | Open a new terminal. |
| `cannot connect to socket`, or other daemon errors | systemd isn't running. Check the systemd section above and run `wsl --shutdown`. |
| `experimental Nix feature 'nix-command' is disabled` | Nix was installed some other way. Add `experimental-features = nix-command flakes` to `~/.config/nix/nix.conf`. |
| `unknown experimental feature 'pipe-operator'` | Nix spells the feature `pipe-operators`. Lix, an alternate distribution of Nix, uses the singular. This warning may safely be ignored.. |
| `Git tree ... is dirty` | Nix assumes `git` is being used to manage your project (and this project is built to be managed via `git`). This warning may safely be ignored, but usually indicates you're doing something wrong. Ensure your repository is tracked by `git`. |
| Nix can't see a file you just created | `git add` it. |
| Everything is very slow | Move the project out of `/mnt/c/` into your home folder. |
| `arachnix: command not found` | You're outside the project's `nix develop` shell, or the flake's `devShells` doesn't list `arachnix`. |
| `flake ... does not provide attribute 'lib'` | The project flake must re-export it: `lib = arachnix.lib;`. |
| `wireviz` not found | Run commands from inside `nix develop`, not an unrelated shell. |
