{
  description = "The Zcash Trailing Finality Layer Book";

  inputs.nixpkgs.url = "github:NixOS/nixpkgs/nixos-26.11";

  outputs = {
    self,
    nixpkgs,
  }: let
    # The systems on which the book can be built. nixpkgs 26.11 does not support x86_64-darwin.
    systems = ["x86_64-linux" "aarch64-linux" "aarch64-darwin"];
    forEachSystem = f: nixpkgs.lib.genAttrs systems (system: f nixpkgs.legacyPackages.${system});

    tfl-book-pkg = pkgs:
      pkgs.stdenv.mkDerivation rec {
        pname = "tfl-book";
        version = "0.1.0"; # BUG: This should be derived from the `git describe --dirty`

        buildInputs = with pkgs; [
          graphviz
          mdbook
          mdbook-graphviz
          mdbook-linkcheck2
          mdbook-katex
          # For util/preprocessor-admonish.py, which renders the `admonish` blocks.
          python3
        ];

        src = ./.;

        builder = pkgs.writeScript "${pname}-builder-${version}" ''
          source "$stdenv/setup"
          cp -a "$src" ./src
          cd ./src
          chmod -R u+w .
          mdbook build
          dest="$out/share/doc/${pname}/"
          mkdir -p "$(dirname "$dest")"
          cp -a ./build/html "$dest"
        '';
      };
  in {
    packages = forEachSystem (pkgs: {default = tfl-book-pkg pkgs;});

    # `nix develop` gives a shell with the tools that the book is built with.
    devShells = forEachSystem (pkgs: {
      default = pkgs.mkShell {inputsFrom = [(tfl-book-pkg pkgs)];};
    });
  };
}
