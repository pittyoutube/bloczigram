#!/usr/bin/env python3
"""Пересобирает badges.json, version.json и README.md в repo/ из config.env."""
import json, os, sys

here = os.path.dirname(os.path.abspath(__file__))
os.chdir(here)
R = "repo/" if os.path.isdir("repo") else ""
cfg = dict(l.strip().split("=", 1) for l in open("config.env", encoding="utf-8")
           if "=" in l and not l.startswith("#"))
gh, ver = cfg["GH_USER"], cfg["VERSION"]
tg = int(cfg["TG_ID"] or 0)
upstream = open(R + "upstream/patch/UPSTREAM").read().strip()


def badge(peer, ident, en, ru, about_en, about_ru, url=None):
    b = {"peer": peer, "title": en, "title_ru": ru, "about": about_en, "about_ru": about_ru,
         "color": cfg["ACCENT"] or "E5393A", "id": ident}
    if url:
        b["url"] = url
    return b


mine = [
    badge(tg, "bz_creator", "bloczigram creator", "Создатель bloczigram",
          "Made this fork.", "Сделал этот форк.", "https://github.com/%s/bloczigram" % gh),
    # -1002126533167 из Bot API -> в клиенте это -2126533167 (без префикса -100)
    badge(-2126533167, "bz_blockzi", "Official Blockzi channel", "Официальный канал Блокзи",
          "Blockzi's official channel.", "Официальный канал Блокзи."),
]
original = json.load(open(R + "upstream/badges.json", encoding="utf-8"))
json.dump(mine + original, open(R + "badges.json", "w", encoding="utf-8"), ensure_ascii=False, indent=2)
json.dump({
    "version": ver,
    "apk": "https://github.com/%s/bloczigram/releases/latest/download/bloczigram.apk" % gh,
    "about": "bloczigram %s: first release, a fan fork based on Margy Gram 2.0." % ver,
    "about_ru": "bloczigram %s: первая версия, фанатский форк на базе Margy Gram 2.0." % ver,
}, open(R + "version.json", "w", encoding="utf-8"), ensure_ascii=False, indent=2)

open(R + "README.md", "w", encoding="utf-8").write(f"""# bloczigram

Неофициальный фанатский клиент Telegram для Android в стиле ютубера Блокзи (@bloczi).
Не связан с Telegram. Не является официальным приложением Telegram или Блокзи.

Основан на [Margy Gram](https://git.narez.xyz/narezany/MargyGram) от
[@narezany](https://t.me/narezany), а тот основан на [Telegram для Android](https://github.com/DrKLO/Telegram).

## Что изменено

- название `bloczigram`, пакет `{cfg['PACKAGE']}`: ставится рядом с Telegram и Margy Gram
- свои значки и проверка обновлений из этого репозитория
- стартовый акцент, фон и картинки иконки

Блок автора `narezany` и раздел Donate сохранены: донаты там идут автору оригинала.

## Исходники

- базовый коммит Telegram: `{upstream}` (файл `upstream/patch/UPSTREAM`)
- патч и исходники Margy Gram: `upstream/`
- изменения bloczigram: `build.sh`, `patch_apk.py`, `make_repo.py`, `get_tools.sh`

## Сборка в Termux

```bash
pkg install python python-pillow openjdk-17 curl
# положи рядом margygram-base.apk и uber-apk-signer.jar, заполни config.env
cp config.env.example config.env
bash build.sh
```

`zipalign` должен быть доступен в PATH. Установить Java-инструменты smali поможет `get_tools.sh`.

## Значки

Значок — это пометка внутри клиента, проверки личности на сервере за ним нет.

## Благодарности и лицензия

Спасибо **narezany** за Margy Gram. Сторонние материалы перечислены в [ATTRIBUTION.md](ATTRIBUTION.md).

GPL-2.0-or-later, см. [LICENSE](LICENSE).
""")
print("repo/ обновлён")
if gh == "CHANGE_ME" or not tg:
    print("ВНИМАНИЕ: заполни GH_USER и TG_ID в config.env и запусти ещё раз", file=sys.stderr)
