{
  lib,
  stdenv,
  fetchurl,
  autoPatchelfHook,
}:
let
  release = builtins.fromJSON (builtins.readFile ./release.json);
  system = stdenv.hostPlatform.system;
  asset = {
    x86_64-linux = "linux_amd64";
    aarch64-linux = "linux_arm64";
    x86_64-darwin = "darwin_amd64";
    aarch64-darwin = "darwin_arm64";
  }.${system};
in
stdenv.mkDerivation {
  pname = "beads";
  inherit (release) version;
  src = fetchurl {
    url = "https://github.com/gastownhall/beads/releases/download/v${release.version}/beads_${release.version}_${asset}.tar.gz";
    hash = release.hashes.${system};
  };
  sourceRoot = ".";
  nativeBuildInputs = lib.optionals stdenv.hostPlatform.isLinux [ autoPatchelfHook ];
  dontStrip = true;
  installPhase = ''
    runHook preInstall
    install -Dm755 bd "$out/bin/bd"
    runHook postInstall
  '';
  meta = {
    description = "beads (bd), the issue graph my agent harness keeps its work in";
    homepage = "https://github.com/gastownhall/beads";
    license = lib.licenses.mit;
    platforms = builtins.attrNames release.hashes;
    mainProgram = "bd";
  };
}
