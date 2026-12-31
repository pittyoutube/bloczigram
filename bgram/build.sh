#!/usr/bin/env bash
# Сборка bloczigram в Termux:  bash build.sh [margygram-base.apk]
set -euo pipefail
cd "$(dirname "$0")"
BASE=${1:-margygram-base.apk}
SIGNER=${SIGNER:-uber-apk-signer.jar}
KS=${KS:-bloczigram.keystore}
die() { echo "Ошибка: $*" >&2; exit 1; }

[ -f "$BASE" ] || die "нет файла $BASE"
[ -f "$SIGNER" ] || die "положи $SIGNER рядом (или задай SIGNER=путь)"
for c in python3 java keytool zipalign; do command -v "$c" >/dev/null || die "не найдена команда $c"; done
[ -n "${SMALI_CP:-}" ] || ls tools/smali/baksmali*.jar >/dev/null 2>&1 || bash get_tools.sh

# Свой ключ подписи: отладочный ключ uber-apk-signer известен всем
if [ -z "${KS_PASS:-}" ]; then
  read -rsp "Пароль ключа подписи (от 6 символов): " KS_PASS; echo
fi
[ ${#KS_PASS} -ge 6 ] || die "пароль короче 6 символов"
export KS_PASS
if [ ! -f "$KS" ]; then
  keytool -genkeypair -keystore "$KS" -storetype PKCS12 -alias bloczigram -keyalg RSA -keysize 4096 \
    -validity 10000 -dname "CN=bloczigram" -storepass:env KS_PASS -keypass:env KS_PASS
  echo ">> Создан $KS. Сделай резервную копию и НЕ выкладывай в GitHub."
fi

W=$(mktemp -d "$PWD/.build.XXXXXX")
trap 'rm -rf "$W"' EXIT
python3 patch_apk.py "$BASE" "$W/unsigned.apk"
zipalign -p -f 4 "$W/unsigned.apk" "$W/aligned.apk"
rm "$W/unsigned.apk"
mkdir "$W/out"
java -jar "$SIGNER" -a "$W/aligned.apk" -o "$W/out" --zipAlignPath "$(command -v zipalign)" \
  --ks "$KS" --ksAlias bloczigram --ksPass "$KS_PASS" --ksKeyPass "$KS_PASS"
mv "$W"/out/*.apk bloczigram.apk
echo "Готово: $PWD/bloczigram.apk"
