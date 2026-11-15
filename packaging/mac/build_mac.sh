#!/bin/zsh
# Builds dist/MineGuard AI.app and dist/MineGuard-AI.dmg. Run from anywhere.
set -e
cd "$(dirname "$0")/../.."
PY=../.venv/bin/python
[ -f packaging/mac/MineGuard.icns ] || $PY packaging/mac/make_icon.py
$PY -m PyInstaller --noconfirm --clean --distpath dist --workpath build packaging/mac/MineGuardAI.spec
rm -rf build/dmg && mkdir -p build/dmg
cp -R "dist/MineGuard AI.app" build/dmg/
ln -s /Applications build/dmg/Applications
rm -f dist/MineGuard-AI.dmg
hdiutil create -volname "MineGuard AI" -srcfolder build/dmg -ov -format UDZO dist/MineGuard-AI.dmg
du -sh "dist/MineGuard AI.app" dist/MineGuard-AI.dmg
