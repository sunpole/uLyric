# uLyric

**AI-assisted toolkit for Russian poetry and song lyrics.**

uLyric is a rule and agent system designed for a ChatGPT Project where the user can work in ordinary Russian without learning technical commands.

## What it helps with

Rhymes, line rewriting, rhythm, syllables, natural Russian, poem analysis, song adaptability, biblical references, theological consistency, preservation of author voice, and stylistic review.

## User experience

The user simply writes:

> «Рифмы к слову “сердце”. Только сильные.»

or:

> «Переделай строку, но последнее слово не трогай.»

or:

> «Проверь этот стих по Библии и по ритму, пока ничего не исправляй.»

The internal routing stays hidden.

## Architecture

`00_MASTER_AGENT.md` → `AGENTS.md` → task-specific modules → `QA_CRITIC`.

Canonical rules are stored in this repository. `ALL_IN_ONE.md` is generated automatically from the individual source files.

## ChatGPT Project setup

For the ChatGPT Project, use the compact Project Source Pack:
- `00_MASTER_AGENT.md`
- `AGENTS.md`
- `ALL_IN_ONE.md`
- `PROJECT_INSTRUCTIONS_COPY.txt`
- `VERSION.md`
- `20_USER_GUIDE.md`

Paste the contents of `PROJECT_INSTRUCTIONS_COPY.txt` into Project Instructions.

GitHub is the canonical development source, while the attached Project files are a reliable fallback if GitHub is unavailable.

## Version

See [VERSION.md](VERSION.md) and [CHANGELOG.md](CHANGELOG.md).

## Защита авторских материалов

Публичный репозиторий содержит только разработку, технические обсуждения и синтетические тесты. Авторские литературные материалы допускается хранить только в проверенном приватном архиве; см. [обязательную политику](AUTHOR_CONTENT_POLICY.md).

## License

MIT — для программного обеспечения и технической документации. Авторские литературные произведения не предоставляются под MIT.

## Локальные операции на macOS: только запускаемые файлы

Для установки зависимостей, настройки, диагностики и других операций в Терминале предоставляй готовый скачиваемый запускаемый файл `.command` (предпочтительно в ZIP с сохранённым исполняемым правом), а не команды для ручного копирования. Пользователю достаточно скачать, распаковать и запустить файл. Ручные команды допустимы только по его прямой просьбе. Скрипт должен быть проверен, выполнять минимально необходимые действия, проверять зависимости и завершаться безопасно при ошибке. По завершении, в том числе при штатно обработанной ошибке, создать временный текстовый отчёт (`.txt`), вывести его путь и скопировать отчёт в буфер обмена через `pbcopy`; при недоступности буфера сохранить файл и сообщить путь. Отчёт содержит только необходимые диагностические статусы и не включает пароли, токены, коды авторизации, приватные тексты или лишние персональные данные. Пользователь возвращает отчёт вставкой из буфера обмена. При работе с GitHub соблюдать политику защиты авторских материалов и проверять приватность архива перед записью. Не заявлять об успешном выполнении локальных действий без отчёта.

## Граница технического репозитория

`sunpole/uLyric` — только техническая разработка и настройка GitHub: инструкции, агенты, методология, документация, скрипты, конфигурация CI/Pages и независимо созданные нейтральные тесты. Никаких авторских произведений, фрагментов, черновиков, изображений, рукописей, индивидуальных разборов, переписки о конкретных текстах или производных тестовых примеров в публичном репозитории, включая коммиты, Issues, PR, Discussions, логи и артефакты. Все такие материалы сохранять только в `sunpole/uLyric-Archive` после проверки Private. Если проверка невозможна, не записывать материалы на GitHub. Разрешение на публикацию отдельного произведения вне проекта не отменяет это ограничение. Не публиковать данные закрытого архива в технической диагностике.

## Настройки GitHub

Основная ветка `main`. GitHub Actions используется только для сборки технических инструкций; Pages — только для технической документации. Настройки и диагностика не должны включать авторские материалы, секреты или данные приватного архива. Ровно два рабочих репозитория: публичная методология и приватный авторский архив.
