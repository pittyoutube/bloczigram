#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
BASE=${1:-margygram-base.apk}
KS=${KS:-bloczigram.keystore}
KS_PASS=${KS_PASS:-bloczi2807}
export KS_PASS

[ -f "$BASE" ] || { echo "Ошибка: нет файла $BASE"; exit 1; }
for c in python3 java keytool zipalign apksigner; do
  command -v "$c" >/dev/null || { echo "Ошибка: не найдена команда $c"; exit 1; }
done
[ -n "${SMALI_CP:-}" ] || ls tools/smali/baksmali*.jar >/dev/null 2>&1 || bash get_tools.sh

if [ ! -f "$KS" ]; then
  keytool -genkeypair -keystore "$KS" -storetype PKCS12 -alias bloczigram -keyalg RSA -keysize 4096 \
    -validity 10000 -dname "CN=bloczigram" -storepass:env KS_PASS -keypass:env KS_PASS
fi

W=$(mktemp -d "$PWD/.build.XXXXXX")
trap 'rm -rf "$W"' EXIT
python3 patch_apk.py "$BASE" "$W/unsigned.apk"
zipalign -p -f 4 "$W/unsigned.apk" "$W/aligned.apk"
rm "$W/unsigned.apk"
apksigner sign --ks "$KS" --ks-key-alias bloczigram --ks-pass env:KS_PASS --key-pass env:KS_PASS --out bloczigram.apk "$W/aligned.apk"
cp bloczigram.apk /sdcard/Download/bloczigram.apk
cp "$KS" /sdcard/Download/bloczigram.keystore
echo "Готово! Скопировано в Download/bloczigram.apk"
