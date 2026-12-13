# Builds one of CACHE's Python GTK4 apps from apps/<dir>/main.py
{ pkgs }:
{ name, src, extraInputs ? [ ], pythonDeps ? (p: [ ]), runtimeDeps ? [ ], wrapperArgs ? [ ]
, desktopName ? null, comment ? "", icon ? "application-x-executable", categories ? [ "System" ], exec ? name }:
let
  py = pkgs.python3.withPackages (p: [ p.pygobject3 ] ++ pythonDeps p);
  item = pkgs.makeDesktopItem { inherit name icon categories comment; desktopName = desktopName; exec = exec; };
in pkgs.stdenvNoCC.mkDerivation {
  pname = name;
  version = "0.1";
  inherit src;
  nativeBuildInputs = [ pkgs.wrapGAppsHook4 pkgs.gobject-introspection ];
  buildInputs = [ pkgs.gtk4 pkgs.libadwaita pkgs.glib ] ++ extraInputs;
  dontBuild = true;
  installPhase = ''
    runHook preInstall
    mkdir -p $out/share/${name} $out/bin
    cp -r . $out/share/${name}/
    printf '#!${pkgs.runtimeShell}\nexec ${py}/bin/python3 %s/main.py "$@"\n' "$out/share/${name}" > $out/bin/${name}
    chmod +x $out/bin/${name}
    ${pkgs.lib.optionalString (desktopName != null) "mkdir -p $out/share/applications && cp ${item}/share/applications/*.desktop $out/share/applications/"}
    runHook postInstall
  '';
  preFixup = ''
    gappsWrapperArgs+=(${pkgs.lib.optionalString (runtimeDeps != [ ]) "--prefix PATH : ${pkgs.lib.makeBinPath runtimeDeps}"} ${pkgs.lib.concatStringsSep " " wrapperArgs})
  '';
}
