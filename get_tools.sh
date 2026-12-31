#!/usr/bin/env bash
# Один раз: качает smali и baksmali с Maven Central в tools/smali
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p tools/smali && cd tools/smali
M=https://repo1.maven.org/maven2
for p in org/smali/smali/2.5.2/smali-2.5.2.jar org/smali/baksmali/2.5.2/baksmali-2.5.2.jar \
  org/smali/util/2.5.2/util-2.5.2.jar org/smali/dexlib2/2.5.2/dexlib2-2.5.2.jar \
  com/beust/jcommander/1.64/jcommander-1.64.jar org/antlr/antlr-runtime/3.5.2/antlr-runtime-3.5.2.jar \
  org/antlr/stringtemplate/3.2.1/stringtemplate-3.2.1.jar antlr/antlr/2.7.7/antlr-2.7.7.jar \
  com/google/guava/guava/27.1-android/guava-27.1-android.jar \
  com/google/guava/failureaccess/1.0.1/failureaccess-1.0.1.jar; do
  f=${p##*/}
  [ -s "$f" ] || { echo "качаю $f"; curl -fL --retry 3 -o "$f.part" "$M/$p" && mv "$f.part" "$f"; }
done
echo "Готово."
