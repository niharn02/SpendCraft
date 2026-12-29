set -e
cd "$(dirname "$(readlink -f "$0")")"; ROOT="$PWD"; rm -rf build dist; mkdir -p build dist
TAG=20261118
B=https://github.com/astral-sh/python-build-standalone/releases/download/20261208
curl -sfL $B/SHA256SUMS > build/sums
url(){ n=$(grep -oE "cpython-3\.12\.[0-9]+\+20261208-$1-install_only\.tar\.gz" build/sums | head -1); curl -sfL -o build/$n $B/$n; (cd build; grep " $n$" sums | sha256sum -c --quiet) >&2; cat build/$n; }
app(){ mkdir -p $1; (cd $ROOT; cp -r local_settings.py credit_cards.py app.py desktop.py database.py analytics.py chatbot static $1/; mkdir -p $1/templates; cp templates/index.html $1/templates/); find $1 -name __pycache__ -exec rm -rf {} +; }
pip wheel -q --no-deps -w build/extra proxy_tools==0.1.0
deps(){ dest=$1; shift; P=""; for p in "$@"; do P="$P --platform $p"; done
  pip download -q -d build/wh-$1 --only-binary=:all: --find-links build/extra --python-version 3.12 $P -r build/req-$1.txt
  for w in build/wh-$1/*.whl; do unzip -qo $w -d $dest; done; }
REQ=$ROOT/requirements-desktop.txt
# Windows
W=$PWD/build/win; mkdir -p $W; url x86_64-pc-windows-msvc | tar xz -C $W
app $W/app
# pip evaluates platform markers for the build host, so name the Windows/mac extras.
(cat $REQ; printf 'pythonnet\ncolorama\n') > build/req-win_amd64.txt
deps $W/python/Lib/site-packages win_amd64
cat > build/i.nsi <<N
Name "SpendCraft"
OutFile "$PWD/dist/SpendCraft-Setup.exe"
InstallDir "\$LOCALAPPDATA\\Programs\\SpendCraft"
RequestExecutionLevel user
SetCompressor /SOLID lzma
Icon "$ROOT/static/brand/icon.ico"
UninstallIcon "$ROOT/static/brand/icon.ico"
Page instfiles
UninstPage instfiles
Section
 nsExec::Exec \`powershell -NoProfile -WindowStyle Hidden -Command "Get-Process pythonw,python -ErrorAction SilentlyContinue | Where-Object Path -like '*\\Programs\\SpendCraft\\*' | Stop-Process -Force; Start-Sleep 2"\`
 RMDir /r "\$INSTDIR\\python"
 RMDir /r "\$INSTDIR\\app"
 SetOutPath "\$INSTDIR"
 File /r "$W/*"
 SetOutPath "\$INSTDIR\\app"
 CreateShortcut "\$DESKTOP\\SpendCraft.lnk" "\$INSTDIR\\python\\pythonw.exe" '"\$INSTDIR\\app\\desktop.py"' "\$INSTDIR\\app\\static\\brand\\icon.ico"
 CreateShortcut "\$SMPROGRAMS\\SpendCraft.lnk" "\$INSTDIR\\python\\pythonw.exe" '"\$INSTDIR\\app\\desktop.py"' "\$INSTDIR\\app\\static\\brand\\icon.ico"
 WriteRegStr HKCU "Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\SpendCraft" "DisplayIcon" "\$INSTDIR\\app\\static\\brand\\icon.ico"
 WriteUninstaller "\$INSTDIR\\Uninstall.exe"
 WriteRegStr HKCU "Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\SpendCraft" "DisplayName" "SpendCraft"
 WriteRegStr HKCU "Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\SpendCraft" "UninstallString" "\$INSTDIR\\Uninstall.exe"
SectionEnd
Section Uninstall
 nsExec::Exec \`powershell -NoProfile -WindowStyle Hidden -Command "Get-Process pythonw,python -ErrorAction SilentlyContinue | Where-Object Path -like '*\\Programs\\SpendCraft\\*' | Stop-Process -Force; Start-Sleep 2"\`
 Delete "\$DESKTOP\\SpendCraft.lnk"
 Delete "\$SMPROGRAMS\\SpendCraft.lnk"
 RMDir /r "\$INSTDIR"
 DeleteRegKey HKCU "Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\SpendCraft"
SectionEnd
N
makensis -V2 build/i.nsi
# macOS
(cat $REQ; printf 'pyobjc-core\npyobjc-framework-Cocoa\npyobjc-framework-WebKit\npyobjc-framework-Quartz\npyobjc-framework-Security\npyobjc-framework-UniformTypeIdentifiers\n') > build/req-mac.txt
for a in arm64:aarch64; do
  A=${a%:*}; C=build/mac-$A/SpendCraft.app/Contents; mkdir -p $C/MacOS $C/Resources
  url ${a#*:}-apple-darwin | tar xz -C $C/Resources
  app $PWD/$C/Resources/app
  cp build/req-mac.txt build/req-macosx_11_0_$A.txt
  extra="macosx_11_0_universal2 macosx_10_13_universal2 macosx_10_9_universal2"
  for v in 9 12 13; do extra="$extra macosx_10_${v}_$A"; done
  deps $C/Resources/python/lib/python3.12/site-packages macosx_11_0_$A $extra
  printf '#!/bin/sh\nR="$(dirname "$0")/../Resources"\nexport PYTHONDONTWRITEBYTECODE=1\nexec "$R/python/bin/python3" "$R/app/desktop.py"\n' > $C/MacOS/SpendCraft; chmod +x $C/MacOS/SpendCraft
  echo '<?xml version="1.0"?><plist version="1.0"><dict><key>CFBundleName</key><string>SpendCraft</string><key>CFBundleExecutable</key><string>SpendCraft</string><key>CFBundleIconFile</key><string>icon.icns</string><key>CFBundleIdentifier</key><string>local.spendcraft.app</string><key>CFBundlePackageType</key><string>APPL</string><key>LSMinimumSystemVersion</key><string>11.0</string></dict></plist>' > $C/Info.plist
  cp $ROOT/static/brand/icon.icns $C/Resources/
  N=$([ $A = arm64 ] && echo AppleSilicon || echo Intel)
  (cd build/mac-$A && zip -qry ../../dist/SpendCraft-Mac-$N.zip SpendCraft.app)
done
ls -lh dist
