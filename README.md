# ArachNix
Nix-native automotive harness design tool.

# Installation
## Windows (via WSL)
This guide assumes the following:
* WSL2 with Ubuntu. Run `wsl --install` in PowerShell (as administrator) if you don't have it yet.
* WSL installation has `systemd` enabled. Nix runs as a background service, requiring a service manager. For the configuration steps, see Microsoft's [systemd guide](https://learn.microsoft.com/en-us/windows/wsl/systemd).
  Add `systemd=true` under `[boot]` in `/etc/wsl.conf`, then run `wsl --shutdown` from PowerShell and reopen Ubuntu.
  Check it with `ps -p 1 -o comm=`, which should print `systemd`.
* WSL has `git` (`sudo apt install -y git`). 

### Installing Nix
Install Nix with the Determinate Nix Installer. The determinate installer enables flakes by default, which is a feature required by ArachNix:
```sh
curl --proto '=https' --tlsv1.2 -sSf -L https://install.determinate.systems/nix | sh -s -- install
```

Open a new terminal and check installation status with `nix --version`. Arachnix requires 2.24 or newer, as it uses the `|>` operator introduced in Nix 2.24.

### Work in the Linux filesystem
Work under the WSL home folder (`~`), not under `/mnt/c/`. Nix and git (a dependency of Nix flakes) are far slower on Windows drives.

## NixOS
Add ArachNix as a flake input and expose its package in your shell or system configuration:
```nix
{
  inputs.arachnix.url = "github:AshSabine/ArachNix";

  outputs = { self, arachnix, nixpkgs, ... }: {
    devShells.x86_64-linux.default =
      nixpkgs.legacyPackages.x86_64-linux.mkShell {
        packages = [ arachnix.packages.x86_64-linux.arachnix ];
      };
  };
}
```

Update it later with `nix flake update arachnix`.

# Starting a project
The easiest start is the template repository:

```sh
cd ~
git clone <TODO> my-harness
cd my-harness
nix develop .
```

The command `nix develop .` builds and caches a derivation, or retrieves a derivation if already cached to the Nix store. Inside the shell provided by the `arachnix` flake, use the `arachnix` command: 
```sh
arachnix help                           # print usage information
arachnix check harness.nix              # list problems found in the harness
arachnix viz harness.nix -o out/        # draw it: out/harness.svg, .png and .html
arachnix eval harness.nix -o eval.json  # save the evaluation
```

Every command also accepts a saved `eval.json` in place of `harness.nix`. Saved evaluations do not require Nix to run, so they can be shared or kept to compare later.

Nix only sees files that git tracks. If Nix can't find a file you've just created, run
`git add <file>`.

# Troubleshooting

| Symptom | Fix |
| --- | --- |
| `nix: command not found` after installing | Open a new terminal. |
| `cannot connect to socket`, or other daemon errors | systemd isn't running. Check the systemd section above and run `wsl --shutdown`. |
| `experimental Nix feature 'nix-command' is disabled` | Add `experimental-features = nix-command flakes` to `~/.config/nix/nix.conf`. |
| `unknown experimental feature 'pipe-operator'` | Nix spells the feature `pipe-operators`. The singular is Lix's name. The warning is harmless. |
| Nix can't see a file you just created | `git add` it. |
| Everything is very slow | Move the project out of `/mnt/c/` into your home folder. |
| `wireviz` not found | Run commands from inside `nix develop`, not an unrelated shell. |
