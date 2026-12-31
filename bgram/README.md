# bloczigram

Неофициальный фанатский клиент Telegram для Android в стиле ютубера Блокзи (@bloczi).
Не связан с Telegram. Не является официальным приложением Telegram или Блокзи.

Основан на [Margy Gram](https://git.narez.xyz/narezany/MargyGram) от
[@narezany](https://t.me/narezany), а тот основан на [Telegram для Android](https://github.com/DrKLO/Telegram).

## Что изменено

- название `bloczigram`, пакет `com.bloczigram.app`: ставится рядом с Telegram и Margy Gram
- свои значки и проверка обновлений из этого репозитория
- стартовый акцент, фон и картинки иконки

Блок автора `narezany` и раздел Donate сохранены: донаты там идут автору оригинала.

## Исходники

- базовый коммит Telegram: `3de37c8cfb039452be7398909461da6288babf15` (файл `upstream/patch/UPSTREAM`)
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
