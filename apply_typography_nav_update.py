#!/usr/bin/env python3
"""
apply_typography_nav_update.py: шрифты Lora и Manrope, быстрая навигация, проще панель, вкладка SEO, исправление теста в CI.

Запуск из корня репозитория:   python3 apply_typography_nav_update.py

Что делает (сначала всё проверяется в памяти; если хоть одна замена не нашла своё место или шрифт не скачался, НИЧЕГО не записывается):
  1. fonts/: Lora вшита в этот скрипт; Manrope скачивается при запуске (нужен интернет; если файлы
     manrope-normal-latin.woff2 и manrope-normal-latin-ext.woff2 уже лежат в fonts/, скачивание пропускается).
     Все остальные шрифты (Inter, Source Serif 4, Caveat и любые другие файлы шрифтов) удаляются.
  2. scripts/build.py, scripts/test_build.py, templates/index.html, admin/index.html, .pages.yml, документация: замены по точному тексту.
  3. content/*.json: из текстов убираются метки шрифта и размера, номерные места 2-7 в блоках заменяются файлами библиотеки,
     добавляются поля SEO и меню (только если их ещё нет).
  4. Бэкап оригиналов в .backup-typography-nav/ (папка добавляется в .gitignore).
  5. В конце запускает scripts/build.py и scripts/test_build.py и честно сообщает результат.
Повторный запуск ничего не меняет (маркер typography-nav-v1 в templates/index.html).
"""
import base64
import json
import re
import shutil
import subprocess
import sys
import urllib.request
from pathlib import Path

ROOT = Path.cwd()
MARKER = 'typography-nav-v1'
BACKUP = ROOT / '.backup-typography-nav'
FONT_SUFFIXES = ('.woff', '.woff2', '.ttf', '.otf', '.eot')
MANROPE_FILES = ('manrope-normal-latin.woff2', 'manrope-normal-latin-ext.woff2')
MANROPE_SOURCES = (
    'https://cdn.jsdelivr.net/fontsource/fonts/manrope:vf@latest/{subset}-wght-normal.woff2',
    'https://cdn.jsdelivr.net/npm/@fontsource-variable/manrope/files/manrope-{subset}-wght-normal.woff2',
    'https://unpkg.com/@fontsource-variable/manrope/files/manrope-{subset}-wght-normal.woff2',
)
DOC_FILES = ('README.md', 'docs/CONCEPT.md', 'docs/CONTENT-REVIEW.md', 'docs/DASHBOARD.md', 'docs/HOSTING.md')

# ---------------------------------------------------------------- замены по точному тексту (каждый фрагмент должен встретиться ровно 1 раз)
REPLACEMENTS = {'.pages.yml': [("        label: 'Сверху на всю ширину'\n"
                 '  - name: hero_font\n'
                 "    label: 'Главный экран: шрифт цитаты'\n"
                 '    type: select\n'
                 '    options:\n'
                 '      values:\n'
                 '      - value: serif\n'
                 "        label: 'Книжный'\n"
                 '      - value: sans\n'
                 "        label: 'Без засечек'\n"
                 '      - value: bold\n'
                 "        label: 'Жирный'\n"
                 '      - value: caps\n'
                 "        label: 'Заглавными'\n"
                 '  - name: hero_size\n'
                 "    label: 'Главный экран: размер цитаты'\n"
                 '    type: select\n'
                 '    options:\n'
                 '      values:\n'
                 '      - value: small\n'
                 "        label: 'Помельче'\n"
                 '      - value: normal\n'
                 "        label: 'Как сейчас'\n"
                 '      - value: large\n'
                 "        label: 'Крупнее'\n"
                 '  - name: quote_photo\n',
                 "        label: 'Сверху на всю ширину'\n  - name: quote_photo\n"),
                ('      - name: look\n'
                 '        label: Оформление (у Фразы quiet — тихая, hand — рукописью, panel — на плашке)\n'
                 '        type: select\n',
                 '      - name: look\n'
                 '        label: Оформление (у Фразы quiet — тихая, closing — заключительная, panel — на плашке)\n'
                 '        type: select\n'),
                ('            label: Итоговая фраза по центру\n'
                 '          - value: hand\n'
                 '            label: Рукописная фраза без плашки\n'
                 '      - name: text\n',
                 '            label: Итоговая фраза по центру\n      - name: text\n'),
                ('        type: text\n'
                 '      - name: size\n'
                 '        label: Размер\n'
                 '        type: select\n'
                 '        options:\n'
                 '          values:\n'
                 '          - value: auto\n'
                 '            label: Автоматически (длинные фразы мельче)\n'
                 '          - value: large\n'
                 '            label: Крупно\n'
                 '          - value: small\n'
                 '            label: Помельче\n'
                 '      - name: style\n'
                 '        label: Стиль абзацев (у Текста и Цитаты; «Стиль 1» это основной текст сайта)\n'
                 '        type: select\n'
                 '        options:\n'
                 '          values:\n'
                 '          - value: auto\n'
                 '            label: По умолчанию (как задано разделом)\n'
                 "          - value: '1'\n"
                 "            label: 'Стиль 1: основной текст (как в большей части сайта)'\n"
                 "          - value: '2'\n"
                 "            label: 'Стиль 2: книжный (с засечками, крупнее и ярче)'\n"
                 "          - value: '3'\n"
                 "            label: 'Стиль 3: акцентная цитата (с засечками, цветная)'\n"
                 "          - value: '4'\n"
                 "            label: 'Стиль 4: тихая заметка (мелкий, приглушённый)'\n"
                 '      - name: width\n'
                 '        label: Ширина блока (у Текста и Цитаты; на телефоне всегда во всю ширину)\n'
                 '        type: select\n'
                 '        options:\n'
                 '          values:\n'
                 '          - value: auto\n'
                 '            label: По умолчанию (как у раздела)\n'
                 '          - value: narrow\n'
                 "            label: 'Узкая: около трети экрана'\n"
                 '          - value: medium\n'
                 "            label: 'Средняя: около 40% экрана'\n"
                 '          - value: wide\n'
                 "            label: 'Широкая: около половины экрана'\n"
                 '          - value: full\n'
                 '            label: На всю колонку раздела\n'
                 '      - name: position\n'
                 '        label: Где стоит блок в колонке раздела (заметно, когда блок уже колонки)\n'
                 '        type: select\n'
                 '        options:\n'
                 '          values:\n'
                 '          - value: auto\n'
                 '            label: По умолчанию\n'
                 '          - value: left\n'
                 '            label: У левого края колонки\n'
                 '          - value: center\n'
                 '            label: По центру колонки\n'
                 '          - value: right\n'
                 '            label: У правого края колонки\n'
                 '      - name: align\n'
                 '        label: Выравнивание текста (у Текста и Цитаты)\n'
                 '        type: select\n'
                 '        options:\n'
                 '          values:\n'
                 '          - value: auto\n'
                 '            label: По умолчанию\n'
                 '          - value: left\n'
                 '            label: По левому краю\n'
                 '          - value: center\n'
                 '            label: По центру\n'
                 '          - value: right\n'
                 '            label: По правому краю\n'
                 '      - name: photo\n',
                 '        type: text\n      - name: photo\n'),
                ("            label: 'Светлая, голубая'\n      - name: face\n        label: 'Шрифт фразы'\n        type: select\n",
                 "            label: 'Светлая, голубая'\n"
                 '      - name: pos\n'
                 "        label: 'Где стоит текст на плашке с фото'\n"
                 '        type: select\n'),
                ('          values:\n'
                 '          - value: book\n'
                 "            label: 'Книжный'\n"
                 '          - value: bold\n'
                 "            label: 'Жирный'\n"
                 '          - value: caps\n'
                 "            label: 'Заглавными'\n"
                 '          - value: sans\n'
                 "            label: 'Без засечек'\n"
                 '      - name: crop\n',
                 '          values:\n'
                 '          - value: bottom\n'
                 "            label: 'Внизу'\n"
                 '          - value: middle\n'
                 "            label: 'По центру'\n"
                 '          - value: top\n'
                 "            label: 'Вверху'\n"
                 '      - name: ink\n'
                 "        label: 'Цвет текста на плашке с фото'\n"
                 '        type: select\n'
                 '        options:\n'
                 '          values:\n'
                 '          - value: light\n'
                 "            label: 'Светлый'\n"
                 '          - value: dark\n'
                 "            label: 'Тёмный'\n"
                 '      - name: crop\n'),
                ('      type: text\n  - name: hero\n',
                 '      type: text\n'
                 '    - name: keywords\n'
                 '      label: Ключевые слова и поисковые фразы (через запятую)\n'
                 '      type: text\n'
                 '    - name: og_title\n'
                 '      label: Заголовок превью ссылки в соцсетях и мессенджерах (пусто = как название страницы)\n'
                 '      type: string\n'
                 '    - name: og_description\n'
                 '      label: Описание превью ссылки (пусто = как описание для поисковиков)\n'
                 '      type: text\n'
                 '    - name: og_image\n'
                 '      label: Картинка превью ссылки (файл media/… из библиотеки; удобнее выбирать в панели, вкладка SEO)\n'
                 '      type: string\n'
                 '  - name: hero\n'),
                ('      type: text\n  - name: footer\n',
                 '      type: text\n'
                 '  - name: meta_notes\n'
                 '    label: SEO страницы «Заметки» (список статей)\n'
                 '    type: object\n'
                 '    fields:\n'
                 '    - name: title\n'
                 '      label: Заголовок страницы заметок\n'
                 '      type: string\n'
                 '    - name: description\n'
                 '      label: Описание страницы заметок\n'
                 '      type: text\n'
                 '    - name: keywords\n'
                 '      label: Ключевые слова и фразы страницы заметок (через запятую)\n'
                 '      type: text\n'
                 '  - name: nav\n'
                 '    label: Меню сверху и кнопки после сессий\n'
                 '    type: object\n'
                 '    fields:\n'
                 '    - name: sessions\n'
                 "      label: 'Меню: «Sessions»'\n"
                 '      type: string\n'
                 '    - name: intro\n'
                 "      label: 'Меню, под Sessions: первый пункт (раздел «Intuition is for everyone…»)'\n"
                 '      type: string\n'
                 '    - name: intuition\n'
                 "      label: 'Меню, под Sessions: второй пункт (раздел «Intuition sessions»)'\n"
                 '      type: string\n'
                 '    - name: reflection\n'
                 "      label: 'Меню, под Sessions: третий пункт (раздел «Reflection sessions»)'\n"
                 '      type: string\n'
                 '    - name: story\n'
                 "      label: 'Меню: «My Story»'\n"
                 '      type: string\n'
                 '    - name: write\n'
                 "      label: 'Меню: «Write to Me»'\n"
                 '      type: string\n'
                 '    - name: menu\n'
                 "      label: 'Кнопка меню на телефоне'\n"
                 '      type: string\n'
                 '    - name: cta\n'
                 "      label: 'Кнопка после каждой из двух сессий (ведёт к форме)'\n"
                 '      type: string\n'
                 '  - name: footer\n')],
 'README.md': [('\n'
                'Репозиторий для **GitHub Pages + Pages CMS**. Одностраничный лендинг без шаблонов продаж: большая фотография, рукописные '
                'цитаты, мягкие формы, рваный ритм, один язык (English). Общий замысел и принципы — в '
                '[`docs/CONCEPT.md`](docs/CONCEPT.md). Если меняется идея сайта, сначала правим этот файл.\n'
                '\n',
                '\n'
                'Репозиторий для **GitHub Pages + Pages CMS**. Одностраничный лендинг без шаблонов продаж: большая фотография, цитаты '
                'шрифтом Lora (курсив), мягкие формы, рваный ритм, один язык (English). Общий замысел и принципы — в '
                '[`docs/CONCEPT.md`](docs/CONCEPT.md). Если меняется идея сайта, сначала правим этот файл.\n'
                '\n'),
               ('Внешний вид `/admin/` стал светлее и проще: холодный фон, белые карточки, синий акцент, вкладки-«таблетка» со значками, '
                'поиск как в Docs, полоса сохранения внизу. Работа панели не менялась. Подробности: '
                '[`docs/DASHBOARD.md`](docs/DASHBOARD.md), [`docs/CONCEPT.md`](docs/CONCEPT.md). Применено скриптом '
                '`apply_docs_look_update.py`.\n',
                'Внешний вид `/admin/` стал светлее и проще: холодный фон, белые карточки, синий акцент, вкладки-«таблетка» со значками, '
                'поиск как в Docs, полоса сохранения внизу. Работа панели не менялась. Подробности: '
                '[`docs/DASHBOARD.md`](docs/DASHBOARD.md), [`docs/CONCEPT.md`](docs/CONCEPT.md). Применено скриптом '
                '`apply_docs_look_update.py`.\n'
                '\n'
                '## Обновление: шрифты Lora и Manrope, быстрая навигация, проще панель, вкладка SEO (декабрь 2026) <!-- typography-nav-v1 '
                '-->\n'
                '\n'
                '**Исправлена ошибка сборки в CI** (`AssertionError` в `check_brand_and_dashboard`). Тест сравнивал название сайта с '
                'константой `Sport Intuitive`, а вы изменили «Название сайта» в панели («Sport Intuitive | Intuition and Self-Discovery '
                'for Athletes»). Теперь тест читает название из `content/site.json`, как и сайт: правка названия в панели больше не роняет '
                'публикацию.\n'
                '\n'
                '**Шрифты.**\n'
                '- На сайте ровно два шрифта: **Lora** (H1, H2, выделенные цитаты курсивом) и **Manrope** (основной текст, H3, H4, меню, '
                'кнопки, подписи полей, подписи, подвал). Inter, Source Serif 4, Caveat и восемь шрифтов Google из редактора текста '
                'удалены: из папки `fonts/`, из CSS, из панели и из сборки. Сборка больше ничего не скачивает (`assets/fonts/rich/` не '
                'создаётся).\n'
                '- Таблица размеров (компьютер от 1200 px и телефон до 768 px), интерлиньяж, отступы между абзацами, ширина строки 720 px, '
                'отступы между разделами заданы **один раз**, в конце `fonts/fonts.css` (блок `typography-v1`, переменные `--fs-*`, '
                '`--lh-*`, `--gap-*`). Между 768 и 1200 px заголовки и цитаты плавно растут от размера телефона к размеру компьютера. И '
                'сайт, и страницы статей, и редактор текста в панели берут значения оттуда. Это и есть исправление расхождения «в панели '
                'одно, на сайте другое».\n'
                '- Почему раньше было по-разному: в текстах лежали метки `[font=opensans]`, `[font=lora]`, `[size=lg]`, `[color=blue]`; '
                'каждый блок получал свой шрифт и размер, а размеры меток считались от шрифта абзаца. Миграция убрала все метки шрифта и '
                'размера из `content/*.json`. Если в каком-то тексте такая метка останется (например, из Pages CMS), сайт и панель молча '
                'её пропускают, буквами она не покажется.\n'
                '- Lora подготовлена как переменный шрифт (вес 400–700, обычный и курсив) в двух наборах знаков (`latin`, `latin-ext`), '
                'формат WOFF. Manrope скачивается скриптом обновления при запуске (переменный, WOFF2, `latin` и `latin-ext`); при сбое '
                'скачивания скрипт ничего не записывает.\n'
                '- Заголовок первого экрана на телефоне теперь 40 px по таблице. В половину ширины экрана он не помещается без переноса '
                'слов, поэтому **на экранах уже 768 px первый экран всегда колонкой**: меню, фото, текст на всю ширину. На планшетах '
                '(768–900 px) работает прежний выбор «фото на телефоне» (кадрирование главного фото).\n'
                '\n'
                '**Быстрая навигация** (первый экран, на тёмно-синем фоне над цитатой, не на фото; на телефоне полоса над фото с кнопкой '
                '«Menu»). Название «Sport Intuitive» (часть названия до вертикальной черты), «Sessions» (раскрывается: Intuition in sport, '
                'Intuition session, Reflection session), «My Story», «Write to Me». Пункт, чьего раздела на странице нет (раздел удалён, '
                'форма выключена), не показывается. Подписи правятся в панели: Тексты → «Остальные тексты» → «Меню сверху и кнопки после '
                'сессий». Цитата на первом экране встала по центру оставшегося места, под меню.\n'
                '**Кнопки после сессий.** После описания «Intuition sessions» и «Reflection sessions» стоит кнопка «Arrange an '
                'introductory conversation», которая ведёт к форме (`#contact`). Если форма выключена, кнопка пишет письмо на ваш email; '
                'если нет и email, кнопка не рисуется. Кнопка стоит перед широкими фото, которыми раздел переходит в следующий.\n'
                '\n'
                '**Панель.**\n'
                '- «Фотографии»: раздел «Первый экран и прежние номерные места (1–7)» удалён. Остались главное фото первого экрана (с '
                'кадрированием) и библиотека. Миграция заменила номера 2–7 в блоках на файлы библиотеки и сняла файлы с номерных мест в '
                '`content/site.json` (сами файлы остались в `media/`; те, что нигде не используются, помечены в библиотеке и удаляются '
                'кнопкой). Сборка по-прежнему понимает номера в старых текстах, это запасной вариант.\n'
                '- «Тексты»: у блоков убраны «Стиль абзаца», «Ширина блока», «Расположение блока», «Выравнивание», «Размер» цитаты и '
                '«Шрифт фразы». В карточке блока видны только заголовок и текст; подсказка и редко нужные поля свёрнуты в строку '
                '«Подсказка и дополнительно». Блоки заметно короче.\n'
                '- Редактор текста: убраны выбор шрифта и размера. Цвета: «Тёмный», «Светлый», «Акцентный (синий)». Выравнивание: слева, '
                'по центру, справа и **по ширине**.\n'
                '- «Расположение раздела» объяснено: в разделах с боковой колонкой все блоки «Фраза» и фото с пометкой «сбоку» стоят в '
                'колонке, где бы они ни были в списке; такие блоки помечены «сбоку».\n'
                '- Плашка фразы теперь по ширине текста (не шире 34rem), с фото она занимает колонку. У плашки с фото два новых выбора: '
                '«Где стоит текст на фото» (внизу, по центру, вверху) и «Цвет текста на фото» (светлый, тёмный); затемнение или осветление '
                'идёт с той стороны, где текст.\n'
                '- Новая вкладка **SEO**: Meta Title, Meta Description, Search Phrases (ключевые слова), заголовок, описание и картинка '
                'для превью ссылки (Social Media Preview), те же поля для страницы «Заметки». Справа пример для поиска и превью ссылки. '
                'Данные лежат в `content/home_en.json` (`meta`, `meta_notes`), поэтому доступны и в Pages CMS.\n'
                '\n'
                '**Что нужно знать про SEO.** Google почти не использует «ключевые слова»: главное заголовок, описание и сам текст. '
                'Разделы Sessions, My Story, Write to Me лежат на одной странице, отдельных заголовков и описаний у разделов быть не '
                'может. К заголовку страницы добавляется название сайта целиком, поэтому длинное «Название сайта» в Настройках удлиняет '
                'заголовок в поиске.\n'
                '\n'
                'Применено скриптом `apply_typography_nav_update.py`; оригиналы лежат в `.backup-typography-nav/` (папка в '
                '`.gitignore`).\n')],
 'admin/index.html': [('  --bad:#b3261e;--bad-t:#fce8e6;--bad-c:#f9dedc;--on-bad:#410e0b;\n'
                       '  --hand:"Caveat","Segoe Script",cursive;\n'
                       '  --sans:"Inter",system-ui,-apple-system,"Segoe UI",Roboto,Helvetica,Arial,sans-serif;--serif:"Source Serif '
                       '4",Georgia,"Times New Roman",serif;\n'
                       '  --ui:"Google Sans Text","Google Sans",Roboto,system-ui,-apple-system,"Segoe UI",Helvetica,Arial,sans-serif;\n',
                       '  --bad:#b3261e;--bad-t:#fce8e6;--bad-c:#f9dedc;--on-bad:#410e0b;\n'
                       '  --sans:var(--font-body);--serif:var(--font-heading);   /* typography-v1: те же два шрифта и размеры, что на '
                       'сайте (fonts/fonts.css); сам интерфейс панели набран системным шрифтом (--ui) */\n'
                       '  --ui:"Google Sans Text","Google Sans",Roboto,system-ui,-apple-system,"Segoe UI",Helvetica,Arial,sans-serif;\n'),
                      ('.tabs '
                       '[data-tab=texts]{--ic:url("data:image/svg+xml,%3Csvg%20xmlns=%27http://www.w3.org/2000/svg%27%20viewBox=%270%200%2024%2024%27%3E%3Cpath%20fill=%27%23000%27%20d=%27M14%202H6c-1.1%200-1.99.9-1.99%202L4%2020c0%201.1.89%202%201.99%202H18c1.1%200%202-.9%202-2V8l-6-6zm2%2016H8v-2h8v2zm0-4H8v-2h8v2zm-3-5V3.5L18.5%209H13z%27/%3E%3C/svg%3E")}\n'
                       '.tabs '
                       '[data-tab=privacy]{--ic:url("data:image/svg+xml,%3Csvg%20xmlns=%27http://www.w3.org/2000/svg%27%20viewBox=%270%200%2024%2024%27%3E%3Cpath%20fill=%27%23000%27%20d=%27M12%201L3%205v6c0%205.55%203.84%2010.74%209%2012%205.16-1.26%209-6.45%209-12V5l-9-4z%27/%3E%3C/svg%3E")}\n',
                       '.tabs '
                       '[data-tab=texts]{--ic:url("data:image/svg+xml,%3Csvg%20xmlns=%27http://www.w3.org/2000/svg%27%20viewBox=%270%200%2024%2024%27%3E%3Cpath%20fill=%27%23000%27%20d=%27M14%202H6c-1.1%200-1.99.9-1.99%202L4%2020c0%201.1.89%202%201.99%202H18c1.1%200%202-.9%202-2V8l-6-6zm2%2016H8v-2h8v2zm0-4H8v-2h8v2zm-3-5V3.5L18.5%209H13z%27/%3E%3C/svg%3E")}\n'
                       '.tabs '
                       '[data-tab=seo]{--ic:url("data:image/svg+xml,%3Csvg%20xmlns=%27http://www.w3.org/2000/svg%27%20viewBox=%270%200%2024%2024%27%3E%3Ccircle%20cx=%2710.5%27%20cy=%2710.5%27%20r=%276%27%20fill=%27none%27%20stroke=%27%23000%27%20stroke-width=%272.4%27/%3E%3Cpath%20d=%27M15.2%2015.2L21%2021%27%20stroke=%27%23000%27%20stroke-width=%272.6%27%20stroke-linecap=%27round%27/%3E%3C/svg%3E")}\n'
                       '.tabs '
                       '[data-tab=privacy]{--ic:url("data:image/svg+xml,%3Csvg%20xmlns=%27http://www.w3.org/2000/svg%27%20viewBox=%270%200%2024%2024%27%3E%3Cpath%20fill=%27%23000%27%20d=%27M12%201L3%205v6c0%205.55%203.84%2010.74%209%2012%205.16-1.26%209-6.45%209-12V5l-9-4z%27/%3E%3C/svg%3E")}\n'),
                      ('/* ---- фотографии ---- */\n'
                       '.photo-list{display:grid;gap:10px;margin-top:14px}\n'
                       '.photo-row{display:grid;grid-template-columns:72px minmax(0,1fr) auto;gap:16px;align-items:center;padding:12px '
                       '16px;background:var(--card);border:1px solid var(--line);border-radius:16px}\n'
                       '.photo-row.drop{border-color:var(--blue);background:var(--blue-t)}\n'
                       '.thumb{width:72px;height:90px;border-radius:12px;background:var(--soft);overflow:hidden;display:grid;place-items:center;color:var(--muted);font-size:.78rem}\n'
                       '.thumb img{width:100%;height:100%;object-fit:cover}\n'
                       '.photo-row h3{margin:0;font:500 1rem var(--ui);display:flex;align-items:center;gap:8px;flex-wrap:wrap}\n'
                       '.photo-row p{margin:2px 0 0;color:var(--muted);font-size:.875rem}\n'
                       '.acts{display:flex;gap:8px;flex-wrap:wrap;justify-content:flex-end}\n',
                       '/* ---- фотографии ---- */\n.acts{display:flex;gap:8px;flex-wrap:wrap;justify-content:flex-end}\n'),
                      ('details.more .inner{padding:0 20px 20px}\n\n',
                       'details.more .inner{padding:0 20px 20px}\n'
                       '.blk details.adv{margin:10px 0 0}.blk '
                       'details.adv>summary{cursor:pointer;width:max-content;max-width:100%;padding:4px '
                       '0;color:var(--muted);font-size:.875rem}.blk details.adv>summary:hover{color:var(--ink)}.blk '
                       'details.adv[open]>summary{margin-bottom:4px}\n'
                       '.seo-grid{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,420px);gap:24px;align-items:start}\n'
                       '.seo-prev{position:sticky;top:12px;display:grid;gap:14px}\n'
                       '.snip{background:#fff;border:1px solid var(--line);border-radius:12px;padding:14px 16px}.snip '
                       'small{display:block;color:var(--muted);font-size:.75rem;margin-bottom:6px}\n'
                       '.snip .u{color:#1e6b3a;font-size:.8125rem;overflow-wrap:anywhere}.snip '
                       '.t{color:#1a0dab;font-size:1.125rem;line-height:1.3;margin:2px 0 4px;overflow-wrap:anywhere}.snip '
                       '.d{color:#4d5156;font-size:.875rem;line-height:1.5}\n'
                       '.scard{border:1px solid var(--line);border-radius:12px;overflow:hidden;background:#fff}.scard '
                       '.im{aspect-ratio:1.91/1;background:var(--soft) center/cover '
                       'no-repeat;display:grid;place-items:center;color:var(--muted);font-size:.8125rem}\n'
                       '.scard .tx{padding:10px 14px 12px}.scard .dm{color:var(--muted);font-size:.75rem;text-transform:uppercase}.scard '
                       '.tt{font-weight:600;line-height:1.3;margin:2px 0}.scard .ds{color:var(--muted);font-size:.875rem;line-height:1.4}\n'
                       '.cnt{margin-left:8px;font-weight:400;font-size:.8125rem;color:var(--muted)}.cnt.over{color:#b3261e;font-weight:500}\n'
                       '@media(max-width:900px){.seo-grid{grid-template-columns:1fr}.seo-prev{position:static}}\n'
                       '.tag{flex:none;padding:2px '
                       '8px;border-radius:8px;background:var(--blue-t);color:var(--on-blue);font-size:.75rem;font-weight:500}\n'
                       '\n'),
                      ('.rt-reset{grid-column:1/-1;font-size:.875rem;text-align:center;border:1px solid var(--line)}\n'
                       '.rt-surface{border:1px solid var(--line);border-radius:12px;padding:14px '
                       '16px;min-height:76px;outline:0;white-space:pre-wrap;overflow-wrap:anywhere;background:var(--rt-bg);color:var(--rt-text);--rt-bg:#efe7d4;--rt-text:#10243a;--rt-muted:#3d5870;font:400 '
                       '1.05rem/1.8 var(--sans);caret-color:var(--blue)}\n'
                       '.rt:focus-within .rt-surface{border-color:var(--blue);box-shadow:0 0 0 1px var(--blue)}\n',
                       '.rt-reset{grid-column:1/-1;font-size:.875rem;text-align:center;border:1px solid var(--line)}\n'
                       '.rt-surface{border:1px solid var(--line);border-radius:12px;padding:14px '
                       '16px;min-height:76px;outline:0;white-space:pre-wrap;overflow-wrap:anywhere;background:var(--rt-bg);color:var(--rt-text);--rt-bg:#efe7d4;--rt-text:#10243a;--rt-muted:#3d5870;font:400 '
                       'var(--fs-body)/var(--lh-body) var(--font-body);caret-color:var(--blue)}\n'
                       '.rt:focus-within .rt-surface{border-color:var(--blue);box-shadow:0 0 0 1px var(--blue)}\n'),
                      ('.rt-surface p{margin:0}.rt-surface p+p{margin-top:.8em}\n'
                       '.rt-surface[data-kind=heading]{font:500 1.6rem/1.3 var(--serif);min-height:56px}\n'
                       '.rt-surface[data-kind=quote]{font:400 1.5rem/1.4 var(--serif);color:var(--rc-blue)}\n'
                       '.rt-surface[data-kind=aside]{font:500 1.55rem/1.35 var(--serif)}\n'
                       '.rt-surface[data-kind=note]{font:400 .92rem/1.7 var(--sans);color:var(--rt-muted);min-height:56px}\n'
                       '.rt-surface[data-kind=small]{font:400 .98rem/1.7 var(--sans);color:var(--rt-muted);min-height:56px}\n'
                       '\n',
                       '.rt-surface p{margin:0}.rt-surface p+p{margin-top:.8em}\n'
                       '.rt-surface[data-kind=heading]{font:500 var(--fs-h3)/var(--lh-h3) '
                       'var(--font-body);min-height:56px;max-width:var(--measure)}\n'
                       '.rt-surface[data-kind=body]{font:400 var(--fs-body)/var(--lh-body) var(--font-body);max-width:var(--measure)}\n'
                       '.rt-surface[data-kind=body] p+p{margin-top:var(--gap-p)}\n'
                       '.rt-surface[data-kind=quote]{font:italic 400 var(--fs-quote)/var(--lh-quote) '
                       'var(--font-heading);color:var(--rc-accent);max-width:var(--measure)}\n'
                       '.rt-surface[data-kind=aside]{font:italic 400 var(--fs-quote)/var(--lh-quote) '
                       'var(--font-heading);max-width:var(--measure)}\n'
                       '.rt-surface[data-kind=note]{font:400 var(--fs-small)/1.65 '
                       'var(--font-body);color:var(--rt-muted);min-height:56px;max-width:var(--measure)}\n'
                       '.rt-surface[data-kind=small]{font:400 var(--fs-small)/1.65 '
                       'var(--font-body);color:var(--rt-muted);min-height:56px;max-width:var(--measure)}\n'
                       '\n'),
                      ('  .phead .go{display:none}.pbody{padding:4px 14px 16px}.brand small{display:none}\n'
                       '  .photo-row{grid-template-columns:56px minmax(0,1fr)}.thumb{width:56px;height:70px}.photo-row '
                       '.acts{grid-column:1/-1;justify-content:flex-start}\n'
                       '  .box{padding:16px}\n',
                       '  .phead .go{display:none}.pbody{padding:4px 14px 16px}.brand small{display:none}\n  .box{padding:16px}\n'),
                      ('  .top a.lnk{display:none}.grow{order:1}.top button.lnk{order:2}.chip{order:3}\n'
                       '  .tabs{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));width:auto;max-width:none;margin:2px var(--gut) '
                       '10px;border-radius:24px;overflow:visible;gap:0}\n'
                       '  .tabs button{flex-direction:column;justify-content:center;gap:2px;min-height:56px;padding:6px 0 '
                       '5px;border-radius:20px;font-size:.6875rem}\n',
                       '  .top a.lnk{display:none}.grow{order:1}.top button.lnk{order:2}.chip{order:3}\n'
                       '  .tabs{display:grid;grid-template-columns:repeat(6,minmax(0,1fr));width:auto;max-width:none;margin:2px var(--gut) '
                       '10px;border-radius:24px;overflow:visible;gap:0}\n'
                       '  .tabs button{flex-direction:column;justify-content:center;gap:2px;min-height:56px;padding:6px 0 '
                       '5px;border-radius:20px;font-size:.6875rem}\n'),
                      ('const sleep = ms => new Promise(r => setTimeout(r, ms));\n'
                       "const getv = (obj, group, name) => ((obj && obj[group] && obj[group][name]) || '');\n",
                       'const sleep = ms => new Promise(r => setTimeout(r, ms));\n'
                       "const SEO_GROUPS = ['meta', 'meta_notes'];   // seo-v1: edited on the tab SEO, stored in content/home_en.json like "
                       'the other texts\n'
                       "const getv = (obj, group, name) => ((obj && obj[group] && obj[group][name]) || '');\n"),
                      ('function changes() {\n'
                       '  const out = { text: {}, textCount: 0, pageCount: pageChangeCount(), contacts: [], photos: [], ready: '
                       'readyChanged(), qa: qaChanged() ? 1 : 0, hero: heroChanged() ? 1 : 0, privacy: privacyChanged() ? 1 : 0, notify: '
                       'notifyFlagChanged() ? 1 : 0, controls: controlsChanged() ? 1 : 0 };\n'
                       '  for (const lang of S.schema.langs) for (const sec of S.schema.groups) for (const f of sec.fields) {\n'
                       '    if (textChanged(lang, sec.name, f.name)) { out.text[lang] = (out.text[lang] || 0) + 1; out.textCount++; }\n'
                       '  }\n',
                       'function changes() {\n'
                       '  const out = { text: {}, textCount: 0, seoCount: 0, pageCount: pageChangeCount(), contacts: [], photos: [], '
                       'ready: readyChanged(), qa: qaChanged() ? 1 : 0, hero: heroChanged() ? 1 : 0, privacy: privacyChanged() ? 1 : 0, '
                       'notify: notifyFlagChanged() ? 1 : 0, controls: controlsChanged() ? 1 : 0 };\n'
                       '  for (const lang of S.schema.langs) for (const sec of S.schema.groups) for (const f of sec.fields) {\n'
                       '    if (textChanged(lang, sec.name, f.name)) { out.text[lang] = (out.text[lang] || 0) + 1; out.textCount++; if '
                       '(SEO_GROUPS.includes(sec.name)) out.seoCount++; }\n'
                       '  }\n'),
                      ('  const uses = [];\n'
                       "  S.schema.photos.forEach(s => { if (S.site[s.field] === path) uses.push(s.num === 1 ? 'первый экран' : `место "
                       '${s.num}`); });\n'
                       '  S.page.sections.forEach((sec, i) => (sec.blocks || []).forEach((b, j) => {\n',
                       '  const uses = [];\n'
                       "  S.schema.photos.forEach(s => { if (s.num === 1 && S.site[s.field] === path) uses.push('первый экран'); });\n"
                       '  S.page.sections.forEach((sec, i) => (sec.blocks || []).forEach((b, j) => {\n'),
                      ('/* ================= rich text (richtext-v1): a text with marks as a list of characters, no DOM here '
                       '================= */\n'
                       '/* Marks inside a text: [b] [i] [size=lg] [color=blue] [font=lora] ... [/b]; at the start of a paragraph: '
                       '[align=center] [indent=2].\n'
                       '   The build (scripts/build.py) turns them into safe HTML; the names come from schema.json, so the site and the '
                       'editor always agree. */\n',
                       '/* ================= rich text (richtext-v1): a text with marks as a list of characters, no DOM here '
                       '================= */\n'
                       '/* Marks inside a text: [b] [i] [color=accent] ... [/b]; at the start of a paragraph: [align=center|justify] '
                       '[indent=2].\n'
                       '   Old marks [size=..] and [font=..] (and old colours) are still understood: they are dropped when a text is '
                       'opened and saved (typography-v1).\n'
                       '   The build (scripts/build.py) turns them into safe HTML; the names come from schema.json, so the site and the '
                       'editor always agree. */\n'),
                      ('const RT_DIR_HEAD = /^\\s*((?:\\[(?:align|indent)=[a-z0-9]+\\])+)/;\n'
                       "const RT_KEYS = { size: 's', color: 'k', font: 'f' };\n"
                       'const rtSpec = () => (S.schema && S.schema.page && S.schema.page.rich) || { sizes: [], colors: [], fonts: [] };\n'
                       "const rtKnown = (tag, v) => (tag === 'size' ? rtSpec().sizes : tag === 'color' ? rtSpec().colors : "
                       'rtSpec().fonts).some(x => x[0] === v);\n'
                       "const rtPlainStyle = () => ({ b: false, i: false, s: '', k: '', f: '' });\n"
                       '/** The words of a text without its marks (previews, search). */\n',
                       'const RT_DIR_HEAD = /^\\s*((?:\\[(?:align|indent)=[a-z0-9]+\\])+)/;\n'
                       "const RT_KEYS = { color: 'k' };\n"
                       'const rtSpec = () => (S.schema && S.schema.page && S.schema.page.rich) || { colors: [], aligns: [], legacy: {} };\n'
                       "const rtKnown = (tag, v) => tag === 'color' && rtSpec().colors.some(x => x[0] === v);\n"
                       '/** An old mark: undefined = not an old one, null = drop it, a name = the colour it became. */\n'
                       'const rtLegacy = (tag, v) => {\n'
                       '  const old = rtSpec().legacy || {};\n'
                       "  if (tag === 'color' && old.colors && old.colors[v]) return old.colors[v];\n"
                       '  return old.dropped && (old.dropped[tag] || []).includes(v) ? null : undefined;\n'
                       '};\n'
                       "const rtPlainStyle = () => ({ b: false, i: false, k: '' });\n"
                       '/** The words of a text without its marks (previews, search). */\n'),
                      ('      for (const m of h[1].matchAll(/\\[(align|indent)=([a-z0-9]+)\\]/g)) {\n'
                       "        if (m[1] === 'align' && (m[2] === 'center' || m[2] === 'right')) para.a = m[2];\n"
                       "        if (m[1] === 'indent' && ['1', '2', '3'].includes(m[2])) para.n = m[2];\n",
                       '      for (const m of h[1].matchAll(/\\[(align|indent)=([a-z0-9]+)\\]/g)) {\n'
                       "        if (m[1] === 'align' && ['center', 'right', 'justify'].includes(m[2])) para.a = m[2];\n"
                       "        if (m[1] === 'indent' && ['1', '2', '3'].includes(m[2])) para.n = m[2];\n"),
                      ('  const stack = [];\n'
                       "  const styleOf = () => { const st = rtPlainStyle(); for (const t of stack) { if (t.tag === 'b') st.b = true; else "
                       "if (t.tag === 'i') st.i = true; else st[RT_KEYS[t.tag]] = t.v; } return st; };\n"
                       '  let cur = rtPlainStyle(), pos = 0;\n',
                       '  const stack = [];\n'
                       '  const styleOf = () => { const st = rtPlainStyle(); for (const t of stack) { if (t.skip) continue; if (t.tag === '
                       "'b') st.b = true; else if (t.tag === 'i') st.i = true; else st[RT_KEYS[t.tag]] = t.v; } return st; };\n"
                       '  let cur = rtPlainStyle(), pos = 0;\n'),
                      ("      const ok = tag === 'b' || tag === 'i' ? v === undefined : v !== undefined && rtKnown(tag, v);\n"
                       '      if (!ok) { put(m[0]); continue; }\n'
                       '      stack.push({ tag, v }); cur = styleOf();\n',
                       "      const ok = tag === 'b' || tag === 'i' ? v === undefined : v !== undefined && rtKnown(tag, v);\n"
                       '      if (!ok) {\n'
                       "        const old = v === undefined || tag === 'b' || tag === 'i' ? undefined : rtLegacy(tag, v);\n"
                       '        if (old === undefined) { put(m[0]); continue; }\n'
                       "        stack.push(old === null ? { tag, v, skip: true } : { tag: 'color', v: old }); cur = styleOf(); continue;   "
                       '// an old mark: dropped, or turned into the accent colour\n'
                       '      }\n'
                       '      stack.push({ tag, v }); cur = styleOf();\n'),
                      ('}\n'
                       "const rtWant = st => [st.f && { tag: 'font', v: st.f }, st.s && { tag: 'size', v: st.s }, st.k && { tag: 'color', "
                       "v: st.k }, st.b && { tag: 'b' }, st.i && { tag: 'i' }].filter(Boolean);\n"
                       'const rtSameMark = (x, y) => x.tag === y.tag && x.v === y.v;\n',
                       '}\n'
                       "const rtWant = st => [st.k && { tag: 'color', v: st.k }, st.b && { tag: 'b' }, st.i && { tag: 'i' "
                       '}].filter(Boolean);\n'
                       'const rtSameMark = (x, y) => x.tag === y.tag && x.v === y.v;\n'),
                      ('}\n'
                       "/** op: {kind:'style', key:'b'|'i'|'s'|'k'|'f', value}  ({key:'b'|'i'} toggles) · {kind:'align', value} · "
                       "{kind:'indent', delta} · {kind:'clear'} */\n"
                       'function rtApply(model, s, e, op) {\n',
                       '}\n'
                       "/** op: {kind:'style', key:'b'|'i'|'k', value}  ({key:'b'|'i'} toggles) · {kind:'align', value} · {kind:'indent', "
                       "delta} · {kind:'clear'} */\n"
                       'function rtApply(model, s, e, op) {\n'),
                      ('  const same = key => (chars.length && chars.every(x => x.st[key] === chars[0].st[key]) ? chars[0].st[key] : '
                       "chars.length ? null : (key === 'b' || key === 'i' ? false : ''));\n"
                       "  return { b: same('b') === true, i: same('i') === true, s: same('s'), k: same('k'), f: same('f'),\n"
                       "           a: ranges.length && ranges.every(r => r.p.a === ranges[0].p.a) ? ranges[0].p.a || 'left' : null,\n",
                       '  const same = key => (chars.length && chars.every(x => x.st[key] === chars[0].st[key]) ? chars[0].st[key] : '
                       "chars.length ? null : (key === 'b' || key === 'i' ? false : ''));\n"
                       "  return { b: same('b') === true, i: same('i') === true, k: same('k'),\n"
                       "           a: ranges.length && ranges.every(r => r.p.a === ranges[0].p.a) ? ranges[0].p.a || 'left' : null,\n"),
                      ("  public_url: ['Адрес сайта', 'Нужен только если у сайта собственный домен. Начинается с https://'],\n"
                       "  hero_font: ['Главный экран: шрифт цитаты', 'Как выглядят две цитаты рядом с фото на первом экране.'],\n"
                       "  hero_size: ['Главный экран: размер цитаты', ''],\n"
                       "  privacy_address: ['Адрес для страницы о конфиденциальности', 'Улица, индекс, город, страна. Можно оставить "
                       "пустым: тогда покажутся имя и email.'],\n",
                       "  public_url: ['Адрес сайта', 'Нужен только если у сайта собственный домен. Начинается с https://'],\n"
                       "  privacy_address: ['Адрес для страницы о конфиденциальности', 'Улица, индекс, город, страна. Можно оставить "
                       "пустым: тогда покажутся имя и email.'],\n"),
                      ("  ['Форма на сайте и заявки', ['form_endpoint', 'inbox_endpoint']],\n"
                       "  ['Главный экран: вид цитаты', ['hero_font', 'hero_size']],\n"
                       "  ['Адреса', ['public_url', 'privacy_address']],\n",
                       "  ['Форма на сайте и заявки', ['form_endpoint', 'inbox_endpoint']],\n"
                       "  ['Адреса', ['public_url', 'privacy_address']],\n"),
                      ('  const fresh = S.req.loaded ? requestCounts(S.req.items).new : 0;\n'
                       "  const badge = { photos: [c.photos.length + c.library + c.hero, ''], texts: [c.textCount + c.pageCount + c.qa, "
                       "''], settings: [c.contacts.length + (c.ready ? 1 : 0), ''], privacy: [c.privacy, ''], requests: [fresh, ' green'] "
                       '};\n'
                       "  tabsBar.querySelectorAll('button').forEach(b => {\n",
                       '  const fresh = S.req.loaded ? requestCounts(S.req.items).new : 0;\n'
                       "  const badge = { photos: [c.photos.length + c.library + c.hero, ''], texts: [c.textCount - c.seoCount + "
                       "c.pageCount + c.qa, ''], seo: [c.seoCount || 0, ''], settings: [c.contacts.length + (c.ready ? 1 : 0), ''], "
                       "privacy: [c.privacy, ''], requests: [fresh, ' green'] };\n"
                       "  tabsBar.querySelectorAll('button').forEach(b => {\n"),
                      ('}\n'
                       '/** "3.jpg", "фото-3.png", "photo 3 final.webp" -> the slot number (1-99); camera names like IMG_2045.jpg give 0. '
                       '*/\n'
                       'function numberFromName(name) {\n'
                       "  const m = String(name || '').replace(/\\.[^.]+$/, '').match(/(?:^|\\D)(\\d{1,2})(?:\\D|$)/);\n"
                       '  return m ? Number(m[1]) : 0;\n'
                       '}\n'
                       'async function takeMany(files) {\n'
                       '  const picked = new Map(), skipped = [];\n'
                       '  for (const file of Array.from(files || [])) {\n'
                       '    const slot = S.schema.photos.find(p => p.num === numberFromName(file.name));\n'
                       '    if (slot) picked.set(slot.num, { slot, file }); else skipped.push(file.name);\n'
                       '  }\n'
                       '  for (const { slot, file } of picked.values()) await takeFile(slot, file);\n'
                       "  if (skipped.length) setNotice('warn', `Не нашла номер места в названии: ${skipped.join(', ')}. Назовите файл с "
                       'номером (например, 3.jpg или фото-3.jpg) или загрузите его в нужную строку ниже.`);\n'
                       '}\n'
                       "const keyClick = id => e => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); "
                       'document.getElementById(id).click(); } };\n'
                       '/** Seven numbered rows, one per photograph on the site. Several files named by number can be dropped onto the '
                       'list at once. */\n'
                       'function usageText(slot) {\n'
                       "  if (slot.num === 1) return 'Первый экран: левая половина экрана (и на компьютере, и на телефоне).';\n"
                       '  const uses = slotUsage(slot.num);\n'
                       "  return uses.length ? 'Показывается: ' + uses.map(u => u.text).join('; ') + '.' : 'Пока нигде не показывается. "
                       "Добавьте блок «Фото» в нужный раздел (вкладка «Тексты»).';\n"
                       '}\n'
                       "function usageShape(slot) { if (slot.num === 1) return 'вертикаль, например половина лица; по краям кадр обрежется "
                       "по центру'; const u = slotUsage(slot.num)[0]; return u ? u.shape : 'вертикаль 4:5'; }\n"
                       'function panelPhotos() {\n'
                       '  const rows = S.schema.photos.map(slot => {\n'
                       '    const src = photoSrc(slot.field), changed = photoChanged(slot.field), pend = S.pending[S.site[slot.field]];\n'
                       "    const input = el('input', { type: 'file', accept: 'image/*', id: 'file-' + slot.num, onchange: e => { const "
                       "file = e.target.files[0]; e.target.value = ''; takeFile(slot, file); } });\n"
                       "    return el('div', { class: 'photo-row', id: 'slot-' + slot.num, 'data-num': String(slot.num) },\n"
                       "      el('div', { class: 'thumb' }, src ? el('img', { src, alt: '', loading: 'lazy', decoding: 'async' }) : "
                       "'пусто'),\n"
                       "      el('div', {},\n"
                       "        el('h3', {}, el('span', { class: 'num' }, String(slot.num)), slot.title, changed ? el('span', { class: "
                       "'tag new' }, 'не сохранено') : null),\n"
                       "        el('p', {}, usageText(slot)),\n"
                       "        el('p', {}, 'Формат: ' + usageShape(slot) + (pend ? `. Новое: ${pend.w}×${pend.h}, после сжатия ${pend.kb} "
                       "КБ` : ''))),\n"
                       "      el('div', { class: 'acts' }, input,\n"
                       "        el('label', { class: 'btn small', for: 'file-' + slot.num, tabindex: 0, onkeydown: keyClick('file-' + "
                       "slot.num) }, src ? 'Заменить' : 'Загрузить'),\n"
                       "        src ? el('button', { class: 'btn ghost small', onclick: () => { S.site[slot.field] = ''; renderPanel(); "
                       "paintBar(); } }, 'Убрать') : null,\n"
                       "        changed ? el('button', { class: 'btn ghost small', onclick: () => { S.site[slot.field] = "
                       "S.orig.site[slot.field] || ''; renderPanel(); paintBar(); } }, 'Вернуть') : null));\n"
                       '  });\n'
                       "  const clearDrop = () => list.querySelectorAll('.drop').forEach(x => x.classList.remove('drop'));\n"
                       "  const list = el('div', { class: 'photo-list',\n"
                       "    ondragover: e => { e.preventDefault(); clearDrop(); const row = e.target.closest('.photo-row'); if (row) "
                       "row.classList.add('drop'); },\n"
                       '    ondragleave: e => { if (!list.contains(e.relatedTarget)) clearDrop(); },\n'
                       '    ondrop: e => {\n'
                       '      e.preventDefault(); clearDrop();\n'
                       "      const files = Array.from(e.dataTransfer.files), row = e.target.closest('.photo-row');\n"
                       '      const slot = row && S.schema.photos.find(s => String(s.num) === row.dataset.num);\n'
                       '      if (files.length === 1 && slot) takeFile(slot, files[0]); else if (files.length) takeMany(files);\n'
                       '    } }, rows);\n'
                       "  const old = el('details', { class: 'more' }, el('summary', {}, 'Первый экран и прежние номерные места (1–7)'),\n"
                       "    el('div', { class: 'inner' },\n"
                       "      el('p', { class: 'lead' }, 'Здесь меняется главное фото первого экрана (номер 1). Остальные номера работают "
                       'как раньше: блок «Фото» может ссылаться и на номер, и на файл из библиотеки. Несколько файлов с номером в названии '
                       "(3.jpg) можно перетащить на этот список сразу.'),\n"
                       "      el('p', { class: 'muted' }, el('a', { href: '../?photos', target: '_blank', rel: 'noopener' }, 'Открыть сайт "
                       "с номерами фото ↗')),\n"
                       '      list));\n'
                       "  return el('div', {}, el('h1', {}, 'Фотографии'), heroPhotoBox(), libraryPanel(), el('div', { style: "
                       "'height:18px' }), old);\n"
                       '}\n',
                       '}\n'
                       "const keyClick = id => e => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); "
                       'document.getElementById(id).click(); } };\n'
                       '/** typography-nav-v1: the seven numbered places are gone from the dashboard. What stays: the main photograph of '
                       'the first screen and the library\n'
                       '    (a block picks a file from the library). The old numbers still work on the site if a text refers to one, but '
                       'nothing in the panel needs them. */\n'
                       'function panelPhotos() {\n'
                       "  return el('div', {}, el('h1', {}, 'Фотографии'), heroPhotoBox(), libraryPanel());\n"
                       '}\n'),
                      ("      const cls = String(box.className || '');\n"
                       '      const a = /rc-a-(center|right)/.exec(cls), n = /rc-in-([123])/.exec(cls);\n'
                       '      if (a) cur.a = a[1]; if (n) cur.n = n[1];\n',
                       "      const cls = String(box.className || '');\n"
                       '      const a = /rc-a-(center|right|justify)/.exec(cls), n = /rc-in-([123])/.exec(cls);\n'
                       '      if (a) cur.a = a[1]; if (n) cur.n = n[1];\n'),
                      ("      if (c === 'rc-b') x.b = true; else if (c === 'rc-i') x.i = true;\n"
                       "      else { const m = /^rc-([sc])-([a-z0-9]+)$/.exec(c); if (m && rtKnown(m[1] === 's' ? 'size' : 'color', m[2])) "
                       "x[m[1] === 's' ? 's' : 'k'] = m[2]; }\n"
                       "      const f = /^rc-f-([a-z0-9]+)$/.exec(c); if (f && rtKnown('font', f[1])) x.f = f[1];\n"
                       '    }\n',
                       "      if (c === 'rc-b') x.b = true; else if (c === 'rc-i') x.i = true;\n"
                       "      else { const m = /^rc-c-([a-z0-9]+)$/.exec(c); if (m && rtKnown('color', m[1])) x.k = m[1]; }\n"
                       '    }\n'),
                      ("  const p = document.createElementNS('http://www.w3.org/2000/svg', 'path'); p.setAttribute('d', d); "
                       "p.setAttribute('fill', 'none'); p.setAttribute('stroke', 'currentColor'); p.setAttribute('stroke-width', '1.5'); "
                       "p.setAttribute('stroke-linecap', 'round'); p.setAttribute('stroke-linejoin', 'round'); s.append(p); return s; };\n"
                       "const RT_ICONS = { left: 'M2 3.5h12M2 7h7M2 10.5h12M2 14h7', center: 'M2 3.5h12M4.5 7h7M2 10.5h12M4.5 14h7', "
                       "right: 'M2 3.5h12M7 7h7M2 10.5h12M7 14h7',\n"
                       "                   more: 'M2 3h12M7 7h7M7 11h7M2.5 6.2l2.8 1.8-2.8 1.8z', less: 'M2 3h12M7 7h7M7 11h7M5.3 6.2L2.5 "
                       "8l2.8 1.8z', clear: 'M3 3l10 10M13 3L3 13', moon: 'M13 9.5A5.5 5.5 0 1 1 6.5 3a4.3 4.3 0 0 0 6.5 6.5z' };\n",
                       "  const p = document.createElementNS('http://www.w3.org/2000/svg', 'path'); p.setAttribute('d', d); "
                       "p.setAttribute('fill', 'none'); p.setAttribute('stroke', 'currentColor'); p.setAttribute('stroke-width', '1.5'); "
                       "p.setAttribute('stroke-linecap', 'round'); p.setAttribute('stroke-linejoin', 'round'); s.append(p); return s; };\n"
                       "const RT_ICONS = { left: 'M2 3.5h12M2 7h7M2 10.5h12M2 14h7', center: 'M2 3.5h12M4.5 7h7M2 10.5h12M4.5 14h7', "
                       "right: 'M2 3.5h12M7 7h7M2 10.5h12M7 14h7', justify: 'M2 3.5h12M2 7h12M2 10.5h12M2 14h12',\n"
                       "                   more: 'M2 3h12M7 7h7M7 11h7M2.5 6.2l2.8 1.8-2.8 1.8z', less: 'M2 3h12M7 7h7M7 11h7M5.3 6.2L2.5 "
                       "8l2.8 1.8z', clear: 'M3 3l10 10M13 3L3 13', moon: 'M13 9.5A5.5 5.5 0 1 1 6.5 3a4.3 4.3 0 0 0 6.5 6.5z' };\n"),
                      ('/** The preview of the extra fonts is loaded in this browser only, and only once a font is looked at or used (the '
                       'site stores its own copies: visitors never contact Google). */\n'
                       'function rtLoadFonts() {\n'
                       '  if (S.rtFonts) return;\n'
                       '  S.rtFonts = true;\n'
                       "  for (const f of rtSpec().fonts) if (f[3]) document.head.append(el('link', { rel: 'stylesheet', href: "
                       "'https://fonts.googleapis.com/css2?family=' + f[3].replace(/ /g, '+') + "
                       "':ital,wght@0,400..700;1,400..700&display=swap' }));\n"
                       '}\n'
                       'function rtCloseMenu() { if (rtMenu) { rtMenu.remove(); rtMenu = null; } }\n',
                       '/** The preview of the extra fonts is loaded in this browser only, and only once a font is looked at or used (the '
                       'site stores its own copies: visitors never contact Google). */\n'
                       'function rtCloseMenu() { if (rtMenu) { rtMenu.remove(); rtMenu = null; } }\n'),
                      ('  ensureRichAssets();\n'
                       "  if (/\\[font=(?!base\\]|serif\\]|hand\\])/.test(String(value || ''))) rtLoadFonts();\n"
                       "  const spec = rtSpec(), full = mode === 'full', mm = full ? 'full' : 'inline';\n",
                       "  ensureRichAssets();\n  const spec = rtSpec(), full = mode === 'full', mm = full ? 'full' : 'inline';\n"),
                      ('    const use = sel || last || { s: 0, e: 0 }, st = rtStateOf(sc.model, use.s, use.e);\n'
                       "    const name = (list, key) => (st[key] === null ? 'разный' : (list.find(x => x[0] === st[key]) || [])[1]);\n"
                       "    ui.font.firstChild.textContent = (st.f === null ? 'разный' : st.f ? (spec.fonts.find(x => x[0] === st.f) || [, "
                       "''])[1].replace(/ \\(.*\\)/, '') : 'Шрифт');\n"
                       "    ui.size.firstChild.textContent = st.s === null ? 'разный' : st.s ? name(spec.sizes, 's') : 'Размер';\n"
                       "    ui.b.setAttribute('aria-pressed', String(st.b)); ui.i.setAttribute('aria-pressed', String(st.i));\n",
                       '    const use = sel || last || { s: 0, e: 0 }, st = rtStateOf(sc.model, use.s, use.e);\n'
                       "    ui.b.setAttribute('aria-pressed', String(st.b)); ui.i.setAttribute('aria-pressed', String(st.i));\n"),
                      ("    ui.color.querySelector('.rt-dot').style.background = color ? color[surface.classList.contains('dark') ? 3 : 2] "
                       ": 'transparent';\n"
                       "    for (const k of ['left', 'center', 'right']) if (ui[k]) ui[k].setAttribute('aria-pressed', String(st.a === "
                       'k));\n'
                       '  };\n',
                       "    ui.color.querySelector('.rt-dot').style.background = color ? color[surface.classList.contains('dark') ? 3 : 2] "
                       ": 'transparent';\n"
                       "    for (const k of ['left', 'center', 'right', 'justify']) if (ui[k]) ui[k].setAttribute('aria-pressed', "
                       'String(st.a === k));\n'
                       '  };\n'),
                      ('  };\n'
                       "  const item = (text, style, picked, pick) => el('button', { class: 'rt-item', type: 'button', role: "
                       "'menuitemradio', 'aria-checked': String(!!picked), style: style || null, onclick: pick }, text);\n"
                       "  ui.font = drop('Шрифт', 'Шрифт', () => (rtLoadFonts(), el('div', { class: 'rt-menu', role: 'menu' },\n"
                       "    item('Как в абзаце (по умолчанию)', '', false, () => apply({ kind: 'style', key: 'f', value: '' })),\n"
                       "    spec.fonts.map(f => item(f[1], 'font-family:' + f[2], false, () => apply({ kind: 'style', key: 'f', value: "
                       'f[0] }))))));\n'
                       "  ui.size = drop('Размер текста', 'Размер', () => el('div', { class: 'rt-menu', role: 'menu' },\n"
                       "    item('Обычный', '', false, () => apply({ kind: 'style', key: 's', value: '' })),\n"
                       "    spec.sizes.map(s => item(s[1], 'font-size:' + (s[2] || '1em'), false, () => apply({ kind: 'style', key: 's', "
                       'value: s[0] })))));\n'
                       "  ui.b = btn('Жирный (Ctrl+B)', el('b', {}, 'B'), () => apply({ kind: 'style', key: 'b' }));\n",
                       "  };\n  ui.b = btn('Жирный (Ctrl+B)', el('b', {}, 'B'), () => apply({ kind: 'style', key: 'b' }));\n"),
                      ("  ui.color.classList.add('rt-colorbtn');\n"
                       "  const bar = el('div', { class: 'rt-bar', role: 'toolbar', 'aria-label': 'Форматирование текста' }, ui.font, "
                       "ui.size, el('span', { class: 'rt-sep' }), ui.b, ui.i, ui.color);\n"
                       '  if (full) {\n'
                       "    for (const k of ['left', 'center', 'right']) ui[k] = btn({ left: 'По левому краю', center: 'По центру', right: "
                       "'По правому краю' }[k], rtSvg(RT_ICONS[k]), () => apply({ kind: 'align', value: k }));\n"
                       "    bar.append(el('span', { class: 'rt-sep' }), ui.left, ui.center, ui.right,\n"
                       "      btn('Уменьшить отступ', rtSvg(RT_ICONS.less), () => apply({ kind: 'indent', delta: -1 })), btn('Увеличить "
                       "отступ', rtSvg(RT_ICONS.more), () => apply({ kind: 'indent', delta: 1 })));\n",
                       "  ui.color.classList.add('rt-colorbtn');\n"
                       "  const bar = el('div', { class: 'rt-bar', role: 'toolbar', 'aria-label': 'Форматирование текста' }, ui.b, ui.i, "
                       'ui.color);\n'
                       '  if (full) {\n'
                       "    for (const k of ['left', 'center', 'right', 'justify']) ui[k] = btn({ left: 'По левому краю', center: 'По "
                       "центру', right: 'По правому краю', justify: 'По ширине (оба края ровные)' }[k], rtSvg(RT_ICONS[k]), () => apply({ "
                       "kind: 'align', value: k }));\n"
                       "    bar.append(el('span', { class: 'rt-sep' }), ui.left, ui.center, ui.right, ui.justify,\n"
                       "      btn('Уменьшить отступ', rtSvg(RT_ICONS.less), () => apply({ kind: 'indent', delta: -1 })), btn('Увеличить "
                       "отступ', rtSvg(RT_ICONS.more), () => apply({ kind: 'indent', delta: 1 })));\n"),
                      ('    input.value = v;\n'
                       '  } else if (rich && rtSpec().fonts.length) {   // richtext-v1: a text with formatting; the other fields stay '
                       'plain\n'
                       "    editor = richEditor({ id, value: v, mode: rich, kind: kind || 'body', label, onChange: m => { onSet(m); "
                       "wrap.dataset.find = (label + ' ' + richPlain(m)).toLowerCase(); paintBar(); paintDots(); } });\n",
                       '    input.value = v;\n'
                       '  } else if (rich && rtSpec().colors.length) {   // richtext-v1: a text with formatting; the other fields stay '
                       'plain\n'
                       "    editor = richEditor({ id, value: v, mode: rich, kind: kind || 'body', label, onChange: m => { onSet(m); "
                       "wrap.dataset.find = (label + ' ' + richPlain(m)).toLowerCase(); paintBar(); paintDots(); } });\n"),
                      ('\n'
                       'function blockCard(sec, si, b, bi) {\n'
                       '  const spec = blockSpec(b.type), last = sec.blocks.length - 1, label = `${si + 1}.${bi + 1}`;\n'
                       '  const fields = spec.fields.filter(f => !f.showIf || Object.entries(f.showIf).every(([k, vals]) => '
                       "vals.includes(b[k]))).map(f => f.type === 'crop' ? null : f.type === 'photo' ? photoWidget(sec, si, b, bi, f) : "
                       'makeField({\n'
                       "    label: f.label, value: b[f.name] ?? f.default, type: f.type, options: f.options, rich: f.rich || '', kind: "
                       "rtKind(b.type, f.name), redraw: (f.name === 'look' && !!spec.fields.some(x => x.showIf)) || f.name === 'comp',\n"
                       "    hint: f.name === 'text' && (b.type === 'aside' || b.type === 'quote') ? 'Подпись: начните новую строку с тире, "
                       "например «— Рик Рубин, The Creative Act». Она станет мельче и встанет отдельной строкой.' : (f.hint || ''), onSet: "
                       'val => { b[f.name] = val; } }));\n'
                       '  const grip = gripButton(`Перетащить блок ${label}`);\n',
                       '\n'
                       '/** showIf: every named field must have one of the listed values; \'*\' means "anything but empty", \'\' means '
                       '"empty". */\n'
                       'const showIfOk = (f, b) => !f.showIf || Object.entries(f.showIf).every(([k, vals]) => { const v = String(b[k] == '
                       "null ? '' : b[k]); return vals.includes('*') ? v !== '' : vals.includes(v); });\n"
                       '/** Sections with a side column send every «Фраза» and every photo marked «сбоку» there, whatever its place among '
                       'the texts (the build does the same). */\n'
                       "const goesToRail = (sec, b) => ['rail-left', 'rail-right'].includes(sec.layout) && (b.type === 'aside' || (b.type "
                       "=== 'photos' && b.place === 'side'));\n"
                       'function blockCard(sec, si, b, bi) {\n'
                       '  const spec = blockSpec(b.type), last = sec.blocks.length - 1, label = `${si + 1}.${bi + 1}`;\n'
                       "  const build = f => (f.type === 'crop' ? null : f.type === 'photo' ? photoWidget(sec, si, b, bi, f) : "
                       'makeField({\n'
                       "    label: f.label, value: b[f.name] ?? f.default, type: f.type, options: f.options, rich: f.rich || '', kind: "
                       "rtKind(b.type, f.name), redraw: (f.name === 'look' && !!spec.fields.some(x => x.showIf)) || f.name === 'comp',\n"
                       "    hint: f.hint || '', onSet: val => { b[f.name] = val; } }));\n"
                       '  const shown = spec.fields.filter(f => showIfOk(f, b));\n'
                       '  const fields = shown.filter(f => !f.advanced).map(build), extra = shown.filter(f => f.advanced).map(build);\n'
                       '  // a short card: only what is edited every day is open; the hint and the rarely used choices are folded into one '
                       'line\n'
                       "  const more = el('details', { class: 'adv' }, el('summary', {}, extra.length ? 'Подсказка и дополнительно' : "
                       "'Подсказка'),\n"
                       "    spec.hint ? el('p', { class: 'hint', style: 'margin:6px 0 10px' }, spec.hint) : null, extra.length ? el('div', "
                       "{ class: 'flds' }, extra) : null);\n"
                       '  const grip = gripButton(`Перетащить блок ${label}`);\n'),
                      ("  const node = el('div', { class: 'blk', 'data-bi': String(bi) },\n"
                       "    el('div', { class: 'bhead' }, grip, el('span', { class: 'num' }, label), el('span', { class: 'bname' }, "
                       "blockName(b)), el('span', { class: 'bprev' }, blockPreview(b)), pos,\n"
                       "      miniBtn('▲', `Поднять блок ${label} выше`, () => moveBlock(sec, bi, bi - 1), bi === 0),\n",
                       "  const node = el('div', { class: 'blk', 'data-bi': String(bi) },\n"
                       "    el('div', { class: 'bhead' }, grip, el('span', { class: 'num' }, label), el('span', { class: 'bname' }, "
                       "blockName(b)), goesToRail(sec, b) ? el('span', { class: 'tag', title: 'В разделе с боковой колонкой этот блок "
                       "всегда стоит сбоку. Его место среди текстов на это не влияет.' }, 'сбоку') : null, el('span', { class: 'bprev' }, "
                       'blockPreview(b)), pos,\n'
                       "      miniBtn('▲', `Поднять блок ${label} выше`, () => moveBlock(sec, bi, bi - 1), bi === 0),\n"),
                      ("      el('button', { class: 'btn danger small', type: 'button', 'aria-label': `Удалить блок ${label}`, onclick: () "
                       "=> deleteBlock(sec, si, bi) }, 'Удалить')),\n"
                       "    spec.hint ? el('p', { class: 'hint', style: 'margin:0 0 10px' }, spec.hint) : null,\n"
                       "    el('div', { class: 'flds' }, fields));\n"
                       "  makeDraggable(node, grip, { group: 'blk:' + sec.id, index: bi, onMove: (from, to) => moveBlock(sec, from, to) "
                       '});\n',
                       "      el('button', { class: 'btn danger small', type: 'button', 'aria-label': `Удалить блок ${label}`, onclick: () "
                       "=> deleteBlock(sec, si, bi) }, 'Удалить')),\n"
                       "    el('div', { class: 'flds' }, fields), more);\n"
                       "  makeDraggable(node, grip, { group: 'blk:' + sec.id, index: bi, onMove: (from, to) => moveBlock(sec, from, to) "
                       '});\n'),
                      ("  const layoutField = makeField({ label: 'Расположение раздела', value: sec.layout, type: 'select', options: "
                       'S.schema.page.layouts,\n'
                       "    hint: 'Боковая колонка нужна блокам «Фраза» (если она не тихая) и фото с пометкой «сбоку»; если таких блоков "
                       "нет, раздел идёт одной колонкой.', onSet: val => { sec.layout = val; } });\n"
                       "  const titleField = makeField({ label: 'Заголовок раздела', value: sec.title, type: 'string', onSet: val => { "
                       'sec.title = val; } });\n',
                       "  const layoutField = makeField({ label: 'Расположение раздела', value: sec.layout, type: 'select', options: "
                       'S.schema.page.layouts,\n'
                       "    hint: 'Это главная настройка раздела, остальное подчиняется ей. «Текст слева/справа, боковая колонка…»: все "
                       'блоки «Фраза» и фото с пометкой «сбоку» уходят в боковую колонку, где бы они ни стояли в списке (такие блоки '
                       'помечены «сбоку»); перестановка не меняет их места на сайте, а порядок обычных текстов меняет. «Одна колонка»: всё '
                       "идёт сверху вниз. Если боковых блоков нет, раздел идёт одной колонкой.', onSet: val => { sec.layout = val; } });\n"
                       "  const titleField = makeField({ label: 'Заголовок раздела', value: sec.title, type: 'string', onSet: val => { "
                       'sec.title = val; } });\n'),
                      ('}\nfunction heroPhotoLink() {\n',
                       '}\n'
                       '/* ---------- SEO (seo-v1): the tab where titles, descriptions and the preview of a shared link are edited '
                       '---------- */\n'
                       '/** One text field of the SEO groups with its own label, a counter against the length search engines show, and '
                       '"return as was". */\n'
                       'function seoField(groupName, name, label, hint, { limit = 0, area = false, after } = {}) {\n'
                       '  const lang = S.lang;\n'
                       '  if (!groupByName(groupName)) return null;\n'
                       '  const changed = () => textChanged(lang, groupName, name);\n'
                       "  const count = el('span', { class: 'cnt' }, '');\n"
                       "  const paint = v => { if (!limit) return; count.textContent = `${v.length} из ${limit}`; count.className = 'cnt' "
                       "+ (v.length > limit ? ' over' : ''); };\n"
                       "  const undo = el('button', { class: 'undo', type: 'button', hidden: !changed(),\n"
                       '    onclick: () => { setv(S.home[lang], groupName, name, getv(S.orig.home[lang], groupName, name)); renderPanel(); '
                       "paintBar(); } }, '↩ вернуть как было');\n"
                       '  const value = getv(S.home[lang], groupName, name);\n'
                       "  const wrap = makeField({ label, value, type: area ? 'text' : 'string', hint, extra: [count, undo],\n"
                       "    onSet: v => { setv(S.home[lang], groupName, name, v); wrap.classList.toggle('chg', changed()); undo.hidden = "
                       '!changed(); paint(v); if (after) after(); } });\n'
                       "  wrap.classList.toggle('chg', changed()); paint(value);\n"
                       '  return wrap;\n'
                       '}\n'
                       "const seoTitleOf = () => String(getv(S.home.en, 'meta', 'title') || '').trim();\n"
                       "const seoBrand = () => String(S.site.brand || S.schema.brand || '').trim();\n"
                       "const seoShort = (s, n) => (s.length > n ? s.slice(0, n - 1).trimEnd() + '…' : s);\n"
                       "const seoHost = () => String(S.site.public_url || 'https://sportintuitive.com').replace(/^https?:\\/\\//, "
                       "'').replace(/\\/$/, '');\n"
                       'function panelSeo() {\n'
                       "  const prevTitle = el('div', { class: 't' }), prevUrl = el('div', { class: 'u' }), prevDesc = el('div', { class: "
                       "'d' });\n"
                       "  const cardImg = el('div', { class: 'im' }), cardHost = el('div', { class: 'dm' }), cardTitle = el('div', { "
                       "class: 'tt' }), cardDesc = el('div', { class: 'ds' });\n"
                       '  const paintPreview = () => {\n'
                       '    const title = seoTitleOf(), brand = seoBrand(), full = title ? `${title} — ${brand}` : brand, desc = '
                       "String(getv(S.home.en, 'meta', 'description') || '').trim();\n"
                       '    prevTitle.textContent = seoShort(full, 60); prevUrl.textContent = seoHost(); prevDesc.textContent = desc ? '
                       "seoShort(desc, 160) : 'Описание не заполнено: поисковик возьмёт случайный кусок текста страницы.';\n"
                       "    const ogTitle = String(getv(S.home.en, 'meta', 'og_title') || '').trim() || full, ogDesc = "
                       "String(getv(S.home.en, 'meta', 'og_description') || '').trim() || desc;\n"
                       "    const image = String(getv(S.home.en, 'meta', 'og_image') || '').trim() || S.site.portrait || '';\n"
                       '    cardTitle.textContent = seoShort(ogTitle, 70); cardDesc.textContent = seoShort(ogDesc, 140); '
                       'cardHost.textContent = seoHost();\n'
                       '    cardImg.style.backgroundImage = image ? `url("${thumbSrc(image)}")` : \'\'; cardImg.textContent = image ? \'\' '
                       ": 'картинка не выбрана';\n"
                       '  };\n'
                       '  const f = (g, n, label, hint, o) => seoField(g, n, label, hint, Object.assign({ after: paintPreview }, o || '
                       '{}));\n'
                       "  const imagePath = () => String(getv(S.home.en, 'meta', 'og_image') || '').trim();\n"
                       '  const imageBox = () => {\n'
                       "    const path = imagePath(), changed = textChanged(S.lang, 'meta', 'og_image');\n"
                       "    return el('div', { class: 'fld' + (changed ? ' chg' : '') }, el('label', {}, 'Картинка для превью ссылки'),\n"
                       "      el('div', { class: 'ptile' }, el('div', { class: 'pframe', style: 'aspect-ratio:1.91/1' }, path ? el('img', "
                       "{ src: thumbSrc(path), alt: '' }) : el('span', {}, 'не выбрана: возьмётся главное фото первого экрана')),\n"
                       "        el('div', { class: 'acts' }, el('button', { class: 'btn small', type: 'button', onclick: () => "
                       "openPicker(path, p => { setv(S.home.en, 'meta', 'og_image', p); renderPanel(); paintBar(); }) }, path ? 'Заменить' "
                       ": 'Выбрать из библиотеки'),\n"
                       "          path ? el('button', { class: 'btn ghost small', type: 'button', onclick: () => { setv(S.home.en, 'meta', "
                       "'og_image', ''); renderPanel(); paintBar(); } }, 'Убрать') : null,\n"
                       "          changed ? el('button', { class: 'btn ghost small', type: 'button', onclick: () => { setv(S.home.en, "
                       "'meta', 'og_image', getv(S.orig.home.en, 'meta', 'og_image')); renderPanel(); paintBar(); } }, 'Вернуть') : "
                       'null)),\n'
                       "      el('p', { class: 'hint' }, 'Сайт сам вырежет из фото картинку 1200×630 (так её показывают мессенджеры). "
                       "Лучше фото, где лицо или главный предмет ближе к центру.'));\n"
                       '  };\n'
                       '  setTimeout(paintPreview, 0);\n'
                       "  const main = el('div', {},\n"
                       "    el('div', { class: 'box' }, el('h2', { class: 'subh', style: 'margin-top:0' }, 'Главная страница: "
                       "поисковики'),\n"
                       "      el('div', { class: 'flds' },\n"
                       "        f('meta', 'title', 'Meta Title: заголовок в результатах поиска', 'Коротко и по делу, до 60 знаков. "
                       "Название сайта (« — ' + (seoBrand() || 'Sport Intuitive') + '») добавится само.', { limit: 60 }),\n"
                       "        f('meta', 'description', 'Meta Description: описание под заголовком', 'Одно-два предложения о том, что "
                       "человек найдёт на сайте, до 160 знаков. Это не обещание результата, а честное описание.', { limit: 160, area: true "
                       '}),\n'
                       "        f('meta', 'keywords', 'Search Phrases: поисковые фразы (через запятую)', 'Какими словами вас могут искать, "
                       'например: intuition coaching for athletes, sport psychology, reflection sessions. Важно: Google и большинство '
                       'поисковиков эти слова почти не учитывают, главное это заголовок, описание и текст самой страницы. Поле нужно как '
                       "памятка и для поисковиков, которые их читают.', { area: true }))),\n"
                       "    el('div', { class: 'box' }, el('h2', { class: 'subh', style: 'margin-top:0' }, 'Главная страница: превью "
                       "ссылки в соцсетях и мессенджерах'),\n"
                       "      el('div', { class: 'flds' },\n"
                       "        f('meta', 'og_title', 'Заголовок превью (Social Media Preview)', 'Можно оставить пустым: возьмётся "
                       "заголовок страницы. До 70 знаков.', { limit: 70 }),\n"
                       "        f('meta', 'og_description', 'Описание превью', 'Можно оставить пустым: возьмётся описание для поисковиков. "
                       "До 200 знаков.', { limit: 200, area: true }),\n"
                       '        imageBox())),\n'
                       "    el('div', { class: 'box' }, el('h2', { class: 'subh', style: 'margin-top:0' }, 'Страница «Заметки» (список "
                       "статей)'),\n"
                       "      el('p', { class: 'hint', style: 'margin-top:0' }, 'Страница появляется, когда опубликована первая статья. "
                       "Заголовок и описание здесь же показываются на самой странице. Если оставить поля пустыми, будет «All notes».'),\n"
                       "      el('div', { class: 'flds' },\n"
                       "        f('meta_notes', 'title', 'Заголовок страницы заметок', 'До 60 знаков.', { limit: 60 }),\n"
                       "        f('meta_notes', 'description', 'Описание страницы заметок', 'До 160 знаков.', { limit: 160, area: true "
                       '}),\n'
                       "        f('meta_notes', 'keywords', 'Поисковые фразы страницы заметок (через запятую)', '', { area: true }))),\n"
                       "    el('div', { class: 'box' }, el('h2', { class: 'subh', style: 'margin-top:0' }, 'Отдельные разделы и статьи'),\n"
                       "      el('p', { class: 'hint', style: 'margin-top:0' }, 'Разделы «Sessions», «My Story», «Write to Me» лежат на "
                       'одной странице: у поисковика одна страница сайта, поэтому отдельных заголовков и описаний у разделов быть не '
                       'может. Их слова поисковик берёт из текста раздела, поэтому заголовок раздела лучше писать так, как человек ищет. У '
                       "каждой статьи свои заголовок и описание: они заполняются в самой статье.'),\n"
                       "      el('button', { class: 'btn small', type: 'button', onclick: () => { S.tab = 'privacy'; try { "
                       "history.replaceState(null, '', '#privacy'); } catch (e) {} renderPanel(); scrollTo(0, 0); } }, 'Политика "
                       "конфиденциальности: её описание правится на вкладке «Политика»')));\n"
                       "  const side = el('div', { class: 'seo-prev' },\n"
                       "    el('div', { class: 'snip' }, el('small', {}, 'Так страницу увидят в поиске (примерно)'), prevUrl, prevTitle, "
                       'prevDesc),\n'
                       "    el('div', {}, el('small', { class: 'muted', style: 'display:block;margin:0 0 6px' }, 'Так выглядит ссылка в "
                       "мессенджере и соцсетях (примерно)'), el('div', { class: 'scard' }, cardImg, el('div', { class: 'tx' }, cardHost, "
                       'cardTitle, cardDesc))),\n'
                       "    el('p', { class: 'hint' }, 'Поисковики обновляют результаты не сразу, обычно от нескольких дней до пары "
                       'недель. Мессенджеры запоминают превью ссылки: после правки новое превью может появиться не сразу. Пока сайт не '
                       "отмечен как готовый к показу (вкладка «Настройки»), он закрыт от поисковиков.'));\n"
                       "  return el('div', {}, el('h1', {}, 'SEO'),\n"
                       "    el('p', { class: 'lead' }, 'Так сайт выглядит в результатах поиска и когда ссылку на него отправляют в "
                       'мессенджере или соцсети. Справа пример: он меняется, пока вы печатаете. Не забудьте «Сохранить и опубликовать» '
                       "внизу.'),\n"
                       "    el('div', { class: 'seo-grid' }, main, side));\n"
                       '}\n'
                       'function heroPhotoLink() {\n'),
                      ("    el('button', { class: 'btn ghost small', type: 'button', onclick: () => { S.tab = 'photos'; renderPanel(); "
                       "window.scrollTo(0, 0); } }, 'открыть вкладку «Фотографии»'),\n"
                       "    el('span', {}, '. Шрифт и размер цитаты: вкладка «Настройки».'));\n"
                       '}\n',
                       "    el('button', { class: 'btn ghost small', type: 'button', onclick: () => { S.tab = 'photos'; renderPanel(); "
                       "window.scrollTo(0, 0); } }, 'открыть вкладку «Фотографии»'),\n"
                       "    el('span', {}, '. Шрифты и размеры одни на весь сайт, здесь их не выбирают.'));\n"
                       '}\n'),
                      ('  const sections = []; S.page.sections.forEach((sec, i) => { sections.push(sectionGap(i), sectionCard(sec, i)); '
                       '}); sections.push(sectionGap(S.page.sections.length));\n'
                       "  const rest = ['meta', 'notes', 'footer'].map(n => groupCard(n)).filter(Boolean);\n"
                       '  setTimeout(() => { applyFilter(); paintDots(); runFocus(); }, 0);\n',
                       '  const sections = []; S.page.sections.forEach((sec, i) => { sections.push(sectionGap(i), sectionCard(sec, i)); '
                       '}); sections.push(sectionGap(S.page.sections.length));\n'
                       "  const rest = ['nav', 'notes', 'footer'].map(n => groupCard(n)).filter(Boolean);   // «meta» moved to the tab "
                       'SEO\n'
                       '  setTimeout(() => { applyFilter(); paintDots(); runFocus(); }, 0);\n'),
                      ('\n'
                       "const TABS = [['photos', 'Фотографии'], ['texts', 'Тексты'], ['privacy', 'Политика'], ['requests', 'Заявки'], "
                       "['settings', 'Настройки']];\n"
                       'function renderPanel() {\n'
                       "  panel.replaceChildren(S.tab === 'photos' ? panelPhotos() : S.tab === 'texts' ? panelTexts() : S.tab === "
                       "'requests' ? panelRequests() : S.tab === 'privacy' ? panelPrivacy() : panelSettings());\n"
                       '  paintTabs();\n',
                       '\n'
                       "const TABS = [['photos', 'Фотографии'], ['texts', 'Тексты'], ['seo', 'SEO'], ['privacy', 'Политика'], ['requests', "
                       "'Заявки'], ['settings', 'Настройки']];\n"
                       'function renderPanel() {\n'
                       "  panel.replaceChildren(S.tab === 'photos' ? panelPhotos() : S.tab === 'texts' ? panelTexts() : S.tab === 'seo' ? "
                       "panelSeo() : S.tab === 'requests' ? panelRequests() : S.tab === 'privacy' ? panelPrivacy() : panelSettings());\n"
                       '  paintTabs();\n')],
 'docs/CONCEPT.md': [('- **Palette:** dawn sky `#e2ecfc`, lavender mist `#ebe4f8`, sea mint `#dcf1ea`, ink blue `#1b3452`, deep dusk '
                      '`#1d3a70`. A warm apricot appears only in the change quote. Dark theme keeps the same moods at night.\n'
                      '- **Type:** Source Serif 4 for headings and calm reading, Inter for small interface text, **Caveat** for everything '
                      'handwritten.\n'
                      '- **Shapes:** organic outlines (`--r-hero-*`, `--r-leaf`, `--r-egg`, `--r-cloud`); cards use large, unequal corner '
                      'radii; photos are never plain rectangles. A test fails if `border-radius: 0` appears.\n',
                      '- **Palette:** dawn sky `#e2ecfc`, lavender mist `#ebe4f8`, sea mint `#dcf1ea`, ink blue `#1b3452`, deep dusk '
                      '`#1d3a70`. A warm apricot appears only in the change quote. Dark theme keeps the same moods at night.\n'
                      '- **Type:** two fonts only (typography-nav-v1): **Lora** for headings H1 and H2 and for highlighted quotations '
                      '(italic), **Manrope** for body text, subheadings H3 and H4, menu, buttons, form labels, captions and footer. Sizes '
                      'live in one place, `fonts/fonts.css`.\n'
                      '- **Shapes:** organic outlines (`--r-hero-*`, `--r-leaf`, `--r-egg`, `--r-cloud`); cards use large, unequal corner '
                      'radii; photos are never plain rectangles. A test fails if `border-radius: 0` appears.\n'),
                     ('- Сайт для посетителей этим обновлением не менялся.\n',
                      '- Сайт для посетителей этим обновлением не менялся.\n'
                      '\n'
                      '## Типографика, навигация, проще панель (typography-nav-v1)\n'
                      '\n'
                      '- **Два шрифта, одно место для размеров.** Lora для заголовков и выделенных цитат (курсив), Manrope для всего '
                      'остального. Размеры, интерлиньяж и отступы в конце `fonts/fonts.css`; сайт, статьи и редактор текста в панели '
                      'читают их оттуда. Новый шрифт или размер добавляется только там. Причина решения: раньше размеры и шрифты были '
                      'разбросаны по десяткам правил и по меткам внутри текстов, поэтому панель и сайт расходились.\n'
                      '- **Курсив только у выделенных цитат** (блоки «Цитата», «Фраза», плашка). Крупная вводная фраза и итоговая строка '
                      'Lora без курсива. Жирный Manrope внутри абзацев не используется как приём оформления.\n'
                      '- **Выравнивание.** Текст по левому краю; «по ширине» это выбор для отдельного абзаца.\n'
                      '- **Меню в первом экране.** Название, «Sessions» (три раздела), «My Story», «Write to Me». Не липкое: оно стоит '
                      'там, где просила владелица, на тёмном фоне, не на фото. После двух сессий кнопка ведёт к форме. Мысль: у посетителя '
                      'несколько простых путей к форме без прокрутки.\n'
                      '- **Меньше настроек.** Каждая настройка, которую владелица не использует, это лишняя прокрутка в панели. Ширина, '
                      'положение, выравнивание и стиль абзаца определяются расположением раздела и общей типографикой. Редкие настройки '
                      'свёрнуты.\n'
                      '- **Плашка с фото**: позиция и цвет текста выбираются, потому что у каждого кадра своя композиция.\n'
                      '- **SEO в панели**: заголовок, описание, поисковые фразы, превью ссылки. Честное ограничение: одна страница, у '
                      'разделов нет своих заголовков для поиска; «ключевые слова» почти не влияют на Google.\n'
                      '- Миграция убрала из текстов метки шрифта и размера; старые метки, которые могут появиться снова, молча '
                      'пропускаются.\n')],
 'docs/CONTENT-REVIEW.md': [('- Если цитата в таком виде кажется слишком тихой, в панели у цитаты выберите «Стиль 3: акцентная цитата» или '
                             'верните «По умолчанию».\n',
                             '- Если цитата в таком виде кажется слишком тихой, в панели у цитаты выберите «Стиль 3: акцентная цитата» или '
                             'верните «По умолчанию».\n'
                             '\n'
                             '## Проверка после обновления typography-nav-v1 <!-- typography-nav-v1 -->\n'
                             '\n'
                             '- [ ] Откройте сайт на компьютере и на телефоне: на первом экране сверху «Sport Intuitive», «Sessions», «My '
                             'Story», «Write to Me»; цитата стоит ниже меню и ничего не перекрывает.\n'
                             '- [ ] «Sessions» раскрывается и ведёт к трём разделам; «My Story» и «Write to Me» ведут к своим местам. На '
                             'телефоне меню открывается кнопкой «Menu».\n'
                             '- [ ] После «Intuition sessions» и «Reflection sessions» есть кнопка «Arrange an introductory conversation», '
                             'она ведёт к форме. Подходит ли текст кнопки?\n'
                             '- [ ] Пройдите страницу и сравните с таблицей шрифтов: заголовки Lora, остальное Manrope, цитаты курсивом '
                             'Lora. Нет ли мест, где текст всё ещё выглядит «не так»?\n'
                             '- [ ] Первый раздел: плашка с цитатой Wooden теперь по размеру текста. Нравятся ли пропорции?\n'
                             '- [ ] На телефоне первый экран теперь колонкой (меню, фото, текст). Лицо на фото осталось в кадре? Если нет, '
                             'кадрирование в «Фотографии» → «Главное фото».\n'
                             '- [ ] Панель, «Фотографии»: нет списка «Первый экран и прежние номерные места». Файлы-черновики с водяным '
                             'знаком показаны в библиотеке как «нигде не используется», их можно удалить.\n'
                             '- [ ] Панель, «Тексты»: блоки стали короче; «Подсказка и дополнительно» открывается по клику. Выравнивание '
                             '«по ширине» работает.\n'
                             '- [ ] Панель, «SEO»: заполните Meta Title, Meta Description, поисковые фразы и превью ссылки. Отправьте '
                             'ссылку на сайт себе в мессенджер: как выглядит превью?\n'
                             '- [ ] Manrope: если в журнале применения скрипта не было сообщений о шрифте, он скачан; на сайте текст '
                             'должен быть без засечек и ровный (не шрифт по умолчанию вашей системы).\n')],
 'docs/DASHBOARD.md': [('Применено скриптом `apply_docs_look_update.py`. Оригинал панели лежит в `.backup-docs-look/` (папка в '
                        '`.gitignore`).\n',
                        'Применено скриптом `apply_docs_look_update.py`. Оригинал панели лежит в `.backup-docs-look/` (папка в '
                        '`.gitignore`).\n'
                        '\n'
                        '## Обновление: шрифты, навигация, компактные блоки, SEO <!-- typography-nav-v1 -->\n'
                        '\n'
                        'Что изменилось в панели (подробности в [`README.md`](../README.md), раздел «шрифты Lora и Manrope…»):\n'
                        '\n'
                        '| Где | Было | Стало |\n'
                        '|---|---|---|\n'
                        '| Вкладка «Фотографии» | библиотека и свёрнутый список «Первый экран и прежние номерные места (1–7)» | главное '
                        'фото первого экрана (кадрирование) и библиотека. Номерных мест нет: блок выбирает файл из библиотеки |\n'
                        '| Вкладка «Тексты», блок | подсказка, поля, «Оформление», «Стиль абзаца», «Ширина блока», «Расположение блока», '
                        '«Выравнивание» | заголовок и текст; остальное свёрнуто в «Подсказка и дополнительно». Поля стиля, ширины, '
                        'положения и выравнивания блока удалены |\n'
                        '| Редактор текста | шрифт, размер, цвет (девять цветов), выравнивание слева/по центру/справа | **B**, *I*, цвет '
                        '(Тёмный, Светлый, Акцентный), выравнивание слева/по центру/справа/**по ширине**, отступ, сброс, «тёмный фон». '
                        'Шрифт и размер не выбираются: они заданы на сайте |\n'
                        '| Настройки | «Главный экран: вид цитаты» (шрифт и размер) | убрано |\n'
                        '| Тексты → «Остальные тексты» | meta (заголовок и описание страницы) | «Меню сверху и кнопки после сессий», '
                        '«Заметки», «Подвал». Заголовок и описание страницы переехали на вкладку SEO |\n'
                        '| Вкладка SEO | не было | поля для поиска и превью ссылки, примеры справа |\n'
                        '\n'
                        '**Как пользоваться.**\n'
                        '- *Расположение раздела* это главная настройка раздела. В вариантах «Текст слева/справа, боковая колонка…» блоки '
                        '«Фраза» и фото «сбоку» всегда уходят в колонку (у таких блоков стоит пометка «сбоку»); перестановка не меняет их '
                        'места. «Одна колонка по центру» и «Одна колонка у левого края»: всё идёт сверху вниз.\n'
                        '- *Фраза на плашке.* Вид «На плашке»: без фото выбирается «Цвет плашки»; с фото появляются «Где стоит текст на '
                        'фото» (внизу, по центру, вверху) и «Цвет текста на фото» (светлый для тёмных фото, тёмный для светлых). Плашка '
                        'без фото по ширине текста.\n'
                        '- *SEO.* Meta Title до 60 знаков, Meta Description до 160 (счётчики рядом с полями). Пустые «заголовок превью» и '
                        '«описание превью» берут заголовок и описание страницы. Картинка превью выбирается из библиотеки; без выбора '
                        'берётся главное фото. Сайт сам вырезает из неё картинку 1200×630. Поисковики и мессенджеры обновляют результаты '
                        'не сразу.\n'
                        '- *Выравнивание по ширине* (Justify): выделите абзац (или поставьте курсор в него) и нажмите значок с четырьмя '
                        'ровными линиями.\n'
                        '- Названия пунктов меню и кнопки после сессий правятся в «Остальные тексты» → «Меню сверху и кнопки после '
                        'сессий».\n'
                        '\n'
                        'Применено скриптом `apply_typography_nav_update.py`. Оригинал панели лежит в `.backup-typography-nav/` (папка в '
                        '`.gitignore`).\n')],
 'docs/HOSTING.md': [('1. **Домен**: купить у регистратора (Hetzner, Infomaniak, INWX, Gandi). Имя вроде `sportintuitive.com` / `.eu`, '
                      'проверьте, что оно свободно.\n'
                      '2. **Шрифты**: готово. Inter, Source Serif 4 и Caveat лежат в папке `fonts/` и отдаются с самого сайта, Google IP '
                      'посетителя не получает.\n'
                      '3. **Форма связи**: сервисы вроде Formspree находятся в США. Варианты: ЕС-сервис форм либо собственный обработчик '
                      'на PHP на европейском хостинге (письма остаются в ЕС).\n',
                      '1. **Домен**: купить у регистратора (Hetzner, Infomaniak, INWX, Gandi). Имя вроде `sportintuitive.com` / `.eu`, '
                      'проверьте, что оно свободно.\n'
                      '2. **Шрифты**: готово. Lora и Manrope лежат в папке `fonts/` и отдаются с самого сайта, Google IP посетителя не '
                      'получает. Других шрифтов нет.\n'
                      '3. **Форма связи**: сервисы вроде Formspree находятся в США. Варианты: ЕС-сервис форм либо собственный обработчик '
                      'на PHP на европейском хостинге (письма остаются в ЕС).\n')],
 'fonts/README.md': [('# Fonts\n'
                      '\n'
                      'These files are the web fonts of the site. They are served from the site itself (`assets/fonts/` after the build),\n'
                      "so a visitor's browser does not connect to Google or any other font provider. Nothing is downloaded at build time.\n"
                      '\n'
                      '| Family | Use | Licence |\n'
                      '|---|---|---|\n'
                      '| Inter | text and small interface text (a neo-grotesque in the Helvetica / "Swiss style" tradition) | SIL OFL 1.1, '
                      '(c) The Inter Project Authors |\n'
                      '| Source Serif 4 | headings and calm reading | SIL OFL 1.1, (c) Adobe |\n'
                      '| Caveat | handwritten quotations | SIL OFL 1.1, (c) The Caveat Project Authors |\n'
                      '\n'
                      'Licence text: https://openfontlicense.org (SIL Open Font License, Version 1.1). The files are variable WOFF2 '
                      'fonts;\n'
                      '`fonts.css` holds the `@font-face` rules and `unicode-range`, so the browser loads only the subsets a page needs.\n'
                      '\n'
                      'To replace a font, put the new `.woff2` files here, update `fonts.css`, and (for the preload hints) the names in\n'
                      '`FONT_PRELOAD` in `scripts/build.py`. The tests check that every file listed in `fonts.css` exists.\n',
                      '# Шрифты\n'
                      '\n'
                      'Файлы этой папки отдаются самим сайтом (после сборки они лежат в `assets/fonts/`), поэтому браузер посетителя не '
                      'обращается ни к Google, ни к другому сервису шрифтов. При сборке ничего не скачивается.\n'
                      '\n'
                      'На сайте ровно два шрифта. Других нет ни в папке, ни в панели.\n'
                      '\n'
                      '| Семейство | Где используется | Файлы | Лицензия |\n'
                      '|---|---|---|---|\n'
                      '| Lora | заголовки H1 и H2, выделенные цитаты (курсив) | `lora-normal-*.woff`, `lora-italic-*.woff` (переменный, '
                      'вес 400–700) | SIL OFL 1.1, © The Lora Project Authors |\n'
                      '| Manrope | основной текст, подзаголовки H3 и H4, меню, кнопки, поля формы, подписи, подвал | '
                      '`manrope-normal-*.woff2` (переменный, вес 200–800; на сайте 400, 500, 600) | SIL OFL 1.1, © The Manrope Project '
                      'Authors |\n'
                      '\n'
                      '`-latin` и `-latin-ext` это два набора знаков: браузер загружает только тот, который нужен странице.\n'
                      '\n'
                      'Текст лицензии: https://openfontlicense.org (SIL Open Font License, Version 1.1).\n'
                      '\n'
                      '## Где заданы размеры\n'
                      '\n'
                      'Один раз, в конце `fonts.css`, блок `typography-v1`: названия шрифтов (`--font-heading`, `--font-body`), размеры '
                      '(`--fs-*`), интерлиньяж (`--lh-*`) и отступы (`--gap-*`) для компьютера (от 768 px) и телефона. Сайт, страницы '
                      'статей и редактор текста в панели берут значения оттуда, поэтому они совпадают.\n'
                      '\n'
                      '## Как заменить шрифт\n'
                      '\n'
                      'Положите новые файлы сюда, поправьте `@font-face` в `fonts.css` и список `FONT_PRELOAD` в `scripts/build.py` '
                      '(подсказки для предзагрузки). Тесты проверяют, что каждый файл из `fonts.css` существует и что в нём лежит '
                      'шрифт.\n')],
 'fonts/fonts.css': [('/* Self-hosted web fonts (SIL Open Font License 1.1, see README.md in this folder).\n'
                      "   They are served by this site itself, so a visitor's browser never contacts a font provider. */\n"
                      '@font-face{font-family:"Inter";font-style:normal;font-weight:400 '
                      '800;font-display:swap;src:url(inter-normal-latin-ext.woff2) format("woff2");unicode-range:U+0100-02BA, U+02BD-02C5, '
                      'U+02C7-02CC, U+02CE-02D7, U+02DD-02FF, U+0304, U+0308, U+0329, U+1D00-1DBF, U+1E00-1E9F, U+1EF2-1EFF, U+2020, '
                      'U+20A0-20AB, U+20AD-20C4, U+2113, U+2C60-2C7F, U+A720-A7FF}\n'
                      '@font-face{font-family:"Inter";font-style:normal;font-weight:400 '
                      '800;font-display:swap;src:url(inter-normal-latin.woff2) format("woff2");unicode-range:U+0000-00FF, U+0131, '
                      'U+0152-0153, U+02BB-02BC, U+02C6, U+02DA, U+02DC, U+0304, U+0308, U+0329, U+2000-206F, U+20AC, U+2122, U+2191, '
                      'U+2193, U+2212, U+2215, U+FEFF, U+FFFD}\n'
                      '@font-face{font-family:"Source Serif 4";font-style:italic;font-weight:400 '
                      '600;font-display:swap;src:url(source-serif-4-italic-latin-ext.woff2) format("woff2");unicode-range:U+0100-02BA, '
                      'U+02BD-02C5, U+02C7-02CC, U+02CE-02D7, U+02DD-02FF, U+0304, U+0308, U+0329, U+1D00-1DBF, U+1E00-1E9F, U+1EF2-1EFF, '
                      'U+2020, U+20A0-20AB, U+20AD-20C4, U+2113, U+2C60-2C7F, U+A720-A7FF}\n'
                      '@font-face{font-family:"Source Serif 4";font-style:italic;font-weight:400 '
                      '600;font-display:swap;src:url(source-serif-4-italic-latin.woff2) format("woff2");unicode-range:U+0000-00FF, U+0131, '
                      'U+0152-0153, U+02BB-02BC, U+02C6, U+02DA, U+02DC, U+0304, U+0308, U+0329, U+2000-206F, U+20AC, U+2122, U+2191, '
                      'U+2193, U+2212, U+2215, U+FEFF, U+FFFD}\n'
                      '@font-face{font-family:"Source Serif 4";font-style:normal;font-weight:400 '
                      '700;font-display:swap;src:url(source-serif-4-normal-latin-ext.woff2) format("woff2");unicode-range:U+0100-02BA, '
                      'U+02BD-02C5, U+02C7-02CC, U+02CE-02D7, U+02DD-02FF, U+0304, U+0308, U+0329, U+1D00-1DBF, U+1E00-1E9F, U+1EF2-1EFF, '
                      'U+2020, U+20A0-20AB, U+20AD-20C4, U+2113, U+2C60-2C7F, U+A720-A7FF}\n'
                      '@font-face{font-family:"Source Serif 4";font-style:normal;font-weight:400 '
                      '700;font-display:swap;src:url(source-serif-4-normal-latin.woff2) format("woff2");unicode-range:U+0000-00FF, U+0131, '
                      'U+0152-0153, U+02BB-02BC, U+02C6, U+02DA, U+02DC, U+0304, U+0308, U+0329, U+2000-206F, U+20AC, U+2122, U+2191, '
                      'U+2193, U+2212, U+2215, U+FEFF, U+FFFD}\n'
                      '@font-face{font-family:"Caveat";font-style:normal;font-weight:400 '
                      '700;font-display:swap;src:url(caveat-normal-latin-ext.woff2) format("woff2");unicode-range:U+0100-02BA, '
                      'U+02BD-02C5, U+02C7-02CC, U+02CE-02D7, U+02DD-02FF, U+0304, U+0308, U+0329, U+1D00-1DBF, U+1E00-1E9F, U+1EF2-1EFF, '
                      'U+2020, U+20A0-20AB, U+20AD-20C4, U+2113, U+2C60-2C7F, U+A720-A7FF}\n'
                      '@font-face{font-family:"Caveat";font-style:normal;font-weight:400 '
                      '700;font-display:swap;src:url(caveat-normal-latin.woff2) format("woff2");unicode-range:U+0000-00FF, U+0131, '
                      'U+0152-0153, U+02BB-02BC, U+02C6, U+02DA, U+02DC, U+0304, U+0308, U+0329, U+2000-206F, U+20AC, U+2122, U+2191, '
                      'U+2193, U+2212, U+2215, U+FEFF, U+FFFD}\n',
                      '/* Self-hosted web fonts (SIL Open Font License 1.1, see README.md in this folder).\n'
                      "   They are served by this site itself, so a visitor's browser never contacts a font provider.\n"
                      '   Two families only: Lora (headings and quotations) and Manrope (body text and interface). */\n'
                      '@font-face{font-family:"Lora";font-style:normal;font-weight:400 '
                      '700;font-display:swap;src:url(lora-normal-latin-ext.woff) format("woff");unicode-range:U+0100-02BA, U+02BD-02C5, '
                      'U+02C7-02CC, U+02CE-02D7, U+02DD-02FF, U+0304, U+0308, U+0329, U+1D00-1DBF, U+1E00-1E9F, U+1EF2-1EFF, U+2020, '
                      'U+20A0-20AB, U+20AD-20C4, U+2113, U+2C60-2C7F, U+A720-A7FF}\n'
                      '@font-face{font-family:"Lora";font-style:normal;font-weight:400 '
                      '700;font-display:swap;src:url(lora-normal-latin.woff) format("woff");unicode-range:U+0000-00FF, U+0131, '
                      'U+0152-0153, U+02BB-02BC, U+02C6, U+02DA, U+02DC, U+0304, U+0308, U+0329, U+2000-206F, U+20AC, U+2122, U+2191, '
                      'U+2193, U+2212, U+2215, U+FEFF, U+FFFD}\n'
                      '@font-face{font-family:"Lora";font-style:italic;font-weight:400 '
                      '700;font-display:swap;src:url(lora-italic-latin-ext.woff) format("woff");unicode-range:U+0100-02BA, U+02BD-02C5, '
                      'U+02C7-02CC, U+02CE-02D7, U+02DD-02FF, U+0304, U+0308, U+0329, U+1D00-1DBF, U+1E00-1E9F, U+1EF2-1EFF, U+2020, '
                      'U+20A0-20AB, U+20AD-20C4, U+2113, U+2C60-2C7F, U+A720-A7FF}\n'
                      '@font-face{font-family:"Lora";font-style:italic;font-weight:400 '
                      '700;font-display:swap;src:url(lora-italic-latin.woff) format("woff");unicode-range:U+0000-00FF, U+0131, '
                      'U+0152-0153, U+02BB-02BC, U+02C6, U+02DA, U+02DC, U+0304, U+0308, U+0329, U+2000-206F, U+20AC, U+2122, U+2191, '
                      'U+2193, U+2212, U+2215, U+FEFF, U+FFFD}\n'
                      '@font-face{font-family:"Manrope";font-style:normal;font-weight:200 '
                      '800;font-display:swap;src:url(manrope-normal-latin-ext.woff2) format("woff2");unicode-range:U+0100-02BA, '
                      'U+02BD-02C5, U+02C7-02CC, U+02CE-02D7, U+02DD-02FF, U+0304, U+0308, U+0329, U+1D00-1DBF, U+1E00-1E9F, U+1EF2-1EFF, '
                      'U+2020, U+20A0-20AB, U+20AD-20C4, U+2113, U+2C60-2C7F, U+A720-A7FF}\n'
                      '@font-face{font-family:"Manrope";font-style:normal;font-weight:200 '
                      '800;font-display:swap;src:url(manrope-normal-latin.woff2) format("woff2");unicode-range:U+0000-00FF, U+0131, '
                      'U+0152-0153, U+02BB-02BC, U+02C6, U+02DA, U+02DC, U+0304, U+0308, U+0329, U+2000-206F, U+20AC, U+2122, U+2191, '
                      'U+2193, U+2212, U+2215, U+FEFF, U+FFFD}\n'
                      '\n'
                      '/* typography-v1. Это единственное место, где заданы шрифты и размеры. Сайт (templates/index.html), страницы статей '
                      'и редактор текста\n'
                      '   в панели берут значения отсюда, поэтому текст в панели и на сайте выглядит одинаково. Меняйте здесь, а не в '
                      'отдельных правилах. */\n'
                      ':root {\n'
                      '  --font-heading: "Lora", Georgia, "Times New Roman", serif;\n'
                      '  --font-body: "Manrope", system-ui, -apple-system, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif;\n'
                      '  /* телефон (уже 768 px) */\n'
                      '  --fs-h1: 40px;  --fs-h2: 32px;  --fs-h3: 20px;  --fs-h4: 17px;\n'
                      '  --fs-body: 16px;  --fs-small: 14px;  --fs-quote: 22px;\n'
                      '  --fs-nav: 14px;  --fs-button: 14px;  --fs-label: 14px;  --fs-caption: 12px;  --fs-footer: 12px;\n'
                      '  --lh-h1: 1.2;  --lh-h2: 1.3;  --lh-h3: 1.35;  --lh-h4: 1.35;  --lh-body: 1.65;  --lh-quote: 1.5;\n'
                      '  --gap-p: 16px;  --gap-h1: 20px;  --gap-h2: 20px;  --section-pad: 62px;  --measure: 100%;\n'
                      '}\n'
                      '@media (min-width: 768px) {   /* компьютер: между 768 и 1200 px размеры плавно растут, от 1200 px они ровно такие, '
                      'как в таблице */\n'
                      '  :root {\n'
                      '    --fs-h1: clamp(40px, calc(40px + 18 * (100vw - 768px) / 432), 58px);\n'
                      '    --fs-h2: clamp(32px, calc(32px + 10 * (100vw - 768px) / 432), 42px);\n'
                      '    --fs-h3: clamp(20px, calc(20px + 3 * (100vw - 768px) / 432), 23px);\n'
                      '    --fs-h4: 18px;  --fs-body: 17px;  --fs-small: 15px;\n'
                      '    --fs-quote: clamp(22px, calc(22px + 4 * (100vw - 768px) / 432), 26px);\n'
                      '    --fs-caption: 13px;  --fs-footer: 13px;\n'
                      '    --lh-h2: 1.25;  --lh-body: 1.7;\n'
                      '    --gap-p: 20px;  --gap-h1: 24px;  --gap-h2: 24px;  --section-pad: 100px;  --measure: 720px;\n'
                      '  }\n'
                      '}\n')],
 'scripts/build.py': [('\n'
                       "# Fonts are stored on this site (fonts/ is copied to assets/fonts/), so a visitor's browser never contacts a font "
                       'provider.\n'
                       "FONT_CSS = 'assets/fonts/fonts.css'\n"
                       "FONT_PRELOAD = ('inter-normal-latin', 'source-serif-4-normal-latin', 'source-serif-4-italic-latin')   # used above "
                       'the fold\n'
                       '\n',
                       '\n'
                       '# nav-v1: подписи быстрой навигации и кнопки после сессий. Правятся в панели (Тексты → «Меню и кнопки»); эти '
                       'значения нужны, если группа nav пропала из home_en.json.\n'
                       "NAV_DEFAULTS = {'nav.sessions': 'Sessions', 'nav.intro': 'Intuition in sport', 'nav.intuition': 'Intuition "
                       "session', 'nav.reflection': 'Reflection session',\n"
                       "                'nav.story': 'My Story', 'nav.write': 'Write to Me', 'nav.menu': 'Menu', 'nav.cta': 'Arrange an "
                       "introductory conversation'}\n"
                       '# (id раздела, ключ подписи): состав меню. Пункт, чьего раздела нет на странице, не показывается. Sessions '
                       'раскрывается списком из трёх.\n'
                       "NAV_SESSIONS = (('intro', 'nav.intro'), ('sessions', 'nav.intuition'), ('change', 'nav.reflection'))\n"
                       "NAV_LINKS = (('about', 'nav.story'), ('contact', 'nav.write'))\n"
                       "CTA_SECTIONS = ('sessions', 'change')   # после этих разделов стоит кнопка «Arrange an introductory conversation»\n"
                       '\n'
                       "# Fonts are stored on this site (fonts/ is copied to assets/fonts/), so a visitor's browser never contacts a font "
                       'provider.\n'
                       "FONT_CSS = 'assets/fonts/fonts.css'\n"
                       "FONT_PRELOAD = ('manrope-normal-latin.woff2', 'lora-normal-latin.woff', 'lora-italic-latin.woff')   # used above "
                       'the fold (name with extension)\n'
                       '\n'),
                      ('    """Preload hints and the stylesheet of the self-hosted fonts. The hrefs are relative: on pages with <base> '
                       'that tag must come first."""\n'
                       '    hints = \'\'.join(f\'<link rel="preload" href="assets/fonts/{name}.woff2" as="font" type="font/woff2" '
                       "crossorigin>' for name in preload)\n"
                       '    return hints + f\'<link rel="stylesheet" href="{FONT_CSS}">\'\n',
                       '    """Preload hints and the stylesheet of the self-hosted fonts. The hrefs are relative: on pages with <base> '
                       'that tag must come first."""\n'
                       '    hints = \'\'.join(f\'<link rel="preload" href="assets/fonts/{name}" as="font" type="font/{name.rsplit(".", '
                       '1)[1]}" crossorigin>\' for name in preload)\n'
                       '    return hints + f\'<link rel="stylesheet" href="{FONT_CSS}">\'\n'),
                      ('FONT_LINKS = font_links(FONT_PRELOAD)\n'
                       "HOME_FONT_LINKS = font_links(FONT_PRELOAD + ('caveat-normal-latin',))\n"
                       'PROGRESS_JS = '
                       '"<script>(function(){if(window.CSS&&CSS.supports&&CSS.supports(\'animation-timeline\',\'scroll()\')&&!matchMedia(\'(prefers-reduced-motion: '
                       "reduce)').matches)return;var b=document.querySelector('.scroll-progress');function u(){var "
                       'm=document.documentElement.scrollHeight-innerHeight;b.style.setProperty(\'--p\',m>0?Math.min(1,scrollY/m).toFixed(4):0)}addEventListener(\'scroll\',u,{passive:true});u()})()</script>"\n',
                       'FONT_LINKS = font_links(FONT_PRELOAD)\n'
                       'PROGRESS_JS = '
                       '"<script>(function(){if(window.CSS&&CSS.supports&&CSS.supports(\'animation-timeline\',\'scroll()\')&&!matchMedia(\'(prefers-reduced-motion: '
                       "reduce)').matches)return;var b=document.querySelector('.scroll-progress');function u(){var "
                       'm=document.documentElement.scrollHeight-innerHeight;b.style.setProperty(\'--p\',m>0?Math.min(1,scrollY/m).toFixed(4):0)}addEventListener(\'scroll\',u,{passive:true});u()})()</script>"\n'),
                      ("    return str(site.get('brand') or '').strip() or BRAND_DEFAULT\n\n",
                       "    return str(site.get('brand') or '').strip() or BRAND_DEFAULT\n"
                       '\n'
                       '\n'
                       'def brand_short(site):\n'
                       '    """The part of the name before a vertical bar: "Sport Intuitive | Intuition and Self-Discovery for Athletes" '
                       'is shown as "Sport Intuitive" in the menu."""\n'
                       "    return brand_name(site).split('|')[0].strip() or BRAND_DEFAULT\n"
                       '\n'),
                      ('    out += f\'  <meta name="twitter:card" content="{"summary_large_image" if cover else "summary"}">\\n\'\n'
                       "    if copy.get('meta.fullTitle'):\n"
                       '        out += f\'  <meta name="twitter:title" content="{esc(copy["meta.fullTitle"])}">\\n\'\n'
                       "    if copy.get('meta.description'):\n"
                       '        out += f\'  <meta name="twitter:description" content="{esc(copy["meta.description"])}">\\n\'\n'
                       '    if image:\n',
                       '    out += f\'  <meta name="twitter:card" content="{"summary_large_image" if cover else "summary"}">\\n\'\n'
                       "    if copy.get('meta.ogTitle'):\n"
                       '        out += f\'  <meta name="twitter:title" content="{esc(copy["meta.ogTitle"])}">\\n\'\n'
                       "    if copy.get('meta.ogDescription'):\n"
                       '        out += f\'  <meta name="twitter:description" content="{esc(copy["meta.ogDescription"])}">\\n\'\n'
                       '    if image:\n'),
                      ("        title = flat.get('meta.title', '').strip()\n"
                       '        values[lang] = {\n'
                       '            **UI[lang], **flat,\n'
                       "            'brand': brand, 'portraitName': name, 'portraitJob': role,\n"
                       "            'footerName': f'{brand} · {name}' if name else brand,\n"
                       "            'meta.fullTitle': f'{title} — {brand}' if title else brand,\n"
                       '        }\n',
                       "        title = flat.get('meta.title', '').strip()\n"
                       "        full_title = f'{title} — {brand}' if title else brand\n"
                       '        values[lang] = {\n'
                       '            **UI[lang], **NAV_DEFAULTS, **{k: v for k, v in flat.items() if v.strip() or k not in NAV_DEFAULTS},\n'
                       "            'brand': brand, 'portraitName': name, 'portraitJob': role,\n"
                       "            'footerName': f'{brand} · {name}' if name else brand,\n"
                       "            'meta.fullTitle': full_title,\n"
                       '            # seo-v1: заголовок и описание для превью ссылки; пустые поля берут заголовок и описание страницы\n'
                       "            'meta.ogTitle': flat.get('meta.og_title', '').strip() or full_title,\n"
                       "            'meta.ogDescription': flat.get('meta.og_description', '').strip() or flat.get('meta.description', "
                       "'').strip(),\n"
                       '        }\n'),
                      ('\n'
                       'def make_og_cover(site):\n'
                       '    """A 1200x630 JPEG of the first-screen photograph for link previews (social networks do not take WebP). '
                       "Returns its path in the site, or ''.\n",
                       '\n'
                       "def make_og_cover(site, chosen=''):\n"
                       '    """A 1200x630 JPEG of the first-screen photograph for link previews (social networks do not take WebP). '
                       "Returns its path in the site, or ''.\n"),
                      ("    try:\n        rel = photo_path(site.get('portrait'))\n        source = OUT / rel if rel else None\n",
                       '    try:\n'
                       "        rel = photo_path(chosen) if chosen else ''\n"
                       '        if not rel or not (OUT / rel).is_file():\n'
                       "            rel = photo_path(site.get('portrait'))\n"
                       '        source = OUT / rel if rel else None\n'),
                      ("    ('finale', 'Итоговая фраза по центру'),\n"
                       "    ('hand', 'Рукописная строка по центру'),\n"
                       ')\n'
                       "ASIDE_LOOKS = (('quiet', 'Тихая: обычным шрифтом, без рамки'), ('closing', 'Заключительная: узкая колонка, много "
                       "воздуха (для конца страницы)'), ('hand', 'Рукописью (Caveat), без плашки'), ('panel', 'На плашке (цвет и шрифт "
                       "выбираются; можно с фото за текстом)'))\n"
                       "QUOTE_SIZES = (('auto', 'Автоматически (длинные фразы мельче)'), ('large', 'Крупно'), ('small', 'Помельче'))\n"
                       "PHOTO_PLACES = (('inline', 'В тексте'), ('side', 'Сбоку, в боковой колонке'))\n",
                       "    ('finale', 'Итоговая фраза по центру'),\n"
                       ')\n'
                       "ASIDE_LOOKS = (('quiet', 'Тихая: без рамки'), ('closing', 'Заключительная: узкая колонка, много воздуха (для конца "
                       "страницы)'), ('panel', 'На плашке (можно с фото за текстом)'))\n"
                       "PHOTO_PLACES = (('inline', 'В тексте'), ('side', 'Сбоку, в боковой колонке'))\n"),
                      ("               ('sand', 'Светлая, песочная'), ('mist', 'Светлая, голубая'))\n"
                       "ASIDE_FACES = (('book', 'Книжный: прямой шрифт с засечками'), ('bold', 'Жирный'), ('caps', 'Заглавными'), ('sans', "
                       "'Прямой, без засечек'))\n"
                       "BAND_BLURS = (('none', 'Без размытия'), ('soft', 'Лёгкое'), ('medium', 'Сильнее'))\n",
                       "               ('sand', 'Светлая, песочная'), ('mist', 'Светлая, голубая'))\n"
                       "ASIDE_PLACES = (('bottom', 'Внизу'), ('middle', 'По центру'), ('top', 'Вверху'))   # где стоит текст на плашке с "
                       'фото\n'
                       "ASIDE_INKS = (('light', 'Светлый (для тёмных фото)'), ('dark', 'Тёмный (для светлых фото)'))\n"
                       '# Старые значения, которых больше нет: рукописный вид и прежний выбор «вид» понимаются как ближайший из '
                       'оставшихся, без предупреждения.\n'
                       "LEGACY_LOOKS = {'text': {'hand': 'finale'}, 'aside': {'hand': 'quiet'}}\n"
                       "BAND_BLURS = (('none', 'Без размытия'), ('soft', 'Лёгкое'), ('medium', 'Сильнее'))\n"),
                      ("FINAL_POSITIONS = (('after', 'После шести тем'), ('before', 'Перед шестью темами'))\n"
                       "HERO_FONTS = (('serif', 'Книжный (как сейчас)'), ('sans', 'Без засечек'), ('bold', 'Жирный'), ('caps', "
                       "'Заглавными'))\n"
                       "HERO_SIZES = (('small', 'Помельче'), ('normal', 'Как сейчас'), ('large', 'Крупнее'))\n"
                       "PHONE_HEROES = (('side', 'Рядом с текстом, узкая полоса (как сейчас)'), ('top', 'Сверху на всю ширину, текст под "
                       "фото'))\n",
                       "FINAL_POSITIONS = (('after', 'После шести тем'), ('before', 'Перед шестью темами'))\n"
                       "PHONE_HEROES = (('side', 'Рядом с текстом, узкая полоса (как сейчас)'), ('top', 'Сверху на всю ширину, текст под "
                       "фото'))\n"),
                      ("SLOT_OPTIONS = [['', '— нет —']] + [[n, f'Фото {n}'] for n in PLACE_SLOTS]\n"
                       '# block-layout-v1: ширина, положение и выравнивание блоков «Текст» и «Цитата». Выбираются в панели; «auto» значит '
                       '«как задано разделом».\n'
                       "BLOCK_WIDTHS = (('auto', 'По умолчанию (как у раздела)'), ('narrow', 'Узкая: около трети экрана'), ('medium', "
                       "'Средняя: около 40% экрана'),\n"
                       "                ('wide', 'Широкая: около половины экрана'), ('full', 'На всю колонку раздела'))\n"
                       "BLOCK_POSITIONS = (('auto', 'По умолчанию'), ('left', 'У левого края колонки'), ('center', 'По центру колонки'), "
                       "('right', 'У правого края колонки'))\n"
                       "BLOCK_ALIGNS = (('auto', 'По умолчанию'), ('left', 'По левому краю'), ('center', 'По центру'), ('right', 'По "
                       "правому краю'))\n"
                       '# text-styles-v1: готовые стили абзацев. «auto» = как задано разделом; 1–4 = один и тот же вид в любом разделе.\n'
                       "BLOCK_STYLES = (('auto', 'По умолчанию (как задано разделом)'),\n"
                       "                ('1', 'Стиль 1: основной текст (как в большей части сайта)'),\n"
                       "                ('2', 'Стиль 2: книжный (с засечками, крупнее и ярче)'),\n"
                       "                ('3', 'Стиль 3: акцентная цитата (с засечками, цветная)'),\n"
                       "                ('4', 'Стиль 4: тихая заметка (мелкий, приглушённый)'))\n"
                       "BLOCK_LAYOUT_ATTRS = (('style', 'data-st', BLOCK_STYLES), ('width', 'data-w', BLOCK_WIDTHS), ('position', "
                       "'data-pos', BLOCK_POSITIONS), ('align', 'data-al', BLOCK_ALIGNS))\n"
                       'BLOCK_LAYOUT_FIELDS = [\n'
                       "    {'name': 'style', 'label': 'Стиль абзацев', 'type': 'select', 'options': _opts(BLOCK_STYLES), 'default': "
                       "'auto',\n"
                       "     'hint': 'Готовые варианты. «Стиль 1» это основной текст сайта: выберите его, чтобы блок не выделялся среди "
                       "остального текста.'},\n"
                       "    {'name': 'width', 'label': 'Ширина блока', 'type': 'select', 'options': _opts(BLOCK_WIDTHS), 'default': "
                       "'auto',\n"
                       "     'hint': 'Размеры указаны для компьютера; на телефоне блок всегда на всю ширину экрана.'},\n"
                       "    {'name': 'position', 'label': 'Где стоит блок в колонке раздела', 'type': 'select', 'options': "
                       "_opts(BLOCK_POSITIONS), 'default': 'auto',\n"
                       "     'hint': 'Заметно, когда блок уже колонки раздела: сначала выберите ширину.'},\n"
                       "    {'name': 'align', 'label': 'Выравнивание текста', 'type': 'select', 'options': _opts(BLOCK_ALIGNS), 'default': "
                       "'auto'},\n"
                       ']\n'
                       'BLOCK_TYPES = {\n',
                       "SLOT_OPTIONS = [['', '— нет —']] + [[n, f'Фото {n}'] for n in PLACE_SLOTS]\n"
                       "# Поля с 'advanced': True в панели лежат в свёрнутой строке «Дополнительно», чтобы карточка блока оставалась "
                       'короткой.\n'
                       'BLOCK_TYPES = {\n'),
                      ("        'label': 'Текст', 'add': 'Текст',\n"
                       "        'hint': 'Абзацы разделяйте пустой строкой. Подзаголовок необязателен.',\n"
                       "        'fields': [\n",
                       "        'label': 'Текст', 'add': 'Текст',\n"
                       "        'hint': 'Абзацы разделяйте пустой строкой. Подзаголовок необязателен. Шрифты и размеры заданы на сайте "
                       "одни для всех блоков и здесь не выбираются.',\n"
                       "        'fields': [\n"),
                      ("            {'name': 'body', 'label': 'Текст', 'type': 'text', 'rich': 'full'},\n"
                       "            {'name': 'note', 'label': 'Мелкая приписка под текстом (необязательно)', 'type': 'text', 'rich': "
                       "'inline'},\n"
                       "            {'name': 'look', 'label': 'Оформление', 'type': 'select', 'options': _opts(TEXT_LOOKS), 'default': "
                       "'plain'},\n"
                       '        ] + BLOCK_LAYOUT_FIELDS,\n'
                       '    },\n',
                       "            {'name': 'body', 'label': 'Текст', 'type': 'text', 'rich': 'full'},\n"
                       "            {'name': 'note', 'label': 'Мелкая приписка под текстом (необязательно)', 'type': 'text', 'rich': "
                       "'inline', 'advanced': True},\n"
                       "            {'name': 'look', 'label': 'Оформление', 'type': 'select', 'options': _opts(TEXT_LOOKS), 'default': "
                       "'plain', 'advanced': True},\n"
                       '        ],\n'
                       '    },\n'),
                      ("        'label': 'Цитата', 'add': 'Цитата',\n"
                       "        'hint': 'Выделенная мысль внутри текста: крупнее, цветом, без курсива и без линии, без отступа слева. "
                       "Подпись: начните новую строку с тире. Для отдельного высказывания лучше блок «Фраза».',\n"
                       "        'fields': [\n"
                       "            {'name': 'text', 'label': 'Цитата', 'type': 'text', 'rich': 'inline'},\n"
                       "            {'name': 'size', 'label': 'Размер', 'type': 'select', 'options': _opts(QUOTE_SIZES), 'default': "
                       "'auto'},\n"
                       '        ] + BLOCK_LAYOUT_FIELDS,\n'
                       '    },\n',
                       "        'label': 'Цитата', 'add': 'Цитата',\n"
                       "        'hint': 'Выделенная мысль внутри текста (Lora, курсив). Подпись: начните новую строку с тире. Для "
                       "отдельного высказывания лучше блок «Фраза».',\n"
                       "        'fields': [\n"
                       "            {'name': 'text', 'label': 'Цитата', 'type': 'text', 'rich': 'inline'},\n"
                       '        ],\n'
                       '    },\n'),
                      ("        'label': 'Фраза', 'add': 'Фраза',\n"
                       "        'hint': 'Отдельное высказывание. «Тихая» по умолчанию, рукописью (Caveat) только когда это уместно. В "
                       'разделе с боковой колонкой стоит сбоку, в остальных прямо в тексте. Перенос строки здесь это перенос строки во '
                       'фразе. Подпись: начните новую строку с тире («— Рик Рубин, The Creative Act»), и она встанет мельче и отдельной '
                       "строкой.',\n"
                       "        'fields': [\n",
                       "        'label': 'Фраза', 'add': 'Фраза',\n"
                       "        'hint': 'Отдельное высказывание (Lora, курсив). В разделе с боковой колонкой все «Фразы» стоят сбоку, а в "
                       'остальных прямо в тексте. Перенос строки здесь это перенос строки во фразе. Подпись: начните новую строку с тире '
                       "(«— Рик Рубин, The Creative Act»), и она встанет мельче и отдельной строкой.',\n"
                       "        'fields': [\n"),
                      ("            {'name': 'photo', 'label': 'Фото за фразой (необязательно)', 'type': 'photo', 'default': '', 'showIf': "
                       "{'look': ['panel']}},\n"
                       "            {'name': 'tint', 'label': 'Цвет плашки (когда за фразой нет фото)', 'type': 'select', 'options': "
                       "_opts(ASIDE_TINTS), 'default': 'auto', 'showIf': {'look': ['panel']}},\n"
                       "            {'name': 'face', 'label': 'Шрифт фразы', 'type': 'select', 'options': _opts(ASIDE_FACES), 'default': "
                       "'book', 'showIf': {'look': ['panel', 'quiet', 'closing']}},\n"
                       '        ],\n',
                       "            {'name': 'photo', 'label': 'Фото за фразой (необязательно)', 'type': 'photo', 'default': '', 'showIf': "
                       "{'look': ['panel']}},\n"
                       "            {'name': 'tint', 'label': 'Цвет плашки', 'type': 'select', 'options': _opts(ASIDE_TINTS), 'default': "
                       "'auto', 'showIf': {'look': ['panel'], 'photo': ['']}},\n"
                       "            {'name': 'pos', 'label': 'Где стоит текст на фото', 'type': 'select', 'options': _opts(ASIDE_PLACES), "
                       "'default': 'bottom', 'showIf': {'look': ['panel'], 'photo': ['*']}},\n"
                       "            {'name': 'ink', 'label': 'Цвет текста на фото', 'type': 'select', 'options': _opts(ASIDE_INKS), "
                       "'default': 'light', 'showIf': {'look': ['panel'], 'photo': ['*']}},\n"
                       '        ],\n'),
                      ("        value = '' if value is None else str(value)\n        if field['type'] == 'photo':\n",
                       "        value = '' if value is None else str(value)\n"
                       "        if field['name'] == 'look':\n"
                       '            value = LEGACY_LOOKS.get(kind, {}).get(value, value)\n'
                       "        if field['type'] == 'photo':\n"),
                      ('# Only the names below exist: no free CSS, no HTML. Anything else stays plain text, so a text can never break the '
                       'page.\n'
                       "RICH_SIZES = (('sm', 'Мелкий', '.85em'), ('lg', 'Крупный', '1.3em'), ('xl', 'Очень крупный', '1.7em'), ('xxl', "
                       "'Огромный', '2.2em'))\n"
                       "RICH_COLORS = (('blue', 'Синий', '#245f9c', '#8dbdf0'), ('green', 'Зелёный', '#1f7a67', '#6fd2b8'), ('gold', "
                       "'Золотой', '#8a5d00', '#f2c85b'),\n"
                       "               ('rose', 'Терракотовый', '#b4533c', '#f0a08a'), ('plum', 'Сливовый', '#7a4a8c', '#c9a3e0'), "
                       "('gray', 'Серый', '#5d6b78', '#b4c2cf'))\n"
                       "RICH_FONTS = (('base', 'Как обычный текст (Inter)', 'var(--sans)', ''), ('serif', 'Книжный (Source Serif)', "
                       "'var(--serif)', ''),\n"
                       "              ('hand', 'Рукописный (Caveat)', 'var(--hand)', ''),\n"
                       '              (\'lora\', \'Lora\', \'"Lora",Georgia,serif\', \'Lora\'), (\'playfair\', \'Playfair Display\', '
                       '\'"Playfair Display",Georgia,serif\', \'Playfair Display\'),\n'
                       '              (\'merriweather\', \'Merriweather\', \'"Merriweather",Georgia,serif\', \'Merriweather\'),\n'
                       '              (\'montserrat\', \'Montserrat\', \'"Montserrat",Arial,sans-serif\', \'Montserrat\'), (\'opensans\', '
                       '\'Open Sans\', \'"Open Sans",Arial,sans-serif\', \'Open Sans\'),\n'
                       '              (\'roboto\', \'Roboto\', \'"Roboto",Arial,sans-serif\', \'Roboto\'), (\'raleway\', \'Raleway\', '
                       '\'"Raleway",Arial,sans-serif\', \'Raleway\'),\n'
                       '              (\'nunito\', \'Nunito\', \'"Nunito",Arial,sans-serif\', \'Nunito\'))\n'
                       "RICH_ALIGNS = ('left', 'center', 'right')\n"
                       "RICH_INDENTS = ('1', '2', '3')\n"
                       "RICH_VALUES = {'size': {k for k, *_ in RICH_SIZES}, 'color': {k for k, *_ in RICH_COLORS}, 'font': {k for k, *_ in "
                       'RICH_FONTS}}\n'
                       "RICH_TOKEN = re.compile(r'\\\\\\[|\\[(/?)(b|i|size|color|font)(?:=([a-z0-9]+))?\\]')\n",
                       '# Only the names below exist: no free CSS, no HTML. Anything else stays plain text, so a text can never break the '
                       'page.\n'
                       "RICH_COLORS = (('dark', 'Тёмный', '#10243a', '#10243a'), ('light', 'Светлый', '#f1f6fb', '#f1f6fb'), ('accent', "
                       "'Акцентный (синий)', '#245f9c', '#8dbdf0'))\n"
                       '# typography-v1: размеры и шрифты внутри текста больше не выбираются (их задаёт fonts/fonts.css). Старые метки из '
                       'прежних текстов\n'
                       '# не показываются на сайте буквами: они молча пропускаются. Прежние цвета: синий и зелёный стали акцентным, '
                       'остальные пропускаются.\n'
                       "RICH_LEGACY = {'size': {'sm', 'lg', 'xl', 'xxl'},\n"
                       "               'font': {'base', 'serif', 'hand', 'lora', 'playfair', 'merriweather', 'montserrat', 'opensans', "
                       "'roboto', 'raleway', 'nunito'},\n"
                       "               'color': {'gold', 'rose', 'plum', 'gray'}}\n"
                       "RICH_LEGACY_COLORS = {'blue': 'accent', 'green': 'accent'}\n"
                       "RICH_ALIGNS = ('left', 'center', 'right', 'justify')\n"
                       "RICH_INDENTS = ('1', '2', '3')\n"
                       "RICH_VALUES = {'color': {k for k, *_ in RICH_COLORS}}\n"
                       "RICH_TOKEN = re.compile(r'\\\\\\[|\\[(/?)(b|i|size|color|font)(?:=([a-z0-9]+))?\\]')\n"),
                      ("RICH_SITE_SCOPE = ':is(.b,.qa-a)'\n"
                       "GOOGLE_FONT_AGENT = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 "
                       "Safari/537.36'\n"
                       "GOOGLE_FONT_SUBSETS = ('latin', 'latin-ext')\n"
                       '\n',
                       "RICH_SITE_SCOPE = ':is(.b,.qa-a)'\n\n"),
                      ('def _rich_class(tag, value):\n'
                       '    """The CSS class of one opening mark, or \'\' when the mark is not one of ours (it is then shown as plain '
                       'text)."""\n'
                       "    if tag in ('b', 'i'):\n"
                       "        return f'rc-{tag}' if value is None else ''\n"
                       "    return f'rc-{tag[0]}-{value}' if value in RICH_VALUES[tag] else ''\n"
                       '\n',
                       'def _rich_class(tag, value):\n'
                       '    """The CSS class of one opening mark; None for an old mark that is skipped silently; \'\' when the mark is not '
                       'one of ours (it is then shown as plain text)."""\n'
                       "    if tag in ('b', 'i'):\n"
                       "        return f'rc-{tag}' if value is None else ''\n"
                       '    if value is None:\n'
                       "        return ''\n"
                       "    if tag == 'color':\n"
                       '        value = RICH_LEGACY_COLORS.get(value, value)\n'
                       "        if value in RICH_VALUES['color']:\n"
                       "            return f'rc-c-{value}'\n"
                       "    return None if value in RICH_LEGACY.get(tag, ()) else ''\n"
                       '\n'),
                      ("                item = stack.pop()\n                out.append('</span>')\n                if item[0] == tag:\n",
                       '                item = stack.pop()\n'
                       '                if item[1]:\n'
                       "                    out.append('</span>')\n"
                       '                if item[0] == tag:\n'),
                      ('                stack.append(item)\n'
                       '                out.append(f\'<span class="rc {item[1]}">\')\n'
                       '        else:\n'
                       '            cls = _rich_class(tag, value)\n'
                       '            if not cls:\n'
                       '                out.append(esc(m.group(0)))\n',
                       '                stack.append(item)\n'
                       '                if item[1]:\n'
                       '                    out.append(f\'<span class="rc {item[1]}">\')\n'
                       '        else:\n'
                       '            cls = _rich_class(tag, value)\n'
                       "            if cls == '':\n"
                       '                out.append(esc(m.group(0)))\n'),
                      ('            stack.append((tag, cls))\n'
                       '            out.append(f\'<span class="rc {cls}">\')\n'
                       '    out.append(esc(text[pos:]))\n'
                       "    out.extend('</span>' for _ in stack)\n"
                       "    return ''.join(out)\n",
                       '            stack.append((tag, cls))\n'
                       '            if cls:\n'
                       '                out.append(f\'<span class="rc {cls}">\')\n'
                       '    out.append(esc(text[pos:]))\n'
                       "    out.extend('</span>' for _, cls in stack if cls)\n"
                       "    return ''.join(out)\n"),
                      ("             f'{scope} .rc-b {{ font-weight:700; }}', f'{scope} .rc-i {{ font-style:italic; }}']\n"
                       "    rules += [f'{scope} .rc-s-{key} {{ font-size:{size}; line-height:1.25; }}' for key, _, size in RICH_SIZES]\n"
                       "    rules += [f'{scope} .rc-c-{key} {{ color:var(--rc-{key}); }}' for key, *_ in RICH_COLORS]\n"
                       "    rules += [f'{scope} .rc-f-{key} {{ font-family:{stack}; }}' for key, _, stack, _g in RICH_FONTS]\n"
                       "    rules += [f'{scope} p.rc-a-center {{ text-align:center; margin-inline:auto; }}', f'{scope} p.rc-a-right {{ "
                       "text-align:right; margin-left:auto; }}']\n"
                       "    rules += [f'{scope} p.rc-in-{n} {{ padding-left:{n * 1.5:g}em; }}' for n in (1, 2, 3)]\n",
                       "             f'{scope} .rc-b {{ font-weight:700; }}', f'{scope} .rc-i {{ font-style:italic; }}']\n"
                       "    rules += [f'{scope} .rc-c-{key} {{ color:var(--rc-{key}); }}' for key, *_ in RICH_COLORS]\n"
                       "    rules += [f'{scope} p.rc-a-center {{ text-align:center; margin-inline:auto; }}', f'{scope} p.rc-a-right {{ "
                       "text-align:right; margin-left:auto; }}',\n"
                       "              f'{scope} p.rc-a-justify {{ text-align:justify; hyphens:auto; -webkit-hyphens:auto; }}']\n"
                       "    rules += [f'{scope} p.rc-in-{n} {{ padding-left:{n * 1.5:g}em; }}' for n in (1, 2, 3)]\n"),
                      ('    """What the dashboard\'s editor needs: the same names and styles as the site (one source of truth)."""\n'
                       "    return {'sizes': [[k, label] for k, label, _ in RICH_SIZES], 'colors': [[k, label, light, dark] for k, label, "
                       'light, dark in RICH_COLORS],\n'
                       "            'fonts': [[k, label, stack, google] for k, label, stack, google in RICH_FONTS],\n"
                       "            'css': rich_css('.rt-surface'), 'vars': rich_vars('.rt-surface', '.rt-surface.dark')}\n"
                       '\n'
                       '\n'
                       'def http_get(url):\n'
                       '    """One download (replaced by the tests). Raises on any failure."""\n'
                       '    import urllib.request\n'
                       "    request = urllib.request.Request(url, headers={'User-Agent': GOOGLE_FONT_AGENT})\n"
                       '    with urllib.request.urlopen(request, timeout=25) as response:\n'
                       '        return response.read()\n'
                       '\n'
                       '\n'
                       'def google_font_css(family):\n'
                       '    """The stylesheet Google serves for one family (variable weights; with italics when the family has them)."""\n'
                       "    name = family.replace(' ', '+')\n"
                       '    last = None\n'
                       "    for axes in (':ital,wght@0,400..700;1,400..700', ':wght@400..700', ''):\n"
                       '        try:\n'
                       '            return '
                       "http_get(f'https://fonts.googleapis.com/css2?family={name}{axes}&display=swap').decode('utf-8')\n"
                       '        except Exception as exc:   # a family without italics answers 400: the next form is tried\n'
                       '            last = exc\n'
                       '    raise last\n'
                       '\n'
                       '\n'
                       'def build_rich_fonts(used):\n'
                       '    """Fonts chosen in the texts are downloaded once at build time and stored on the site: visitors never contact '
                       'Google.\n'
                       "    Returns the stylesheet text ('' when nothing is used or nothing could be downloaded; the text then falls back "
                       'to a similar system font)."""\n'
                       '    wanted = [f for f in RICH_FONTS if f[0] in used and f[3]]\n'
                       '    if not wanted:\n'
                       "        return ''\n"
                       "    folder = OUT / 'assets/fonts/rich'\n"
                       '    css_parts = []\n'
                       '    for key, _label, _stack, family in wanted:\n'
                       '        try:\n'
                       '            source = google_font_css(family)\n'
                       "            faces = re.findall(r'/\\*\\s*([\\w-]+)\\s*\\*/\\s*(@font-face\\s*\\{[^}]*\\})', source)\n"
                       '            got = 0\n'
                       '            for subset, face in faces:\n'
                       '                if subset not in GOOGLE_FONT_SUBSETS:\n'
                       '                    continue\n'
                       "                url = re.search(r'url\\((https://fonts\\.gstatic\\.com/[^)\\s]+\\.woff2)\\)', face)\n"
                       '                if not url:\n'
                       '                    continue\n'
                       "                style = (re.search(r'font-style:\\s*(\\w+)', face) or [None, 'normal'])[1]\n"
                       "                weight = (re.search(r'font-weight:\\s*([\\d ]+)', face) or [None, '400'])[1].strip()\n"
                       "                span = re.search(r'unicode-range:\\s*([^;]+);', face)\n"
                       '                folder.mkdir(parents=True, exist_ok=True)\n'
                       "                name = f'{key}-{style}-{subset}.woff2'\n"
                       '                (folder / name).write_bytes(http_get(url.group(1)))\n'
                       '                css_parts.append(f\'@font-face {{ font-family:"{family}"; font-style:{style}; '
                       'font-weight:{weight}; font-display:swap; src:url(rich/{name}) format("woff2");\'\n'
                       "                                 + (f' unicode-range:{span.group(1).strip()};' if span else '') + ' }')\n"
                       '                got += 1\n'
                       '            if not got:\n'
                       "                raise ValueError('no usable font files in the answer')\n"
                       '        except Exception as exc:\n'
                       "            _warn(f'font {family} could not be downloaded ({exc}); the text uses a similar system font instead')\n"
                       '    if not css_parts:\n'
                       "        return ''\n"
                       "    (OUT / 'assets/fonts').mkdir(parents=True, exist_ok=True)\n"
                       "    (OUT / 'assets/fonts/rich-fonts.css').write_text('\\n'.join(css_parts) + '\\n', encoding='utf-8')\n"
                       '    return \'<link rel="stylesheet" href="assets/fonts/rich-fonts.css">\'\n'
                       '\n'
                       '\n'
                       'def rich_fonts_link(rendered_html):\n'
                       '    """Called with the page\'s HTML before the style rules of the marks are added to it."""\n'
                       '    return build_rich_fonts(set(re.findall(r\'class="rc rc-f-([a-z0-9]+)"\', rendered_html)))\n'
                       '\n',
                       '    """What the dashboard\'s editor needs: the same names and styles as the site (one source of truth)."""\n'
                       "    return {'colors': [[k, label, light, dark] for k, label, light, dark in RICH_COLORS], 'aligns': "
                       'list(RICH_ALIGNS),\n'
                       "            'legacy': {'colors': RICH_LEGACY_COLORS, 'dropped': {k: sorted(v) for k, v in RICH_LEGACY.items()}},\n"
                       "            'css': rich_css('.rt-surface'), 'vars': rich_vars('.rt-surface', '.rt-surface.dark')}\n"
                       '\n'),
                      ('        self.site, self.ready, self.cache = site, ready, {}\n\n',
                       '        self.site, self.ready, self.cache = site, ready, {}\n'
                       "        self.cta_href, self.cta_label = '', ''   # nav-v1: the button that closes a session section (set by "
                       'build_home)\n'
                       '\n'),
                      ('\n'
                       'def layout_attrs(block):\n'
                       '    """block-layout-v1: ширина, положение и выравнивание, выбранные для блока «Текст» или «Цитата», как атрибуты '
                       'data-* (правила в templates/index.html). Без выбора ничего не пишется."""\n'
                       "    out = ''\n"
                       "    if block['type'] in ('text', 'quote'):\n"
                       '        for key, attr, options in BLOCK_LAYOUT_ATTRS:\n'
                       "            value = block.get(key, 'auto')\n"
                       "            if value not in ('', 'auto') and value in [o[0] for o in options]:\n"
                       '                out += f\' {attr}="{value}"\'\n'
                       '    return out\n'
                       '\n'
                       '\n'
                       'def render_block(block, label, ctx, in_rail):\n',
                       '\ndef render_block(block, label, ctx, in_rail):\n'),
                      ("        return ''\n"
                       '    kind, number = block[\'type\'], f\'data-blk="{label}"\' + layout_attrs(block)\n'
                       "    if kind == 'text':\n",
                       '        return \'\'\n    kind, number = block[\'type\'], f\'data-blk="{label}"\'\n    if kind == \'text\':\n'),
                      ('                    f\'{heading}{para_html(block["body"])}</div>\')\n'
                       "        if look == 'hand':\n"
                       '            return (f\'<div class="b b-hand finale finale-hand" {number}><span class="finale-line" '
                       'aria-hidden="true"></span>\'\n'
                       '                    f\'<p class="finale-note">{rich_inline(strip_directives(block["body"]).strip())}</p></div>\')\n'
                       "        classes = 'b b-text' + (' has-h' if heading else '') + (' b-dropcap' if look == 'dropcap' else '')\n",
                       '                    f\'{heading}{para_html(block["body"])}</div>\')\n'
                       "        classes = 'b b-text' + (' has-h' if heading else '') + (' b-dropcap' if look == 'dropcap' else '')\n"),
                      ("        text = block['text'].strip()\n"
                       "        small = block['size'] == 'small' or (block['size'] == 'auto' and len(rich_plain(split_signature(text)[0])) "
                       '> 70)\n'
                       '        return f\'<blockquote class="b b-quote pull{" pull-long" if small else ""}" '
                       "{number}>{quote_inner(text)}</blockquote>'\n"
                       "    if kind == 'aside':\n"
                       "        text = block['text'].strip()\n"
                       '        face = f\' data-face="{block["face"]}"\' if block[\'face\'] not in (\'\', \'book\') else \'\'\n'
                       "        if block['look'] == 'closing':\n"
                       '            return f\'<div class="b b-aside aside-closing" {number}{face}><p '
                       'class="statement">{quote_inner(text)}</p></div>\'\n'
                       "        if block['look'] == 'quiet':\n"
                       '            return f\'<div class="b b-aside aside-quiet" {number}{face}><p '
                       'class="statement">{quote_inner(text)}</p></div>\'\n'
                       "        if block['look'] == 'hand':\n"
                       '            return f\'<div class="b b-aside aside-hand" {number}><blockquote '
                       'class="quote-text">{quote_inner(text)}</blockquote></div>\'\n'
                       "        figure = ctx.photo(block['photo'], '', '(max-width:900px) 100vw, 600px', bg=True) if block['photo'] else "
                       "''\n"
                       '        tint = f\' data-tint="{block["tint"]}"\' if block[\'tint\'] not in (\'\', \'auto\') and not figure else '
                       "''\n"
                       '        return f\'<div class="b b-aside quote-panel" {number}{face}{tint}>{figure}<blockquote '
                       'class="quote-text">{quote_inner(text)}</blockquote></div>\'\n'
                       "    if kind == 'photos':\n",
                       "        text = block['text'].strip()\n"
                       '        return f\'<blockquote class="b b-quote pull" {number}>{quote_inner(text)}</blockquote>\'\n'
                       "    if kind == 'aside':\n"
                       "        text = block['text'].strip()\n"
                       "        if block['look'] == 'closing':\n"
                       '            return f\'<div class="b b-aside aside-closing" {number}><p '
                       'class="statement">{quote_inner(text)}</p></div>\'\n'
                       "        if block['look'] == 'quiet':\n"
                       '            return f\'<div class="b b-aside aside-quiet" {number}><p '
                       'class="statement">{quote_inner(text)}</p></div>\'\n'
                       "        figure = ctx.photo(block['photo'], '', '(max-width:900px) 100vw, 600px', bg=True) if block['photo'] else "
                       "''\n"
                       '        tint = f\' data-tint="{block["tint"]}"\' if block[\'tint\'] not in (\'\', \'auto\') and not figure else '
                       "''\n"
                       '        # a plate with a photograph: where the words stand (top, middle, bottom) and their colour (light or dark), '
                       'both chosen in the dashboard\n'
                       '        on_photo = (f\' data-at="{block["pos"]}"\' if block[\'pos\'] in (\'top\', \'middle\') else \'\') + (\' '
                       'data-ink="dark"\' if block[\'ink\'] == \'dark\' else \'\') if figure else \'\'\n'
                       '        return f\'<div class="b b-aside quote-panel" {number}{tint}{on_photo}>{figure}<blockquote '
                       'class="quote-text">{quote_inner(text)}</blockquote></div>\'\n'
                       "    if kind == 'photos':\n"),
                      ('        segments.insert(0, f\'<div class="sec-grid"><div class="rail">{rail_html}</div></div>\')\n'
                       "    title = section['title'].strip()\n",
                       '        segments.insert(0, f\'<div class="sec-grid"><div class="rail">{rail_html}</div></div>\')\n'
                       "    if section['id'] in CTA_SECTIONS and ctx.cta_href and ctx.cta_label.strip():\n"
                       '        # nav-v1: after the description of a session, before the wide photographs that only lead into the next '
                       'section\n'
                       '        cta = (f\'<div class="sec-cta" data-cta="{section["id"]}"><a class="button button-primary" '
                       'href="{esc(ctx.cta_href)}">{esc(ctx.cta_label.strip())}</a></div>\')\n'
                       '        at = len(segments)\n'
                       '        while at > 0 and \'class="b b-band\' in segments[at - 1]:\n'
                       '            at -= 1\n'
                       '        segments.insert(at, cta)\n'
                       "    title = section['title'].strip()\n"),
                      ("    return replace_required(template, '<!--@@SECTIONS@@-->', '\\n\\n'.join(parts), 'sections marker'), tone\n\n",
                       "    return replace_required(template, '<!--@@SECTIONS@@-->', '\\n\\n'.join(parts), 'sections marker'), tone\n"
                       '\n'
                       '\n'
                       'def nav_html(page, copy, site):\n'
                       '    """Quick navigation at the top of the first screen (nav-v1): the name, Sessions with its three sections, My '
                       'Story, Write to Me.\n'
                       '    An item whose section is not on the page (deleted, empty, form switched off) is left out; no sections, no '
                       'navigation."""\n'
                       '    present = set(re.findall(r\'<section\\b[^>]*\\bid="([a-z0-9-]+)"\', page))\n'
                       "    label = lambda key: esc(copy.get(key, NAV_DEFAULTS.get(key, '')))\n"
                       '    sessions = [(sid, key) for sid, key in NAV_SESSIONS if sid in present]\n'
                       '    links = [(sid, key) for sid, key in NAV_LINKS if sid in present]\n'
                       "    items = ''\n"
                       '    if sessions:\n'
                       '        items += (\'<li class="has-sub"><button class="nav-link nav-sub-btn" type="button" aria-expanded="false" '
                       'aria-haspopup="true" aria-controls="nav-sub">\'\n'
                       '                  f\'{label("nav.sessions")}</button><ul class="nav-sub" id="nav-sub">\'\n'
                       '                  + \'\'.join(f\'<li><a href="#{sid}">{label(key)}</a></li>\' for sid, key in sessions) + '
                       "'</ul></li>')\n"
                       '    items += \'\'.join(f\'<li><a class="nav-link" href="#{sid}">{label(key)}</a></li>\' for sid, key in links)\n'
                       '    menu = (f\'<button class="nav-toggle" type="button" aria-expanded="false" '
                       'aria-controls="site-nav">{label("nav.menu")}</button>\'\n'
                       '            f\'<nav class="site-nav" id="site-nav" aria-label="Main"><ul>{items}</ul></nav>\') if items else \'\'\n'
                       '    return f\'<header class="hero-nav"><a class="nav-brand" '
                       'href="#top">{esc(brand_short(site))}</a>{menu}</header>\'\n'
                       '\n'),
                      ('def hero_settings(template, site):\n'
                       '    """Font, size and phone layout of the first screen: written as data attributes, and only when they differ from '
                       'the default."""\n'
                       "    attrs = ''\n"
                       "    for key, choices, default, name in (('hero_font', HERO_FONTS, 'serif', 'font'), ('hero_size', HERO_SIZES, "
                       "'normal', 'size'), ('hero_phone', PHONE_HEROES, 'side', 'phone')):\n"
                       '        value = str(site.get(key) or default)\n'
                       '        if value not in dict(choices):\n'
                       '            value = default\n'
                       '        if value != default:\n'
                       '            attrs += f\' data-{name}="{value}"\'\n'
                       '    if not attrs:\n'
                       '        return template\n'
                       '    return replace_required(template, \'<section class="band band-deep hero" id="hero">\', f\'<section class="band '
                       'band-deep hero" id="hero"{attrs}>\', \'hero section\')\n',
                       'def hero_settings(template, site):\n'
                       '    """The phone layout of the first screen: written as a data attribute, and only when it differs from the '
                       'default.\n'
                       '    (Font and size of the quotation are no longer chosen: typography-v1 sets them for the whole site.)"""\n'
                       "    value = str(site.get('hero_phone') or 'side')\n"
                       '    if value not in dict(PHONE_HEROES):\n'
                       "        value = 'side'\n"
                       "    if value == 'side':\n"
                       '        return template\n'
                       '    attrs = f\' data-phone="{value}"\'\n'
                       '    return replace_required(template, \'<section class="band band-deep hero" id="hero">\', f\'<section class="band '
                       'band-deep hero" id="hero"{attrs}>\', \'hero section\')\n'),
                      ('    context = PageContext(site, ready)\n'
                       '    template, last_tone = place_sections(template, sections, context)\n'
                       '    notes_tone = NOTES_TONE[last_tone]\n'
                       "    template = replace_required(template, '<!--@@NOTES@@-->', notes_section(posts, notes_tone), 'notes marker')\n"
                       '    rich_link = rich_fonts_link(template)   # richtext-v1: fonts used in the texts are stored on the site; then '
                       'the styles of the marks are added\n'
                       "    template = replace_required(template, '/*@@RICH-CSS@@*/', rich_css(RICH_SITE_SCOPE) + rich_vars(':root', "
                       "'.band-deep, .band-teal'), 'rich text styles')\n"
                       "    template = replace_required(template, '<!--@@FONTS@@-->', HOME_FONT_LINKS + rich_link, 'fonts marker')\n"
                       '    template = replace_required(template, \'<span id="year">2026</span>\', f\'<span '
                       'id="year">{dt.date.today().year}</span>\', \'year marker\')\n',
                       '    context = PageContext(site, ready)\n'
                       '    email = owner_email(site)\n'
                       "    context.cta_href = '#contact' if flag_on(site, 'contact_form_enabled') else "
                       "(f'mailto:{email}{FREE_SUBJECT_QUERY}' if email else '')\n"
                       "    context.cta_label = copy.get('nav.cta', '')\n"
                       '    template, last_tone = place_sections(template, sections, context)\n'
                       "    template = replace_required(template, '<!--@@NAV@@-->', nav_html(template, copy, site), 'navigation marker')\n"
                       '    notes_tone = NOTES_TONE[last_tone]\n'
                       "    template = replace_required(template, '<!--@@NOTES@@-->', notes_section(posts, notes_tone), 'notes marker')\n"
                       "    template = replace_required(template, '/*@@RICH-CSS@@*/', rich_css(RICH_SITE_SCOPE) + rich_vars(':root', "
                       "'.band-deep, .band-teal'), 'rich text styles')\n"
                       "    template = replace_required(template, '<!--@@FONTS@@-->', FONT_LINKS, 'fonts marker')\n"
                       '    template = replace_required(template, \'<span id="year">2026</span>\', f\'<span '
                       'id="year">{dt.date.today().year}</span>\', \'year marker\')\n'),
                      ('    template = re.sub(r\'(<meta name="description" content=")[^"]*\', lambda m: m.group(1) + '
                       "esc(copy['meta.description']), template, count=1)\n"
                       '    template = re.sub(r\'(<meta property="og:title" content=")[^"]*\', lambda m: m.group(1) + esc(doc_title), '
                       'template, count=1)\n'
                       '    template = re.sub(r\'(<meta property="og:description" content=")[^"]*\', lambda m: m.group(1) + '
                       "esc(copy['meta.description']), template, count=1)\n"
                       '    if public_url:\n'
                       '        cover = make_og_cover(site)\n'
                       "        template = replace_required(template, '</head>', seo_head(site, public_url, copy, cover) + '</head>', "
                       "'head')\n",
                       '    template = re.sub(r\'(<meta name="description" content=")[^"]*\', lambda m: m.group(1) + '
                       "esc(copy['meta.description']), template, count=1)\n"
                       '    template = re.sub(r\'(<meta property="og:title" content=")[^"]*\', lambda m: m.group(1) + '
                       "esc(copy['meta.ogTitle']), template, count=1)\n"
                       '    template = re.sub(r\'(<meta property="og:description" content=")[^"]*\', lambda m: m.group(1) + '
                       "esc(copy['meta.ogDescription']), template, count=1)\n"
                       "    keywords = ', '.join(p.strip() for p in re.split(r'[,;\\n]', copy.get('meta.keywords', '')) if p.strip())   # "
                       'seo-v1\n'
                       '    template = re.sub(r\'[ \\t]*<meta name="keywords" content="[^"]*">\\n?\', lambda m: f\'  <meta name="keywords" '
                       'content="{esc(keywords)}">\\n\' if keywords else \'\', template, count=1)\n'
                       '    if public_url:\n'
                       "        cover = make_og_cover(site, copy.get('meta.og_image', '').strip() if "
                       "photo_ref_ok(copy.get('meta.og_image', '').strip()) else '')\n"
                       "        template = replace_required(template, '</head>', seo_head(site, public_url, copy, cover) + '</head>', "
                       "'head')\n"),
                      ('\n'
                       "def article_shell(*, title, description, lang, css_prefix, body, public_url, ready, author, brand, image='', "
                       "date='', kind='article', brand_html='S', favicon_html=''):\n"
                       "    canonical = (public_url + css_prefix + '/') if public_url else ''\n",
                       '\n'
                       "def article_shell(*, title, description, lang, css_prefix, body, public_url, ready, author, brand, image='', "
                       "date='', kind='article', brand_html='S', favicon_html='', keywords=''):\n"
                       "    canonical = (public_url + css_prefix + '/') if public_url else ''\n"),
                      ('<meta name="referrer" content="strict-origin-when-cross-origin"><meta name="color-scheme" content="light '
                       'dark"><meta name="theme-color" content="#06121e"><base href="{route}">{favicon_html}{FONT_LINKS}<meta '
                       'name="robots" content="{ROBOTS_INDEX if ready else \'noindex,nofollow\'}">\n'
                       '<meta name="description" content="{desc}"><meta property="og:type" content="{\'article\' if kind == \'article\' '
                       'else \'website\'}"><meta property="og:title" content="{esc(title)}">\n'
                       '<meta property="og:description" content="{desc}"><title>{esc(title)} — {name}</title>\n',
                       '<meta name="referrer" content="strict-origin-when-cross-origin"><meta name="color-scheme" content="light '
                       'dark"><meta name="theme-color" content="#06121e"><base href="{route}">{favicon_html}{FONT_LINKS}<meta '
                       'name="robots" content="{ROBOTS_INDEX if ready else \'noindex,nofollow\'}">\n'
                       '<meta name="description" content="{desc}">{f\'<meta name="keywords" content="{esc(keywords)}">\' if keywords else '
                       '\'\'}<meta property="og:type" content="{\'article\' if kind == \'article\' else \'website\'}"><meta '
                       'property="og:title" content="{esc(title)}">\n'
                       '<meta property="og:description" content="{desc}"><title>{esc(title)} — {name}</title>\n'),
                      ('.brand-name { min-width:0; overflow:hidden; text-overflow:ellipsis; }\n'
                       '.article-nav { display:flex; align-items:center; gap:22px; flex:none; margin-left:auto; white-space:nowrap; '
                       'font-weight:650; color:var(--header-muted); font-size:.91rem; }\n'
                       '.article-layout { min-height:65vh; padding:clamp(72px,9vw,128px) 0 clamp(56px,8vw,100px); }\n'
                       '.article-wrap { max-width:760px; }\n'
                       '.article-wrap h1 { font:500 clamp(2.5rem,6vw,4.3rem)/1.08 var(--serif); letter-spacing:-.035em; margin:10px 0 '
                       '23px; text-wrap:balance; }\n'
                       '.article-intro { font-size:clamp(1.12rem,2.4vw,1.38rem); line-height:1.6; color:var(--text-muted); margin:0 0 '
                       '48px; text-wrap:pretty; }\n'
                       '.post-meta { color:var(--mint-strong); letter-spacing:.04em; font-size:.84rem; font-weight:700; }\n'
                       '.post-hero-image { max-height:490px; margin-bottom:52px; box-shadow:var(--shadow-strong); }\n'
                       '.article-body { overflow-wrap:anywhere; font-size:1.14rem; line-height:1.9; }\n'
                       '.article-body > * { max-width:100%; }\n'
                       '.article-body p { margin:0 0 1.4em; }\n'
                       '.article-body h2 { font:500 1.9rem/1.25 var(--serif); letter-spacing:-.015em; margin:38px 0 14px; }\n'
                       '.article-body h3 { font:500 1.5rem/1.25 var(--serif); letter-spacing:-.015em; margin:34px 0 12px; }\n'
                       '.article-body a { color:var(--blue-deep); text-decoration:underline; text-underline-offset:3px; }\n',
                       '.brand-name { min-width:0; overflow:hidden; text-overflow:ellipsis; }\n'
                       '.article-nav { display:flex; align-items:center; gap:22px; flex:none; margin-left:auto; white-space:nowrap; '
                       'font:500 var(--fs-nav)/1.2 var(--font-body); color:var(--header-muted); }\n'
                       '.article-layout { min-height:65vh; padding:clamp(72px,9vw,128px) 0 clamp(56px,8vw,100px); }\n'
                       '.article-wrap { max-width:760px; }\n'
                       '.article-wrap h1 { font:500 var(--fs-h1)/var(--lh-h1) var(--font-heading); margin:10px 0 var(--gap-h1); '
                       'text-wrap:balance; }\n'
                       '.article-intro { font:var(--type-lead); color:var(--text-muted); margin:0 0 48px; text-wrap:pretty; }\n'
                       '.post-meta { color:var(--mint-strong); font:600 var(--fs-caption)/1.4 var(--font-body); }\n'
                       '.post-hero-image { max-height:490px; margin-bottom:52px; box-shadow:var(--shadow-strong); }\n'
                       '.article-body { overflow-wrap:anywhere; font:var(--type-body); }\n'
                       '.article-body > * { max-width:100%; }\n'
                       '.article-body p { margin:0 0 var(--gap-p); }\n'
                       '.article-body h2 { font:500 var(--fs-h2)/var(--lh-h2) var(--font-heading); margin:38px 0 var(--gap-h2); }\n'
                       '.article-body h3 { font:500 var(--fs-h3)/var(--lh-h3) var(--font-body); margin:34px 0 12px; }\n'
                       '.article-body a { color:var(--blue-deep); text-decoration:underline; text-underline-offset:3px; }\n'),
                      ("    chrome = site_chrome()\n    (OUT / 'assets/articles.css').write_text(ARTICLES_CSS, encoding='utf-8')\n",
                       '    chrome = site_chrome()\n'
                       "    seo = collect_values(site)['en']   # seo-v1: title, description and keywords of the notes page come from the "
                       'dashboard (tab SEO)\n'
                       "    (OUT / 'assets/articles.css').write_text(ARTICLES_CSS, encoding='utf-8')\n"),
                      ('        path.parent.mkdir(parents=True, exist_ok=True)\n'
                       '        path.write_text(article_shell(**chrome, title=BLOG_LABEL[lang], description=BLOG_LABEL[lang], lang=lang,\n'
                       "                                      css_prefix=f'{lang}/articles', body=body, public_url=public_url, "
                       'ready=ready,\n',
                       '        path.parent.mkdir(parents=True, exist_ok=True)\n'
                       "        path.write_text(article_shell(**chrome, title=seo.get('meta_notes.title', '').strip() or BLOG_LABEL[lang], "
                       "description=seo.get('meta_notes.description', '').strip() or BLOG_LABEL[lang],\n"
                       "                                      keywords=', '.join(p.strip() for p in re.split(r'[,;\\n]', "
                       "seo.get('meta_notes.keywords', '')) if p.strip()), lang=lang,\n"
                       "                                      css_prefix=f'{lang}/articles', body=body, public_url=public_url, "
                       'ready=ready,\n')],
 'scripts/test_build.py': [("    assert cms_keys(entries['home_en']['fields']) == set(flat), '.pages.yml and content/home_en.json differ'\n"
                            "    unused = {k for k in flat if k not in wanted and not k.startswith(('meta.', 'notes.'))}\n"
                            "    assert not unused, f'copy that the template never shows: {sorted(unused)}'\n",
                            "    assert cms_keys(entries['home_en']['fields']) == set(flat), '.pages.yml and content/home_en.json differ'\n"
                            "    unused = {k for k in flat if k not in wanted and not k.startswith(('meta.', 'meta_notes.', 'notes.', "
                            "'nav.'))}   # the menu is drawn by build.py, not by the template\n"
                            "    assert not unused, f'copy that the template never shows: {sorted(unused)}'\n"),
                           ("    assert '.mm' not in css and '.plate' not in css and '.scene' not in css and '.sessions' not in css, 'the "
                            "butterfly and the fixed section styles stay removed'\n"
                            "    for needed in ('.pull {', '.b-photos', '.rail {', '.sec-grid', '.b-panel', '.aside-hand', '.finale {', "
                            "'.b-dropcap'):\n"
                            "        assert needed in css, f'block style missing: {needed}'\n",
                            "    assert '.mm' not in css and '.plate' not in css and '.scene' not in css and '.sessions' not in css, 'the "
                            "butterfly and the fixed section styles stay removed'\n"
                            "    for needed in ('.pull {', '.b-photos', '.rail {', '.sec-grid', '.b-panel', '.finale {', '.b-dropcap'):\n"
                            "        assert needed in css, f'block style missing: {needed}'\n"),
                           ('    assert \'<link rel="stylesheet" href="assets/fonts/fonts.css">\' in home and \'assets/fonts/fonts.css\' '
                            "in pages['privacy/index.html']\n"
                            "    files = re.findall(r'url\\(([^)]+\\.woff2)\\)', fonts_css)\n"
                            "    assert files, 'fonts.css lists no font files'\n",
                            '    assert \'<link rel="stylesheet" href="assets/fonts/fonts.css">\' in home and \'assets/fonts/fonts.css\' '
                            "in pages['privacy/index.html']\n"
                            "    files = re.findall(r'url\\(([^)]+\\.woff2?)\\)', fonts_css)\n"
                            "    assert files, 'fonts.css lists no font files'\n"),
                           ("        data = (destination / 'assets/fonts' / name).read_bytes()\n"
                            "        assert data[:4] == b'wOF2' and len(data) > 1000, f'{name} is not a WOFF2 font'\n"
                            "    for family in ('Inter', 'Source Serif 4', 'Caveat'):\n"
                            '        assert f\'font-family:"{family}"\' in fonts_css, f\'{family} is missing from fonts.css\'\n'
                            "    assert fonts_css.count('font-display:swap') == fonts_css.count('@font-face'), 'every font shows text at "
                            "once (font-display: swap)'\n",
                            "        data = (destination / 'assets/fonts' / name).read_bytes()\n"
                            "        magic = b'wOF2' if name.endswith('.woff2') else b'wOFF'\n"
                            "        assert data[:4] == magic and len(data) > 1000, f'{name} is not a {magic.decode()} font'   # "
                            'FONT-MAGIC-CHECK\n'
                            '    families = set(re.findall(r\'font-family:"([^"]+)"\', fonts_css))\n'
                            "    assert families == {'Lora', 'Manrope'}, f'exactly two fonts: Lora and Manrope (found "
                            "{sorted(families)})'\n"
                            "    assert sorted(p.name for p in (destination / 'assets/fonts').iterdir() if p.suffix in ('.woff', '.woff2', "
                            "'.ttf', '.otf')) == sorted(set(files)), 'no font file lies around unused'\n"
                            "    for old in ('Inter', 'Source Serif', 'Caveat', 'Playfair', 'Montserrat', 'Open Sans', 'Roboto', "
                            "'Raleway', 'Nunito', 'Merriweather'):\n"
                            '        assert not any(re.search(r\'["\\\']\' + old + r\'["\\\',]\', text) for text in list(pages.values()) + '
                            "[fonts_css]), f'{old} must not exist on the site any more'\n"
                            '    # typography-v1: the table of the owner (desktop from 1200 px, phone below 768 px) lives in one place\n'
                            "    for token, phone, desktop in (('--fs-h1', '40px', '58px'), ('--fs-h2', '32px', '42px'), ('--fs-h3', "
                            "'20px', '23px'), ('--fs-h4', '17px', '18px'), ('--fs-body', '16px', '17px'),\n"
                            "                                  ('--fs-small', '14px', '15px'), ('--fs-quote', '22px', '26px'), "
                            "('--fs-nav', '14px', None), ('--fs-button', '14px', None), ('--fs-label', '14px', None),\n"
                            "                                  ('--fs-caption', '12px', '13px'), ('--fs-footer', '12px', '13px')):\n"
                            "        assert re.search(re.escape(token) + r':\\s*' + phone, fonts_css), f'{token}: phone size {phone}'\n"
                            '        if desktop:\n'
                            "            assert re.search(re.escape(token) + r':[^;]*\\b' + desktop, fonts_css), f'{token}: desktop size "
                            "{desktop}'\n"
                            "    for token, phone, desktop in (('--lh-h2', '1.3', '1.25'), ('--lh-body', '1.65', '1.7'), ('--gap-p', "
                            "'16px', '20px'), ('--gap-h1', '20px', '24px')):\n"
                            "        assert token + ': ' + phone in fonts_css and token + ': ' + desktop in fonts_css, f'{token}: {phone} "
                            "/ {desktop}'\n"
                            "    assert '--lh-h1: 1.2' in fonts_css and '--lh-h3: 1.35' in fonts_css and '--measure: 720px' in fonts_css "
                            'and \'--font-heading: "Lora"\' in fonts_css and \'--font-body: "Manrope"\' in fonts_css\n'
                            "    css = pages['assets/site.css']\n"
                            "    assert '.title { font:500 var(--fs-h2)/var(--lh-h2) var(--font-heading)' in css and '.hero-q1 { font:500 "
                            "var(--fs-h1)/var(--lh-h1) var(--font-heading)' in css\n"
                            "    assert 'var(--type-quote)' in css and 'italic 400 var(--fs-quote)' in css, 'highlighted quotes: Lora "
                            "italic'\n"
                            "    assert fonts_css.count('font-display:swap') == fonts_css.count('@font-face'), 'every font shows text at "
                            "once (font-display: swap)'\n"),
                           ("    home = (destination / 'index.html').read_text(encoding='utf-8')\n"
                            '    brand = builder.BRAND_DEFAULT\n'
                            "    assert brand in re.search(r'<title>(.*?)</title>', home).group(1), 'brand missing from <title>'\n",
                            "    home = (destination / 'index.html').read_text(encoding='utf-8')\n"
                            "    site = json.loads((ROOT / 'content/site.json').read_text(encoding='utf-8'))\n"
                            '    brand = builder.brand_name(site)   # the owner can change the name in Settings: the test follows the file '
                            'instead of repeating a value\n'
                            "    assert brand in re.search(r'<title>(.*?)</title>', home).group(1), 'brand missing from <title>'\n"),
                           ("    admin = (destination / 'admin/index.html').read_text(encoding='utf-8')\n"
                            "    # richtext-v1: the owner's own browser may fetch the extra fonts for the editor preview (once, and only "
                            'when a font is looked at or used);\n'
                            '    # the public pages never do (checked in check_fonts and check_rich_text)\n'
                            "    assert 'noindex' in admin and admin.count('fonts.googleapis') == 1 and 'rtLoadFonts' in admin and "
                            "'localStorage' in admin\n"
                            "    assert 'takeMany' in admin and 'numberFromName' in admin and 'photo-row' in admin, 'dashboard: one row "
                            "per numbered photo; several files can be dropped by number'\n"
                            "    for needed in ('moveSection', 'moveBlock', 'addBlock', 'deleteBlock', 'slotUsage', "
                            '"content/sections.json"):\n',
                            "    admin = (destination / 'admin/index.html').read_text(encoding='utf-8')\n"
                            "    assert 'noindex' in admin and 'localStorage' in admin\n"
                            "    assert 'fonts.googleapis' not in admin and 'rtLoadFonts' not in admin, 'typography-v1: the dashboard "
                            "loads no font from anywhere'\n"
                            "    assert 'takeMany' not in admin and 'numberFromName' not in admin and 'photo-row' not in admin and "
                            "'прежние номерные места' not in admin, 'the seven numbered places are gone from the dashboard'\n"
                            "    assert 'heroPhotoBox' in admin and 'libraryPanel' in admin, 'the main photograph and the library stay'\n"
                            "    for needed in ('moveSection', 'moveBlock', 'addBlock', 'deleteBlock', 'slotUsage', "
                            '"content/sections.json"):\n'),
                           ('    assert \'data-tab\' in admin and "[\'requests\', \'Заявки\'" in admin, \'dashboard: the Requests tab\'\n'
                            "    for needed in ('addToLibrary', 'loadLibrary', 'libraryPanel', 'openPicker', 'openCrop', 'photoSlots', "
                            "'removeFromLibrary', 'pendingKept'):\n",
                            '    assert \'data-tab\' in admin and "[\'requests\', \'Заявки\'" in admin, \'dashboard: the Requests tab\'\n'
                            '    assert "[\'seo\', \'SEO\']" in admin and \'function panelSeo\' in admin and \'content/home_en.json\' in '
                            "admin, 'dashboard: the SEO tab'\n"
                            "    for needed in ('addToLibrary', 'loadLibrary', 'libraryPanel', 'openPicker', 'openCrop', 'photoSlots', "
                            "'removeFromLibrary', 'pendingKept'):\n"),
                           ("    articles_css = (destination / 'assets/articles.css').read_text(encoding='utf-8')\n"
                            "    allowed = ('.button', '.icon-button', '.contact-links', 'summary::after', '.field', '.slot-badge', "
                            "'.num-badge', '.skip', '.lb-close', '.quote-panel', '.b-photos .photo', '#lightbox img')\n"
                            '    for sheet in (css, articles_css):\n',
                            "    articles_css = (destination / 'assets/articles.css').read_text(encoding='utf-8')\n"
                            "    allowed = ('.button', '.icon-button', '.contact-links', 'summary::after', '.field', '.slot-badge', "
                            "'.num-badge', '.skip', '.lb-close', '.quote-panel', '.b-photos .photo', '#lightbox img', '.nav-toggle')\n"
                            '    for sheet in (css, articles_css):\n'),
                           ("    assert 'data-fallback' not in home, 'no place borrows the photograph of another place'\n"
                            '    assert \'preload" href="assets/fonts/caveat-normal-latin.woff2"\' in home, \'the handwriting font is '
                            "preloaded'\n"
                            '\n',
                            "    assert 'data-fallback' not in home, 'no place borrows the photograph of another place'\n"
                            '    assert \'preload" href="assets/fonts/manrope-normal-latin.woff2"\' in home and \'preload" '
                            'href="assets/fonts/lora-normal-latin.woff"\' in home and \'caveat\' not in home.lower(), \'the two fonts are '
                            "preloaded, no handwriting font'\n"
                            '\n'),
                           ("        {'id': 'intro', 'type': 'text', 'title': 'Sample intro', 'layout': 'rail-right', 'blocks': [\n"
                            "            text('First paragraph.'), {'type': 'quote', 'text': 'A short quote.', 'size': 'auto'},\n"
                            "            {'type': 'aside', 'text': 'Set\\naside', 'look': 'panel', 'photo': '2'}]},\n",
                            "        {'id': 'intro', 'type': 'text', 'title': 'Sample intro', 'layout': 'rail-right', 'blocks': [\n"
                            "            text('First paragraph.'), {'type': 'quote', 'text': 'A short quote.'},\n"
                            "            {'type': 'aside', 'text': 'Set\\naside', 'look': 'panel', 'photo': '2'}]},\n"),
                           ("        {'id': 'change', 'type': 'text', 'title': 'Sample change', 'layout': 'rail-left', 'blocks': [\n"
                            "            {'type': 'aside', 'text': 'Hand\\nwritten', 'look': 'hand', 'photo': ''}, text('Scene text.', "
                            "'Scene heading')]},\n"
                            "        {'id': 'about', 'type': 'text', 'title': 'Sample story', 'layout': 'centered', 'blocks': [\n"
                            "            text('Story lead.', look='lead'), text('Part one A.\\n\\nPart one B.', look='dropcap'),\n"
                            "            {'type': 'quote', 'text': 'A long highlighted phrase that is clearly longer than seventy "
                            "characters, so it is set smaller.', 'size': 'auto'},\n"
                            "            photos('4', '5', caption='From the FIFA archive', alt='Archive photographs'), text('Part two.'), "
                            "photos('6', '7', alt='Recent photographs'),\n"
                            "            text('Closing line.', look='hand')]},\n"
                            "        {'id': 'contact', 'type': 'contact'}, {'id': 'qa', 'type': 'qa'}]}\n",
                            "        {'id': 'change', 'type': 'text', 'title': 'Sample change', 'layout': 'rail-left', 'blocks': [\n"
                            "            {'type': 'aside', 'text': 'Quiet\\nphrase', 'look': 'quiet', 'photo': ''}, text('Scene text.', "
                            "'Scene heading')]},\n"
                            "        {'id': 'about', 'type': 'text', 'title': 'Sample story', 'layout': 'centered', 'blocks': [\n"
                            "            text('Story lead.', look='lead'), text('Part one A.\\n\\nPart one B.', look='dropcap'),\n"
                            "            {'type': 'quote', 'text': 'A long highlighted phrase that is clearly longer than seventy "
                            "characters; it has the same size as a short one.'},\n"
                            "            photos('4', '5', caption='From the FIFA archive', alt='Archive photographs'), text('Part two.'), "
                            "photos('6', '7', alt='Recent photographs'),\n"
                            "            text('Closing line.', look='finale')]},\n"
                            "        {'id': 'contact', 'type': 'contact'}, {'id': 'qa', 'type': 'qa'}]}\n"),
                           ("        about = section_html(home, 'about')\n"
                            '        assert re.findall(r\'<(?:div|blockquote) class="b (b-[a-z]+)\', about) == [\'b-lead\', \'b-text\', '
                            "'b-quote', 'b-photos', 'b-text', 'b-photos', 'b-hand'], 'story: lead, part one, phrase, archive photos, part "
                            "two, recent photos, closing line'\n"
                            '        assert about.count(\'<figure class="photo frame">\') == 4 and \'From the FIFA archive\' in about and '
                            '\'class="b-cap"\' in about\n'
                            "        assert 'b-dropcap' in about and about.count('<p>Part one') == 2, 'a text block splits paragraphs at "
                            "blank lines'\n"
                            "        assert 'pull pull-long' in about, 'a long phrase is set smaller'\n"
                            '        assert \'sec-centered\' in about and \'sec-grid\' not in about and \'data-blk="4.4"\' in about, '
                            "'blocks carry their number'\n",
                            "        about = section_html(home, 'about')\n"
                            '        assert re.findall(r\'<(?:div|blockquote) class="b (b-[a-z]+)\', about) == [\'b-lead\', \'b-text\', '
                            "'b-quote', 'b-photos', 'b-text', 'b-photos', 'b-finale'], 'story: lead, part one, phrase, archive photos, "
                            "part two, recent photos, closing line'\n"
                            '        assert about.count(\'<figure class="photo frame">\') == 4 and \'From the FIFA archive\' in about and '
                            '\'class="b-cap"\' in about\n'
                            "        assert 'b-dropcap' in about and about.count('<p>Part one') == 2, 'a text block splits paragraphs at "
                            "blank lines'\n"
                            "        assert 'pull-long' not in about, 'typography-v1: a quotation has one size, long or short'\n"
                            '        assert \'sec-centered\' in about and \'sec-grid\' not in about and \'data-blk="4.4"\' in about, '
                            "'blocks carry their number'\n"),
                           ('        assert \'quote-panel\' in intro and \'class="photo quote-bg"\' in intro and \'b-quote pull"\' in '
                            "intro, 'statement set aside and quote in the text are two different things'\n"
                            "        assert 'aside-hand' in change and 'finale-hand' in about and 'data-write' not in home and "
                            "'quote-stroke' not in home and 'data-finale' not in home, 'statements are still: no typing, no drawn line, no "
                            "reveal'\n"
                            '        assert \'theme-grid\' in sessions and sessions.index(\'class="b b-themes themes"\') > '
                            'sessions.index(\'class="blocks"\'), \'themes take the full width after the columns\'\n',
                            '        assert \'quote-panel\' in intro and \'class="photo quote-bg"\' in intro and \'b-quote pull"\' in '
                            "intro, 'statement set aside and quote in the text are two different things'\n"
                            "        assert 'aside-quiet' in change and 'aside-hand' not in home and 'finale-hand' not in home and "
                            "'data-write' not in home and 'quote-stroke' not in home and 'data-finale' not in home, 'statements are still: "
                            "no typing, no drawn line, no reveal'\n"
                            '        assert \'theme-grid\' in sessions and sessions.index(\'class="b b-themes themes"\') > '
                            'sessions.index(\'class="blocks"\'), \'themes take the full width after the columns\'\n'),
                           ('        assert re.findall(r\'data-sec="(\\d+)"\', home) == [\'1\', \'3\', \'4\', \'5\'], \'numbers still '
                            "count the hidden empty section, so they match the dashboard'\n"
                            '        assert \'class="b b-aside aside-quiet"\' in home and \'<p class="statement">Quiet statement</p>\' in '
                            "home and 'aside-hand' in home\n"
                            "        assert 'data-write' not in home and 'quote-stroke' not in home and 'data-finale' not in home, "
                            "'nothing is typed, drawn or revealed'\n",
                            '        assert re.findall(r\'data-sec="(\\d+)"\', home) == [\'1\', \'3\', \'4\', \'5\'], \'numbers still '
                            "count the hidden empty section, so they match the dashboard'\n"
                            '        assert \'class="b b-aside aside-quiet"\' in home and \'<p class="statement">Quiet statement</p>\' in '
                            'home\n'
                            "        assert 'data-write' not in home and 'quote-stroke' not in home and 'data-finale' not in home, "
                            "'nothing is typed, drawn or revealed'\n"),
                           ("        rule = lambda selector: re.search(re.escape(selector) + r' \\{([^}]*)\\}', css).group(1)\n"
                            "        for selector in ('.pull', '.pull-long', '.finale p', '.hero-q2', '.sec-centered .b-lead', "
                            "'.statement'):\n"
                            "            assert 'italic' not in rule(selector), f'{selector}: no italics'\n"
                            "        assert 'border' not in rule('.pull') and 'border' not in rule('.b-text.has-h') and 'border' not in "
                            "rule('.themes'), 'no rules around quotations, subheadings or the list of themes'\n",
                            "        rule = lambda selector: re.search(re.escape(selector) + r' \\{([^}]*)\\}', css).group(1)\n"
                            "        for selector in ('.finale p', '.hero-q2', '.sec-centered .b-lead'):\n"
                            "            assert 'italic' not in rule(selector), f'{selector}: no italics (only the highlighted quotations "
                            "are Lora italic)'\n"
                            "        assert 'border' not in rule('.pull') and 'border' not in rule('.b-text.has-h') and 'border' not in "
                            "rule('.themes'), 'no rules around quotations, subheadings or the list of themes'\n"),
                           ("        root = re.search(r':root \\{([^}]*)\\}', css).group(1)\n"
                            "        for token in ('--type-body', '--type-quote', '--type-statement', '--type-hand'):\n"
                            "            assert token in root, f'text style {token} is defined centrally'\n"
                            "        assert 'var(--type-quote)' in rule('.pull') and 'var(--type-statement)' in rule('.statement') and "
                            "'var(--type-hand)' in rule('.quote-text')\n"
                            "    assert builder.default_block('aside')['look'] == 'quiet', 'a new statement is the quiet one; handwriting "
                            "is a choice'\n"
                            '\n',
                            "        root = re.search(r':root \\{([^}]*)\\}', css).group(1)\n"
                            "        for token in ('--type-body', '--type-quote', '--type-lead', '--type-small'):\n"
                            "            assert token in root, f'text style {token} is defined centrally'\n"
                            "        assert 'var(--type-quote)' in rule('.pull') and 'var(--type-quote)' in rule('.statement') and "
                            "'var(--type-quote)' in rule('.quote-text'), 'quotations and statements: one style'\n"
                            "    assert builder.default_block('aside')['look'] == 'quiet', 'a new statement is the quiet one'\n"
                            '\n'),
                           ("    assert re.search(r'\\.theme\\.theme-final \\{[^}]*margin-inline:auto', css), 'seventh theme: the block "
                            "itself stays in the middle'\n"
                            '    for needle in (\'.theme-final\', \'.b-band\', \'.pp-dialog\', \'.q-by\', \'[data-tint="sand"]\', '
                            '\'[data-face="caps"]\', \'.hero[data-phone="top"]\'):\n'
                            "        assert needle in css, f'css for {needle}'\n",
                            "    assert re.search(r'\\.theme\\.theme-final \\{[^}]*margin-inline:auto', css), 'seventh theme: the block "
                            "itself stays in the middle'\n"
                            '    for needle in (\'.theme-final\', \'.b-band\', \'.pp-dialog\', \'.q-by\', \'[data-tint="sand"]\', '
                            '\'.hero-nav\', \'.hero[data-phone="top"]\'):\n'
                            "        assert needle in css, f'css for {needle}'\n"),
                           ("        {'type': 'text', 'heading': '', 'body': 'Without heading.', 'note': '', 'look': 'plain'},\n"
                            "        {'type': 'quote', 'text': 'Quote text\\n— Someone, Somewhere', 'size': 'auto'},\n"
                            "        {'type': 'aside', 'text': 'Panel text\\n— Rick Rubin, The Creative Act', 'look': 'panel', 'photo': "
                            "'', 'tint': 'sand', 'face': 'bold'},\n"
                            "        {'type': 'aside', 'text': 'Quiet one', 'look': 'quiet', 'photo': '', 'tint': 'auto', 'face': "
                            "'caps'},\n"
                            "        {'type': 'aside', 'text': 'Photo panel', 'look': 'panel', 'photo': cover, 'tint': 'sand', 'face': "
                            "'book'},\n"
                            "        {'type': 'themes', 'heading': '', 'intro': '', 'finalTitle': 'Seventh', 'finalText': 'Close by.', "
                            "'finalPos': 'before', 't1': 'Theme one', 'd1': 'Detail one'},\n",
                            "        {'type': 'text', 'heading': '', 'body': 'Without heading.', 'note': '', 'look': 'plain'},\n"
                            "        {'type': 'quote', 'text': 'Quote text\\n— Someone, Somewhere'},\n"
                            "        {'type': 'aside', 'text': 'Panel text\\n— Rick Rubin, The Creative Act', 'look': 'panel', 'photo': "
                            "'', 'tint': 'sand'},\n"
                            "        {'type': 'aside', 'text': 'Quiet one', 'look': 'quiet', 'photo': '', 'tint': 'auto'},\n"
                            "        {'type': 'aside', 'text': 'Photo panel', 'look': 'panel', 'photo': cover, 'tint': 'sand', 'pos': "
                            "'top', 'ink': 'dark'},\n"
                            "        {'type': 'themes', 'heading': '', 'intro': '', 'finalTitle': 'Seventh', 'finalText': 'Close by.', "
                            "'finalPos': 'before', 't1': 'Theme one', 'd1': 'Detail one'},\n"),
                           ("        site.update({'portrait': cover, 'publish_ready': True, 'portrait_crop': '30,40,1.4', "
                            "'portrait_crop_m': '20,10,1',\n"
                            "                     'hero_phone': 'top', 'hero_font': 'caps', 'hero_size': 'large'})\n"
                            "        data = json.loads((work / 'content/home_en.json').read_text(encoding='utf-8'))\n",
                            "        site.update({'portrait': cover, 'publish_ready': True, 'portrait_crop': '30,40,1.4', "
                            "'portrait_crop_m': '20,10,1',\n"
                            "                     'hero_phone': 'top'})\n"
                            "        data = json.loads((work / 'content/home_en.json').read_text(encoding='utf-8'))\n"),
                           ('    assert \'<span class="q-by">— Someone, Somewhere</span>\' in home and \'<blockquote class="b b-quote '
                            'pull"\' in home, \'quote: signature on a smaller line of its own\'\n'
                            '    panel = re.search(r\'<div class="b b-aside quote-panel"[^>]*data-face="bold"[^>]*>\', home)\n'
                            '    assert panel and \'data-tint="sand"\' in panel.group(0) and \'<span class="q-by">— Rick Rubin, The '
                            "Creative Act</span>' in home, 'panel: tint, face and signature'\n"
                            '    assert \'data-face="caps"\' in re.search(r\'<div class="b b-aside aside-quiet"[^>]*>\', home).group(0), '
                            "'quiet phrase: face'\n"
                            '    photo_panel = re.search(r\'<div class="b b-aside quote-panel"[^>]*>(?=<figure)\', home)\n'
                            "    assert photo_panel and 'data-tint' not in photo_panel.group(0), 'a panel with a photo does not take a "
                            "tint'\n"
                            '    assert home.index(\'class="theme theme-final"\') < home.index(\'class="theme-grid"\'), \'seventh theme '
                            "can stand before the six'\n",
                            '    assert \'<span class="q-by">— Someone, Somewhere</span>\' in home and \'<blockquote class="b b-quote '
                            'pull"\' in home, \'quote: signature on a smaller line of its own\'\n'
                            '    panel = re.search(r\'<div class="b b-aside quote-panel"[^>]*data-tint="sand"[^>]*>\', home)\n'
                            "    assert panel and 'data-at' not in panel.group(0) and 'data-ink' not in panel.group(0) and '<span "
                            'class="q-by">— Rick Rubin, The Creative Act</span>\' in home, \'panel: tint and signature; no text position '
                            "without a photo'\n"
                            "    assert 'data-face' not in home, 'typography-v1: no choice of font for a phrase'\n"
                            '    photo_panel = re.search(r\'<div class="b b-aside quote-panel"[^>]*>(?=<figure)\', home)\n'
                            "    assert photo_panel and 'data-tint' not in photo_panel.group(0), 'a panel with a photo does not take a "
                            "tint'\n"
                            '    assert \'data-at="top"\' in photo_panel.group(0) and \'data-ink="dark"\' in photo_panel.group(0), \'a '
                            "panel with a photo: where the text stands and its colour'\n"
                            '    assert home.index(\'class="theme theme-final"\') < home.index(\'class="theme-grid"\'), \'seventh theme '
                            "can stand before the six'\n"),
                           ('    assert '
                            're.search(r\'<img[^>]*data-slot="1"[^>]*style="--hx:30%;--hy:40%;--hz:1.4;--mx:20%;--my:10%;--mz:1"\', home), '
                            "'first-screen photo: crop for computer and phone'\n"
                            '    assert \'<section class="band band-deep hero" id="hero" data-font="caps" data-size="large" '
                            'data-phone="top">\' in home, \'first screen: font, size, phone layout\'\n'
                            '    assert \'<a href="privacy/" data-privacy>Privacy Policy</a>\' in home and \'id="privacy-dialog"\' in home '
                            "and '<!--@@' not in home, 'form note link and privacy dialog'\n",
                            '    assert '
                            're.search(r\'<img[^>]*data-slot="1"[^>]*style="--hx:30%;--hy:40%;--hz:1.4;--mx:20%;--my:10%;--mz:1"\', home), '
                            "'first-screen photo: crop for computer and phone'\n"
                            '    assert \'<section class="band band-deep hero" id="hero" data-phone="top">\' in home and \'data-font=\' '
                            "not in home and 'data-size=' not in home, 'first screen: only the phone layout is a choice'\n"
                            '    assert \'<a href="privacy/" data-privacy>Privacy Policy</a>\' in home and \'id="privacy-dialog"\' in home '
                            "and '<!--@@' not in home, 'form note link and privacy dialog'\n"),
                           ("for (const t of ['Just words', 'Two\\n\\nparagraphs', 'a\\nb']) assert.strictEqual(rt(t, t.includes('\\n\\n') "
                            "? 'full' : 'inline'), t, 'a plain text is saved exactly as it was');\n"
                            "const text = 'Hi [b]bold [i]both[/i][/b] [size=lg]big[/size] "
                            "[font=lora]Lora[/font]\\n\\n[align=center][indent=2][color=blue]blue[/color] tail';\n"
                            "assert.strictEqual(rt(text, 'full'), text, 'a text with marks survives opening and saving');\n"
                            "assert.ok(rt('x [color=zzz]y[/color]', 'inline').includes('\\\\[color=zzz]'), 'an unknown mark is kept as "
                            "text');\n"
                            "const m = d.markupToModel('abcdef', 'inline');\n",
                            "for (const t of ['Just words', 'Two\\n\\nparagraphs', 'a\\nb']) assert.strictEqual(rt(t, t.includes('\\n\\n') "
                            "? 'full' : 'inline'), t, 'a plain text is saved exactly as it was');\n"
                            "const text = 'Hi [b]bold [i]both[/i][/b] "
                            "[color=accent]blue[/color]\\n\\n[align=justify][indent=2][color=dark]dark[/color] tail';\n"
                            "assert.strictEqual(rt(text, 'full'), text, 'a text with marks survives opening and saving');\n"
                            "assert.ok(rt('x [color=zzz]y[/color]', 'inline').includes('\\\\[color=zzz]'), 'an unknown mark is kept as "
                            "text');\n"
                            '// typography-v1: old marks of size and font vanish when a text is opened and saved; old colours become the '
                            'accent colour or vanish\n'
                            "assert.strictEqual(rt('[font=lora][size=lg]old[/size][/font] [color=blue]b[/color] [color=gold]g[/color]', "
                            "'inline'), 'old [color=accent]b[/color] g', 'old size, font and colours are cleaned');\n"
                            "assert.ok(rt('[size=huge]x', 'inline').includes('\\\\[size=huge]'), 'an unknown size is still plain text');\n"
                            "const m = d.markupToModel('abcdef', 'inline');\n"),
                           ("d.rtApply(m, 1, 4, { kind: 'style', key: 'b' }); assert.strictEqual(d.modelToMarkup(m), 'abcdef', 'the same "
                            "button takes bold off again');\n"
                            "d.rtApply(m, 2, 2, { kind: 'style', key: 'f', value: 'base' }); assert.strictEqual(d.modelToMarkup(m), "
                            "'[font=base]abcdef[/font]', 'no selection: the whole text');\n"
                            "const p = d.markupToModel('one\\n\\ntwo\\n\\nthree', 'full');\n"
                            "d.rtApply(p, 4, 9, { kind: 'align', value: 'center' }); d.rtApply(p, 0, 0, { kind: 'indent', delta: 1 });\n"
                            "assert.strictEqual(d.modelToMarkup(p), '[indent=1]one\\n\\n[align=center]two\\n\\n[align=center]three');\n"
                            "d.rtApply(p, 0, 20, { kind: 'clear' }); assert.strictEqual(d.modelToMarkup(p), 'one\\n\\ntwo\\n\\nthree');\n"
                            "assert.ok(d.modelToHtml(d.markupToModel('[b]<img src=x onerror=1>[/b]', 'inline')).includes('&lt;img'), 'the "
                            "editor never turns a text into html');\n"
                            "assert.strictEqual(d.richPlain('[b]Hi[/b] [color=blue]you[/color]'), 'Hi you');\n"
                            "assert.strictEqual(d.blockPreview({ type: 'text', body: '[b]Short[/b] words' }), 'Short words', 'previews "
                            "show words, not marks');\n",
                            "d.rtApply(m, 1, 4, { kind: 'style', key: 'b' }); assert.strictEqual(d.modelToMarkup(m), 'abcdef', 'the same "
                            "button takes bold off again');\n"
                            "d.rtApply(m, 2, 2, { kind: 'style', key: 'k', value: 'light' }); assert.strictEqual(d.modelToMarkup(m), "
                            "'[color=light]abcdef[/color]', 'no selection: the whole text');\n"
                            "const p = d.markupToModel('one\\n\\ntwo\\n\\nthree', 'full');\n"
                            "d.rtApply(p, 4, 9, { kind: 'align', value: 'justify' }); d.rtApply(p, 0, 0, { kind: 'indent', delta: 1 });\n"
                            "assert.strictEqual(d.modelToMarkup(p), '[indent=1]one\\n\\n[align=justify]two\\n\\n[align=justify]three', "
                            "'justify is a paragraph mark');\n"
                            "assert.strictEqual(d.rtStateOf(p, 5, 6).a, 'justify');\n"
                            "assert.ok(d.modelToHtml(p).includes('rc-a-justify'));\n"
                            "d.rtApply(p, 0, 20, { kind: 'clear' }); assert.strictEqual(d.modelToMarkup(p), 'one\\n\\ntwo\\n\\nthree');\n"
                            "assert.ok(d.modelToHtml(d.markupToModel('[b]<img src=x onerror=1>[/b]', 'inline')).includes('&lt;img'), 'the "
                            "editor never turns a text into html');\n"
                            "assert.strictEqual(d.richPlain('[b]Hi[/b] [color=blue]you[/color] [font=lora]x[/font]'), 'Hi you x');\n"
                            "assert.strictEqual(d.blockPreview({ type: 'text', body: '[b]Short[/b] words' }), 'Short words', 'previews "
                            "show words, not marks');\n"),
                           ('def check_rich_text(builder):\n'
                            '    """richtext-v1: marks inside texts (bold, size, colour, font, alignment, indent). Safe HTML, no change '
                            'for plain texts, fonts stored on the site."""\n'
                            '    r = builder.rich_inline\n',
                            'def check_rich_text(builder):\n'
                            '    """richtext-v1 and typography-v1: marks inside texts (bold, italic, three colours, alignment with '
                            'justify, indent). Safe HTML, no change for plain texts;\n'
                            '    no size and no font marks any more, and old ones never show up as letters."""\n'
                            '    r = builder.rich_inline\n'),
                           ('    assert r(\'a [b]bold[/b] b\') == \'a <span class="rc rc-b">bold</span> b\'\n'
                            '    assert r(\'[font=lora][size=lg]x[/size][/font]\') == \'<span class="rc rc-f-lora"><span class="rc '
                            'rc-s-lg">x</span></span>\'\n'
                            '    assert r(\'[b]open [i]both[/b] only i[/i]\') == \'<span class="rc rc-b">open <span class="rc '
                            'rc-i">both</span></span><span class="rc rc-i"> only i</span>\', \'crossed marks are repaired\'\n',
                            '    assert r(\'a [b]bold[/b] b\') == \'a <span class="rc rc-b">bold</span> b\'\n'
                            '    assert r(\'[color=accent][i]x[/i][/color]\') == \'<span class="rc rc-c-accent"><span class="rc '
                            'rc-i">x</span></span>\'\n'
                            '    assert r(\'[b]open [i]both[/b] only i[/i]\') == \'<span class="rc rc-b">open <span class="rc '
                            'rc-i">both</span></span><span class="rc rc-i"> only i</span>\', \'crossed marks are repaired\'\n'),
                           ("    assert '<span' not in r('[color=zzz]x [size=huge]y [font=comic]z [b=1]w'), 'unknown names stay plain "
                            "text: no free styles'\n"
                            "    assert '<script' not in r('[b]<script>alert(1)</script>[/b]') and '&lt;script&gt;' in "
                            "r('[b]<script>[/b]'), 'html in a text is always escaped'\n",
                            "    assert '<span' not in r('[color=zzz]x [size=huge]y [font=comic]z [b=1]w'), 'unknown names stay plain "
                            "text: no free styles'\n"
                            "    assert r('[font=lora][size=lg]old[/size][/font] text') == 'old text', 'old font and size marks are "
                            "skipped silently (no letters, no style)'\n"
                            '    assert r(\'[font=opensans]a [color=blue]b[/color] [color=gold]c[/color][/font]\') == \'a <span class="rc '
                            'rc-c-accent">b</span> c\', \'old colours: blue becomes the accent colour, the rest is dropped\'\n'
                            "    assert '<script' not in r('[b]<script>alert(1)</script>[/b]') and '&lt;script&gt;' in "
                            "r('[b]<script>[/b]'), 'html in a text is always escaped'\n"),
                           ("    assert builder.rich_plain('[b]Hi[/b] [color=blue]you[/color]') == 'Hi you'\n"
                            "    out = builder.para_html('[align=center][indent=2]Centered\\n\\nPlain', 'x')\n"
                            '    assert out == \'<p class="x rc-a-center rc-in-2">Centered</p><p class="x">Plain</p>\', out\n'
                            "    assert builder.para_html('One\\n\\nTwo') == '<p>One</p><p>Two</p>'\n",
                            "    assert builder.rich_plain('[b]Hi[/b] [color=blue]you[/color]') == 'Hi you'\n"
                            "    out = builder.para_html('[align=center][indent=2]Centered\\n\\n[align=justify]Even\\n\\nPlain', 'x')\n"
                            '    assert out == \'<p class="x rc-a-center rc-in-2">Centered</p><p class="x rc-a-justify">Even</p><p '
                            'class="x">Plain</p>\', out\n'
                            "    assert builder.para_html('One\\n\\nTwo') == '<p>One</p><p>Two</p>'\n"),
                           ("    assert 'rc-a-left' not in builder.rich_css(':is(.b)') and 'border-radius' not in "
                            "builder.rich_css(':is(.b)')\n"
                            '\n'
                            "    sections = lambda body: {'sections': [{'id': 'marks', 'type': 'text', 'title': 'T', 'layout': 'column', "
                            "'blocks': [\n"
                            "        {'type': 'text', 'heading': '[color=blue]Head[/color]', 'body': body, 'note': '', 'look': 'plain'}]}, "
                            "{'id': 'contact', 'type': 'contact'}, {'id': 'qa', 'type': 'qa'}]}\n"
                            '    calls = []\n'
                            "    sheet = ('/* latin-ext */\\n@font-face { font-family: \\'Lora\\'; font-style: normal; font-weight: 400 "
                            "700; font-display: swap; src: url(https://fonts.gstatic.com/s/lora/v1/ext.woff2) format(\\'woff2\\'); "
                            "unicode-range: U+0100-02AF; }\\n'\n"
                            "             '/* cyrillic */\\n@font-face { font-family: \\'Lora\\'; font-style: normal; font-weight: 400 "
                            "700; src: url(https://fonts.gstatic.com/s/lora/v1/cyr.woff2) format(\\'woff2\\'); unicode-range: U+0400-045F; "
                            "}\\n'\n"
                            "             '/* latin */\\n@font-face { font-family: \\'Lora\\'; font-style: normal; font-weight: 400 700; "
                            "font-display: swap; src: url(https://fonts.gstatic.com/s/lora/v1/lat.woff2) format(\\'woff2\\'); "
                            "unicode-range: U+0000-00FF; }\\n')\n"
                            '\n'
                            '    def fake(url):\n'
                            '        calls.append(url)\n'
                            "        return sheet.encode() if 'googleapis' in url else b'wOF2fake'\n"
                            '\n'
                            '    def build(body, getter):\n'
                            '        def mutate(work, site):\n'
                            "            (work / 'content/sections.json').write_text(json.dumps(sections(body), ensure_ascii=False), "
                            "encoding='utf-8')\n"
                            '        saved = builder.http_get\n'
                            '        builder.http_get = getter\n'
                            '        try:\n'
                            '            return build_fixture(builder, mutate, posts=False)\n'
                            '        finally:\n'
                            '            builder.http_get = saved\n'
                            '\n'
                            '    def never(url):\n'
                            "        raise AssertionError('nothing is downloaded when no font is chosen')\n"
                            '\n'
                            "    temporary, work = build('Just words, [b]bold[/b] and [size=xl]large[/size].', never)\n"
                            '    with temporary:\n',
                            "    assert 'rc-a-left' not in builder.rich_css(':is(.b)') and 'border-radius' not in "
                            "builder.rich_css(':is(.b)')\n"
                            "    assert 'rc-a-justify' in builder.rich_css(':is(.b)') and 'rc-s-' not in builder.rich_css(':is(.b)') and "
                            "'rc-f-' not in builder.rich_css(':is(.b)')\n"
                            "    assert [c[0] for c in builder.RICH_COLORS] == ['dark', 'light', 'accent'], 'a small palette: dark, light, "
                            "accent'\n"
                            "    assert not hasattr(builder, 'http_get') and not hasattr(builder, 'build_rich_fonts'), 'nothing is "
                            "downloaded at build time any more'\n"
                            '\n'
                            "    sections = lambda body: {'sections': [{'id': 'marks', 'type': 'text', 'title': 'T', 'layout': 'column', "
                            "'blocks': [\n"
                            "        {'type': 'text', 'heading': '[color=accent]Head[/color]', 'body': body, 'note': '', 'look': "
                            "'plain'}]}, {'id': 'contact', 'type': 'contact'}, {'id': 'qa', 'type': 'qa'}]}\n"
                            '\n'
                            '    def mutate(work, site):\n'
                            "        (work / 'content/sections.json').write_text(json.dumps(sections('Just words, [b]bold[/b], "
                            "[font=lora][size=xl]old marks[/size][/font].\\n\\n[align=justify]Even.'), ensure_ascii=False), "
                            "encoding='utf-8')\n"
                            '    temporary, work = build_fixture(builder, mutate, posts=False)\n'
                            '    with temporary:\n'),
                           ("        css = (work / '_site/assets/site.css').read_text(encoding='utf-8')\n"
                            '        assert \'class="rc rc-b"\' in home and \'rc-s-xl\' in home and \'<h3><span class="rc '
                            'rc-c-blue">Head</span></h3>\' in home\n'
                            "        assert 'rich-fonts.css' not in home and not (work / '_site/assets/fonts/rich').exists(), 'no chosen "
                            "font: nothing is added'\n"
                            "        assert '.rc-c-blue' in css and '--rc-blue:#245f9c' in css and '.band-deep, .band-teal { "
                            "--rc-blue:#8dbdf0' in css, 'colours have a light and a dark set'\n"
                            "        assert '@@RICH-CSS@@' not in home\n",
                            "        css = (work / '_site/assets/site.css').read_text(encoding='utf-8')\n"
                            '        assert \'class="rc rc-b"\' in home and \'rc-s-\' not in home and \'rc-f-\' not in home and \'[font=\' '
                            "not in home and '[size=' not in home\n"
                            '        assert \'<h3><span class="rc rc-c-accent">Head</span></h3>\' in home and \'class="rc-a-justify"\' in '
                            'home\n'
                            "        assert '.rc-c-accent' in css and '--rc-accent:#245f9c' in css and '.band-deep, .band-teal {' in css "
                            "and '--rc-accent:#8dbdf0' in css, 'colours have a light and a dark set'\n"
                            "        assert 'p.rc-a-justify' in css and 'text-align:justify' in css\n"
                            "        assert not (work / '_site/assets/fonts/rich').exists() and 'rich-fonts.css' not in home, 'no extra "
                            "fonts exist'\n"
                            "        assert '@@RICH-CSS@@' not in home\n"),
                           ("        rich = schema['page']['rich']\n"
                            "        assert {f[0] for f in rich['fonts']} >= {'base', 'serif', 'hand', 'lora'} and len(rich['fonts']) >= 9 "
                            "and rich['sizes'] and rich['colors'] and '.rt-surface' in rich['css']\n"
                            "        body_field = [f for t in schema['page']['blockTypes'] if t['type'] == 'text' for f in t['fields'] if "
                            "f['name'] == 'body'][0]\n",
                            "        rich = schema['page']['rich']\n"
                            "        assert [c[0] for c in rich['colors']] == ['dark', 'light', 'accent'] and 'justify' in rich['aligns'] "
                            "and 'fonts' not in rich and 'sizes' not in rich and '.rt-surface' in rich['css']\n"
                            "        body_field = [f for t in schema['page']['blockTypes'] if t['type'] == 'text' for f in t['fields'] if "
                            "f['name'] == 'body'][0]\n"),
                           ("        assert 'contenteditable' in admin and 'function richEditor' in admin and 'innerHTML = ' in admin\n"
                            "        node = shutil.which('node')\n",
                            "        assert 'contenteditable' in admin and 'function richEditor' in admin and 'innerHTML = ' in admin\n"
                            "        assert 'rtLoadFonts' not in admin and 'fonts.googleapis' not in admin, 'the dashboard loads no fonts "
                            "from anywhere'\n"
                            "        node = shutil.which('node')\n"),
                           ("            assert result.returncode == 0 and 'rich model ok' in result.stdout, f'rich text model: "
                            "{(result.stderr or result.stdout)[:900]}'\n"
                            '\n'
                            "    temporary, work = build('Words in [font=lora]Lora[/font] and [font=serif]serif[/font].', fake)\n"
                            '    with temporary:\n'
                            "        home = (work / '_site/index.html').read_text(encoding='utf-8')\n"
                            "        fonts_css = (work / '_site/assets/fonts/rich-fonts.css').read_text(encoding='utf-8')\n"
                            '        assert \'href="assets/fonts/rich-fonts.css"\' in home and \'fonts.googleapis\' not in home and '
                            "'fonts.gstatic' not in home, 'visitors load the font from this site, not from Google'\n"
                            "        assert (work / '_site/assets/fonts/rich/lora-normal-latin.woff2').exists() and (work / "
                            "'_site/assets/fonts/rich/lora-normal-latin-ext.woff2').exists()\n"
                            "        assert not list((work / '_site/assets/fonts/rich').glob('*cyrillic*')), 'only the subsets English "
                            "text needs'\n"
                            "        assert 'fonts.gstatic' not in fonts_css and 'url(rich/lora-normal-latin.woff2)' in fonts_css and "
                            "fonts_css.count('@font-face') == 2\n"
                            "        assert all(u.startswith('https://fonts.googleapis.com/') or "
                            "u.startswith('https://fonts.gstatic.com/') for u in calls) and calls, 'downloads happen at build time only'\n"
                            '\n'
                            '    def broken(url):\n'
                            "        raise OSError('no network')\n"
                            "    temporary, work = build('A [font=lora]chosen font[/font].', broken)\n"
                            '    with temporary:\n'
                            "        home = (work / '_site/index.html').read_text(encoding='utf-8')\n"
                            "        assert 'rc-f-lora' in home and 'rich-fonts.css' not in home, 'a failed download never stops the "
                            "build: the text uses a similar system font'\n"
                            '        assert \'font-family:"Lora",Georgia,serif\' in (work / '
                            "'_site/assets/site.css').read_text(encoding='utf-8')\n"
                            '\n',
                            "            assert result.returncode == 0 and 'rich model ok' in result.stdout, f'rich text model: "
                            "{(result.stderr or result.stdout)[:900]}'\n"
                            '\n'),
                           ('def check_block_layout(builder):\n'
                            '    """block-layout-v1: ширина, положение и выравнивание блоков «Текст» и «Цитата» это настройки блока '
                            '(панель); текст в разделе по центру той же ширины, что цитата.\n'
                            '    Страница своя: проверка не зависит от того, что владелица написала в content/sections.json."""\n'
                            "    expected = {'width': ['auto', 'narrow', 'medium', 'wide', 'full'], 'position': ['auto', 'left', 'center', "
                            "'right'], 'align': ['auto', 'left', 'center', 'right']}\n"
                            "    for kind in ('text', 'quote'):\n"
                            "        fields = {f['name']: f for f in builder.BLOCK_TYPES[kind]['fields']}\n"
                            '        for name, values in expected.items():\n'
                            "            assert name in fields and fields[name]['type'] == 'select' and fields[name]['default'] == 'auto', "
                            "f'{kind}: setting {name} (default: as the section says)'\n"
                            "            assert [o[0] for o in fields[name]['options']] == values, f'{kind}: the choices of {name}'\n"
                            "        assert builder.default_block(kind)['width'] == 'auto', 'a new block starts with no width of its own'\n"
                            "    for kind in ('aside', 'photos', 'band', 'themes'):\n"
                            "        assert not set(expected) & {f['name'] for f in builder.BLOCK_TYPES[kind]['fields']}, f'{kind}: has "
                            "its own layout, no text settings'\n"
                            '\n'
                            '    def text(**extra):\n'
                            "        return {'type': 'text', 'heading': '', 'body': 'Words.', 'note': '', 'look': 'plain', **extra}\n"
                            "    data = {'sections': [\n"
                            "        {'id': 'story', 'type': 'text', 'title': 'Story', 'layout': 'centered', 'blocks': [\n"
                            "            text(), text(width='narrow', position='center', align='center'),\n"
                            "            {'type': 'quote', 'text': 'A quote.', 'size': 'auto', 'width': 'wide', 'align': 'right'},\n"
                            "            text(width='huge', position='sideways', align='justify'), text(look='lead', width='full', "
                            "position='left')]},\n"
                            "        {'id': 'contact', 'type': 'contact'}, {'id': 'qa', 'type': 'qa'}]}\n"
                            '\n'
                            '    def mutate(work, site):\n'
                            "        (work / 'content/sections.json').write_text(json.dumps(data, ensure_ascii=False), encoding='utf-8')\n"
                            '    temporary, work = build_fixture(builder, mutate, posts=False)\n'
                            '    with temporary:\n'
                            "        home = (work / '_site/index.html').read_text(encoding='utf-8')\n"
                            "        css = (work / '_site/assets/site.css').read_text(encoding='utf-8')\n"
                            "        schema = json.loads((work / '_site/admin/schema.json').read_text(encoding='utf-8'))\n"
                            "        story = section_html(home, 'story')\n"
                            '        tag = lambda n: re.search(r\'<(?:div|blockquote) class="b [^"]*" data-blk="1\\.\' + str(n) + '
                            'r\'"[^>]*>\', story).group(0)\n'
                            "        assert not re.search(r'data-(?:w|pos|al)=', tag(1)), 'no choice, no attributes: the block is as the "
                            "section sets it'\n"
                            '        assert \'data-w="narrow" data-pos="center" data-al="center"\' in tag(2), \'the three choices of a '
                            "text block'\n"
                            '        assert tag(3).startswith(\'<blockquote class="b b-quote pull"\') and \'data-w="wide"\' in tag(3) and '
                            '\'data-al="right"\' in tag(3) and \'data-pos\' not in tag(3), \'the choices of a quote\'\n'
                            "        assert not re.search(r'data-(?:w|pos|al)=', tag(4)), 'a value the dashboard does not offer falls back "
                            "to the default and never breaks the page'\n"
                            '        assert \'data-w="full"\' in tag(5) and \'data-pos="left"\' in tag(5), \'a lead text takes the choices '
                            "too'\n"
                            "        assert 'block-layout-v1' in css and '.sec-centered .b-text p { max-width:none; }' in css, 'text in a "
                            "centered section is as wide as the quote'\n"
                            '        for rule in (\'[data-w="narrow"]\', \'[data-w="medium"]\', \'[data-w="wide"]\', \'[data-w="full"]\', '
                            '\'[data-pos="left"]\', \'[data-pos="center"]\', \'[data-pos="right"]\', \'[data-al="left"]\', '
                            '\'[data-al="center"]\', \'[data-al="right"]\'):\n'
                            "            assert '.sec .blocks > .b' + rule in css, f'css for {rule}'\n"
                            "        assert css.index('block-layout-v1') > css.index('.sec:not(.sec-centered) .b-text:not(.b-dropcap) p'), "
                            "'the layout rules come after the reading-text rules, so they win'\n"
                            "        assert 'max-width:none' in re.search(r'\\.pull \\{([^}]*)\\}', css).group(1), 'a quote has no limit "
                            "of its own: the column is its width'\n"
                            "        for kind in ('text', 'quote'):\n"
                            "            fields = {f['name']: f for t in schema['page']['blockTypes'] if t['type'] == kind for f in "
                            "t['fields']}\n"
                            "            assert all(name in fields for name in expected), f'the dashboard form of {kind} has the three "
                            "settings'\n"
                            '\n',
                            'def check_block_layout(builder):\n'
                            '    """simple-blocks-v1: no per-block width, position, alignment or paragraph style (the section layout and '
                            'the central typography decide);\n'
                            '    the card of a block is short (rarely used choices are folded); a plate with a photograph has the position '
                            'and colour of its text."""\n'
                            '    schema = builder.page_schema()\n'
                            "    for kind in ('text', 'quote', 'aside', 'photos', 'band', 'themes'):\n"
                            "        names = {f['name'] for t in schema['blockTypes'] if t['type'] == kind for f in t['fields']}\n"
                            "        assert not names & {'width', 'position', 'align', 'style', 'face', 'size'}, f'{kind}: the removed "
                            "settings must not come back ({sorted(names)})'\n"
                            "    text = {f['name']: f for t in schema['blockTypes'] if t['type'] == 'text' for f in t['fields']}\n"
                            "    assert [n for n, f in text.items() if not f.get('advanced')] == ['heading', 'body'], 'a text block shows "
                            "its heading and its text; the rest is folded'\n"
                            "    assert text['note'].get('advanced') and text['look'].get('advanced')\n"
                            "    aside = {f['name']: f for t in schema['blockTypes'] if t['type'] == 'aside' for f in t['fields']}\n"
                            "    assert set(aside) == {'text', 'look', 'photo', 'tint', 'pos', 'ink'}, sorted(aside)\n"
                            "    assert aside['pos']['showIf'] == {'look': ['panel'], 'photo': ['*']} and aside['ink']['showIf'] == "
                            "{'look': ['panel'], 'photo': ['*']}, 'position and colour belong to a plate with a photograph'\n"
                            "    assert [o[0] for o in aside['pos']['options']] == ['bottom', 'middle', 'top'] and [o[0] for o in "
                            "aside['ink']['options']] == ['light', 'dark']\n"
                            "    assert not any(o[0] == 'hand' for f in aside.values() if f.get('options') for o in f['options']), 'no "
                            "handwriting'\n"
                            "    css = (ROOT / 'templates/index.html').read_text(encoding='utf-8')\n"
                            "    for gone in ('data-w=', 'data-pos=', 'data-al=', 'data-st=', 'block-layout-v1', 'text-styles-v1', "
                            "'data-face', '--hand'):\n"
                            "        assert gone not in css, f'{gone} must be gone from the template'\n"
                            "    assert '.quote-panel { width:fit-content; max-width:min(100%,34rem)' in css, 'the plate is as wide as its "
                            "text, not as the column'\n"
                            '    assert \'.quote-panel[data-at="top"]\' in css and \'.quote-panel[data-at="middle"]\' in css and '
                            '\'.quote-panel[data-ink="dark"]\' in css\n'
                            '    # an old text with the removed keys and old looks still builds; the keys are dropped, "hand" becomes the '
                            'nearest look\n'
                            "    block = builder.clean_block({'type': 'text', 'body': 'Hi', 'look': 'hand', 'style': '2', 'width': 'wide', "
                            "'align': 'right', 'position': 'right'}, [])\n"
                            "    assert block['look'] == 'finale' and 'style' not in block and 'width' not in block and 'align' not in "
                            'block\n'
                            "    block = builder.clean_block({'type': 'aside', 'text': 'Hi', 'look': 'hand', 'face': 'caps'}, [])\n"
                            "    assert block['look'] == 'quiet' and 'face' not in block\n"
                            "    block = builder.clean_block({'type': 'aside', 'text': 'Hi', 'look': 'panel', 'pos': 'sideways', 'ink': "
                            "'pink'}, [])\n"
                            "    assert block['pos'] == 'bottom' and block['ink'] == 'light', 'wrong choices fall back to the defaults'\n"
                            "    admin = (ROOT / 'admin/index.html').read_text(encoding='utf-8')\n"
                            '    for needle in (\'class: \\\'adv\\\'\', \'goesToRail\', \'showIfOk\', "vals.includes(\'*\')"):\n'
                            "        assert needle in admin, f'dashboard: {needle}'\n"
                            '\n'
                            '\n'
                            'def check_nav_and_seo(builder):\n'
                            '    """nav-v1: quick navigation at the top of the first screen (not on the photograph) and the buttons after '
                            'the sessions; seo-v1: keywords and the preview of a link."""\n'
                            '    def build(mutate_home=None, sections=None, **site_extra):\n'
                            '        def mutate(work, site):\n'
                            "            site.update({'brand': 'Sport Intuitive | Intuition and Self-Discovery for Athletes', "
                            "'publish_ready': True, **site_extra})\n"
                            "            (work / 'content/sections.json').write_text(json.dumps(sections or sample_sections(builder), "
                            "ensure_ascii=False), encoding='utf-8')\n"
                            '            if mutate_home:\n'
                            "                data = json.loads((work / 'content/home_en.json').read_text(encoding='utf-8'))\n"
                            '                mutate_home(data)\n'
                            "                (work / 'content/home_en.json').write_text(json.dumps(data, ensure_ascii=False), "
                            "encoding='utf-8')\n"
                            '        return build_fixture(builder, mutate, posts=False)\n'
                            '\n'
                            '    temporary, work = build()\n'
                            '    with temporary:\n'
                            "        home = (work / '_site/index.html').read_text(encoding='utf-8')\n"
                            '        nav = re.search(r\'<header class="hero-nav">.*?</header>\', home, re.S).group(0)\n'
                            '        assert home.index(\'<header class="hero-nav">\') > home.index(\'class="hero-side"\') and '
                            'home.index(\'<header class="hero-nav">\') < home.index(\'<div class="hero-quote">\'), \'the menu stands above '
                            "the quotation, in the text half'\n"
                            '        assert home.index(\'<figure class="photo hero-photo">\') < home.index(\'<header class="hero-nav">\') '
                            'and \'</figure>\' in home[home.index(\'<figure class="photo hero-photo">\'):home.index(\'<header '
                            'class="hero-nav">\')], \'the menu is not inside the photograph\'\n'
                            '        assert \'<a class="nav-brand" href="#top">Sport Intuitive</a>\' in nav, \'the name before a vertical '
                            "bar'\n"
                            '        assert re.findall(r\'href="#(\\w+)"\', nav) == [\'top\', \'intro\', \'sessions\', \'change\', '
                            "'about', 'contact'], 'Sessions with its three sections, then My Story and Write to Me'\n"
                            "        for text in ('>Sessions</button>', '>Intuition in sport</a>', '>Intuition session</a>', '>Reflection "
                            "session</a>', '>My Story</a>', '>Write to Me</a>', '>Menu</button>'):\n"
                            "            assert text in nav, f'menu text {text}'\n"
                            '        assert \'aria-haspopup="true"\' in nav and \'aria-expanded="false"\' in nav and \'aria-label="Main"\' '
                            'in nav\n'
                            "        for sid in ('intro', 'sessions', 'change', 'about', 'contact'):\n"
                            '            assert f\'id="{sid}"\' in home, f\'the target {sid} exists\'\n'
                            '        ctas = re.findall(r\'<div class="sec-cta" data-cta="(\\w+)"><a class="button button-primary" '
                            'href="#contact">Arrange an introductory conversation</a></div>\', home)\n'
                            "        assert ctas == ['sessions', 'change'], 'one button after each of the two sessions'\n"
                            "        sessions = section_html(home, 'sessions')\n"
                            '        assert sessions.index(\'class="b b-themes themes"\') < sessions.index(\'class="sec-cta"\'), \'the '
                            "button follows the description of the session'\n"
                            "        assert 'sec-cta' not in section_html(home, 'about') and 'sec-cta' not in section_html(home, 'intro')\n"
                            '        assert \'nav-toggle\' in home and "navBox.addEventListener(\'click\'" in home, \'the menu button and '
                            "its script'\n"
                            '\n'
                            "    # labels are the owner's; an absent section leaves its item out; no form: no link to it, the buttons use "
                            'the email or disappear\n'
                            "    sections = {'sections': [s for s in sample_sections(builder)['sections'] if s['id'] != 'about']}\n"
                            "    temporary, work = build(lambda d: d['nav'].update({'write': 'Contact me', 'cta': 'Book a call'}), "
                            "sections, contact_form_enabled=False, email='me@example.org')\n"
                            '    with temporary:\n'
                            "        home = (work / '_site/index.html').read_text(encoding='utf-8')\n"
                            '        nav = re.search(r\'<header class="hero-nav">.*?</header>\', home, re.S).group(0)\n'
                            "        assert '#about' not in nav and '#contact' not in nav and 'Contact me' not in nav, 'no section, no "
                            "menu item'\n"
                            '        assert re.findall(r\'<a class="button button-primary" href="(mailto:[^"]+)">Book a call</a>\', home) '
                            "and home.count('data-cta=') == 2, 'without the form the buttons write an email'\n"
                            "    temporary, work = build(contact_form_enabled=False, email='')\n"
                            '    with temporary:\n'
                            "        home = (work / '_site/index.html').read_text(encoding='utf-8')\n"
                            "        assert 'data-cta=' not in home, 'a button that leads nowhere is not drawn'\n"
                            '\n'
                            '    # seo-v1\n'
                            '    def seo(d):\n'
                            "        d['meta'].update({'title': 'Intuition coaching', 'description': 'A calm place.', 'keywords': "
                            "'intuition, sport ; reflection\\nsessions', 'og_title': 'Share title', 'og_description': 'Share text'})\n"
                            "        d['meta_notes'].update({'title': 'Notes on intuition', 'description': 'Short reflections.', "
                            "'keywords': 'notes, writing'})\n"
                            '    temporary, work = build(seo)\n'
                            '    with temporary:\n'
                            "        home = (work / '_site/index.html').read_text(encoding='utf-8')\n"
                            '        assert \'<meta name="keywords" content="intuition, sport, reflection, sessions">\' in home\n'
                            '        assert \'<meta property="og:title" content="Share title">\' in home and \'<meta '
                            'property="og:description" content="Share text">\' in home\n'
                            '        assert \'<meta name="twitter:title" content="Share title">\' in home and \'<meta name="description" '
                            'content="A calm place.">\' in home\n'
                            '        assert re.search(r\'"meta\\.ogTitle":\\s*"Share title"\', home), \'the script keeps the same preview '
                            "text'\n"
                            "        archive = (work / '_site/en/articles/index.html').read_text(encoding='utf-8')\n"
                            '        assert \'<title>Notes on intuition\' in archive and \'<meta name="description" content="Short '
                            'reflections.">\' in archive and \'<meta name="keywords" content="notes, writing">\' in archive\n'
                            "    temporary, work = build(lambda d: d['meta'].update({'title': 'Plain', 'description': 'Plain text.'}))\n"
                            '    with temporary:\n'
                            "        home = (work / '_site/index.html').read_text(encoding='utf-8')\n"
                            '        assert \'name="keywords"\' not in home, \'no keywords, no tag\'\n'
                            '        assert re.search(r\'<meta property="og:title" content="Plain — Sport Intuitive\', home) and \'<meta '
                            'property="og:description" content="Plain text.">\' in home, \'empty preview fields follow the page title and '
                            "description'\n"
                            "        archive = (work / '_site/en/articles/index.html').read_text(encoding='utf-8')\n"
                            '        assert \'name="keywords"\' not in archive\n'
                            '\n'),
                           ('def check_text_styles(builder):\n'
                            '    """text-styles-v1: «Стиль абзацев» это настройка блока «Текст» и «Цитата»; стили 1–4 одинаковы в любом '
                            'разделе.\n'
                            '    Страница своя: проверка не зависит от того, что владелица написала в content/sections.json."""\n'
                            "    values = ['auto', '1', '2', '3', '4']\n"
                            "    for kind in ('text', 'quote'):\n"
                            "        fields = {f['name']: f for f in builder.BLOCK_TYPES[kind]['fields']}\n"
                            "        assert 'style' in fields and fields['style']['type'] == 'select' and fields['style']['default'] == "
                            "'auto', f'{kind}: style setting'\n"
                            "        assert [o[0] for o in fields['style']['options']] == values, f'{kind}: the presets'\n"
                            "        assert builder.default_block(kind)['style'] == 'auto', 'a new block keeps the look of its section'\n"
                            "    for kind in ('aside', 'photos', 'band', 'themes'):\n"
                            "        assert 'style' not in {f['name'] for f in builder.BLOCK_TYPES[kind]['fields']}, f'{kind}: no text "
                            "presets'\n"
                            '\n'
                            '    def text(**extra):\n'
                            "        return {'type': 'text', 'heading': '', 'body': 'Words.', 'note': '', 'look': 'plain', **extra}\n"
                            "    data = {'sections': [\n"
                            "        {'id': 'story', 'type': 'text', 'title': 'Story', 'layout': 'centered', 'blocks': [\n"
                            "            text(), text(style='1'), {'type': 'quote', 'text': 'A quote.', 'size': 'auto', 'style': '1'},\n"
                            "            {'type': 'quote', 'text': 'Another.', 'size': 'auto', 'style': '3'}, text(style='9')]},\n"
                            "        {'id': 'contact', 'type': 'contact'}, {'id': 'qa', 'type': 'qa'}]}\n"
                            '\n'
                            '    def mutate(work, site):\n'
                            "        (work / 'content/sections.json').write_text(json.dumps(data, ensure_ascii=False), encoding='utf-8')\n"
                            '    temporary, work = build_fixture(builder, mutate, posts=False)\n'
                            '    with temporary:\n'
                            "        home = (work / '_site/index.html').read_text(encoding='utf-8')\n"
                            "        css = (work / '_site/assets/site.css').read_text(encoding='utf-8')\n"
                            "        schema = json.loads((work / '_site/admin/schema.json').read_text(encoding='utf-8'))\n"
                            "        story = section_html(home, 'story')\n"
                            '        tag = lambda n: re.search(r\'<(?:div|blockquote) class="b [^"]*" data-blk="1\\.\' + str(n) + '
                            'r\'"[^>]*>\', story).group(0)\n'
                            "        assert 'data-st' not in tag(1), 'no choice, no attribute'\n"
                            '        assert \'data-st="1"\' in tag(2), \'a text block takes the preset\'\n'
                            '        assert tag(3).startswith(\'<blockquote class="b b-quote pull\') and \'data-st="1"\' in tag(3), \'a '
                            "quote takes the preset too: it can look like the main text'\n"
                            '        assert \'data-st="3"\' in tag(4), \'preset 3\'\n'
                            "        assert 'data-st' not in tag(5), 'a preset the dashboard does not offer is ignored'\n"
                            "        assert 'text-styles-v1' in css\n"
                            "        for n in '1234':\n"
                            '            assert f\'.sec .blocks > .b[data-st="{n}"] p\' in css, f\'css of preset {n}\'\n'
                            '        assert \'.sec .blocks > .b[data-st="1"], .sec .blocks > .b[data-st="1"] p { font:var(--type-read)\' '
                            "in css, 'style 1 is the main text of the site'\n"
                            "        assert css.index('text-styles-v1') > css.index('.sec:not(.sec-centered) .b-text:not(.b-dropcap) p'), "
                            "'the presets come after the section rules, so they win'\n"
                            "        for kind in ('text', 'quote'):\n"
                            "            fields = {f['name']: f for t in schema['page']['blockTypes'] if t['type'] == kind for f in "
                            "t['fields']}\n"
                            "            assert 'style' in fields, f'the dashboard form of {kind} has the presets'\n"
                            '\n',
                            'def check_text_styles(builder):\n'
                            '    """The central typography is the only place of sizes: no preset, no size in a block."""\n'
                            "    assert not hasattr(builder, 'BLOCK_LAYOUT_FIELDS') and not hasattr(builder, 'QUOTE_SIZES') and not "
                            "hasattr(builder, 'HERO_FONTS') and not hasattr(builder, 'ASIDE_FACES')\n"
                            "    sizes = (ROOT / 'fonts/fonts.css').read_text(encoding='utf-8')\n"
                            "    assert sizes.count('typography-v1') == 1 and sizes.rstrip().endswith('}')\n"
                            '\n'),
                           ("    assert '.tabs{display:flex' in admin and 'border-radius:999px' in admin, 'tabs: a pill bar, like the "
                            "toolbar in Docs'\n"
                            "    for tab in ('photos', 'texts', 'privacy', 'requests', 'settings'):\n"
                            "        assert f'.tabs [data-tab={tab}]{{--ic:url(' in admin, f'tab icon: {tab}'\n",
                            "    assert '.tabs{display:flex' in admin and 'border-radius:999px' in admin, 'tabs: a pill bar, like the "
                            "toolbar in Docs'\n"
                            "    for tab in ('photos', 'texts', 'seo', 'privacy', 'requests', 'settings'):\n"
                            "        assert f'.tabs [data-tab={tab}]{{--ic:url(' in admin, f'tab icon: {tab}'\n"),
                           ("    assert 'button.btn{' in admin or 'button.btn,' in admin, 'filled pill buttons'\n"
                            "    assert admin.count('fonts.googleapis') == 1, 'only the rich-text editor loads web fonts'\n"
                            '\n',
                            "    assert 'button.btn{' in admin or 'button.btn,' in admin, 'filled pill buttons'\n"
                            "    assert 'fonts.googleapis' not in admin, 'the dashboard loads no web font from a third party'\n"
                            '\n'),
                           ('    check_block_layout(builder)\n    check_text_styles(builder)\n',
                            '    check_block_layout(builder)\n    check_nav_and_seo(builder)\n    check_text_styles(builder)\n')],
 'templates/index.html': [('  <meta name="description" content="">\n  <meta property="og:type" content="website">\n',
                           '  <meta name="description" content="">\n'
                           '  <meta name="keywords" content="">\n'
                           '  <meta property="og:type" content="website">\n'),
                          ('    :root {\n'
                           '      --serif:"Source Serif 4",Georgia,"Palatino Linotype",serif;\n'
                           '      --sans:"Inter",-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,Arial,sans-serif;\n'
                           '      --hand:"Caveat","Segoe Script","Bradley Hand","Comic Sans MS",cursive;\n'
                           '      --ease:cubic-bezier(.16,1,.3,1);\n',
                           '    :root {\n'
                           '      --serif:var(--font-heading);   /* старые имена остались как псевдонимы: сами шрифты и размеры заданы в '
                           'fonts/fonts.css (typography-v1) */\n'
                           '      --sans:var(--font-body);\n'
                           '      --ease:cubic-bezier(.16,1,.3,1);\n'),
                          ('      --float-hi:0 1px 0 rgba(255,255,255,.4) inset,0 22px 36px -16px rgba(6,18,30,.6),0 8px 16px -8px '
                           'rgba(6,18,30,.3);\n'
                           '      /* text-system-v1. Три вида текста определены здесь один раз: меняйте значения, и вся страница последует '
                           'за ними.\n'
                           '         Текст (body): спокойный, для чтения. Цитата (quote): выразительная, цветом и размером. Фраза '
                           '(statement): отдельное высказывание.\n'
                           '         Рукописный Caveat (--type-hand) нужен только там, где выбран «рукописью» или «на плашке». */\n'
                           '      --type-body:400 clamp(1.08rem,1.4vw,1.2rem)/1.8 var(--serif);\n'
                           '      --type-lead:400 clamp(1.4rem,2.6vw,2.1rem)/1.35 var(--serif);\n'
                           '      --type-quote:400 clamp(1.5rem,2.6vw,2.2rem)/1.34 var(--serif);\n'
                           '      --type-quote-long:400 clamp(1.2rem,1.9vw,1.55rem)/1.5 var(--serif);\n'
                           '      --type-statement:500 clamp(1.75rem,3.2vw,2.8rem)/1.26 var(--serif);\n'
                           '      --type-hand:500 clamp(2rem,3.6vw,3.2rem)/1.2 var(--hand);\n'
                           '      --type-read:400 clamp(1.02rem,1.3vw,1.12rem)/1.85 var(--sans);   /* основной текст разделов: один вид, '
                           'как в «Intuition sessions» */\n'
                           '      --type-panel:500 clamp(1.45rem,2.4vw,2rem)/1.4 var(--serif);\n'
                           '    }\n',
                           '      --float-hi:0 1px 0 rgba(255,255,255,.4) inset,0 22px 36px -16px rgba(6,18,30,.6),0 8px 16px -8px '
                           'rgba(6,18,30,.3);\n'
                           '      /* typography-v1: размеры, шрифты и отступы заданы один раз в fonts/fonts.css (--fs-*, --lh-*, --gap-*). '
                           'Здесь только готовые наборы из них. */\n'
                           '      --type-body:400 var(--fs-body)/var(--lh-body) var(--font-body);\n'
                           '      --type-lead:400 var(--fs-quote)/var(--lh-quote) var(--font-heading);\n'
                           '      --type-quote:italic 400 var(--fs-quote)/var(--lh-quote) var(--font-heading);\n'
                           '      --type-read:var(--type-body);\n'
                           '      --type-small:400 var(--fs-small)/1.65 var(--font-body);\n'
                           '    }\n'),
                          ('    /* Light bands are warm sand, never white or cool grey: easier on the eyes after a dark band. */\n'
                           '    .band { position:relative; isolation:isolate; padding:calc(var(--blend) + clamp(12px,2vw,36px)) 0 '
                           'clamp(56px,7vw,104px); color:var(--c-text); background:var(--c-bg); }\n'
                           '    .band > .container, .band > .hero-grid { position:relative; z-index:1; }\n',
                           '    /* Light bands are warm sand, never white or cool grey: easier on the eyes after a dark band. */\n'
                           '    .band { position:relative; isolation:isolate; padding:calc(var(--blend) + clamp(12px,2vw,36px)) 0 '
                           'var(--section-pad); color:var(--c-text); background:var(--c-bg); }\n'
                           '    .band > .container, .band > .hero-grid { position:relative; z-index:1; }\n'),
                          ('    html { scroll-behavior:smooth; scroll-padding-top:0; }\n'
                           '    body { margin:0; min-width:320px; color:var(--text); background:var(--bg); font-family:var(--sans); '
                           'line-height:1.65; -webkit-font-smoothing:antialiased; overflow-x:hidden; }\n'
                           '    main { overflow-x:clip; }\n',
                           '    html { scroll-behavior:smooth; scroll-padding-top:0; }\n'
                           '    body { margin:0; min-width:320px; color:var(--text); background:var(--bg); font:400 '
                           'var(--fs-body)/var(--lh-body) var(--font-body); -webkit-font-smoothing:antialiased; overflow-x:hidden; }\n'
                           '    main { overflow-x:clip; }\n'),
                          ('    .container { width:min(1200px,calc(100% - 48px)); margin-inline:auto; }\n'
                           '    .title { font:500 clamp(2rem,4.2vw,3.4rem)/1.12 var(--serif); letter-spacing:-.025em; margin:0 0 '
                           'clamp(20px,3vw,32px); color:var(--c-text); }\n'
                           '    .lead { font-size:clamp(1.03rem,1.35vw,1.15rem); line-height:1.85; color:var(--c-muted); max-width:58ch; '
                           '}\n'
                           '    .lead + .lead { margin-top:1.2em; }\n',
                           '    .container { width:min(1200px,calc(100% - 48px)); margin-inline:auto; }\n'
                           '    .title { font:500 var(--fs-h2)/var(--lh-h2) var(--font-heading); letter-spacing:0; margin:0 0 '
                           'var(--gap-h2); color:var(--c-text); }\n'
                           '    .lead { font:var(--type-body); color:var(--c-text); max-width:var(--measure); }\n'
                           '    .lead + .lead { margin-top:1.2em; }\n'),
                          ('    /* ---------- Buttons and fields ---------- */\n'
                           '    .button { display:inline-flex; align-items:center; justify-content:center; gap:10px; min-height:52px; '
                           'padding:13px 32px; border:1px solid var(--border); border-radius:var(--r-pill); background:var(--glass); '
                           'color:var(--text); font-weight:650; font-size:.95rem; letter-spacing:.005em; text-align:center; '
                           'box-shadow:var(--float); transition:transform .5s var(--ease),box-shadow .5s var(--ease),background-color '
                           '.3s,border-color .3s,filter .3s; }\n'
                           '    .button:hover { transform:translateY(-3px); box-shadow:var(--float-hi); }\n',
                           '    /* ---------- Buttons and fields ---------- */\n'
                           '    .button { display:inline-flex; align-items:center; justify-content:center; gap:10px; min-height:52px; '
                           'padding:13px 32px; border:1px solid var(--border); border-radius:var(--r-pill); background:var(--glass); '
                           'color:var(--text); font:600 var(--fs-button)/1.2 var(--font-body); text-align:center; box-shadow:var(--float); '
                           'transition:transform .5s var(--ease),box-shadow .5s var(--ease),background-color .3s,border-color .3s,filter '
                           '.3s; }\n'
                           '    .button:hover { transform:translateY(-3px); box-shadow:var(--float-hi); }\n'),
                          ('    .photo.has-photo .ph { display:none; }\n'
                           '    .slot-badge { position:absolute; left:12px; top:12px; z-index:30; padding:8px 15px; '
                           'border-radius:var(--r-pill); background:#ffd23f; color:#111; font:800 .95rem/1 Inter,system-ui,sans-serif; '
                           'letter-spacing:.02em; box-shadow:0 10px 22px -8px rgba(0,0,0,.55); pointer-events:none; }\n'
                           '    .show-slots .photo { outline:3px dashed #ffd23f; outline-offset:-3px; }\n',
                           '    .photo.has-photo .ph { display:none; }\n'
                           '    .slot-badge { position:absolute; left:12px; top:12px; z-index:30; padding:8px 15px; '
                           'border-radius:var(--r-pill); background:#ffd23f; color:#111; font:800 .95rem/1 system-ui,sans-serif; '
                           'letter-spacing:.02em; box-shadow:0 10px 22px -8px rgba(0,0,0,.55); pointer-events:none; }\n'
                           '    .show-slots .photo { outline:3px dashed #ffd23f; outline-offset:-3px; }\n'),
                          ('    .hero-photo > img { object-position:var(--hx,88%) var(--hy,42%); transform:scale(var(--hz,1)); '
                           'transform-origin:var(--hx,88%) var(--hy,42%); }   /* 88% 42%: прежнее положение, если кадрирование не задано '
                           '*/\n'
                           '    .hero-quote { align-self:center; padding:clamp(40px,6vw,96px) max(24px,calc((100vw - 1200px) / 2)) '
                           'clamp(40px,6vw,96px) clamp(24px,4vw,72px); }\n'
                           '    .hero-quote::before { content:""; display:block; width:64px; height:3px; '
                           'margin-bottom:clamp(24px,3vw,40px); background:linear-gradient(90deg,var(--blue-hi),var(--green-hi)); }\n'
                           '    .hero-q1 { font:500 clamp(2.2rem,4vw,4rem)/1.08 var(--serif); letter-spacing:-.03em; animation:riseIn 1.6s '
                           'var(--ease) .5s both; }\n'
                           '    .hero-q2 { margin-top:clamp(22px,3vw,36px); max-width:24em; font:400 clamp(1.05rem,1.5vw,1.3rem)/1.6 '
                           'var(--serif); color:var(--c-muted); animation:riseIn 1.6s var(--ease) 1.1s both; }\n'
                           '\n',
                           '    .hero-photo > img { object-position:var(--hx,88%) var(--hy,42%); transform:scale(var(--hz,1)); '
                           'transform-origin:var(--hx,88%) var(--hy,42%); }   /* 88% 42%: прежнее положение, если кадрирование не задано '
                           '*/\n'
                           '    .hero-side { display:flex; flex-direction:column; min-width:0; }\n'
                           '    .hero-quote { flex:1; display:flex; flex-direction:column; justify-content:center; '
                           'padding:clamp(28px,4vw,64px) max(24px,calc((100vw - 1200px) / 2)) clamp(40px,6vw,96px) clamp(24px,4vw,72px); '
                           '}   /* the quotation stands in the middle of what the menu leaves free */\n'
                           '    .hero-quote::before { content:""; display:block; width:64px; height:3px; '
                           'margin-bottom:clamp(24px,3vw,40px); background:linear-gradient(90deg,var(--blue-hi),var(--green-hi)); }\n'
                           '    .hero-q1 { font:500 var(--fs-h1)/var(--lh-h1) var(--font-heading); letter-spacing:0; animation:riseIn 1.6s '
                           'var(--ease) .5s both; }\n'
                           '    .hero-q2 { margin-top:var(--gap-h1); max-width:24em; font:var(--type-body); color:var(--c-muted); '
                           'animation:riseIn 1.6s var(--ease) 1.1s both; }\n'
                           '\n'),
                          ('    .sec-head .title { margin:0; max-width:24em; }\n'
                           '    .sec-head .title-long { font-size:clamp(1.8rem,3.4vw,2.8rem); max-width:19em; }\n'
                           '    .sec-centered .sec-head { max-width:46rem; margin-inline:auto; text-align:center; }\n',
                           '    .sec-head .title { margin:0; max-width:24em; }\n'
                           '    .sec-head .title-long { max-width:19em; }\n'
                           '    .sec-centered .sec-head { max-width:46rem; margin-inline:auto; text-align:center; }\n'),
                          ('    .b-text { color:var(--c-text); }\n'
                           '    .b-text p { font:var(--type-body); color:var(--c-text); max-width:56ch; }\n'
                           '    .b-text p + p { margin-top:1.1em; }\n'
                           '    .b-text.has-h { margin-top:clamp(34px,5vw,64px); padding:0; }   /* подзаголовок отделяется воздухом, а не '
                           'линией */\n'
                           '    .b-text.has-h h3 { margin-bottom:10px; font:500 clamp(1.25rem,2vw,1.6rem)/1.25 var(--serif); '
                           'color:var(--c-text); }\n'
                           '    .b-text.has-h p { font:400 clamp(1.02rem,1.3vw,1.12rem)/1.85 var(--sans); color:var(--c-muted); '
                           'max-width:62ch; }\n'
                           '    .blocks > .b-text.has-h:first-child { margin-top:0; padding-top:0; border-top:0; }\n'
                           '    .b-dropcap p { font-size:clamp(1.08rem,1.45vw,1.22rem); line-height:1.95; }\n'
                           '    .b-dropcap p:first-of-type::first-letter { float:left; padding:.07em .1em 0 0; font:500 3.7em/.82 '
                           'var(--serif); color:var(--c-a); }\n'
                           '    .b-lead { max-width:24em; font:var(--type-lead); letter-spacing:-.01em; color:var(--c-text); }\n'
                           '    .b-lead p + p { margin-top:.8em; }\n'
                           '    .blocks > .b-lead { margin-bottom:clamp(14px,3vw,36px); }\n'
                           '    .sec-centered .b-lead { margin-inline:auto; text-align:center; font:400 clamp(1.25rem,2.1vw,1.7rem)/1.45 '
                           'var(--serif); color:var(--c-a); }\n'
                           '    .b-panel { display:grid; gap:14px; padding:clamp(24px,3.4vw,40px); background:var(--c-panel); '
                           'border-left:3px solid var(--c-b); }\n'
                           '    .b-panel h3 { font:500 clamp(1.25rem,2vw,1.6rem)/1.25 var(--serif); }\n'
                           '    .b-panel p { color:var(--c-muted); line-height:1.8; }\n'
                           '    .b p.b-note, .b-lead p.b-note { margin-top:1em; font:400 .92rem/1.7 var(--sans); color:var(--c-muted); }\n'
                           '    .b-panel p.b-note { margin:0; color:var(--c-text); }\n'
                           '    /* Quotation: upright serif, accent colour, larger and set in by space. No italics, no rule. */\n'
                           '    .pull { margin:clamp(18px,2.4vw,30px) 0; padding:0; font:var(--type-quote); letter-spacing:-.012em; '
                           'color:var(--c-a); max-width:none; white-space:pre-line; text-wrap:pretty; }\n'
                           '    .pull-long { font:var(--type-quote-long); max-width:none; }\n'
                           '    .pull:empty { display:none; }\n',
                           '    .b-text { color:var(--c-text); }\n'
                           '    .b-text p { font:var(--type-body); color:var(--c-text); max-width:var(--measure); }\n'
                           '    .b-text p + p { margin-top:var(--gap-p); }\n'
                           '    .b-text.has-h { margin-top:clamp(34px,5vw,64px); padding:0; }   /* подзаголовок отделяется воздухом, а не '
                           'линией */\n'
                           '    .b-text.has-h h3 { margin-bottom:12px; font:500 var(--fs-h3)/var(--lh-h3) var(--font-body); '
                           'color:var(--c-text); }\n'
                           '    .b-text.has-h p { font:var(--type-body); color:var(--c-text); max-width:var(--measure); }\n'
                           '    .blocks > .b-text.has-h:first-child { margin-top:0; padding-top:0; border-top:0; }\n'
                           '        .b-dropcap p:first-of-type::first-letter { float:left; padding:.07em .1em 0 0; font:500 3.7em/.82 '
                           'var(--serif); color:var(--c-a); }\n'
                           '    .b-lead { max-width:24em; font:var(--type-lead); color:var(--c-text); }\n'
                           '    .b-lead p + p { margin-top:.8em; }\n'
                           '    .blocks > .b-lead { margin-bottom:clamp(14px,3vw,36px); }\n'
                           '    .sec-centered .b-lead { margin-inline:auto; text-align:center; font:var(--type-lead); color:var(--c-a); }\n'
                           '    .b-panel { display:grid; gap:14px; padding:clamp(24px,3.4vw,40px); background:var(--c-panel); '
                           'border-left:3px solid var(--c-b); }\n'
                           '    .b-panel h3 { font:500 var(--fs-h3)/var(--lh-h3) var(--font-body); }\n'
                           '    .b-panel p { color:var(--c-text); }\n'
                           '    .b p.b-note, .b-lead p.b-note { margin-top:1em; font:var(--type-small); color:var(--c-muted); }\n'
                           '    .b-panel p.b-note { margin:0; color:var(--c-text); }\n'
                           '    /* Quotation: upright serif, accent colour, larger and set in by space. No italics, no rule. */\n'
                           '    .pull { margin:clamp(18px,2.4vw,30px) 0; padding:0; font:var(--type-quote); color:var(--c-a); '
                           'max-width:none; white-space:pre-line; text-wrap:pretty; }\n'
                           '    .pull:empty { display:none; }\n'),
                          ('    .quote-panel::before { content:""; position:absolute; inset:0; z-index:-1; '
                           'background:linear-gradient(180deg,rgba(6,18,30,.05),rgba(6,18,30,.72)); }\n'
                           '    .quote-text { margin:0; font:var(--type-hand); color:var(--c-a); text-wrap:balance; }\n'
                           '    .quote-panel .quote-text { color:#fff; text-shadow:0 2px 22px rgba(4,14,24,.55); }\n',
                           '    .quote-panel::before { content:""; position:absolute; inset:0; z-index:-1; '
                           'background:linear-gradient(180deg,rgba(6,18,30,.05),rgba(6,18,30,.72)); }\n'
                           '    .quote-text { margin:0; font:var(--type-quote); color:var(--c-a); text-wrap:balance; }\n'
                           '    .quote-panel .quote-text { color:#fff; text-shadow:0 2px 22px rgba(4,14,24,.55); }\n'),
                          ('    .aside-quiet { padding:clamp(8px,2vw,24px) 0; }\n'
                           '    .statement { margin:0; max-width:22em; font:var(--type-statement); letter-spacing:-.015em; '
                           'color:var(--c-text); text-wrap:balance; white-space:pre-line; }\n'
                           '    .sec-centered .aside-quiet { margin-inline:auto; text-align:center; }\n'
                           '    .sec-centered .aside-quiet .statement { margin-inline:auto; }\n'
                           '    .aside-hand { padding:clamp(8px,2vw,24px) 0; }\n'
                           '\n',
                           '    .aside-quiet { padding:clamp(8px,2vw,24px) 0; }\n'
                           '    .statement { margin:0; max-width:22em; font:var(--type-quote); color:var(--c-text); text-wrap:balance; '
                           'white-space:pre-line; }\n'
                           '    .sec-centered .aside-quiet { margin-inline:auto; text-align:center; }\n'
                           '    .sec-centered .aside-quiet .statement { margin-inline:auto; }\n'
                           '\n'),
                          ('    .b-photos.n3 .photo:nth-child(2) { margin-top:clamp(14px,3vw,40px); }\n'
                           '    .b-cap { grid-column:1/-1; display:flex; align-items:center; gap:16px; font:700 .74rem/1.2 var(--sans); '
                           'letter-spacing:.16em; text-transform:uppercase; color:var(--c-a); }\n'
                           '    .b-cap::after { content:""; flex:1; height:1px; background:var(--c-line); }\n',
                           '    .b-photos.n3 .photo:nth-child(2) { margin-top:clamp(14px,3vw,40px); }\n'
                           '    .b-cap { grid-column:1/-1; display:flex; align-items:center; gap:16px; font:400 var(--fs-caption)/1.4 '
                           'var(--font-body); color:var(--c-muted); }\n'
                           '    .b-cap::after { content:""; flex:1; height:1px; background:var(--c-line); }\n'),
                          ('    .finale .glyph { margin:0 auto 18px; width:40px; height:40px; }\n'
                           '    .finale h3 { margin:0 0 clamp(14px,2vw,24px); font:500 clamp(2rem,4.4vw,3.4rem)/1.12 var(--serif); '
                           'letter-spacing:-.025em; color:var(--c-text); }\n'
                           '    .finale p { margin:0 auto; max-width:28em; font:400 clamp(1.25rem,2.1vw,1.7rem)/1.55 var(--serif); '
                           'color:var(--c-text); }\n'
                           '    .finale p + p { margin-top:.8em; }\n'
                           '    .finale-hand .finale-note { margin:0 auto; font:500 clamp(2.1rem,5vw,3.8rem)/1.2 var(--hand); '
                           'color:var(--c-b); text-wrap:balance; }\n'
                           '\n',
                           '    .finale .glyph { margin:0 auto 18px; width:40px; height:40px; }\n'
                           '    .finale h3 { margin:0 0 var(--gap-h2); font:500 var(--fs-h2)/var(--lh-h2) var(--font-heading); '
                           'color:var(--c-text); }\n'
                           '    .finale p { margin:0 auto; max-width:28em; font:var(--type-lead); color:var(--c-text); }\n'
                           '    .finale p + p { margin-top:.8em; }\n'
                           '\n'),
                          ('    .themes { margin-top:clamp(64px,9vw,120px); }\n'
                           '    .themes-title { font:500 clamp(1.5rem,2.8vw,2.2rem)/1.2 var(--serif); letter-spacing:-.02em; '
                           'margin-bottom:14px; }\n'
                           '    .theme-grid { list-style:none; margin:clamp(28px,4vw,48px) 0 0; padding:0; display:grid; '
                           'grid-template-columns:repeat(3,minmax(0,1fr)); gap:0; }\n',
                           '    .themes { margin-top:clamp(64px,9vw,120px); }\n'
                           '    .themes-title { font:500 var(--fs-h3)/var(--lh-h3) var(--font-body); margin-bottom:14px; }\n'
                           '    .theme-grid { list-style:none; margin:clamp(28px,4vw,48px) 0 0; padding:0; display:grid; '
                           'grid-template-columns:repeat(3,minmax(0,1fr)); gap:0; }\n'),
                          ('    .glyph { display:block; width:36px; height:36px; margin-bottom:16px; fill:none; stroke:var(--c-a); '
                           'stroke-width:1.5; stroke-linecap:round; stroke-linejoin:round; }\n'
                           '    .theme strong { display:block; font:500 clamp(1.15rem,1.7vw,1.4rem)/1.25 var(--serif); }\n'
                           '    .theme span { display:block; margin-top:8px; max-width:40ch; color:var(--c-muted); font-size:.98rem; '
                           'line-height:1.7; }\n'
                           '\n',
                           '    .glyph { display:block; width:36px; height:36px; margin-bottom:16px; fill:none; stroke:var(--c-a); '
                           'stroke-width:1.5; stroke-linecap:round; stroke-linejoin:round; }\n'
                           '    .theme strong { display:block; font:600 var(--fs-h4)/var(--lh-h4) var(--font-body); }\n'
                           '    .theme span { display:block; margin-top:8px; max-width:40ch; color:var(--c-muted); font:var(--type-small); '
                           '}\n'
                           '\n'),
                          ('    .show-blocks [data-blk] { position:relative; outline:2px dashed #ffd23f; outline-offset:6px; }\n'
                           '    .num-badge { position:absolute; left:0; top:-18px; z-index:35; padding:6px 12px; '
                           'border-radius:var(--r-pill); background:#ffd23f; color:#111; font:800 .85rem/1 Inter,system-ui,sans-serif; '
                           'letter-spacing:.02em; box-shadow:0 10px 22px -8px rgba(0,0,0,.55); pointer-events:none; }\n'
                           '    .num-sec { left:auto; right:12px; top:12px; }\n',
                           '    .show-blocks [data-blk] { position:relative; outline:2px dashed #ffd23f; outline-offset:6px; }\n'
                           '    .num-badge { position:absolute; left:0; top:-18px; z-index:35; padding:6px 12px; '
                           'border-radius:var(--r-pill); background:#ffd23f; color:#111; font:800 .85rem/1 system-ui,sans-serif; '
                           'letter-spacing:.02em; box-shadow:0 10px 22px -8px rgba(0,0,0,.55); pointer-events:none; }\n'
                           '    .num-sec { left:auto; right:12px; top:12px; }\n'),
                          ('    .contact-links { display:grid; gap:10px; margin-top:clamp(24px,4vw,40px); max-width:380px; }\n'
                           '    .contact-links a { display:flex; justify-content:space-between; align-items:center; gap:14px; padding:15px '
                           '24px; border:1px solid var(--c-line); border-radius:var(--r-pill); background:rgba(255,255,255,.34); '
                           'box-shadow:var(--float); font-weight:650; font-size:.93rem; transition:transform .5s var(--ease),box-shadow '
                           '.5s var(--ease),background-color .3s,border-color .3s; }\n'
                           '    .contact-links a::after { content:"\\2192"; color:var(--c-a); transition:transform .5s var(--ease); }\n',
                           '    .contact-links { display:grid; gap:10px; margin-top:clamp(24px,4vw,40px); max-width:380px; }\n'
                           '    .contact-links a { display:flex; justify-content:space-between; align-items:center; gap:14px; padding:15px '
                           '24px; border:1px solid var(--c-line); border-radius:var(--r-pill); background:rgba(255,255,255,.34); '
                           'box-shadow:var(--float); font:600 var(--fs-button)/1.2 var(--font-body); transition:transform .5s '
                           'var(--ease),box-shadow .5s var(--ease),background-color .3s,border-color .3s; }\n'
                           '    .contact-links a::after { content:"\\2192"; color:var(--c-a); transition:transform .5s var(--ease); }\n'),
                          ('    .field { display:block; margin-bottom:16px; }\n'
                           '    .field span { display:block; margin:0 0 8px; font-size:.86rem; color:var(--c-muted); }\n'
                           '    .field input, .field textarea { width:100%; padding:14px 18px; border:1px solid var(--c-line); '
                           'border-radius:var(--r-soft); background:#f4ecda; color:#10243a; box-shadow:0 12px 24px -18px '
                           'rgba(16,36,58,.55); }\n',
                           '    .field { display:block; margin-bottom:16px; }\n'
                           '    .field span { display:block; margin:0 0 8px; font:500 var(--fs-label)/1.4 var(--font-body); '
                           'color:var(--c-muted); }\n'
                           '    .field input, .field textarea { width:100%; padding:14px 18px; border:1px solid var(--c-line); '
                           'border-radius:var(--r-soft); background:#f4ecda; color:#10243a; box-shadow:0 12px 24px -18px '
                           'rgba(16,36,58,.55); }\n'),
                          ('    .hp { position:absolute!important; left:-9999px!important; width:1px; height:1px; opacity:0; }\n'
                           '    .form-status { min-height:1.6em; margin-top:12px; font-size:.92rem; color:var(--c-muted); }\n'
                           '    .form-status.is-error { color:#b64c56; }\n'
                           '    .form-note { margin-top:10px; font-size:.8rem; line-height:1.6; color:var(--c-muted); }\n'
                           '    .form-note a { text-decoration:underline; text-underline-offset:3px; }\n'
                           '    .form-sent { display:grid; place-content:center; min-height:260px; text-align:center; font:500 '
                           'clamp(1.8rem,3.4vw,2.6rem)/1.35 var(--hand); color:var(--c-a); }\n'
                           '\n',
                           '    .hp { position:absolute!important; left:-9999px!important; width:1px; height:1px; opacity:0; }\n'
                           '    .form-status { min-height:1.6em; margin-top:12px; font:var(--type-small); color:var(--c-muted); }\n'
                           '    .form-status.is-error { color:#b64c56; }\n'
                           '    .form-note { margin-top:10px; font:400 var(--fs-caption)/1.6 var(--font-body); color:var(--c-muted); }\n'
                           '    .form-note a { text-decoration:underline; text-underline-offset:3px; }\n'
                           '    .form-sent { display:grid; place-content:center; min-height:260px; text-align:center; '
                           'font:var(--type-lead); color:var(--c-a); }\n'
                           '\n'),
                          ('    .free { display:grid; grid-template-columns:minmax(0,1fr) auto; gap:clamp(24px,5vw,72px); '
                           'align-items:center; margin-top:clamp(48px,7vw,96px); padding:clamp(28px,5vw,64px); color:#fff; '
                           'background:linear-gradient(120deg,#0e5560,#1b7f6c); }\n'
                           '    .free h3 { font:500 clamp(1.6rem,3vw,2.4rem)/1.2 var(--serif); letter-spacing:-.015em; margin-bottom:14px; '
                           '}\n'
                           '    .free p { color:rgba(255,255,255,.9); line-height:1.8; max-width:52ch; }\n'
                           '    .free .button { color:#fff; border-color:rgba(255,255,255,.62); background:rgba(255,255,255,.1); '
                           'white-space:nowrap; }\n',
                           '    .free { display:grid; grid-template-columns:minmax(0,1fr) auto; gap:clamp(24px,5vw,72px); '
                           'align-items:center; margin-top:clamp(48px,7vw,96px); padding:clamp(28px,5vw,64px); color:#fff; '
                           'background:linear-gradient(120deg,#0e5560,#1b7f6c); }\n'
                           '    .free h3 { font:500 var(--fs-h3)/var(--lh-h3) var(--font-body); margin-bottom:14px; }\n'
                           '    .free p { color:rgba(255,255,255,.92); font:var(--type-body); max-width:var(--measure); }\n'
                           '    .free .button { color:#fff; border-color:rgba(255,255,255,.62); background:rgba(255,255,255,.1); '
                           'white-space:nowrap; }\n'),
                          ('    .qa .split { grid-template-columns:minmax(0,.62fr) minmax(0,1.38fr); }\n'
                           '    .qa-ask { display:inline-flex; align-items:center; gap:12px; margin-top:clamp(20px,3vw,32px); padding:12px '
                           '0; font-weight:650; color:var(--c-a); border-bottom:1px solid currentColor; }\n'
                           '    .qa-ask::after { content:"\\2192"; transition:transform .5s var(--ease); }\n',
                           '    .qa .split { grid-template-columns:minmax(0,.62fr) minmax(0,1.38fr); }\n'
                           '    .qa-ask { display:inline-flex; align-items:center; gap:12px; margin-top:clamp(20px,3vw,32px); padding:12px '
                           '0; font:600 var(--fs-button)/1.4 var(--font-body); color:var(--c-a); border-bottom:1px solid currentColor; }\n'
                           '    .qa-ask::after { content:"\\2192"; transition:transform .5s var(--ease); }\n'),
                          ('    .qa-body { counter-reset:qa; display:grid; gap:clamp(36px,5vw,60px); }\n'
                           '    .qa-group-title { display:flex; align-items:center; gap:18px; margin-bottom:6px; font:700 .76rem/1.2 '
                           'var(--sans); letter-spacing:.16em; text-transform:uppercase; color:var(--c-a); }\n'
                           '    .qa-group-title::after { content:""; flex:1; height:1px; background:var(--c-line); }\n',
                           '    .qa-body { counter-reset:qa; display:grid; gap:clamp(36px,5vw,60px); }\n'
                           '    .qa-group-title { display:flex; align-items:center; gap:18px; margin-bottom:6px; font:600 '
                           'var(--fs-caption)/1.3 var(--font-body); letter-spacing:.06em; text-transform:uppercase; color:var(--c-a); }\n'
                           '    .qa-group-title::after { content:""; flex:1; height:1px; background:var(--c-line); }\n'),
                          ('    .qa summary::-webkit-details-marker { display:none; }\n'
                           '    .qa-n::before { content:counter(qa,decimal-leading-zero); font:500 .95rem/1 var(--serif); '
                           'letter-spacing:.06em; font-variant-numeric:tabular-nums; color:var(--c-a); }\n'
                           '    .qa-q { font:500 clamp(1.1rem,1.7vw,1.4rem)/1.35 var(--serif); letter-spacing:-.01em; color:var(--c-text); '
                           'text-wrap:balance; }\n'
                           '    .qa summary::after { content:""; flex:none; width:40px; height:40px; border:1px solid var(--c-line); '
                           'border-radius:50%; color:var(--c-a); background:linear-gradient(currentColor,currentColor) center/14px 2px '
                           'no-repeat,linear-gradient(currentColor,currentColor) center/2px 14px '
                           'no-repeat,linear-gradient(160deg,rgba(141,189,240,.18),rgba(141,189,240,.05)); background-size:14px 2px,2px '
                           '14px,100% 100%; box-shadow:0 12px 22px -12px rgba(2,10,18,.85),inset 0 1px 0 rgba(255,255,255,.14); '
                           'transition:transform .5s var(--ease),translate .45s var(--ease),border-color .3s ease,background-size .4s '
                           'var(--ease),box-shadow .45s var(--ease); }\n',
                           '    .qa summary::-webkit-details-marker { display:none; }\n'
                           '    .qa-n::before { content:counter(qa,decimal-leading-zero); font:500 var(--fs-small)/1 var(--font-body); '
                           'letter-spacing:.04em; font-variant-numeric:tabular-nums; color:var(--c-a); }\n'
                           '    .qa-q { font:600 var(--fs-h4)/var(--lh-h4) var(--font-body); color:var(--c-text); text-wrap:balance; }\n'
                           '    .qa summary::after { content:""; flex:none; width:40px; height:40px; border:1px solid var(--c-line); '
                           'border-radius:50%; color:var(--c-a); background:linear-gradient(currentColor,currentColor) center/14px 2px '
                           'no-repeat,linear-gradient(currentColor,currentColor) center/2px 14px '
                           'no-repeat,linear-gradient(160deg,rgba(141,189,240,.18),rgba(141,189,240,.05)); background-size:14px 2px,2px '
                           '14px,100% 100%; box-shadow:0 12px 22px -12px rgba(2,10,18,.85),inset 0 1px 0 rgba(255,255,255,.14); '
                           'transition:transform .5s var(--ease),translate .45s var(--ease),border-color .3s ease,background-size .4s '
                           'var(--ease),box-shadow .45s var(--ease); }\n'),
                          ('    .qa-a { padding:0 var(--qa-pad) clamp(24px,3vw,34px) calc(var(--qa-pad) + var(--qa-num) + var(--qa-gap)); '
                           '}\n'
                           '    .qa-a p { max-width:62ch; color:var(--c-muted); line-height:1.85; }\n'
                           '    .qa details[open] .qa-a p { animation:fadeIn .6s ease both; }\n',
                           '    .qa-a { padding:0 var(--qa-pad) clamp(24px,3vw,34px) calc(var(--qa-pad) + var(--qa-num) + var(--qa-gap)); '
                           '}\n'
                           '    .qa-a p { max-width:var(--measure); color:var(--c-text); font:var(--type-body); }\n'
                           '    .qa details[open] .qa-a p { animation:fadeIn .6s ease both; }\n'),
                          ('    .blog-body { display:flex; flex:1; flex-direction:column; padding:24px 26px 26px; }\n'
                           '    .blog-category { font-size:.78rem; font-weight:700; color:#1f7a67; }\n'
                           '    .blog-body h3 { font:500 1.3rem/1.35 var(--serif); margin:8px 0 10px; }\n'
                           '    .blog-body > p { margin:0 0 12px; font-size:.93rem; color:#46607a; }\n'
                           '    .article-link { margin-top:auto; font-weight:700; color:#1f5f9e; }\n',
                           '    .blog-body { display:flex; flex:1; flex-direction:column; padding:24px 26px 26px; }\n'
                           '    .blog-category { font:600 var(--fs-caption)/1.4 var(--font-body); color:#1f7a67; }\n'
                           '    .blog-body h3 { font:600 var(--fs-h4)/var(--lh-h4) var(--font-body); margin:8px 0 10px; }\n'
                           '    .blog-body > p { margin:0 0 12px; font:var(--type-small); color:#46607a; }\n'
                           '    .article-link { margin-top:auto; font-weight:700; color:#1f5f9e; }\n'),
                          ('    .footer-inner { display:flex; align-items:center; justify-content:space-between; gap:16px; flex-wrap:wrap; '
                           '}\n'
                           '    .footer-inner p { margin:0; color:#a6bccf; font-size:.86rem; }\n'
                           '    .footer-links { display:flex; align-items:center; gap:22px; flex-wrap:wrap; }\n'
                           '    .footer-inner a { color:var(--blue-hi); font-weight:700; font-size:.88rem; }\n'
                           '    .footer-privacy { margin-top:14px; max-width:64ch; font-size:.8rem; line-height:1.6; color:#8ea6bb; }\n'
                           '\n',
                           '    .footer-inner { display:flex; align-items:center; justify-content:space-between; gap:16px; flex-wrap:wrap; '
                           '}\n'
                           '    .footer-inner p { margin:0; color:#a6bccf; font:400 var(--fs-footer)/1.6 var(--font-body); }\n'
                           '    .footer-links { display:flex; align-items:center; gap:22px; flex-wrap:wrap; }\n'
                           '    .footer-inner a { color:var(--blue-hi); font:600 var(--fs-footer)/1.6 var(--font-body); }\n'
                           '    .footer-privacy { margin-top:14px; max-width:64ch; font:400 var(--fs-footer)/1.6 var(--font-body); '
                           'color:#8ea6bb; }\n'
                           '\n'),
                          ('      .hero-grid { min-height:min(88svh,760px); }   /* still two halves on a phone: the vertical photograph, '
                           'and the text */\n'
                           '      .hero-quote { padding:clamp(28px,6vw,56px) clamp(18px,4vw,36px) clamp(36px,7vw,64px) '
                           'clamp(14px,3.2vw,28px); }\n'
                           '      .hero-quote::before { width:44px; margin-bottom:clamp(16px,3vw,26px); }\n'
                           '      .hero-q1 { font-size:clamp(1.45rem,5.6vw,2.7rem); line-height:1.12; letter-spacing:-.02em; '
                           'overflow-wrap:break-word; }\n'
                           '      .hero-q2 { margin-top:clamp(14px,2.6vw,24px); font-size:clamp(.9rem,2.5vw,1.15rem); line-height:1.55; }\n'
                           '      .split, .sec-rail-right .sec-grid, .sec-rail-left .sec-grid, .contact .split, .qa .split { '
                           'grid-template-columns:1fr; }\n',
                           '      .hero-grid { min-height:min(88svh,760px); }   /* still two halves on a phone: the vertical photograph, '
                           'and the text */\n'
                           '      .hero-side { display:contents; }   /* the menu becomes a bar above the photograph and the text: never on '
                           'the photograph */\n'
                           '      .hero-quote { display:block; flex:none; align-self:center; padding:clamp(28px,6vw,56px) '
                           'clamp(18px,4vw,36px) clamp(36px,7vw,64px) clamp(14px,3.2vw,28px); }\n'
                           '      .hero-quote::before { width:44px; margin-bottom:clamp(16px,3vw,26px); }\n'
                           '      .hero-q1 { overflow-wrap:break-word; }\n'
                           '      .split, .sec-rail-right .sec-grid, .sec-rail-left .sec-grid, .contact .split, .qa .split { '
                           'grid-template-columns:1fr; }\n'),
                          ('    .aside-closing { margin:clamp(72px,12vw,168px) auto clamp(24px,5vw,72px); padding:0; text-align:center; }\n'
                           '    .aside-closing .statement { max-width:16em; margin-inline:auto; font:400 clamp(1.45rem,2.6vw,2.2rem)/1.42 '
                           'var(--serif); letter-spacing:-.01em; color:var(--c-text); }\n'
                           '    /* owner-feedback-v2. Обратная связь владелицы (ноябрь 2026). Блок стоит в конце таблицы: он дополняет '
                           'правила выше. */\n',
                           '    .aside-closing { margin:clamp(72px,12vw,168px) auto clamp(24px,5vw,72px); padding:0; text-align:center; }\n'
                           '    .aside-closing .statement { max-width:16em; margin-inline:auto; font:var(--type-quote); '
                           'color:var(--c-text); }\n'
                           '    /* owner-feedback-v2. Обратная связь владелицы (ноябрь 2026). Блок стоит в конце таблицы: он дополняет '
                           'правила выше. */\n'),
                          ('    /* Не зависит от того, есть ли в разделе подзаголовки: так первый раздел, «Intuition sessions» и «Presence '
                           'sessions» читаются одинаково. */\n'
                           '    .sec:not(.sec-centered) .b-text:not(.b-dropcap) p { font:var(--type-read); color:var(--c-muted); '
                           'max-width:62ch; }\n'
                           '    /* Подпись под цитатой или фразой: строка, начатая с тире. Мельче и с новой строки. */\n'
                           '    .q-by { display:block; margin-top:.9em; font:500 .86rem/1.5 var(--sans); letter-spacing:.03em; '
                           'text-transform:none; text-shadow:none; white-space:pre-line; opacity:.85; }\n'
                           '    /* Плашка: прямой книжный шрифт; цвет подкладки выбирается в панели. «Авто»: на тёмном и бирюзовом фоне '
                           'плашка светлее фона, на светлом тёмная. */\n'
                           '    .quote-panel .quote-text { font:var(--type-panel); letter-spacing:-.005em; }\n'
                           '    .quote-panel:not(:has(.quote-bg)) { min-height:0; align-content:center; }\n',
                           '    /* Не зависит от того, есть ли в разделе подзаголовки: так первый раздел, «Intuition sessions» и «Presence '
                           'sessions» читаются одинаково. */\n'
                           '    .sec:not(.sec-centered) .b-text:not(.b-dropcap) p { font:var(--type-read); color:var(--c-text); '
                           'max-width:var(--measure); }\n'
                           '    /* Подпись под цитатой или фразой: строка, начатая с тире. Мельче и с новой строки. */\n'
                           '    .q-by { display:block; margin-top:.9em; font:500 var(--fs-caption)/1.5 var(--font-body); '
                           'letter-spacing:.02em; text-transform:none; text-shadow:none; white-space:pre-line; opacity:.85; }\n'
                           '    /* Плашка: прямой книжный шрифт; цвет подкладки выбирается в панели. «Авто»: на тёмном и бирюзовом фоне '
                           'плашка светлее фона, на светлом тёмная. */\n'
                           '    /* Плашка по размеру текста: не шире читаемой строки, в колонке по левому краю, в разделе по центру по '
                           'центру. С фото она занимает всю колонку. */\n'
                           '    .quote-panel { width:fit-content; max-width:min(100%,34rem); min-width:min(100%,18rem); }\n'
                           '    .sec-centered .quote-panel { margin-inline:auto; }\n'
                           '    .rail .quote-panel, .quote-panel:has(.quote-bg) { width:100%; max-width:none; }\n'
                           '    .quote-panel:not(:has(.quote-bg)) { min-height:0; align-content:center; }\n'),
                          ('    .quote-panel[data-tint="sand"] .quote-text, .quote-panel[data-tint="mist"] .quote-text { color:#10243a; '
                           'text-shadow:none; }\n'
                           '    /* Начертание фразы (панель, тихая, заключительная) */\n'
                           '    [data-face="bold"] .statement, [data-face="bold"] .quote-text { font-weight:700; }\n'
                           '    [data-face="caps"] .statement { font-size:clamp(1.2rem,2.2vw,1.9rem); text-transform:uppercase; '
                           'letter-spacing:.05em; font-weight:600; line-height:1.45; }\n'
                           '    [data-face="caps"] .quote-text { font-size:clamp(1.05rem,1.8vw,1.5rem); text-transform:uppercase; '
                           'letter-spacing:.05em; font-weight:600; line-height:1.5; }\n'
                           '    [data-face="sans"] .statement, [data-face="sans"] .quote-text { font-family:var(--sans); font-weight:500; '
                           'letter-spacing:-.005em; }\n'
                           '    /* Седьмая тема списка («Trusting yourself first»): того же размера, что остальные, по центру, вплотную к '
                           'списку */\n',
                           '    .quote-panel[data-tint="sand"] .quote-text, .quote-panel[data-tint="mist"] .quote-text { color:#10243a; '
                           'text-shadow:none; }\n'
                           '    /* Седьмая тема списка («Trusting yourself first»): того же размера, что остальные, по центру, вплотную к '
                           'списку */\n'),
                          ('    /* Главный экран: вид цитаты и (по желанию) фото сверху на телефоне */\n'
                           '    .hero { --hs:1; }\n'
                           '    .hero[data-size="small"] { --hs:.82; }\n'
                           '    .hero[data-size="large"] { --hs:1.2; }\n'
                           '    .hero-q1 { font-size:calc(clamp(2.2rem,4vw,4rem) * var(--hs)); }\n'
                           '    .hero-q2 { font-size:calc(clamp(1.05rem,1.5vw,1.3rem) * var(--hs)); }\n'
                           '    .hero[data-font="sans"] .hero-q1, .hero[data-font="sans"] .hero-q2 { font-family:var(--sans); }\n'
                           '    .hero[data-font="sans"] .hero-q1 { font-weight:600; }\n'
                           '    .hero[data-font="bold"] .hero-q1 { font-weight:700; }\n'
                           '    .hero[data-font="bold"] .hero-q2 { font-weight:600; }\n'
                           '    .hero[data-font="caps"] .hero-q1 { text-transform:uppercase; letter-spacing:.02em; line-height:1.2; '
                           'font-size:calc(clamp(1.7rem,3vw,3rem) * var(--hs)); }\n'
                           '    @media (max-width:900px) {\n'
                           '      .hero-photo > img { object-position:var(--mx,var(--hx,88%)) var(--my,var(--hy,42%)); '
                           'transform:scale(var(--mz,var(--hz,1))); transform-origin:var(--mx,var(--hx,88%)) var(--my,var(--hy,42%)); }\n'
                           '      .hero-q1 { font-size:calc(clamp(1.45rem,5.6vw,2.7rem) * var(--hs)); }\n'
                           '      .hero-q2 { font-size:calc(clamp(.9rem,2.5vw,1.15rem) * var(--hs)); }\n'
                           '      .hero[data-font="caps"] .hero-q1 { font-size:calc(clamp(1.15rem,4.4vw,2.1rem) * var(--hs)); }\n'
                           '      .hero[data-phone="top"] .hero-grid { grid-template-columns:minmax(0,1fr); min-height:0; }\n',
                           '    /* Главный экран: вид цитаты и (по желанию) фото сверху на телефоне */\n'
                           '    @media (max-width:900px) {\n'
                           '      .hero-photo > img { object-position:var(--mx,var(--hx,88%)) var(--my,var(--hy,42%)); '
                           'transform:scale(var(--mz,var(--hz,1))); transform-origin:var(--mx,var(--hx,88%)) var(--my,var(--hy,42%)); }\n'
                           '      .hero[data-phone="top"] .hero-grid { grid-template-columns:minmax(0,1fr); min-height:0; }\n'),
                          ('      .hero[data-phone="top"] .hero-quote { padding:clamp(24px,6vw,40px) clamp(18px,5vw,32px) '
                           'clamp(40px,8vw,64px); }\n'
                           '    }\n',
                           '      .hero[data-phone="top"] .hero-quote { padding:clamp(24px,6vw,40px) clamp(18px,5vw,32px) '
                           'clamp(40px,8vw,64px); }\n'
                           '      /* typography-v1: the headline is 40 px on a phone (the table of the owner). It does not fit into half a '
                           'screen without breaking words,\n'
                           '         so below 768 px the first screen is always a column: the menu, the photograph, then the text across '
                           'the whole width. */\n'
                           '      @media (max-width:767px) {\n'
                           '        .hero-grid { grid-template-columns:minmax(0,1fr); min-height:0; }\n'
                           '        .hero-photo { min-height:0; width:100%; aspect-ratio:4/5; max-height:58svh; }\n'
                           '        .hero-quote { padding:clamp(24px,6vw,40px) clamp(18px,5vw,32px) clamp(40px,8vw,64px); }\n'
                           '      }\n'
                           '    }\n'),
                          ('    .pp-close { position:sticky; top:0; float:right; z-index:2; width:44px; height:44px; margin:-8px -8px 0 '
                           '12px; border:1px solid var(--border); background:var(--paper); color:var(--text); font:400 1.6rem/1 '
                           'var(--sans); cursor:pointer; }\n'
                           '    .pp-title { margin:0 0 18px; font:500 clamp(1.8rem,3.4vw,2.6rem)/1.15 var(--serif); letter-spacing:-.02em; '
                           '}\n'
                           '    .pp-body { font:400 1.02rem/1.75 var(--sans); }\n'
                           '    .pp-body h2 { margin:30px 0 8px; font:500 1.3rem/1.3 var(--serif); }\n'
                           '    .pp-body p { margin:0 0 .9em; }\n',
                           '    .pp-close { position:sticky; top:0; float:right; z-index:2; width:44px; height:44px; margin:-8px -8px 0 '
                           '12px; border:1px solid var(--border); background:var(--paper); color:var(--text); font:400 1.6rem/1 '
                           'var(--sans); cursor:pointer; }\n'
                           '    .pp-title { margin:0 0 18px; font:500 var(--fs-h2)/var(--lh-h2) var(--font-heading); }\n'
                           '    .pp-body { font:var(--type-body); }\n'
                           '    .pp-body h2 { margin:30px 0 8px; font:500 var(--fs-h3)/var(--lh-h3) var(--font-body); }\n'
                           '    .pp-body p { margin:0 0 .9em; }\n'),
                          ('      /* owner-feedback-v3 (маркер: патч уже применён) */\n'
                           '    /* block-layout-v1 (маркер: патч уже применён). Ширина, положение и выравнивание блоков «Текст» и «Цитата» '
                           'выбираются в панели (поля width, position, align). Без выбора блок выглядит как задано разделом. */\n'
                           '    /* Обычный текст в разделе с одной колонкой по центру занимает всю колонку, как цитата рядом с ним: раньше '
                           'его держал предел в 56 знаков, и он был вдвое уже цитаты. */\n'
                           '    .sec-centered .b-text p { max-width:none; }\n'
                           '    .sec .blocks > .b[data-w="narrow"] { max-width:min(28rem,100%); }\n'
                           '    .sec .blocks > .b[data-w="medium"] { max-width:min(37rem,100%); }\n'
                           '    .sec .blocks > .b[data-w="wide"] { max-width:min(46rem,100%); }\n'
                           '    .sec .blocks > .b[data-w="full"] { max-width:100%; }\n'
                           '    .sec .blocks > .b[data-w] p { max-width:none; }   /* когда ширину задал владелец, мерой служит сам блок, а '
                           'не знаки в строке */\n'
                           '    .sec .blocks > .b[data-pos="left"] { margin-inline:0 auto; }\n'
                           '    .sec .blocks > .b[data-pos="center"] { margin-inline:auto; }\n'
                           '    .sec .blocks > .b[data-pos="right"] { margin-inline:auto 0; }\n'
                           '    .sec .blocks > .b[data-al="left"] { text-align:left; }\n'
                           '    .sec .blocks > .b[data-al="center"] { text-align:center; }\n'
                           '    .sec .blocks > .b[data-al="right"] { text-align:right; }\n'
                           '    /* text-styles-v1 (маркер: патч уже применён). Готовые стили абзацев для блоков «Текст» и «Цитата», '
                           'выбираются в панели (поле style, атрибут data-st). Без выбора блок выглядит как задано разделом. */\n'
                           '    /* Стиль 1 = основной текст сайта (--type-read: тот же вид, что у текста в «Intuition sessions»). */\n'
                           '    .sec .blocks > .b[data-st="1"], .sec .blocks > .b[data-st="1"] p { font:var(--type-read); '
                           'letter-spacing:0; color:var(--c-muted); }\n'
                           '    .sec .blocks > .b[data-st="2"], .sec .blocks > .b[data-st="2"] p { font:var(--type-body); '
                           'letter-spacing:0; color:var(--c-text); }\n'
                           '    .sec .blocks > .b[data-st="3"], .sec .blocks > .b[data-st="3"] p { font:var(--type-quote-long); '
                           'letter-spacing:-.012em; color:var(--c-a); }\n'
                           '    .sec .blocks > .b[data-st="4"], .sec .blocks > .b[data-st="4"] p { font:400 clamp(.9rem,1.1vw,.98rem)/1.7 '
                           'var(--sans); letter-spacing:0; color:var(--c-muted); opacity:.92; }\n'
                           '    .sec .blocks > .pull[data-st="1"], .sec .blocks > .pull[data-st="2"], .sec .blocks > .pull[data-st="4"] { '
                           'margin-top:clamp(16px,2vw,24px); margin-bottom:0; }   /* цитата в виде обычного текста стоит с теми же '
                           'отступами, что текст */\n'
                           '  /* richtext-v1: the styles of the text marks are put here by build.py */\n',
                           '      /* owner-feedback-v3 (маркер: патч уже применён) */\n'
                           '    /* Обычный текст в разделе с одной колонкой по центру занимает всю колонку, как цитата рядом с ним: раньше '
                           'его держал предел в 56 знаков, и он был вдвое уже цитаты. */\n'
                           '    .sec-centered .b-text p { max-width:none; }\n'
                           '    /* typography-nav-v1 (маркер: патч уже применён). nav-v1. Быстрая навигация вверху первого экрана, на '
                           'тёмно-синем фоне рядом с цитатой (на телефоне полосой над фото) и кнопки после сессий. */\n'
                           '    .hero-nav { position:relative; z-index:30; display:flex; align-items:center; '
                           'justify-content:space-between; gap:20px; padding:22px max(24px,calc((100vw - 1200px) / 2)) 0 '
                           'clamp(24px,4vw,72px); }\n'
                           '    .nav-brand { font:500 20px/1.2 var(--font-heading); color:#e8f0f7; white-space:nowrap; }\n'
                           '    .site-nav > ul { list-style:none; margin:0; padding:0; display:flex; align-items:center; '
                           'gap:clamp(14px,2vw,28px); }\n'
                           '    .site-nav a, .nav-link { font:500 var(--fs-nav)/1.2 var(--font-body); color:#e8f0f7; padding:8px 2px; '
                           'background:none; border:0; border-bottom:1px solid transparent; white-space:nowrap; }\n'
                           '    .site-nav a:hover, .nav-link:hover { border-bottom-color:var(--blue-hi); }\n'
                           '    .site-nav > ul > li { display:flex; align-items:center; }\n'
                           '    .nav-link { display:inline-flex; align-items:center; }\n'
                           '    .has-sub { position:relative; }\n'
                           '    .nav-sub-btn::after { content:""; display:inline-block; width:6px; height:6px; margin-left:9px; '
                           'border-right:1.5px solid currentColor; border-bottom:1.5px solid currentColor; transform:rotate(45deg) '
                           'translateY(-2px); opacity:.8; }\n'
                           '    .nav-sub { list-style:none; margin:0; padding:8px; position:absolute; left:-14px; top:100%; '
                           'min-width:230px; display:none; flex-direction:column; background:var(--abyss); border:1px solid '
                           'rgba(141,189,240,.26); box-shadow:0 24px 44px -20px rgba(0,0,0,.8); }\n'
                           '    .nav-sub a { display:block; padding:10px 12px; border:0; }\n'
                           '    .nav-sub a:hover { background:rgba(141,189,240,.1); }\n'
                           '    .has-sub.open > .nav-sub, .has-sub:hover > .nav-sub { display:flex; }\n'
                           '    html:not(.js) .has-sub:focus-within > .nav-sub { display:flex; }\n'
                           '    .nav-toggle { display:none; align-items:center; padding:8px 16px; border:1px solid rgba(141,189,240,.4); '
                           'border-radius:var(--r-pill); background:rgba(141,189,240,.08); color:#e8f0f7; font:500 var(--fs-nav)/1.2 '
                           'var(--font-body); }\n'
                           '    @media (max-width:900px) {   /* the menu on tablets and phones: a bar above the photograph (placed after '
                           'the base rules so that it wins) */\n'
                           '      .hero-nav { grid-column:1 / -1; order:-1; padding:14px clamp(16px,4vw,28px); }\n'
                           '      .js .nav-toggle { display:inline-flex; }\n'
                           '      .js .site-nav { display:none; }\n'
                           '      .js .hero-nav.open .site-nav, html:not(.js) .site-nav { display:block; }\n'
                           '      .site-nav { position:absolute; right:clamp(16px,4vw,28px); top:100%; width:min(300px,calc(100vw - '
                           '32px)); padding:10px; background:var(--abyss); border:1px solid rgba(141,189,240,.26); box-shadow:0 24px 44px '
                           '-20px rgba(0,0,0,.8); }\n'
                           '      html:not(.js) .site-nav { position:static; width:auto; border:0; box-shadow:none; padding:8px 0 0; }\n'
                           '      html:not(.js) .hero-nav { flex-wrap:wrap; }\n'
                           '      .site-nav > ul { flex-direction:column; align-items:stretch; gap:0; }\n'
                           '      .site-nav > ul > li { display:block; }\n'
                           '      .site-nav a, .nav-link { display:block; width:100%; padding:11px 8px; text-align:left; border-bottom:0; '
                           '}\n'
                           '      .nav-sub { position:static; display:flex; min-width:0; padding:0 0 0 12px; border:0; box-shadow:none; '
                           'background:none; }\n'
                           '      .nav-sub-btn { cursor:default; }\n'
                           '      .nav-sub-btn::after { display:none; }\n'
                           '    }\n'
                           '    .sec-cta { margin-top:clamp(36px,5vw,64px); display:flex; }\n'
                           '    .sec-centered .sec-cta { justify-content:center; }\n'
                           '    /* Плашка с фото: где стоит текст (data-at) и какого он цвета (data-ink). Затемнение или осветление идёт с '
                           'той стороны, где текст. */\n'
                           '    .quote-panel:has(.quote-bg) { --veil:rgba(6,18,30,.74); --veil-0:rgba(6,18,30,0); }\n'
                           '    .quote-panel[data-ink="dark"] { --veil:rgba(244,247,250,.84); --veil-0:rgba(244,247,250,0); }\n'
                           '    .quote-panel:has(.quote-bg)::before { background:linear-gradient(180deg,var(--veil-0),var(--veil)); }\n'
                           '    .quote-panel[data-at="top"] { align-content:start; }\n'
                           '    .quote-panel[data-at="top"]::before { background:linear-gradient(180deg,var(--veil),var(--veil-0)); }\n'
                           '    .quote-panel[data-at="middle"] { align-content:center; }\n'
                           '    .quote-panel[data-at="middle"]::before { background:linear-gradient(180deg,var(--veil-0),var(--veil) '
                           '36%,var(--veil) 64%,var(--veil-0)); }\n'
                           '    .quote-panel[data-ink="dark"] .quote-text { color:#10243a; text-shadow:none; }\n'
                           '  /* richtext-v1: the styles of the text marks are put here by build.py */\n'),
                          ('        </figure>\n'
                           '        <div class="hero-quote">\n'
                           '          <h1 class="hero-q1" data-i18n="hero.quote1"></h1>\n'
                           '          <p class="hero-q2" data-i18n="hero.quote2"></p>\n'
                           '        </div>\n',
                           '        </figure>\n'
                           '        <div class="hero-side">\n'
                           '          <!--@@NAV@@-->\n'
                           '          <div class="hero-quote">\n'
                           '            <h1 class="hero-q1" data-i18n="hero.quote1"></h1>\n'
                           '            <p class="hero-q2" data-i18n="hero.quote2"></p>\n'
                           '          </div>\n'
                           '        </div>\n'),
                          ('      $(\'meta[name="description"]\').content = t(\'meta.description\');\n'
                           '      $(\'meta[property="og:title"]\').content = t(\'meta.fullTitle\');\n'
                           '      $(\'meta[property="og:description"]\').content = t(\'meta.description\');\n'
                           "      $$('[data-i18n]').forEach(node => { const text = t(node.dataset.i18n); if (node.textContent !== text) "
                           'node.textContent = text; });   // the build already wrote this text: touch only what differs\n',
                           '      $(\'meta[name="description"]\').content = t(\'meta.description\');\n'
                           '      $(\'meta[property="og:title"]\').content = t(\'meta.ogTitle\');\n'
                           '      $(\'meta[property="og:description"]\').content = t(\'meta.ogDescription\');\n'
                           "      $$('[data-i18n]').forEach(node => { const text = t(node.dataset.i18n); if (node.textContent !== text) "
                           'node.textContent = text; });   // the build already wrote this text: touch only what differs\n'),
                          ('      if (image.complete) loaded();\n    });\n\n',
                           '      if (image.complete) loaded();\n'
                           '    });\n'
                           '\n'
                           '    /* ---------- Quick navigation: the menu button (phones) and the Sessions list ---------- */\n'
                           "    const navBox = $('.hero-nav');\n"
                           '    if (navBox) {\n'
                           "      const menuButton = $('.nav-toggle', navBox), subButton = $('.nav-sub-btn', navBox), subItem = subButton "
                           "&& subButton.closest('.has-sub');\n"
                           '      const closeNav = () => {\n'
                           "        navBox.classList.remove('open'); if (menuButton) menuButton.setAttribute('aria-expanded', 'false');\n"
                           "        if (subItem) { subItem.classList.remove('open'); subButton.setAttribute('aria-expanded', 'false'); }\n"
                           '      };\n'
                           "      if (menuButton) menuButton.addEventListener('click', () => { const open = "
                           "!navBox.classList.contains('open'); closeNav(); if (open) { navBox.classList.add('open'); "
                           "menuButton.setAttribute('aria-expanded', 'true'); } });\n"
                           "      if (subButton) subButton.addEventListener('click', () => { const open = "
                           "!subItem.classList.contains('open'); subItem.classList.toggle('open', open); "
                           "subButton.setAttribute('aria-expanded', String(open)); });\n"
                           '      navBox.addEventListener(\'click\', event => { if (event.target.closest(\'a[href^="#"]\')) closeNav(); '
                           '});\n'
                           "      document.addEventListener('click', event => { if (!navBox.contains(event.target)) closeNav(); });\n"
                           "      document.addEventListener('keydown', event => { if (event.key === 'Escape') { const was = "
                           "navBox.classList.contains('open') || (subItem && subItem.classList.contains('open')); closeNav(); if (was) "
                           '(subItem && subItem.contains(document.activeElement) ? subButton : menuButton || subButton).focus(); } });\n'
                           '    }\n'
                           '\n')]}

# ---------------------------------------------------------------- Lora (Latin и Latin-ext, обычный и курсив; SIL OFL 1.1), WOFF в base64
LORA = {'lora-italic-latin-ext.woff': 'd09GRgABAAAAAGCwABIAAAAApWAAAwIMAAAAAAAAAAAAAAAAAAAAAAAAAABHREVGAAAwbAAAAToAAAGdOvoGYkdQT1MAADGoAAAM\n'
                               'WgAAGQzwj9qQR1NVQgAAPgQAAAGpAAAC4odzcGVIVkFSAAA/sAAAAOAAAAF9WAoIoU9TLzIAAAIMAAAAUQAAAGBk2BIuU1RBVAAA\n'
                               'QJAAAABUAAAAbuiY1aRjbWFwAAAD2AAAAd4AAAJ2MozyuWZ2YXIAAEDkAAAAOgAAAESJ+2mSZ2FzcAAAMGQAAAAIAAAACAAAABBn\n'
                               'bHlmAAAHzAAAJjgAAEHqxede+Gd2YXIAAEEgAAAfjgAAM3p0lm5faGVhZAAAAZQAAAA2AAAANitgL2RoaGVhAAABzAAAACIAAAAk\n'
                               'B6oGHWhtdHgAAAJgAAABdwAABCQScR+CbG9jYQAABbgAAAIUAAACFGbTd91tYXhwAAAB8AAAABoAAAAgARYA0m5hbWUAAC4EAAAC\n'
                               'RQAABVSioMRecG9zdAAAMEwAAAAVAAAAIP+cADIAAQAAAAMCDMBqgSRfDzz1AAMD6AAAAADhjRO9AAAAAOcy1g//g/7kBAIDxQAC\n'
                               'AAYAAgAAAAAAAHicY2BkYGB+9+8dkPzyv/mfFwsT8wsGEwYkwMgJAMETB88AAHicY2BkYGDkZIhhYGEoAWIgDwkA+QAUlADqAAB4\n'
                               'nGNgYfJlnMDAysDA1MUU8f8PgzeIZhBijGMwYtRhQAILGBhqgBQXjO8cGeTK0MjIoCjM/O7fOwYGlm2MakBhRpAc4xemPUBKgYEZ\n'
                               'AL8vDnAAAAB4nIXSuUsDQRQG8G/eYtRG8BY1CRqPnB6FQTGCZ6GgYmEvKCgY0GBhYRqxs7EVxMpWrC3s/RNExCZVECwMAcHC8dvN\n'
                               'BtfdDRY/3hzvzc7MjvpEUI51yeMOIx4FRG1dln3E/BgKE7KATssHkrUYdcx1UKusf6hEl2F1oEsmuWJO1Rz34hWTL6TcjDaMe7Ri\n'
                               'zFLmfnKsc0pj1Nc1wpLHgEcR6f8YBfS6ySnaa9rhvNMABt3UM+/GRRIYqlKvHPPzhri6h2FZ0mcSQFNNGYzLOhKMzdSjFlHvJtuM\n'
                               'YX1pkgbm21QP0n/kKKK17LLGbZYauX+vfpMRRFQ98jtOtwj54plUFh0qqz8rsUI2EPiP0Yc6NxFd9qOe0OJUffvmvaKION6RsO73\n'
                               'HPPW+b8RkUPMSDcM2eTZ8ghZ7+ccy7RG02T24wAmaYSSlLIdUc5ux+z5FbvPPP3CuGfXjP6OY8tuJxxrZSjq6E/RmrpBSg3yP18w\n'
                               'nmDuB4qzs3QAeJxlkllIlGEUhp/zzYQWBalBi/X3K5ojUVRG446ZodmQWrYYlmQLFS20kNhCQmnRpg5SlC1qZFE4WlmZZTuplEbp\n'
                               'bfgH3XSRQXddzD99zV164JwXDoeHw8sLKMChe5KeElSnKtWaSQZjUOKW41ItXmmUNnki/TIoP+SXBFSkmqncqkh5VbfqVV8dTkeo\n'
                               'UWlcN/6Ypukz280Os9PsiooIBNBYSQoyGqRVM/pkQL7LsNhqijJGMSo04/doBthVgeyglvBf2cV2rP+nnWGn2S7/sH8IvvnAem4l\n'
                               'WPGWy4qxood69AuZtP27lkRJ1jNZUiVdciRXPLKSESVZuj0jtzjZo93apV3ZSwj7GMsBxnGQUPYznkNMoIwIjjKRcsI5op08RhiH\n'
                               'iaSSqZxgBqeYThXRnMPkDPHUEkc1sVzARQ2zOE8MXmZTx1wuMY/LLKCe+Vwhgass5BqLuEEiTbhppIEkbpLOHVK4RRq3Wcw9ltDC\n'
                               'UlrJwkc298mlnWU8JIcH5NNJHk9ZQQfrecdaXrOKLop4yxpesY43bKCbTXyglO18ZicD7OALj0mlmdW81CnZTSEvMDjNNE4yh4tM\n'
                               'pkKn5S7LeUQBz4jiLCX0Usx7NtLDFvrYzEe20s82Pv0FY9KO5wAAAAAAFQBVAGEAbAB4AIQAvgDKANYA4gDuATQBQAFIAZUB5gHy\n'
                               'Af0CCQIVAiECKQIxAjwCkAKcAqgCtALAAswDKAOIA/AD/AQIBDoERgRRBF0EaQR0BIAEwATLBS8FOgVGBXgFgwWPBZoFpgXkBjUG\n'
                               'QQZNBlkGzwcKBxYHIgcuBzoHjAeYCAcIeAiECI8ImwjsCPgJAwkPCRoJJgl7Ca4J6AnzCf8KCwpYCmQKcAp8CogKlAqgCqwKuAsc\n'
                               'CygLNAtAC0wLpQuxC70LyQvVC+EL7QwZDCUMMAw8DIwMmAyjDK8Muwz5DQUNEA0bDScNjw2bDgwOSg5VDmAObA53DoIOvg7GDtEP\n'
                               'KQ+LD5cPog+tD7kPxRAuEJMRARENERkRUhFdEWgRdhGBEZQR1xImEp8SqxK2EvcTAhMOExkTJRNkE84T2hPmE/IT/hRvFKgUtBTA\n'
                               'FMsU1hUjFS8VoxXuFfoWBRYQFmcWchZ9FogWkxaeFvAXJhcxFz0XSBdTF7oXxhfRF90X6Bf0GAAYDBgXGJQYoBisGLgYxBkoGTMZ\n'
                               'PxlKGVUZYBnIGdQZ3xnrGjAabxrdGvUbFxsfGygbMBuJG/IcShytHOcdKR0xHTkdQR1JHVEdeh2SHaodwh3qHgQeFx4qHkUedR6c\n'
                               'Hqoe4h79HxEfKR9EH2wfkR+fH8gf4B/4IAogHCA6IGMgjiCkILYgviDGIM4g9XicpXsJmBxlmX99X3VX9X1Vd1Xfd1cf090z0+cc\n'
                               'nbkzmcxkhkwyuUnIJeSAhCsByQoSOSUggiKrgheKsq6L8hdQOVxcFBUfWBQR12N18c+hIIlkk4jp3vf7qrpmAsiD8DyZSfdvvq56\n'
                               'z9/7vl99zWAmxDDoafQawzI8wwgxNlYvC4k6ut3f3LrypHgSvda0pNBdDINbR+DXLvwEE2CS8BlBFPk6n6jXanI6rec5jr4bwHWB\n'
                               'vObLaVlGqx422PEwfhbJXh0XajEZo9U4he9DvmTY/nuLWTQv/8OwScBPnPyBZ0TS5WMomndt4nZ7g07yJtKTwt3XBXuC//lYuNFq\n'
                               'Kfdnb8cygxiG4eHXp0GqNn6PinNMa3YePdBezRxhbmUeInjzOaKFhp9A2dYf4HWx9Sq+BT/OpEC3kiiV02U+IcuJuA3znCiWS7W6\n'
                               'ZMOJeBHXB1j06Z4teYRrlqR+15rqGVMFnX543+TwBzt8xR3bslMXz2V1uq71V+LHw+Ha85vOLMztn9x04/LeuqdvQKptuXxqyVVn\n'
                               'DzGtlnJP9vMgC0dlOYnWE41U/B4NbzEPLMDv0PAm86MF+M0a/gJawTzEYCYDNrgPP8h4mQ6iVRh73KBDjHqpVqsTn0lx+M3CjyiW\n'
                               'QMlatSKj6pobzqx3b/v4tuZJLIc55MUsFpIC+3s5ZsQS0mExGXNsuGb6JvygPHvJ3NKrdw3EcKSeQHe7U3aEUT7pLaWbpwVkK0Ib\n'
                               'PrX58k8RXaksVCezqtOtVHavIiPmGBvgbPs9vAoynRCR9RjPvlPJvRg1cOSdSo8mSkV03jvUACIkC5L14geYErzhEzVZ5nkIDl6C\n'
                               'e9fLFLBjIhjIWOZPERV36CCxGvLqVMzIGidytQCOmWNYrHQstYBAD+dH0mzc0WSwHOKwFxBXyoXxA//Wv8gDwvjL2c8iUyb/y7xs\n'
                               'wOwfQCgWBcb6v3eqxMTGVEKaIXY1Qx6lNlbwe1QcMuSSefTm9mqIGgfJEBU/oOFHmH9X8OaLRH8NP4HCrZcAr7YO41/ix8GDP2OI\n'
                               'FBJE42JYxzFPz79nvw6fe1q5+wSxZh7Q30K+9TCMPi7LkFXlkihKJO2KeEHa1ep11YplnqB8Is4Bw6A922+e4nTd669ck1w6FsB1\n'
                               'SxLVTu+rbp4s6vSNfacFGo0AhzFyJp1wm2DEpkMGr6MnFZlzzN1+zpKr9wxbvc7OPwyuKXauunB808fmTJJzn7/kI6aMhbJp060W\n'
                               'm8UG0lM5qU29ik2RgdpUwe9p4xDPDy7A79DwJvNjBYdwBH01/BjgjLb+Zg1/Aa2kuUvwP4F9WKbBMCleX+ffhZXgCkB3W9+tqZ5L\n'
                               '6zpe+wfM1c6S5yBL+kmWgCQkQ0E0pTbUaaHQ3gqazETkWFsF+Hw0YqK56kq68K9pGpua/2yeByBPJMhr5R1ZbEJntf+MH4ghf2ey\n'
                               'ORlIW6l8JE/u1T2z8K2WNrC0K/mNp9pJhKn8h0F+lhkkGujrqXerxWF8chDj//fedCmCC2541/qo2fwcjdOIGqdf0TjhORqnETVO\n'
                               '7wPtqf9QB+gfeCv/tVWFFYmw4Q1aSQvsH+hONqffUkDKUxDb98I9ZCZB751D04zKX+hsmmsE5xATUSVFHTRDlNUvMLvaPIXmKE8l\n'
                               'VJ4KqDz1HNGgfRXmhO4PgKZh9T72Rm314davIc9Q60jrVbQTZCF/52lJIWVelquVWr0metykvpRV1eNU951sLG7FDn1qaZ+3GJE8\n'
                               'PhFjvdtgCUmsG7PIGY87iQ38hWDzgU3nV6xRvzuCcMSut+oNBmSr96Prg7UgRtQW9P63sl8CuXJUZ51B9QJ0Iw8wwwxTfnOMlWmM\n'
                               'xdtvgRCkMAZKALHT0Hel41yiHaFZxTWnxJdx5kpb2uuIOPAzODc6mNoVjDt2JjplD95viiSFvQ7ZafXbLKo73xhf4NqvPerudCKU\n'
                               'jbFivf5pZ0H6eKnTEgsWfJ/3Fczo16rf2xVJ6WTyCvdfRj0KXHgL9VBe5cIvMoQ7SI+QAq1Dp2pdLbcDsU5LbUapkxizroTr11ok\n'
                               'fmdwXBd3vlHcaC3ZXElr5vS6J9Q+JEV7rk4q0clzcBvFP1RRnvkTMrceIThImqKSKquPXcxoqx/QVj/DHEeS6jUZ5E+pucPXlY6A\n'
                               'Sk07gjo/iFWl1Bzi72bvtmrSN91UN36WnbUp+pFsAh0+fLB28GWiBl627gmq4xWNnv6j7aRCTKF1FD8P9+6CeoogBhLziUuaIy2A\n'
                               'EERL+ZRwYvHy5ledCSd2IKwjHr8PRUImCGrkgEi+CA14ch7sUSPofpwK6XHQjP6/r8vXnPGVJWrmAMjxsFoPmo1wI4weF5M2zQMn\n'
                               'nwarUQmp5atqtztCmUjB79HwFnOHgoPtn6dWrqpRQvoHDPj/Uk39zBSpjG+RrrQe8v+oFQ6y+sySUqwU1FLa2xmDP/zDxuno33RO\n'
                               'pyvqWZD2wYHug7V/1Gagazcw5UvQBQiUn9p9MEwh1coAlqDSezjI/NIAvC9idNvaS2flwvprTyf/lzdfNTO4ZTSJ/L0bR4e3jsQj\n'
                               'i9bjxwfed2DR0NUXLFm0/f2Lpg+dM5jp23xBX/m8rQN9Wy7s7b9gYw+Jb3pXysN9ah/5OvWIgqM2zhxFX2Qe0PD7NfyPzC8oEyv4\n'
                               'AQ0/Aj58CCprV+se/CL+C3T4GabCMFK6rigEvY1Ul8CDipZAZkgbwSSqpJwGz30531dsBEG/laXV8VKp0t9DdC4sixrQkuB4DpRO\n'
                               'IJR8guocad7vH5wOnB7fuKtC9PW4l8eXV26aJDZw2tdgzh8iFmhc80FqgAuLTVbwEBtQGdnPguyDarTO0OiDvox9BP+EqTETWucK\n'
                               'kSfFFowE5fmRgPRhhIslUSEBjoNApMRG/8aR/g3ted9NU3oyMa4NLY6iW3RRNt4eFqZyFT+OmeIwLOScGSch5e/mh+m4MJ4eZ4Ol\n'
                               'iB9qTnAktOSSZTpd7z7H+k9vW3L13jGMzNz8/PA5Oj6keIx/AxzCodCS/u8ZDJ1Qjo74a36z5bSPnbXp+hm1+9mOH4aufCnEWxgT\n'
                               'dcKsWl7U6sLFZVpeBgi2sDjVanQmA/8RtAYB2bnlgm4Wx1ZMOxwmi2XAEcpG8CVi1r3IEnYbY0HWBOpYvF7Lwg4i5WJ79lYINZod\n'
                               'IWd9dRnGt+wofgh1zVbl04YcLqfZ7dkd6PDFhP7YbrEmIPQIqTgIv6HTQDgdLCcfhZc4Ot4r96aFdkXaTlloRPEr86rWD22nLDSi\n'
                               'VKoV7UoF9tBWH2Nuo5WqEyKbg7ys0RhIS4l6meQhGAJ8nqabBCSYSZ9eUYIA/CyFWbAnssvbZLaiT6PuuWp6LI/Z6lxncQ7U9HQt\n'
                               'XyRvzOCyOZmc7B+YwDg9kk4vH5VZ3NjtcPkSTy9aLgd7MqXhIpDcsl5/oyfhCXf8qmt1bUlnup51CenyRLm+uovoSSWkeo6rer5E\n'
                               '9VTwe1Qc9FymoHqiT3s1wswNzPxV7tBWN9fT1WCVBavBKtdSq0Rg9V5gZtUqdZWKa3Kap/MJT9srViHjugA2guGeGIVFVxSWh4NC\n'
                               'fzA71sHq1m31sTe5s+EfTE3pXeBYlr0eR3w8tuNg74YRZEK/6FlZg7k+O7LcEYl4HIK8rGd2VodyX/PKLhadua55i8klRbzhSD2J\n'
                               'cl3rl2QTLQbHeqY6arM10tiSHSx8sdJptGd59pSQhlYQXuGL9TJ2VSurYhCZtmDABoUnFjLhyFmDPfqUEz/w0/6ZNEIn/1sLwGg9\n'
                               'jl5Hc+t+SriifReWiSk7GcLb3OsLGI3jj7zt/dAyOY7Ofpt7gm/oPal/pxX/nkc8lmw5iCQqyjPHmW9R/ybBkwvxdidWA0+q3YTS\n'
                               'ydhYuve1YMokmc6pQa9tdDyPII+xTRcf3TW1fFe/R28F55HS+BscDxuRlTXJy0cnNpb0LrVkqu3Ni8P7N1Rza67a+Gd/EhIadcSC\n'
                               'KdvJnp1z3WMXzSD/gtmBSkZr0wq1Nh2hca3g97Rx6CLubONsB61ZCn4UZ2jNUtbfr+F/ZJ6gNUvBD2j4EeYVBW++qHYjCn6C+Q3d\n'
                               '/VDW36fhr6q7KAp+SJMTMV+n81WwdVSH8UOkquhZyqbEmhwnSaQlgVoilAXyCixKCovWobA8myDrEySHkO0TdidrC9rwq7jPbx2y\n'
                               'eK2Ys9ssulsDO6w+CzYHrAHZJxg5l8mdceMfY1/CH3A96T/f7jTorF7rp8zYU10kwggSY4uNFwuznc60HDOh25pXF9Z3hkYTU9tH\n'
                               'uiRnGpp8ssQa7imefAV9uDISjo3EmmcSP1A92C+CfhvU+vg4o9fwOzW8iRoL8Ks0/HW0fwE+f52/oT2MHuzkgTi+DSKwV50F6vPG\n'
                               'ikM3QNgUUysRQ2HVShxHG26SWk+QRhpxt3tF7Ag7cBMXU5zLWXAbHE4YwnwWqSBxDrdJAPM8jrtH5etM7ZSjCXU+EjKktORjwe5o\n'
                               'cDpm9Qes3rw7M5kxBUImxSwDQ698U01CYhEqMeXKzepEfQWNQAX/kIa/TvZ3CN4aJxpq+P8y/8nMX+fzGv435t4F17lLw//CfJdG\n'
                               'moIfauMQaR9UIg3wUbCgRCyIwEx6jvBMjEfaTBJk0eWOmLvZ7B/Ux53oVdy8WIo6j41sglGkiO1SQdThmdVPJE7+Npqy6dBpcz8h\n'
                               'HiPXpfKdpXpe2RFT8HtUHJhn1zx6s7b6BchYsr+Vgq4/ichc3qPsuNtYj1vdZweuoQ19Qn2ltrrkzwNsVZbR0vBE1GC3GjjRmbUH\n'
                               'WSFaDGfiZp71lstdntrS5NI9ucJo3hNMBepdsmjPoJbR0Lho9yqvO5Ovcq7OYriUCY2lJtcV7cs3jV+6pZ4srdpZH1pZ23De/hrH\n'
                               'ES9Q+TCx9m4q95+ZmxgNZ7GKc8wr++dXP6itPsJcp6wG1gAtNfwE8/PWS+CbdOso+iZS9jBKpN/lEhxVWel3QVWldNJnDtQCSOwY\n'
                               'S4tur6A36Auhjr64PdKT8PdUhIRvZCq9dmewbwNqRaoxMYDCZqPbGPQVJ1dlxlfJUr3L2bc4svvc7l0beolM9N74dZDpXCrTS8y/\n'
                               'tJoq/iDLqDhotqGNPsZyGvpyrKld46faNV5gHm41wasy2KEDOvsq6Y4lZS6rkU5ITVHaGMML1ZunOhunS0o+UyOQcPjXYiM0fHCz\n'
                               'PWjVGY06aA11+W6/IWQUbLzVaBCcGXtIcX7KwLOB4WFjdLBiM5g5R8KZG8wHLBFzeU1l68dXYZxcuoiUkIzBwtc+ddHQZWcnhfh8\n'
                               'KAymNpwR65y4cDixus7p4n0TM6mx04mtiD43szzouU/dF/gGfUpB8DzoyQI/LVP2Cdn3rC3Os82vsJn3qjM+J63rOHnNe9EcPEk8\n'
                               'fC9EaIjsdigxCn3Am+OStvx0NEP+5FCmZ/2Znb5SOtRfE2PBoWXFM9aHG6d3FvsjuurmgQRqiaWObCPt1Q/M5fzVnFAZi160pW/P\n'
                               'mnJ8YGuNT/bK0bwaXffS3LuYxtyfz2/H7f008xT0ldWMtvZpFSWR+G1mHn9QW31kN0WbLxKtNPREN8nGHIl8RPd1lJgF/83zkTrF\n'
                               'pel8Sqzwk8xU1/CZF5ZRcf3Sjkpm0ZQOeysd8algzNc7Im/dEG6sN/vrHaXRnKRP6t3xipzp2r9ndENXNCHEOzyXbO07e3WJSMO2\n'
                               'GPQ1zGCO+Tmjvaca/lzREIofan2oeRhdi0+Q5wCIbnFwYHqIGtITlElnxtt0SlTVoCx6CEmS+aMOBRFoo5HK8C67ICLWZfBG3Bbd\n'
                               'DewNiGV1LG+R8tMNOWNw2V0esyuRcpmNWKfTs2v1a8255fg4Cvh5tzUownyJE/2ndaaxv9bbG1r60YPv6wv4DIIdIZ/bMPmhf90W\n'
                               'qNWqPtSx9MJxEjk2kPeHYM0SMwZdL3SNaSUrPO723kytTe1ye+onSmAW2H0BAX7e1d0VRRbR6gpwpqyrdzRpMELIe4pdnRLkSGLJ\n'
                               '3qn4Yq/OaDbpDcPn5ILVQkJkrQlXfTIvWKPNwwYh5rVJNkmy2OzWxra+/gOliXWdjvLa+vC+jVUoCP90yf6eLZcOoHJ9w7n7oHmo\n'
                               'rjojV5yktZzqQCPwoMr+H2I0nHrooOKhs9roz1iDhr5cmF/Latd4Dfnmr0Ej9qAasT+mnELwZ8FurLq3QJ/5vGvroWdx83+w/z3Z\n'
                               'sAJE8l/v2oyI6QaW7ASWXErnQSJttaKxnZSQKwDRHlelSiAYEtNqonHcPGuiuzvjRrPR4HYHat1paFxXIM5ktfE6Fo8r/KgzmVjW\n'
                               'aOQxGx8ZjjZKNpvRBc2Bj3VFCuZSMTi9em3aEvR0z+2+oMfus/JmQ+Dcj9xyddFvs+oIN/oGGpLvtDXL/Rs2J6er9Qu2hFzBjhrv\n'
                               '7CqEIaY7QJNRyvfTCtuj96jPVbh5J0afeC9a4V2E5697b7pBPDqJl9jvQDxeS+PxldZzzLcAD1D83zX85dZdMDUihge2rNPOjREU\n'
                               'QnxDdaNmUSiTvTKXMzvMdgfp03RCuCNYzFvsFrPTkYO+zRXJo1ZvZ3h67bqcW4Si5OnuCHYV8ytnV3RYo2qRAknoHWk2Xq/UAwuj\n'
                               'ogOU4RX0iJ6iwPB1/IyKyog9jfL8yy+pnzgDP6V94vAPlE8cxhX8DLPwE2nmZjRGu2kW3Ugm4tatzcPM/4DWBVVrbp51wbs8YV0d\n'
                               'uD4NvMxRzW/MdOg4zhUpL+/3lY1um9vHGiyhXFiw6JGexcjqtMu2IOsIF1CrXM6eP7Do4MWbe7xhi8cW8ut7N+zcMm7q2Ze3hRAq\n'
                               'gCW6OyPQZYMUKMMaQIrqO5Wjnk7w6XpZeufyfPYC/AH3J/Hl71SumfPO8d/2ObpbfRT9CbJkglmp7AApz6Jo4C9MD603Iju7nJog\n'
                               'NEN4jzLYibTFgA6JJBjZNPugXPYL4RBv4c1WJU8sdpInzqQTMsVrCOmNBtZo17PhwbFEIufOrRpJpBxmj9fm9BqDXCB/5IztnNsD\n'
                               '84B5YHEpj1B2ZUpJleDeG265uhNSRW2SSLKM3zq1brMcKQUSy/otCEVkqSuKkT+lD1ZizRXLrGER44FtdIcbNGYfhYj6uJI7jI75\n'
                               'HsGbJ4klVJxjju1VdlWOIjvYJwe+I9ygOyVx0vKp1vk5azaynMVi5KDrU8acQjgrI8SbbQ5ezyJXwqUnLIH/QmTO7b5gz4aQEFMT\n'
                               'O5vxbf3AtQerAadJVUzZPYGcodP2rcrTrwm9ih6gXe6tSpfLfJJWqhpoYadaKKuPGdvXWAxatFc/w3yJPP1qtQD3Ak54AboPfiHf\n'
                               'UfUILyqNCVHv2e5z2fN5s3FBR5tGyMCfxs7qLFaLbolO0a1520xt+bIPpxdoFrxgoqenN7Vj9yon5TdGYSUMExDh579Xa+iWyjw1\n'
                               'kZh7Q/gtIOhngZqtRt7tDvaUMhJCc0hn5Hleh0wKdxGB4zEjxkYd5eZMl8dup+RM/0ZKzrLVazNAy5W1u88rK7HmLEwN9o8kBLMr\n'
                               'oLJbqi8WrLg3bJOT/YlTi47CV3gDPgn2v12d1J5jNJxdA5b+BVPCR6F/vH0BjrX1rzAfU/DmSWIbDT9G/0eE+dDfwGYrlT6t2u40\n'
                               'uPlWg5rrbW1Ils+bEHL1BVepK0pbDh1vjntLS4pmnveE3saO+YhZT42Y7RaNnGVw94LmjbNBRdz4hR0D2zNTI29ryoFsbMwLluxa\n'
                               '1Zs9s/fCr29Tp5hfgYZ2Jq5N2pz6vLAmyeT5C2Eb9XFFuLa61HfOzMiqbP/egfxQAiGTrxDP9MSdCBn9ReDDrePLr5trnDkwe81s\n'
                               'Ci3aMRRfNpIDHpxYkUxMDqXbc8evaK26Q+0cD2rzyMt4UMOPMi+1/qqt/6uKc8wfT5+/yoMaeuQA6RDjrXvQi7jESEyCKYI+yqMy\n'
                               'olAaKL49fko8C+6jOkHS0UdMkiDL6LvZhugD9fo7BqODoVD/3ulGp+Mpa9KrKKg/j2psMD9lzeJSaE1wuht09Z/u2xhZVwF9o7ub\n'
                               'T8IYQXQN9F5OlI8uiaAeKUDkVSQjkfoVNVK/QHvaDETkCcyAtMO0c2rPkeRpiKjNkXI6oT3FrSn7oFivOodOM+CcFHyKRh6eTY50\n'
                               'lOZ2VHGkEggO9cOcOTJTjPZ12rCjOpQYWZ6s7ZruXuJkbdXx5i/zjTDoJHbEk5WoAyFWKCB3vC/JJicH0lB4nZ2FTCPr0y9emWKx\n'
                               'r4cOpGI+HigEqZNXIFQr+bqimq+TQzM5/9RkScc2NtX0Qqwrno3TTIJfZOapMEy5nSa4WluQJvNMQzZ7CB0qWfU+hCEdDDrEe7R8\n'
                               'KIQxMurZ0OBwNJzxeVx+HKx2JtyE+Q3OzpnB4ZGIyS23w74iVkNrNqUiAVdYdHNd6/ac3223W2neE6moV76qeuUjjIZTnviqMsUM\n'
                               'qixBdNDQYy6iWRgi8RLQbEDbz1lIEYRj0xpzqKq197Eon5JyTmL0ocxk0edye3R6QxfMi3JfJFSN5WfK8miH1+USdXp9Oi7mgpIs\n'
                               'JpeVO1eZfV1xMeB38A6D6C0VArmUyyUXQ6lFKW8+7PF5HQa7wSm5E14hGrR5OhsduREZdKDSUo3vpjq8tI9R0aupvgr6SkpBHUQz\n'
                               'DT0+2157E53lFPTlP1IUbLNw7bFFCyfz+psmc6z8e/NYrn+LsTyScul5q9Vg6lg+os3jUsRt1WE9b+A5/BYTOdu3dfCSRz7atfSi\n'
                               '8flZPNpYUXZObNq+ccKpTuOIEUGfM/HlhP8EZbtgfnNxngppTa4/6/oM+1md2cDp3aIplBT8odGudMHNWQzr2MUjAr78ehnn1q2d\n'
                               'jQnZgCEcdZarsVpEPufKCZSbHIX6f0y5F1jpPmqlv37iGbAdkeCf2ZKKku7ifpinCO44ZfVxeiZaBEsvRI/liRYc8Mg0ROGy+V3F\n'
                               'NxSh9qYp5Yh0WXTTdvItN5Xxk1CsHQ6jy5GmQ0ghnMmarCbeIwRrXbKH1iiDgdQos2N+fzll5tn4QMOcbMR7zt8SFILtTbTO4Ip1\n'
                               'c1FzWFxYnTqnB/tGYi6zy9+xYMN5w5Yk0ZFqQ2vEA2qNuJnRcBqnDyhxelEbncMD2uqjaLZ1QrvKX7XVfzxn/toPaquPMIeUazdf\n'
                               'JBbU8BNMkz6/Utaf0PBXma/Ny0JnJeXqh2eIH/SAvg5+2KBwOccrGxF1bTvw1PbqzW5pQxKldfKwnFMpo4Y/WKhLRsFRHpnO+csh\n'
                               'vb13LN5XNJgMCxwVSLoMZgMvOH3lfNzN6lZjDJ5zx0M95YyVM7EeHydarSFzAObKjeeUC9N9Ud9II7c4M13NrJod82hekzoisbWn\n'
                               'z3hsQVe4b+7sEX9P2BAylE6fWxYPdaFAaTTtHl7cY7JaPKJZsoM9qOaUWR5VuBQ1qJ0oTvlCwV9mvjGP010eBX8esQvw+eu8iNJ0\n'
                               'vnyt+Sp6Ciy7GPJUpVleLeNFVpnmJF5W+iz66Es5DtO2njZA2fBQPBe0FjBn4sTOjpjB6I2kPLzoFgRdlNW75Ui8I2AUkgEeBytx\n'
                               'I6ezGlxiyBWJ2+VF8dKG1TAMJ/ySVGF1KF7utvYdOHBB2ZnEuKeoCzSqsWTFV77i2v7u/QdqPtnAspJDFOW+6MiHrxpYf34ZOIDq\n'
                               'Qe3xI4U/DUwbpdH3I+VZF5IZDafWUFa/+IF59E8a+pf18+hTGnrYRyLSBezyb9BhLCXniAjD4joMnGlyOhrKD5isPRq3v8NBC7GG\n'
                               'EBvW59tC+FAp6htdEg0W8hL2d7k9ckp0ynxAbwh3h8LFYtha8YXtg7O5/FgSSfWUr1iAv7O6gJ4PdoXC/X1hMW/2pTZsziX7qsGg\n'
                               'DWOrVUq43EZ73BntCjgcZjEoLNte613THfA5nELC4Dapf3O5rBAfij7EIk+qNfsWGjcUp9zwpMIN4xpKo+xJdS/xLnpKST2Tz8TI\n'
                               'CUt9vMjWUzVqEvIEsEwekJbI4R42TdJQD20Wunjx7pkuD4sHUGLkjP7eLUOmpLlmSKxcmVh36XSM1dU3/dNMdc1ojmsmcbBnzh4d\n'
                               '2vj+STR27mw+P9f4Tc3rNze2Hxg67bpdjUxxbu+QrvfsVWXiH/XbADAtKmdCFhyTmT8UQp5K8vS0EfJvvDwV9CyaLVdW1jhOXr/E\n'
                               'p/sYJOvz/WMsdKk/Q89Nbc5x/Oz7HbMND3QQ6em+nqk0i3J3eGWXDp22+onEMV3/Gf0Tm7vJ3dUddnJSUCA8Re5Mpj6le6Fb+znM\n'
                               'p5VnyG8XN0RKMi/a8Hf6VnZg7BOdbiNCXntPuH+SZcPjvXqTSY+kDvfbRs4PrT7r2q1plq1tbDHZRkiMIGTzWLxiMLB9tnc6jZLB\n'
                               'euDvR84JR9jRu746dlYffWrxKvMZZg/5Pk2d9pek+ajVdnrBm0lJiiKc2pPyB5LJgJ8cSIWaOw1d+VbGTddTsoCEqbYZZFs47koG\n'
                               'fU6fTW8xCL7Y1nzct3gy4nbX+v2IDboCIchBteOBifNyGpUjQBcT0AHx8P5hpr07QPYMOLo7gJgEfOLP+Lj6lFdUzyXXFAHIBhHQ\n'
                               'GSRlogLDirL5wc3PAfBneIX8glPH8gGzPJVyxERvwpGcTBqtJofHYQ5C+2yRbKlJWfsLZ8UGDz4uxR31SwsGiw7b3C47wnoLX18Z\n'
                               'WHv/tzdu/Pb9awMr67xFj5HdJdgQ1lkMhUvrjrhEZpZFELED+EfMIDPKLFHO+JG+oUr31ZT6tjCLSC/ssbHkR+k16L4Wquv5FPyg\n'
                               'St/OkbhojSYzHdKaxQPDfWtrfNJa4v1Q5TonS/5K3lGq5M3x7qj99NHOgU4xGx2da/4EoxO4aSW/HaHR3uyQpLd6vZLXWpgpFsf7\n'
                               'NvceWR3NuqVcLVqciHKWcEjidJ40GLO/PzxWX7YqjgIyju+EH5oF8Ov4wrMU/CDWDiKrh8jrdlxXDiaV6DPJurKfCPW9Qs/0mK7B\n'
                               '1+Jr2Wv06sGd31EUfZ99lP0+/r4N6fDw+xrYA/4I+qJhjPOz+5bR83iPdXV1ZeBn88Ij2Z7xrsXZ8a7x5qsB2dq/cxT73e5QXu7e\n'
                               'PldidGQHCS/FD9HvJBbI5FEHfkiBoEKpfTYUJl763LH+944gKixTxGmMTsfNO/Al6Ootlw2FJ684S+81GUBcRzhix4fnj8enXGz1\n'
                               '7FokbMBWIejq3dJgsb869QU5fqacQncX1gylVy0too8qh9tR4Q1nDVE6UE7+BV7N9XWOZgXCwWH49X56xizWPs+unPSKveEUGALk\n'
                               'EXrOy6ueKxtVj4H522dSmtdhPKqcTEHXk6NeyiGw5ox6/gTfIsdJ7M6fOOPJKXShnqLfYHm7c2cHMboON/eS3+e9/emzGfns+An4\n'
                               'QVf//SNowABLIX8mIX845td0n35GPYfCMb+ZIu/74f1G8C7H/NbdPrF2Gf37f9OTFzl4fyl9/zuO2LEH70BZ/DTwnERZXI3MNt8p\n'
                               'r48LfoRDLrcXo9Ad86+DeEdUlKJRSYy2/yff9cRbmE/SK5I9dO1KO8QgRnG3GEJg6adjPl+M/JDvquFR5nv4JGOC9UBZZF9MlKR/\n'
                               'OcsJMwIrBKwzeHQ3xAxwlFm6gpzFh/X/0V5PF5NWebF3xuYXWB3PufCo+woJ5gmdKyiQE+14KdqH/8oYCTeTT8AHgFX085/9sWtP\n'
                               'UOb1DqF5WDzDGYSr6E0evEI6L4TMBkG0bhcvEc16nd7pc8H9L8A55ncsT/VLky/oSpR4r/eLTtaw2KDHuiLOuXOLF4Ws8IEMOcDA\n'
                               'nAfTwZ2sge4NqE8M0A0fwNeIX8aH8LSyw080G0NbWUy/K5yuS2UojN86JF2CD4l34rHP+c7f77+DfA8CD4PH7mKs1F/qOVAybn4u\n'
                               'OuGQrH3RWJ/LI03i4UK3QYrHAsZSEaxQxH3Ma1BL7OS7R6RaV5VulyeFgrYMPN3MOuTtCKBwp8/bEUTRTsEFlOMThRC0DrhPyEbC\n'
                               'BZ+QiUQKviBK+KM5hJL+EJ0hJ/FOdCt+ipyXEtJKI0CfM2id3zafbSgYzcRFKeXwCn3+SC7pdWbxedZEJ0J+P0IBn6U7F/BLDLXE\n'
                               'laiXfk+VnuwssMjI4it7KvS7jbgGGfQnOnMrD2yVnaD2BkmdKka14fhDKGA1mRAO+FwhjFm3xeIGhTrj1RpGPsHqQrjm8poNkskd\n'
                               'FcysQW+xudzOqKcc9oVtRruBzA7/hXuYWZZlLHA/UEck3Qvco8fnEzC7RKdD2JthWSFTKwYdVr/VX6ad2Q70GGLxYsZANCjRqrXD\n'
                               'mIzpJ7jMMHqsqxSI9iaVb2qOM4daXyPRJC3Ils1uL0JhAXINRVaERTFMfujZ6OZJ5kutx6g0NPrqtG+a8PldSLdEr8MgTfOkKo3P\n'
                               '5quUqD1bDphJDeRbkNDHk2mRI0HIt8tQt85fTHiCKXs8UQrbks5YArO5geFXI3qr4LV7LLzJefYqo0kOhHN+O5G62UI6pkq9TS1e\n'
                               'X3AMh+OuyXdhdnBzBafHcpGQKy3YPCPNVm+he8Uih99eHkpG0g6HU8rAlTajCvoyWt/29GZyThdVCN9C5rImVGYvfzM3lRe83ugJ\n'
                               'IBT1uP0YRW5wk9dujw+sxpriPn887vfF2/+TLg16pdfYz76Ba357k2jhWNYREC7DxzfafIKONelc+2kcHmf+t71e44sRz2VCwIl1\n'
                               'eouIjwf3u3QmVif4bHT9CfRl9vPkm+IoraT5LXffZf8P/E18Yt2awKHrYU2DZdG97NfJGiEBaV6XjuL7hDu/bmfZj4TO2OKn39Vi\n'
                               's2ia/TT5LjDJVS3JbfiecC1nDdiGZXnM6Xd197BZbzFm8cRiHkus6KW+Zm3obvbDxNcC2SwgCULngvZ37D8lZoWgezQSzsai7kDe\n'
                               '4Xdk8qI/HU+wy0NBZ76CkDvgjvlt2bzT7XfT6NEjPUSPX4keNd8Wxk+Z8xdTIkKC0+IzReN9UXvWIkcxLo6MvR7T2z0+u9PBG5x7\n'
                               'VhqNuVA4H3LAVXvxmcwd+Bm1Tmibm3ulcFQUI1H8TMTvi0R8/gisncF/Qzeydyy06wdu/IjjTvRJ/Le1y92HriffaFJ5nmP+SHvl\n'
                               'AD4LpfFnyP7+K7+nf1fYFaY7OsUNsxK6in0E6oKg1QVOrQvUzU86Lgongc9d7ubr3iWulJXHVjvr8+4IILtB8JhXuPcErTbeJdn/\n'
                               'D3CRsKd4nJ1T3WrUQBg9s5O2W12LiBTthYRFisLaP6GIerMtFor1t1IreJPuxjQ2212SbLUv4UP4AD6AT+CTeOWll1548uVLk2wL\n'
                               'ggyTOfPNN+c7c2YC4IZZhIVxZgH8Ys+xQZOzHDfQwm/FFh1T5DiYNx3FU1gwG4qnGX+veAaPTay4iZb5pngW++a74su43bimuFXB\n'
                               'V0y7sa54Dut2X/FNXLdfckwtLftVsSl1mgYWrNYyFrfsD8XUbH8qnsKc/aN4Gi3nkuIZXHXmFTfRdBaxiSFGOEWMEAEOkcLFGlaw\n'
                               'yubiDSM+xx1mxfCIXnIc4iOjPcntYszxUNYTzu8IR0rOBA+xzBaQOcsY4wBL3DXEgNGe1PTJGXH1lPk+o0Wde9SVa4rYQmbfRYfs\n'
                               'n5TLxWvmJ+wxTvjtM7LFvcei6TkZBqK7fcbYZu0CbzPLU977jK+wPcAj1nxH3idEpY5qbulCNbonKhLirL5bYfwXSyiOZSiVSJ9M\n'
                               'A44xjhgb4gO/mxWflmqzF+yB7H4qe0Z0OKE3IVV44laXGT4+s4ec7TF6zP3eWVZ2W+d9nry/Xk1Bpj2Qd5GrL13fFcUp78iT/OJ8\n'
                               'Oa/PrERvakzcF9dcuU1fdm/TGZenGklulXmnxtCRs9Q9X6WyrLsVZfW6pdsn7Nl5Pb7HSFbKV+VJ3S5eCU7pgHvOj4SsmWMjRhPW\n'
                               'TIStcGaZJ9ii4v/bddELfSv3l/+bz8TBkA4OJl7hrrydEBtkiMTl6urF0ewfCsgVyY1VuSfZdPwLbbjOmAAAAHicY2BmYPj/F4jn\n'
                               'MBgxYAEAYRYDzQAAAAABAAH//wAPeJwl0F0oQ2Ecx/Hff8ds5owZNvMyaxbNe2i1lJSkpZTcSckNkpISuRDlRq5FSimlpCQXSsmd\n'
                               'lFwIl6SUHOR13h1vvx3Pt+dT53l6Ls4fAgVOGEsC3CGYUMJthsACG1Vhpw64qQde6oOfBhCkRUz4opSWo5KGEKbVqKG1TFCHetqA\n'
                               'RtqEZtqCVtqGdtqBTtqNHtqLPtqPATqIITqMETqKMTqOCTqJKTqNGTqLOTqPBbqIJbrMBCtYpWtYpxvYpFvYpjvYpXvYpwc4osdM\n'
                               'cMYEF0ygMQVRpkBnCs+E47EiNiuN57rxrRq6/m9jP4pIbIjA4cnpuXZ5dX1ze3f/8Bh9en55fXv/+NS/vn9+xaTEmeMt1gRbompP\n'
                               'SnakOFPT0l3uDE9mVnaON9fnz8svCBYWl1VUhSNdf1TUTlgAAHicrVkNcBXVFT733t19ySMkkLy8FyBCjIAoGCIiIgJiRKTIYERq\n'
                               'Mc1YoBQtxAiRRqX+RLS0VbTU0oj8iT8IRkAgEfmJGYFItToYqVrGv0HrAIkYQoT8j9vvnt1N3nt56nSmu7P7zrnn3HPP+c65Z3cT\n'
                               'EkTkp7E0h9TESVNnUODX9xUVUKBg9uJCyiQDUrJtkiRweZzCj+bVgt8UFVLgztlFC6jvnQvuXEAZLCG+C0+L4pKK0iSoOFx+ug2j\n'
                               '6TQR0ngaEXWOgSyebqRcuoluplvoFzSTboVvgtaxVQO/aamf0E77/dBqqrArQol0xP5HMJFkj2PaZsLOnh/TQEqlziNlBkUddnuw\n'
                               'mn/bAg12e2iFMxoqidDpCC0kSl1mt+rxpK7x06HSSFthdG1gVfS69vHgF7CRFzFnTcrF3Xz6DlcdrmYwaSkH7OYky24J1dlfwIfG\n'
                               '1In2Oe1nYJXdAp13u+zBH/bbroLOSU0H0jtl34ZK7ObQQsT7NfNnQLekHGG6GbabndjtpqiY9HptbAvxJJ6MkJ1x/NDr2MdDK7A+\n'
                               '+JQDjjQVGQg0sF6Dh6s7rxW6DY4MemeJnBz82GE3BSq7jX3TfZ5dnbqMiaRInGPa/E6vHTV2QvsdNfamWzc9HJvhGNkduOpTS72a\n'
                               'sdt+YK2zwakR/JduHk55+ffqJbxuPD9Ddd3GGmPg0YjdoA9f8Avma6Ny+V1YrXzj4a/r1vX9cCgbdRJZny8Hcp04nd+uI3KPsE5d\n'
                               'l83OsaMxcrTFXcMK5kfLWN6WZLlruHHrnMbem+6+LLVbdY682tNYuHuuw4una55dG55jB2/7eMoM1HkkXvuDY2P51/0Ij7t7j4le\n'
                               'y9kbP3DEp7IPdjP60ZlQnt2M+Fq6asLe7dQN0626L+F3q56TWE89nLzz2GnE4+W1DTYatI3gi66P2PdO/diNUXuzKVjdNZa6vbN3\n'
                               '1bq2Wru7bNeH16yrV9vlS6deVVd+XD9crGLUfFOMsdZYeq6v8S5/zsGE6XZd55p3Y4jhu6cXwX/u1vxJr39G5hS4/mhv8XB3Dre+\n'
                               'mmLsDfRVrx9Tpq4Jp8+i1/9E74JeAnr2qc7azu60edijQ212DfZFtavvHeluT3bn2qfD6qklvP69WtEHaqm1aw1nnmvnNGrrrIcP\n'
                               '9OrC7CEXiHGh0/sSO3utXe+u7eIejify1UW3O/7YjfyMiuxLO0IRnRbPuzpg7PYqXG9j/zS4/Bntn+O/rgGvlyHeheH42e+4e+8j\n'
                               'J3asWeLM8fpR+HpeLXb15si86XH4tD3G870sNMv+CmulBTPtg9wPs+29bs/eF8jFvi/RsdsbU7Gu89ywn0lssz8FvhXomYP4mZnp\n'
                               'vYtgv5aG4xiBZ3jPb3P7he6XbVF4Nkfh2eHVTIw+3+a8N0QeMfr8514NBcNyj3rhvCL2Brxb1CNPHSlfOVIdl9MbvfrqnIf9Y38b\n'
                               'vv/Dnl8n8H50NCzOFuDX5ubwU8i+8fx13w06Y9bj/Nzw6reje1w/HWe0Xdc/5/mcHON5MDc04afX+V+OGDmq7e6T/e8Y7xHes9h0\n'
                               '98A59J8OrqluPcj+T4x32mPRewPYr/Wem129oPMI/B9iF3Q7f4GY5MN3RDwlUE/qTcmUQgHqQ/3wRZFJg+lCGkJDKYuy6VJ8TYyk\n'
                               'UXQFjaZxNJ6uoWvxfXAdXU+T6Wc0hW6I8ZVxB/2W5lMBFdJdtIiK6G4qpntoCf2e7qcH6BH6Ay2j5fQE/YVW0N9oJT1Nz9BqWoNv\n'
                               'kmdpAz1Hz9Mm2kyv0FbaRq/SDtpJ5VRBr9Ee2kv76A16k/bTATpIH9AR+heiySbJp45KIq54xKTjSkZEfRCZjioFcWXiG2owIlOI\n'
                               'bSidh/iyqD9mj6BExDgS91GIMonj9CHO64DJ9YiwB2K8Cd9CN+M0EOetuM/B2ReRzqcgIi3AyjpaE/HeTb0QbzG+4e7BOQBxPwDU\n'
                               'H8EZ4shDiH05nY/4n0AGNAZxjEI/4PA0fHwGZ2/gsRoW1uDsDVzW4f4scPEzMvHA5hXY3Ap00oDPa4h2D84LGJ90IPQGWUDpIO4f\n'
                               'AKE+QOUSRshkjEzGSDFGApYDuGukFCOlGCnBSAlGKsBICUZKMFKCkRKMlEJNXIO7xkuE4dWT8YpjvOIYr2TGK5Hxshgvi/GSXB+S\n'
                               'kZKMVBIjlUSPASmDkfIzUn5GKoVKgZQBnNbhrnHxMS6ScZGMi68Tl33Ih0YknhGJZ0R6611boveD4rvB98l8t/ieXkL8nS7gu4hb\n'
                               'D0sibrOwYP0ixhFfCvDGYAzjsEIIXB9UUzKylomsDIJeP0YvA9hnId/ZdBkyNIquxO66CrgNpQk4hzNu2YzbZTQNuI0Gank0lvLp\n'
                               'V9hps2kedprGbRpQuwvyRbSYfk73Aatb6SEqoduA159oFrD6K3Q1PoWMz0Lgsxa7T+NTTBuBzxIqw/kg4/MQ47MUuFTTH+kQvQN8\n'
                               '36X3MV/js4o+xbmGvsS5lo7jXEfrxXQxXkzGvUDMwVUsSsRjYqdYKdaLzfitFIdEjagXn+CqF1+LeilFi5QyQybIIO7ZcoycIvPk\n'
                               'XPe8VxbiulcuxblclsoNcq8sw3VYVuPC6cuXR335vnxlya9wnZJNylJBNVhl45ygctV8lYdrsXpMrVTr1TZVpQ6ro+qkajHijDQj\n'
                               '0xhmjDUmGblGnjHXKDQWG48aTxqrjM3GbuOA8Z7xmdFodJiWGTQzzGxzjDnRnGbO9E11TnOOudQswrXcXGtuMXeZh8wa85hZZ541\n'
                               'v7fSrERcQ6zRVr412ZqO+zyr2CqxVlgbrO3WXqvGOmY1+Sxfum+YbxSs5fsKSIkbVbl5RFaDmqqqRILYDSpHVpHf0m85l6HelNir\n'
                               'ysVRuQHUVlmlkq1eoHarTWaDNR9UKSxMkUtB/VlWyS1mI6h7VbkhZSGoYrXJyLRyQP1OVRlpYiaoBbBy1vwnqKdlpbla17u4EtRA\n'
                               'piapHVaWRFcU+2D5eYnOKPZgtXyzA9Q2WWXeYT4JahOkWdIPajXG3jaXYLfXKOw480NQ76sqWk91oN7S0Zj6u3S0joY+UC/Ro+IA\n'
                               'qG9ZkgPJ9RznA6qc/ECA6HLmF8oqY5ep+/ObWGGemYax51W5+lCsBPV3SKebBqjnEM94o017p3aJYaSlrwDNTJrP0kozmyPL1fbN\n'
                               'DNBj2P61WL/a0BFMAcLjBbqWGIexHGMbqLuA4YPiYlAbIc0QGUztoiZ0Ou1HFZ3C7kYvYFurdCxGMfiLmN+oXqf3WJ7D/AvqcapU\n'
                               'wFwOkPvRMfzkvGQoeZFapj5m/lrmlXqBnlLbMWeResSoZslEtnE7Ii42kkHdoDZgvBckV3JfGsfyRWqnmiUfBFWkHldPqXxQv9R+\n'
                               'Kf0m3IN17tAYkH7TSGB+HjLmN/DmSz2ZHy/LKCDnanSUhCQOkqEsuVoR+MHghzF/uQSvjoK/mPkhslXMZW8vdXhFYq5K5JlXicXy\n'
                               'LKhB8gQy/Bl0BrBOf1mGPtEE6gIlxUq1GlSGrFUlUo8NUKSKVQWoVKw1XhWg754R2o6lfQOPFyK2Mxw94oDQWRuppNytpjNG48gv\n'
                               'R0AnkXVGKoWOqf2bxPylslbMl7qSB+MhOEN7Sq/LPZizBDoBrtUdap+L8xDGeTyPvq2a5KOyP6hXJYkEqet9N3Dzo/aIBrPOHkSf\n'
                               'LltAvSY/gk2dgWSW7JMnhRTHQW3Bui/JUlBlapz8RCzj3fGWrJHIPh2UB8VhORD+zZbtsK3fklPZ89k6euxuov7M3wwvcuQ0UFna\n'
                               'C3oJkniWDNI5kiPBxzE/Ah4FSHeb4TqbciYkfpZkyHbpF7NAJfBqt0CSxJIEZKZYas+/xzr3s+eN0CExQlPaF6G/Ngaxdrwah71d\n'
                               'CcnXem3ezQOd+oFvfRn/C5mfyDM3gz/f3Y0tdFi/h4kJ8K1awIYYBRuFYjFLW2k7zx7L2jnyJN4KdU/co/3lmH0sqdF5pzHgJfO7\n'
                               '5Dmscxv43sy/CP1DeMYi76yps3seZzeD5YL91vwIzlcb29dao1jrGtbqgXrW3hBdxXxP+ONojWStTB5NwdwK1hvu8Ig5l3RF95K1\n'
                               'rn4/1r+A11oj92O0L/g+rD9H717+u3+as3uZ17NSeFZf3C3wwulEeO/AGwnePfNwV3SCGqmd/5+QqGtF+wZus46PbV7Na5Yxr21m\n'
                               'sc1ePPqyrHTju4T5OMzPwm+5RpO1J7D2FSytwCJObon5cvWwq5XNWteV0H8B3VZbrAAAeJxdkt1KG1EUhb89Y2IqtoQQqKVQUhGh\n'
                               'rRb/EPqDWGy1YqzWeiVCGQZLkTEVTQXfItAX8B2kN/amD9EbA7X/5q4X3nqha04m6aQczp6z91p7n7XPHgzoYZUD/Kez5VWK4f5O\n'
                               'RDEKqhX6KArN4y0ulUuUVpYWZeHigozihkdXfJKfTXzfRbJBEFUZDIPdDYbCcGubsehdGPFwu/J+i+lqbGddBs7G2Z6rFnvmbLez\n'
                               'Oa5IQ4WarduefbYv9tfrSxg5ZdylwAIv+cgn6hzzk1/85g+nfOWEb3znB+eWE7vAPMscciRWPYX+y2hYJlX5mtS0KpvOrexYq08v\n'
                               'Q0zpi6tsNDX5Tn3NvUSDs9i3gtskuN/kG+2Ip/48957dmkOXKl/V/Xmuy7vBLbFL9Kv+AHe4yT2t2wxzX7ERJhSd5IGQR1IzzDRP\n'
                               'GGWGZ4wzR1nYC3XwmFesCVvnNc8JeCPkLZuspLrt0f7AuVNek/ZsG1nW3XltT5GSYg3XozluzM66f8SSBZn2qeU1K5ljWlIhfW9z\n'
                               'Pt5/718Q/zg1pzi/nppWJ7MT6ci8BC+EaW4AAAB4nIXOS27CMBAGYCc4UCeBGpLySKAJBBKgPNVSlQ3iBFVVqffoFbgsYtcFCwQI\n'
                               'xPwOWfezxhrPyKNhGgOX4pdlUJNMp9uj+KY3VdZ02Cztbnd/+8PxdL5cmabnuCFMy5blilv3m62gE3XjpD+azl/fFu8fy9Xn14+a\n'
                               'gKkbZmiiHUAJnohKSjxJiimfxOsYxuMoinylDPf9ikPSUkYOVDIu1FOcWJAHKaWh8DD07DvdtmswDAIhBLJJvwCdfCqH1aqK14TH\n'
                               'jGp3FfzjSWg5nll70AbPjmP+rzdtvNwAWUIj8XicY2BkYGTgYGBiYGAQYWAFkioMTOXpGSWMQGZmSWIOI0iei0GKQY3BiMGOgRko\n'
                               'zMTIyjgBSO0BskHKGBjZGL/A2exMEXA2B1QNkAc2hwEA8rMH9XicY2BkYGAQYGBiYGQQYWBh4ChPzyhhnMDAAMJMe4ByQAlGRgif\n'
                               'kQmIvwAxM1AuAkizQNQAANvpBnwAAHicrXoJkCRZeV5elWdVZdaRlXXf1Vd19/Qxfc3sHDu7O7CLluVakGRLSLY5HJYclmzCksN2\n'
                               'TFXtGoUsZKxAgCQDQuEAAl9IYrFBSCAvx8Jec0/P9HTX2XXf95GV6ZfVx3TVAAteciIm+n/5Mt/3/vP78xUEQxAEg38QMgNT4G8I\n'
                               'mQP/aaGz0OPQ09B7ofdD/xH6BPQZ6AvQ/4ISUAGqw7PwP4Z/A/4I/O/hj8Ifhz8Ffxb+ArwPl+EOAiEkokPehfwxsoukkQqqR22o\n'
                               'H11A19EL6FvRf41eQX+I3kB3MAijMD1mxbzYM9jvYf8Z+1PsL7C2KqBaVG2oLqqeVD2v+phqD1/Ct/BL+FP4R/GP43+Cfx7/Mv5X\n'
                               'eJXgifPEW4hniPcR/4n4NPF54svEXxPfJL5LvEbcIV3kDLlMniEfI58jP0Z+kvws+UXyK+TXyW0yTubJBrVCnaEuUU9R76aeoz5G\n'
                               'fZL6HPUlqkNJ9LvoMP379B/Rf0r/Bf3f6Ht0nM4xp5krzO8xH2c+zfw58yWmq35S/Vn1F9VfUe+p0+qyuquBNJTmnObfaG5p9jRp\n'
                               'rVnr0c5ol7Sb2g9p/0b7ovZl7Q3tDrvO/hr7Yfa32N9lQ+zX2L/jDNzbufdyv8p9kPvv3Fe5b3Lf4V7hbuoMunO6y7qndc/qfkX3\n'
                               'Fd3/0X1b9wPdNd1dXUKX19X1z+p/Rf8B/W/qP6L/v/of6q/r7+kT+rzhrOExw9sM7zZ81PCCkTLajZvGC8bLxqeNf2jc4138B/mP\n'
                               '83/Lf4d/mb/O3+VjvGzSmXymNdM7Tf/E9C9NYdOnTF833TbFBUZwCYvCo8KzwkeEPxI+I3xTeE2ICWVBNBvMK+b3mD9k/oj535qf\n'
                               'N/+B+UsXoSswREIG4BtXyOlpaK1VX4GmQxHU59vdjYzuvQPc8wUDXv+0y1kop5LpVJWfW5wK+D2IiiRQWCJZjcq7L8shyB9SyYLD\n'
                               '6/WEGI9bMFgbreVHAgF/SOv3+d0W+d7+3e/x/A+v7kYOVsWBV8IwAlf8sDQ+YnhoROWH6fERqx+2HYw8AxBOi4X9WCze7d67XYUR\n'
                               'zre8supAxU4PZilkKPY7rWaz2emLEBYKmVUMI8vDYX1/fz+RrONawWIWLH4dCYdxGFySJD83tlIUm0TT+ilGUtgR4n8I8C2cvnh+\n'
                               'yWW3WGxW42BYqojDXm8wkOr9welLj25unj175sziwsqivXn3fgqFdKEQXti+U+ohaNjlcTPd4Ss3Ynt70SiUSFYlaXHR6/X7fT6f\n'
                               'sX6zGJ3Qpqw7QqIC64bAuw528wHFxkuo0/YzIkHTJlPuZ4EzWu2fgdVOs9pyuVAdLJy7sL6x9cFH8EKONzYa1S65cebM1hZUz+Vy\n'
                               'FNkXixVR7Pb6fbHW7QMDXfGWSrlUIpFMNWBUo7UvTxNEuVwslsrV5eXpabCQ02JRPOwBjnF7vfiQLTIPjdzGJv3p7kMjEnbkYQea\n'
                               '7Bxq8kA6fSgRil4RE5CfH8n/Ssmzg0a93Wq2ur1eJZ/P5kOzid1kU4ZYL/BLNz5olNJ7u7vRWPzWzq4KY3mdmmFoCGVINYSGQhjD\n'
                               'qhA4giCYKjQtiq1sLBaLpuoIbXa5XDaOrNZq+/vpNEGk90WjBZckaYhgz41jv4lO7rj7E0YO9iCBxZ8f1xt6pJPfATP0KlW1+mZ2\n'
                               '9vyb2dm/AwjOeT3BWbfb5/N43PN+bzJ1605qPzXypo3HHzlz4EqKOw+BK21tXrq4sbEFYjyZSt+NJSBH6AoTjVYG7YUFr9cHspRm\n'
                               '5EO5/JE85lMhDZgrdjSaMR/7DwDFBQxcbwYJDKBwxUSiCL0JOOO21Domrftg5BzA7NjafOLSxkl85YHY6x/gg1ZHmqlKvR+59MHO\n'
                               'FRZxBV6FLkKhCS9prk6uTaxOxhL90Ehg9Si6jkZMx3PeA9aafeaZX/4Hzz773vc+sTQl4DCqMrgX1tbWVk4tLgYXA1YzSGB2n39m\n'
                               '5TT09tAVIrpX7hZoEg1bWZd/6bHHHttaDPrdTrfb5dGU67WSso9Jna28/Qj37ytWPdTJmM02V2GCkqSeJDvsSxcuP/3M5UuPLHts\n'
                               'Hq9bgsQBzJs9geXl9QOtoo+cgeaBIietBtTKsq/eSe3t3b8P5HiuDSG4ye5ePw0UrYMJGqsXM+l0JnOo/AmUxvnxKBXAIgf6fxTI\n'
                               'LpDCq0OQwsXBsNoZnNm6/NhBDlfBKOrzjnx+ElCLRA8S6YzHM545uw95kd8B90+uzoE3Pn9CXj+W36lU4YP1z2ytn8BwgHAwlI9R\n'
                               'Kqh0IxxLi63uMZYQO0L66lUSH/O8D4M3r6Q53un1BQIen3dx2t/p11sSBMqWLFfbPZcEtQr5/f1MJnc/mdZxTptGw0B0SA1/7X/+\n'
                               '1899ziKYD53aq+Nmc/n8SBHMoxd+4Zd+6ZVr0ZGkGsGBJ2ppnj7SBwkwhMErr0BS5KQ+cDB2sP/PKj6k1WgJsZHfuXnrTqzURxBE\n'
                               'FnsDBGmm07mfagOaiR2gC0Y9GXZrvfOblx74tNvYSy38/+5tFFs9UPUb1VIuW6xk9wuNTr/TaJR6uqnV5VN+HukWrv/dV7/29e/d\n'
                               '2ofSgImIzUqp0hbDNpQ2CJQ0hFLJTA3W6ASLzWYzUZ1iu1PZn9Dcd9OTnlRPw+rxkdfSkzlh53jknwOUq52dRKrU6g66zWa/md2v\n'
                               'qyGpVSvnc6VqS4JVt+9ny3399OrKkrVXvPGtF/73N16P82wIQKYyEkmzRgVrmFbRdk23VRrtwDLonK8W9w/w284coE9ffYk328as\n'
                               'ehe85MCqf6JYVRx02+1Wqy1iMgJrNIVCvtILnj2/tr7xjzaxfNaoq9UrHZwLrm1tbW4MK5lslsRRFdQbwoMeIDZDGh70TaurqwEG\n'
                               'FMErNODNJK7CEEhGQv4TXEf7gOtUyuVKLRj0eKZnphS2Y5Bkj8vp6jSz9+OpRDTa5h1T0wdM688UhKtza49fvLC28eSlx9/2zJPr\n'
                               'Z8+tzc8hhJajGZPHvXRulKE2Lz31xOMnEn+916emAedTshyzOBe0MTSDQDy0CYITIQex+9H9VL1dqQ7cFjvwMH2/WhH7sTvb23fu\n'
                               'LIJMBWj+ZInSSbFYHcVEcdDv9trVfrcYi4zZF92EkXGLW45HjvLL5qHmfwvIm0aDxWIaYi6/z2bUYb1uR6KNaKNarbZlhtMbaPVU\n'
                               'gIAHkNrl9wecnqXF+bngfNArQF5A8wlclo1GixNcdhaqRa+//Pr9fL0jyWFhiMJwsynW4rFYByI5Ts2xakZDoePZsOGd9GHKO56L\n'
                               'WbDQ8z9xhv14xm8r+5nzTXm2zq1vBIFRzUu/4PX0h1J7YWt5eW399MrySq/f6Q0AETbMb526dOGD73/fu8H11COL0PlQyEbop90e\n'
                               'j8fMcXK/3am+emMnms5V41uP+LBGiPT5rGqkSAnaML1NaRic0KgJRD706lGl0Ota7VJp4J6dBfl2Juj3ZnLRRKGw7/Tzpl4PUoeu\n'
                               'aGu14n48nlg4Mi/tcdOdYTwRz9VqB7p5UukGWx0V+oZvM9Q0mir0xm880lxHPa65LnjHyUpDH8sfVOqBhraaGUbNiNU6POz3+t0u\n'
                               'oKSDcquzsfbo+dOrKyvnHwvirdx+CnSFidR2NAYxoSvkKBPWd3eKYRpXVa7fug2q8t5eiI/uVet3/v4b1ztGg26Qiv1ojrXPPOQP\n'
                               'D42omcksV2Yms9zgoZEeM8mFag/NkY/X+qgS8fV6ty+JEoxurD118dzirEMwGc3uqanBmaV5t9Vi4Y1wMRmPJdLFarpSI3CtntNb\n'
                               '5koDGcUp1iTMwxAXIlRMJQ0YeDTkjSYbMK6bCgS8a+/68D+VJELvW1hYWjmN3vjeD1+9GRtN4qLxRLZDqlTxm7vxeCyZUI1Hd44D\n'
                               'oTiO+aGR+kMj+PHI74J9na3UEvv1Ri1dq7dagPzPzZ7ZnA0E7BZesPAmDWvSSK0WiJFhQ5RYrT24PL+8fOrU/NLq/BxkDl1Rj9wr\n'
                               'UY8nR4gt0TjYsciodaTY75frWDt69drdqHKF1NHdYit35Jjjvqgxj9d980N1nwFj45FvNE/6wtA8aUP0eM4aeItlKP39Sy993+Ex\n'
                               'mdptWH7HOy89Mqjt7g6HoNO8Qjlugy1ki61+P0RtP3F50WsRGIoax3mzM7lm/qGRu50jFB8Ba56RRJlkaBLHcarbSCVAqu61G4NS\n'
                               'qZSKxjO1ntjvNZvN7lDuUo6p2dlZj5bqZrav3dgtQnAoxEmiwWnWqrVBUJssrFqFhMkmXHv1hRduNuSwiVK+B0GJRFWG6tTCwoLf\n'
                               'hNWyqURkTG/wWFT3JmTxWD7Cn4SPYuMXwYzgQEIJgujXMkrg7tyv9FUmz1TAZ1dLnUqpjIFc0OmAHbR7fagfCjlheNjK53JtUZSh\n'
                               'UjweTxW7iD6wEJxzm3galUIqGJKVDz7jOov2J+tU8aER3U+Y88dKhKJyr91uV3PZWDoW392+vX397t37uWZDrVbrdFqNRsPCg0IO\n'
                               'BY9CQ1W/329Was0BZFC3QdhGd9P7dLGp4j0zMzN+iAqFURkGlUsNI+re/e3tu3eHQxkOcek4iak0BuMDe9iacPfqN795vwfNz5sG\n'
                               'zVY1FU8kErt376ZqyHzk+PtFGLzzBG8liXL1zeDVKoBP4kWHsdjw5wT6QKfvAzjnJJwmSZK1egOBaZcGblUKCCKKKA4s3mz1YI1z\n'
                               'enqGzAAoUC8U0ouAtHUH4gAS5ubmHHodJfZDOrmJdJs9KBYrE2abBbhN7KR/lsGDJ/3x/hvI0WP5mDX0jvz1WQVxq1oql8vp+9ev\n'
                               'br++1+M4Hd5Mv3b1+tVbqUoPzhcb7VoVtAkqXAZBH3JgFE1isAylEslcF2fsdjvZbadv376dKDQkNIyRiFpLnvwKNTX2FSoJ5AM0\n'
                               'fwDk8xoecB8LR6pEGVazJtdUcN5lC876HQIvqOEBaTPQNK01u/wLs34L0W1UcoVKs9uFMLEPM5A9dIWTq/n07q1bt3fjsb1oPBYv\n'
                               'h9BE4tonHpffIZtkSvbLH4C/uBfWqI1mH1Cx2wp6k/5fPiZfliGZk59GP3EtkQghmOqo9/hDxdeMcHuAqVSE1uIFHhCccphU5eju\n'
                               'TiKTK9Ta3S4it1qtRqPeKA01rM5gMBqdbjXeye1t39lLFyBzAAdpadoGIaGQVaXWG4wuIDvNRqPd5XJxg3rxWy+8cK0qhVXNUrML\n'
                               'vM8miUaHQWt1sBBAqIcrCt9O1OXOXs0wN5bTUfDOk7atTcimCZn4sfM/peyTolqtN7NXWtns0V7RdrHY/nlseITv0wq+Wi6ZTCZA\n'
                               'mYzGcw2RETxTU1PT04BjdzqtWjGTSqSz2Wyhi8BWm81ud/r8XqddR+EIrtVqOZ1Ox+hUcrlIkajYUoyhp3UGHdVO52I3btzYjtdU\n'
                               'Bl4OcVqjaT6oSX7jK1+8tn0Q/oyY39mr8KeffOtbZ5kw288OTC7BApTjtXBqHDnMxJ9XEMZi+fzurddff/21V15++eVXb0WzHVSj\n'
                               '1+sNBtDCJZMgSd24+tr1mzdv3kmVSzhBkKDr47Q0OWzVy3WQoVhxCK5a4d52q1nJxqHKoRp/XlDH4r4NKMB4PbAdj7xb6bkFD4gO\n'
                               'TwBo2WPSQZLZbFQjYgOk3GYdNDQ1ETbwAxGhDZARFNp+s99qIDbXQY5kaSzMqQ0YjA2yxVu3bkUzIPVKJyMfB0+d9MXOscwoMrrX\n'
                               'Ul4LOSNj/n40Z/RtD9sz9kH39dHRyPvByCmNxWqzW4H5zQadfiiCGkpweqtg0OOdUg50udl8sVQVIS3bbIsoDflDIbJZz776vdei\n'
                               '5X7YqTMaHQHQuJksFgtVu/Pdb//gxn4mf/vOdrLQAgTjAP2/AOts/GzrGI08TxltUxPrTb/BelA+Hs/LBHHE4/7HiEUXM+nKkNXz\n'
                               'gt3n8/n9zUa9Xq8UcplcplSpZkql6pCmvF630+4JBHw2AynDBMiZOoNGYzSqGRUvtqulCkVCHRMMPBKwC5ThICkUUvelzH6hXK8O\n'
                               'US0Hh/RaXsDvf/XP/stXvvz6cSGkWukb397d+NCHzrBhs4pECAqDYbhD0tbZ4PzSypRTAxkM6pCqXShVUOM415akI1Z3YMs6WPTA\n'
                               'lr8M5HmHw+P3u2x2J2gYvUZWEk0GlkGHSL3RrFeK2UwqWyjtFwulPqY4wRVDf4hCP/zCX90jjPyBe5OwHNahrFVbe/Wv//LLrxxh\n'
                               'nuBJCSMsPjghCU/44HBCfhR6x6E8+gZ16tz66trKaXBNeXTsTMDjMHFGFQ66VowAORORh5IEaQQTtAYKUdDfakQn0RlKr92kcJao\n'
                               '3d8+ie5zimWLKZDY9u7dvXv3XqLYJnjPNKAGM4Dt9nqA8dbrTRB4HZS02mFUqb89CSRgk9mkRmVRVhgmSwPeo4H6uQwMASNDg4MM\n'
                               'p6c7B2ljJ9ullbTBg7RhnXJCsWs7+WzmODbDJD8TWHzq6acXNWFOav7IzHHEIAYntATRoTH5ClKckJFjeeTBLjVCcBwIF//COrg2\n'
                               'V6dsjCSKQ7ApHMI0wvi+G43JffMgm/Ng3ySFC7NLS0vBuSmvG5oJ+bVag9Xt8S5sbGzMTwXcvllA6M2DWp/G4pPbn/FgyRv3x7ZP\n'
                               'mNXWy6Pdk4NmvV6uNRDtgQc/BVD7ewMIwzDgxcMuqICdXo+w+gNTPger6iS3r1+/fitaUug7Jg/FoRxGYRRFQvpkMteSEDVvszvM\n'
                               'LCq1i+nUWP3OgkfGuRjWh/GTM145nnH0ne9I/nUgLzVoAj+ABSFQoVg9gNaspPUcQ4iKR+3Fe5hOMFt4bTJdBQ8TJNBnT8FIDCED\n'
                               'x1EoEhHI66BeHmCs308msi2JmVsrZZMnc++945X/XJEvULRKpcIZk8vj0KvhSjLa67Y6EsWgktxtDnBsoHRl4qA6xDEtiyOce3pm\n'
                               'dsZrUiO1DOhqokltDcN4n3ea74HmoQo1gLd2ypUyIBkd1DI9N+/R6wH7Dat6ncGg0gjPKxqFZAjWkqReAx1r1mZzOU2MGq6lYskK\n'
                               'xgs2ge7nj87rfxMgXe8ATt3q9trNVrvdajxwpC7gBDxv0DFIHwEUXWxUMvkWcUgqlFNd4yhQ7FI81mjVTzqK4ABzbHSYbZfT9+7d\n'
                               'i6Vi+w2V4HDJz41ZChuzXHpC1h/LYSUqaGQAaAyqNigl1+e2sSqQ1weEul8D6FsiTuqtViunEmu1WrVcqKk0ZsCUjaaZgBOMG9QQ\n'
                               'pA+FbChJ6ZVhmmYYweFw6MRmZm8nVax1Wv2wXQKOEYvFSq1Ws1ECuSbT6Ms0A6M4QaqOMtERVv0Y1saEnJ+QzROyeCwrHfzWOKs3\n'
                               '++fmF+aDC4vTjjE6b6BREDtD0M+fJPSmMUKfKHQg3oBI/UFYOEnh/V69SBK9zN07R/R9tPrblMj1e6Eh0Kl3VC79Xr/fvXWa1wwb\n'
                               'LUBn2w0RIdQE5AqBNMbF45lSmzQ7Z0DiWJybEugwofHOz5j78XgIxujxeka5YP3JSuIa00BrQiaO5c+MOm1Y7Ha7LWDi6hDRGXp9\n'
                               'GdfoPIAde/zAtQJ2A9nJRXfAdY8gKYoiSYZlNQzDUFI3sy9LslaWRQz4RTmbbwGioAL8C2HMqkIin33gqPp2tdyCWLPRBfYTMJPt\n'
                               'UhEO8fViPn0vCblOBUxmK9DfYUNLHDS0O92TPgyDN5/cReVYPtICq4KJk56zP/FE/aEniqqjbvMoB44/IR3Lfzs64yxlaoxzcWPB\n'
                               'CFcb4HmcJBFQEIALNxo16Vh3Dp/CGxQDuy28hYOrCrfJ6PWcg+MMAggRQU2BRnTQyiQrKCRLnXw+X2oqGRuxv+W3L4J1f+cZTxhj\n'
                               'uUGlGeZwq1pslE7q0tApl8p9ijcIZpPJNP/Euy/P2PUhe0Meshqpg7AmQQicec+vvW9hePvane3t7VihPKbJqxN5HJmQJ/N86lj+\n'
                               'uKKFs6dmZmbWLrzlnU8/+cTF9YXpwLSL13IcqzdzRKUJse7ZmfmV1cWVRy5e2HSzOr3FaLS5zCC4LO6pZVBkiYtPPfXeZ5+AToWu\n'
                               'OCSCNYMSG5gOBuf9gkaLdavZeCyRSiOwhkQivIqirCuPrK+vGtLXXnzl6nWghFi2FabEdpMBfNdvgcdq2BR46UnkT07I5ISMTMjc\n'
                               'sTw6uWIgQBQhFUnQDGiK6spZmhIAtapCc1uwzAJmyxs9gv/xZx8FAbO8MTvrNuoMMIIisMViszE2Ow+KUH+A0wpPtLEMiYhyIxWL\n'
                               '7dy8fvUqaM1eun3n3vUb23uJetgDg0IAyY10Q1jgDX7/HMgRU4DzLLtBmpgPznhd2jA2BH2ZNF4Jx1li5sfKvwrkxUY2mW/jmu+9\n'
                               'eDXV6WO8wzYcGgWORvsYiQOHJtWIjqrv/OD7jz66NW+DOiGdLOumVuaMJimrfFMq9FE0BKuxiF5slUsdCJZtDqcJqTY7gOweWuJd\n'
                               'YJ2ZmQWirTEqrQSMYqgueFbHdQaYNB2cmyHJUzOX33Lp/Plz6wvQ6VDIMjQEAx6v18vJw3K+UiylX7kRjWYLyqdbYluC+63B8OgL\n'
                               '4+hrm1FDKs7kDa6sriytLRo5DoVljW/B55uZDgbsgt3lBKxdTVFqVs+CfOwiCWA1XG02TW2srYImdfM3fv3py6vBpZXT8w5oKrRe\n'
                               'q7WGCG02A//FKYoDlI5Eq+Wewvn6dh7/sRbTHVpswUnjBCb2xE7tUAcORfdqhVnScAdUyT4EhzCnk2fpMEqz/GEfeQrMMmG83QrK\n'
                               'jarX6IKXobhUqdYHkDqkmZ4RQC6EulC/K8pSGMWMwvSDL5AhUI8OYhpTeG8x8tzJ31oZD+8pvzs6I+OcwcCbrUZGReAoDCEYIuns\n'
                               'FrNJ0Gu0pVI+k00no6/e7XcBE5MGvX67qDSNmWIHGoZs/X6zmO0YLWabwGswWGwUctlsug8IqNwPWXuSChL76b1UrtAQYRVo02xm\n'
                               'K9/JFpv9Q018UrHY63/zratXr96KRm8nRb0Rzt/b2b1fl9QcUypRFOgpyzCDD4dDnccTPHN+Ixi0kyJIqjdeeinWbqQa+RtUIYeq\n'
                               '9pOguGRDIY1WB8O4ioExzuHi2dCalMkAOs0wCHLKSQOL9OvVLs1ZbJ7ZWY/Fqmc5BuKBcXk1WgNxSFitBG624JEHv8w6WyxH4+Vy\n'
                               'EVWVSpiqXCyWS5Vkvjg3s7k2OzOj1U7PaDXTc3MzM0GXTq8Fvmdy+JeWTq2snz0HrYP2b3SKu5Os5fZLg8bRaa57dFhGDko9qZas\n'
                               'Lq+4nAK8f2cnWWgOBoPSzk66/fwBgudH/Va53220Ts1vLS0tz007XZu/+Jbzo58bnd7cWl468duaeq+vXthUjp23loMBHwWcqyED\n'
                               'd/OF7ElZTjQ5rg3BUi0ey9a7CtccnTV7PO7Js2Y5Hq+jmEkABYRFBlKnEH/QX/j2M7uxXC5p9xqMnQ7HNpqFQs8JsnTAOzXrdfcG\n'
                               'OlY573SMTote/M6LL9+4kUjcuPHa91988TtHJ0JQKgQlD3U8+m1Lb6BhOj2GesOTTyGNYum9wWDvpzj9HPm+5sj3R9L+mFQbkwY/\n'
                               'WjoNBGHOZ7UI/sW18xcfXWdJWRIpg9UXmLJGhGq1C9GgausYuXry78PdWcHThJYHDNesxcMQFcHsdoNWCXStwX5iDq1BcHlICVOz\n'
                               'gUCErteLdRVr0VEscXKOEWJIzjO/eXp2HswhWEpvAeQ7f5RXFsEc45SRBdlubcE3xUP9tqg2eWycEDE2ACVzC6zc7g60Oq1jxm0m\n'
                               'hsjhc3bwHMMrJ1eEDQB1CBGmJcEYQeMYLA/bh7OMyk52du7ff/1eohwhJr74jO5qIYNZ0NhMEaItGR0OvXz0rFsxBIM0SwSDUVoV\n'
                               'areYIppyuSlplYABIdguH848C2YiBg4P8yqWt3hnZqY9ZpNOrVZrjVbld4wRG3ADSqO3AaM7eC0p9SyAFWoRFOV0oMiM3rEE3sFb\n'
                               'QZ9J4IgM6GtLryMxitHoTNYIX0LUeh0nOF1uj4uFAbWt5nK5yuHq6gMuaTRE0CrPH40qXu+dn19YmAMFdxZodmr1/LlHzm8tAgI8\n'
                               'u3hq7fz582fOA8+IeJXfYA27g1Hr0+xUcvlUKlWtdRBQYejhQILkfu/wnU7wTjXmspn0hnIunU5X5Yh6y+ey6GgEBzhn1g7n8Ype\n'
                               'W8r5u0XQPkcWAOBOp5gpRI4td4XGtRoNBfcajeYgwmg0IOmChlaEVJoTa6FsszMM4YFZ0C/4jBH1bqMzxNVGDoPEcuxw3jqYZ4ah\n'
                               'eqkJUj2EkirS63JNed2BwJRDh0XMJUQedFqtWqVcrSAIiatUGAUNWtXS4fOK3hGalEMcsJ3B6vH7vBZOQ2ACR0X4brfR60M4tZ+p\n'
                               'DVV6wF68bnzQPaF3FCdNxsjJzDCKPDUJODDJ8nany2Q1atSM0e6dnQv6IoLBYHVNnT59en7Wa3jwt8dwMmJgXIMOVKw3GDBEaBoe\n'
                               'wpx9LmB1usYiDxp0IL3NZ1brwByn0xqYs7PQ8Ig76sEcnFW3arDeEsH1Or0L8LiT94hWrU/w1gguy4TBpkMP7/nBPdbnNhD49JzL\n'
                               'P+fyXTi/Eoiw+Xw6U6Yp5aLLmXT+xF7NTo9ZgFCNXkNTNAU06XVbTYLV7nBGQjxNCj6P2+UPLoEisDpl1wP6wKgOc9QZ8LRVBpar\n'
                               'A1oyRDEVISFmwWS26JVw1iARa1YadNudTrNSqZQqJWA9FQ6sh0qgLzuZBXwLm+trs049STG2COP3G2gY+DJMG/wndzzUmwAj4iM4\n'
                               'xsrW6WkhcpJdLB+yC+V0H8GhZ0NQf+y+7fC+kq34gCAIKxvnVqfn1G0J0goup9UGbYUMZRpDWEKq5os92mxZCE6bKCYC/T9sEisn\n'
                               'AAA=',
 'lora-italic-latin.woff': 'd09GRgABAAAAAL94ABIAAAABNOAAAwIMAAAAAAAAAAAAAAAAAAAAAAAAAABHREVGAABKNAAAATQAAAFsJen870dQT1MAAEtoAAA4\n'
                           '7QAAa4DPg6SsR1NVQgAAhFgAAAPRAAAHIIKzoLFIVkFSAACILAAAATUAAAGeVpA/A09TLzIAAAIQAAAAUQAAAGBkD/MwU1RBVAAA\n'
                           'iWQAAABUAAAAbuiY1aRjbWFwAAAE+AAAAfYAAAKWbJBsm2Z2YXIAAIm4AAAAOgAAAESJ+2mSZ2FzcAAASiwAAAAIAAAACAAAABBn\n'
                           'bHlmAAAJLAAAPp8AAGIiqtCRf2d2YXIAAIn0AAA1ggAAS5DdYm3maGVhZAAAAZQAAAA2AAAANiwwL1NoaGVhAAABzAAAACMAAAAk\n'
                           'CHoHPGhtdHgAAAJkAAAClAAABHQ2oSutbG9jYQAABvAAAAI8AAACPNi48nttYXhwAAAB8AAAAB0AAAAgASwA2G5hbWUAAEfMAAAC\n'
                           'RQAABVSioMRecG9zdAAAShQAAAAVAAAAIP+cADIAAQAAAAMCDPuag3xfDzz1AAMD6AAAAADhjRO9AAAAAOcy1g//gv7wBNMDqAAC\n'
                           'AAYAAgAAAAAAAHicY2BkYGB+9+8dAwPLz/9N/wJYLjO/YDBhQAKMsgDRqAi/AHicY2BkYGCUZchnYGdIZ2BhAPKQADMDIwAXvAEG\n'
                           'AAAAeJxjYGHyZZzAwMrAwNTFFPH/D4M3iGYQYoxjMGLUYUACDQwM6UDKC8Z3jgxyZWhk4FUSZX737x0DA8s2RjWgMCNIjvEL0x4g\n'
                           'pcDADADByw6KAAAAeJx108tL1FEUB/DvOXdGJywfU74zG0drnIcp2vhozBItEEsLekCkaWJpRg2ELWpTYxsJAyEoon1Q9A+4Fd0F\n'
                           'EREGbqyFJYWFUQn26/v7MbZwcvHh3Pu7T865P/mJEr1pfd+MmbIW9QoC+hJVjgW2F1DAb5UpSugbwsaNSjn2H9e45xPOOYyAeYhd\n'
                           'uoqIzexATYrtqHbiCsJ6yllTafc1znYU+/Q2ynUR0RSPkW8WsFPvA3oHuY4B9stRsaklFIkFv8xhr01D2KMuBGSe/Y3arYSmIVNj\n'
                           'qJE2pG+q1HpkUw/nFSNqRuDRS0h3bOEZqcrsaEqY3wPwKqwfPGePzHKvF8zVuHVXRpCnJ5CWIhMu44NbfchStVbWyTvuk+B9L1oJ\n'
                           'mcQhGUazdqOB+ayTfpTqNhRzTYlmwWgGfBpEtUxjt9ahXgOcN45uekDn6QxFqZ96aYwu0FWZsd7rPGL6CjFTiEbJRExG0SSDbI+y\n'
                           '7unAP+0AFhHEF4SwyjlZaDMuBCUbrVhjnEOtvIaH4wflHussfAMBFOmE9dXkoJprIs5YO3roHPUR72OtMZ6UD2jRo2gxyniWZlAg\n'
                           'QdY3aC1LJ9zSaX2SIVTJkPXRvoM8pTG0yg004w3vMM0cuVHIWlRIHIWUKwPowiy6TAHr9Byl8pn32ooy1jRoc2WjUxJoxC9EZIL3\n'
                           'W0K9uNEmf+DXPOS5/Hzn4xiQBb7dEJo0hzVeYZ79fJdTqOXYLRqhPvJQF+Uzp0ek35pXL/+7HPLidDIGyUdhZ8yLkN029dhv19cM\n'
                           'ocb129l3OGkyGQephy4nz7Ijq4IGClOE4lRFHcn+utCG/rpGOi693GOZeywzB28RFx9z/AwdfAMRqXC+RXAdGaxx719xJtHheJxt\n'
                           'kldMVFEQhr9z76pYUNxddIEVDlfFrrDYWLBjF4lLNPbeezeRxAefDTEKKCQ2LFiIvviggl03sRuNShSX+2rsNfHBXcfrE8ZJZubh\n'
                           '5J+Z//8PYACmpFeqcrrL2Ck9D40LP/H0I4cd1BBTWarIqDPCxkujwXSZcTpBe3WyTtWWztCZOlsHdb4O6Zp0y3JbibGYTImXKZkE\n'
                           'OcxZQYeM2iZoj/Zpv9YOOqBz/kGXCL4AJ2Jpf2q0MJoXzY2av37a1XbV3xe72A7bR+wSu8AuswON5yL1kacOj6DkNCL8AFWu9tMk\n'
                           '1C61W5Xy/6igijuc4jXfuc9dLnKJk7zhIOc5wGkOCZuPvOcDx7gnu1rSija0xSPaJdKBFFGtE6mkkU4PetGbPvQVFfszgIEMEjUv\n'
                           'c4YrfOWC8sidIxnFaMYySdhOplCuns4MZjKLOSxhGctZwSpWs4GNbGIz26jlGXV8ppKjvKKRBmye81C5ecR2bvOFx8rHEz5Rzj7l\n'
                           '5RsPOKGSKKOYMHvZQynHaSbem7QQl5sTR2vctCOB9iTTER9JjnddsehMN7rwlgyyxcssAgymJysZSq78kuEMYRgjyGci4xjPBKYy\n'
                           'hRBFjGE2C5jLPBYxn3csZD1rWMs6trCUrXRnsfKrFG5yi6tc5wbXeEE91b8BBE6KhgAAAAAAFQBVAGEAbAB4AIQAkACbAQ0BdAGu\n'
                           'AboCAAJNAp4CqgK2AsICzgMdA3ED0QQDBA4EGQQkBC8EbwTTBQUFdQXGBdIGDQYZBiUGMQY9Bo8GmwcKB18HtAgJCHoIywj+CUsJ\n'
                           'VwljCW8JewnDCicKhgrfCusLFwtnC3MLfguKC5YLogutDDMMjgzMDNcNPw2RDc8N2w3mDfEN/Q5VDrcPHA8nD2APaw+wD7sPxg/R\n'
                           'D9wQHxCYENkRbBHWEeESGhImEjESPBJIEpUSoBMUE3wT6BQ7FIYU3RVvFaUWDBYYFiMWLxY7FpkXFhd/F+MX7xf6GGIY9BlqGbYZ\n'
                           '5hosGmoajxraG0IbcBu/HBwcShyqHQUdDR0tHTUdPR1yHXodgh2KHZIdmh2pHbgdxx3XHfkePx6cHsMewx7DHsMewx7bHv0fCR8V\n'
                           'HyUfTh92H9YgNyBAIF0gxyD6IQkhGSElIS4hNiE+IUohViGIIZQhoyGyIcEhySHXIf4iJSJ+ItYi6yL/IwcjEyNRI14jgSOKI6sj\n'
                           'zCPhI/QkCCQVJJklDCUrJb8mKybKJ18njCeaJ6YntCfKKCMovCjMKNQpGSluKcgqGSqFKusq8yr7KwMrUitaK2IrniutK8Mr0Svq\n'
                           'K/osDywjLDcsQyxrLH0skSyZLQ4tti2+LcYtzi3eLeYt+i4CLg4uFi6ELq0uxS7dLvAvIC9HL1UvfS+mL74v1i/oMBcwQDBrMIEw\n'
                           'kzCbMKMwqzCzMLswwzDLMNMw5TDuMRF4nK28B5wkV3kvWudUdVfnVNVVHapTdXdV55xmpqcnz+xO2J3dnc15V1pJK+0qS1gooIwI\n'
                           'QsggoogCYQO2bF1ABln4CjAPXwFGsi4YEHAxXFmyEYq+0kPb875T1d0zGwi/37srzXTXOWeqvvz9vxOKwlSIotDT6FWKpliK4mJ0\n'
                           'rFnl4k30sUD3yLZTwin0ateWRH9JUXj1Zfh1HH+fClIJ+BtOENgmG282GoqqGlijUbvq4CZHvrNVVVHQ9q+bnHgC/ytSfIwxtEql\n'
                           'zHbzAv4K8ifCzl/arIJ1+dcTFg5//9S3vZMik4uhaM5zwHixT3KTi0gricvvlFrSD/6fcHt1VX8+/SmsUIiiKBZZqd8CVf32B3rt\n'
                           'RmQ7uNZ662C0mfrQutFrd7FQ713X/rlBu536wrr2dw3u7tiLof3fKYq+Cz9KTVLzFBVvVhqNJiIiiLHxhqKwrAODCEhrVWuIyyAS\n'
                           '6Bf1phiRU9Oot3mbLAcih7/w4UBGdqDbhbyI0YsM6KKt7EjGzLR5PlMP4Jg1hoVahkt6bIjB/z03odCyq0vhcMSGDKPXjeb5DL+E\n'
                           't/3QhZzRiCsWyvJYRBjl/npk1AufgWr6k5ZU7se5JIvQvwUVOx2aHflGAnkz4b0I447UCiEmh2g0JeRyAthDCjifwI9REapMTYDG\n'
                           'KwJhy6t9xDUWOOCGcF1pcD0GBaECbDeBZVom/MF3GAeXKHfVW41YmW+dvNBAT1w83f05VsJGLAAnnqSHbl4yHy77CF+uvGpcOsrQ\n'
                           '+cWhaMyOLZziGpqJIpybwo9t3R0dL1vw+Uuju4oxFBtKogeCqp3wiLv3I/y/gCmEFhdGZkJozJNJfhUhOjeVbLR40F1h9UV8H36C\n'
                           'SmqciFUVNEMUAywZBYEQLQJbcgE3OzT6aOtwDuGGLWE4vrN+cCHPGCaunp94W9ZfuPBoeuEtK2mGKe25HT8RDjeePXAsv3LN/IF7\n'
                           'loea3uGO2Dh888LcHZeMU6ur8EwDeSbYjkWzKSdYLAhVk+xX8N9TPipLqAljL3+mSEUiPnog0Ua9pqD6zruPNctH33+0e4oID/kw\n'
                           'jbkER/9SiZlB1QwWEjHX3rcv3Yv/Xtly3crGO493YjjSjKOH+KSTSCnhq6jdzZqU9n7k0M0fASMGGnRaaEqiihABwITpP5UiH0Zt\n'
                           'HPlTqUIbKgV0+Z9KGaLSQNkQ+FgFLta5lbjmVk5MCAMaey7VJxVn1zvPhkwj2HOe7EZiYl/PTaq66yghI/bpJojxo2uO8gmkeYpi\n'
                           'wvSviaeg4PTIN06nmOhXo1CLJQ49IiEfiRm99gcG7Tbq7evabx20m6nH17Wv3cdCfRWsRJdA4GwJVDWO18eVDq72gm9fAgGQQHxU\n'
                           '2ShHTNiyKZETNQlw2QSn8lbg2C3Lbvw7XWFnCaAcfwTZUumfpJMWhH9AXAz87wz2EZUDj/o5eFSLogyyooDfVCuCIBLHKuB1jtVo\n'
                           'NntUVVnSyhKqjUZ08rw/XzAy5T2370xsnA7ipi2BGvuG64fmC4yhffXmYLsdNGKM3Ak3PEaKOBhk8rlayciKa+VjJ+buPDlh97mL\n'
                           'vx7bWShuv2r2wPtWLKL76kDFT6iLhdKq5YM2h83Rk+KvQIojRIrwfGLDQJAusKaWugaX3IBSQmisTzj8fTRi0azZk/DgZzS5Wbof\n'
                           'sq41gCWJYPn6FRlsQRf0u/GjMRQoJrrzvWilifLLzA/XXw4kC0NLib99ck3OQD/KAv3Bc9HfJxhGxMOmMygU1z0/WE50l875wJ4l\n'
                           'ows1CxS0LGe9omeX6DL6s4NW9y/6rZs1K9ZbzVK/NbvuDhYeLHj15dUX0UVAu0po1wIICbKKUq9BkhC8PIkm1R4bssbHRXRMtmOX\n'
                           'Iblx2FeIiF6/gLGBN9lCIs1jGml2C/wE8lL30QNX1OzRAB9BOOI02A0mE3I0R9C7pYaEEfDV0/198HzIX9Wz9VvV9Cv3L8F4xTDx\n'
                           'JCBQBfyiysZ43zrSukBP07B50+0O1eeKuPAPcWZqLHlckl0XxYuKF19jiSS4S12K2x5w2HpKOFPLoJC/+hZfdCOUjtFCs/lRd158\n'
                           'f6Voi0l5/6f8eSt6pqctwgfJGEngI3Q6H/Vq3yCaWlBM6RENY9oT9zwzsIivjc0ysvtMAqKNRHebFt2Wdn8fnhFe/S/6GDxjA/gz\n'
                           'XcBqvBfvz3YOwH5itdHQI69iNHo5fm1Y3V2rNepxlkYf/6LZbjdjzDIBbKA5haMfw5GQFeexQZPI+z/sjLqwPWaLzs9H7sH+mItG\n'
                           'iKSOn2IpbEM4/oIF/SgQVyOtI7nuy0KO0+n2Z3zocW/WixDKdo+lV7LBheCGD31oLoa8pXR3yBNx6DbuhXSzwymFHEunVokM86uv\n'
                           '4WeBvxLwh0C78TXmSDobcIcId6cZCo2Xu19wx93YhTBDKP8KioQsYJjIBdZ4Lep4M17s7dnGIzgZMmDJiv63v+TvbvJXNRAWC4LY\n'
                           'v94LT912uB1GTwgJx0ATp54GH9Io1LBmRMsDDuqvIA9gqgyR9nmItJzmR/3sDFilXutgEWKq1wh2WwHZ1woY3b/rxi1Kfs9d+8hn\n'
                           '9dAdm8YOTyVQYGj/1MSRSTkyugc/0Tn/raPjd145N3ren40uvevEWGr40JXD1cuPdIYPXzU0cuX+FokJ2lM1j471stsmLVvp7Q8M\n'
                           '2m3UY+vabx20m6nX17Wv3cdCvQg80VRp9WH8HH4FcEeKqlGUqDZ1hiCLiE0RvFHnElwRDYCaqDGpqKCjz+WGC20J+NtW2SFXKrWR\n'
                           'FuE5vxg1oTlpNgNMxxFKfF/jOdJ9JDC2FNwn7z9eI/x6+WV5uXbvPJGB27kTGwMhIoH229+mCeCqQpfmvGsyeNeAdoeWmTHJffTj\n'
                           '+LtUQ/MWPftBQBP/GP4XdPxvNILJaf6k9RlJpkQnz793wUBw5a4QAN77mCgt9yHMQqYG+N8iE/zvTrlJSPmH3IQGYmbVWVqqRAIQ\n'
                           'G6XJ0Nx1iwwzdLVrz0ePzt156TRGVuPZ8B/jn4HbG1FobuQbJlMRwubLgUbAatv8vgsOvBt0rEXNjYD8k8AfQcs9TciqjjXOCAeN\n'
                           'hgYN2V6yb4AJpg/fNB6ev+0Cg89iIpg+HHHil9YiKAD++iWNCEQnOyd5hg63aRyoL+DH8jvH1e0bC+i9euRD+dNDFkJqsJp4Bb6t\n'
                           'DBen0lyP0iL4dJqgkDMiPPHuSnWNelJiEXdXhUZVpxMazwrsBT/tCNgO39CJLNx+AWNicK9nxOq1H7yGoYP1hQLjPzOY4kIG5bcN\n'
                           'x7dsyBeyvIW0/SPEp0PLuY7KIUrzYYW2gQ+nqPaaD5NqShDDdNWr5ZwC/YedOj578ZxUrEQztbBojyYqhUiyls6G/7Cft669eLMT\n'
                           'sYGwWhDYmEGU5IbC/37H12V6Hv46SHQjUBrGxJjDdC819jKjUVbi5wSea8agFX5AefHwlWUax7YuuVwWm63jCqUj+DohzY/awrw5\n'
                           'JtEWMBCbz2dbj1nAQFqX1kj6srpC7uaOKpQUaSgAUWlLXdk87vK4rbz34mDWH+NGYhcLDQ6hx88JUxFWpWriW/AVR2eHlCGVI5mg\n'
                           'CF5tBF00NN9VxXizSkTd0ApXVSsBSRAiSLamO69RUxNIAjmVowpdM6iovFJXp3OYrq8UCytAoLe0PKrsT+GqNZGYH+lswFidVNXl\n'
                           'KYXG7YtdHn/86dFlRWqlKhMF8JTFoUC7FfeGsz8t7WjMFdVm2sOp1Q3V5o4SoTABOniLnu/7yJ8+TdwApuAbfotBwZ56bXsMpOaQ\n'
                           'gg5IcLGQBUcuGGsZkm786FMjm1SETv1iIJxoU0a/Qyu7nyJPaYAcehlRQ5asQzPA9Xhdm6ToCWdQXDyLSO3uYOSp4wvLx0e8Bjum\n'
                           'aeIkP8Ny2IzstEVZntqwv2Lw9JyHAFBIcs9NXLO3ntl5x/7fBhIcSd8xKek41bpopTx97SYUWIdHNcq0nFHs5Z4ZLZfo7Q8M2m3U\n'
                           'l9a13zpoN+tzQ2fdx0I9q1VWImTaR4BzAq6IHTsMbJzW7FqPHKK4BnH6XD+CcyURs65wbXMr8E3OCQJ3QGFQ9Xm2CooVOwIeuSTb\n'
                           'rE6WU3jCMc40DG5l/vpH78De6pgAiFSmm5XnWhfI8fHcylVbQ4GErY/vpNXXINI8Ro0R7HUWHZBbuDXQRa+px0GztEa3htWQ4wNO\n'
                           'N02oehEPB+zjNp8dG50OG/PB4IV2vw1bg/ag4ufMRo+FT/H4f2B/PBD0/HPgCqfbxNh99o9Ysbc+SgiN0YX2c/ktRbeqxCzo/u6d\n'
                           '+T3F0FR84bzJkuhWAbKSIfZwq3DqBfSO2mQ4NhnrHqO0GTIK3wlyhRhXJmRCflN77MSAHQDYzdMQOGGvUSEJRSDziH20jUvDyXc2\n'
                           'Z/gAbyLsgHGXc5i/8sJg1UWg1rdwdKgmXveAK+pyhB34v3DCb7DecQmXCXjTXsiTo+W/23Isms5orGBrLPnwOxOTOtZicqPhTzwn\n'
                           'FPykC4my+xvvCw6HsF5peYH6+4H6oV4uaa6pQgbaSQzAmg50w+inGW0agrjm9wn8RsaP+QRIeS7cxYWk0ePO8yaXG0oTv03Mi0YX\n'
                           'b+FA+E/g8pTyTkvfbTXHvAJxKRLKcjGpHJWWYvZA0O7L8an5lCUYsuhC74y/8KWeMxM/0SjW7LvZ8xNes28J2qeAE5FwgoBcg5HE\n'
                           'ixiLBrWCRKObXTG+2x0ZM8hu9CLuvkWMuv/P5AEoFQrYKeYFBm/a8f34qZ9Hk1B7b175Ltw5CX6TQKuAQ1v6PJqD9vK92TOIHVpd\n'
                           'F+9962Ux0t2h64qCNoY3RE1Ou8kouNNOieaihXBKtrK0r1oteRsbExtPZvJTOa+UDDZLiuBMoVWzqX3txdt9fCpXN3qKhXAlFZpO\n'
                           'zu8uOJcPzN54uJmobL+oOb6tsffyaxpGI5GHRh8+BfIY1uRBU/9IDdppU6/diJj22uinB6MR9W7qXHfB1N+sa39j0G6gvriu/cnB\n'
                           '3Y1LZGYtAK3/CLKaoDZTe9flfL4HlEQd3RqNfWnVtPxD0g3BLMY4QZUaGm40aPB0YoEEMHJwDw0FKzhTqAdM/rErdvuahchQhYuG\n'
                           '5zbKI4vB7KHi+Hh954VVhGmzmlOGTEZa9LhFhMo7hyptV2Tnl+QNY5AZ8kJqS8TI/EQdThrrh0fFGFoNJBNmoVZRLa2dJTBKbmQy\n'
                           'mC0X8yPl3ETGg5E3nNlYSIRYl8npQyIXGlbLmVyx+xyy+AvJZAgzqZjUQR7UPDhqiA1nIxEbQT/x1dfQDwDrZ6lRiiIMwP9VfcKo\n'
                           'h/IVdS2wacnGwWhzAwzEj28wZiPNWCwGmi/VqkKh6YtMHp93FUpe1mK2Ap4lSYbJVfym90r1nMwjW5bLjaYEE0JR/Io0OiTm9h2t\n'
                           'b9iRsde2lWeuO1BnzKYjH7373p0BB8GZKZON7T6DmrtPXF6xWVFybGk5Ob0ZvEgFqr+E9LmNiq4To2biej3iPV2TRIdIyE6rAu/j\n'
                           'DCZDPpQdlp2RVjzQqnFx/+SCuusiaXgvWo3UY0IQha1m3iz5C/PbU7PbFbFZcg/PRC6+rHx87xCxKXXVRZ4NNjWl2ZTpCJGjAjaV\n'
                           'BTnWSd0h6hMpDWIivXCklRwkn+FzuCVWK3rs0sgnjvvFQjs0ccshp2RnzGYGYBeTKwdMITPnYO1mE+dOOUO6myZNLB2cmDBHx2oO\n'
                           'k9XoirszY7mgLWKt7qwdef92jBMbR509UTY+cu34TZckOHnNaceSew/GihuumojvaBoZeXjDpuT0Pm0mHCT8HVruVRoi2y9tFd0j\n'
                           'IOIWsMqqQDFbh/KKLCr0AwrYP1oIVWoT4dTM7nJ+qZQY25KLNgSaV6MT8pi/reSXoubweG4kG6/IIOoqLQfa8mV3L5//jm3JypEN\n'
                           'MyeXUqCwQG7bhsDm6KzVjmKMzdH9bfOS5f3nZTfs2JlUyj6gkVjBl8EKQmQWpl8NsWfrXgO+mmOiQGI81dpzrOivqKGRhhCTxhcL\n'
                           'B/eE2/uKhZEIUz/UiaNVoZJNt1WfobOSCdQzXG06eu3h4ZM7q3LnSINNDCnRnGYF8GwtEs314tlnKarX/g0tns3p8UyiBqOfHrSi\n'
                           'E9Q57oGp98InWr21+xK6C7+h1SPaXBwJRETSEGuqBAuyDka3nQYowkukTpBxE5IeGHo7mWI9Tk5AtMfki/A25m76bkTTDM3axNxS\n'
                           'W0mZPE6P1+qJJz1WM2YYA73LsMuaWcavo2CA5e2SABUrjo9sLqo40BgaCm187y3nDwf9Js6JkJ83zd/6xaPBRqPuR9mNV80SW3EA\n'
                           'vd8BPVSoaYghgFNV3fa9/KD07CcfpT+PQJjANJjLOpf9lKdciiKbYPcEjZa0Z2gqYTKDeXsLpaII/hCfu3RBnvExZqvFYJo4kZHq\n'
                           '+bhA2+Oe5nyOs0e7L5m4mM8hOkTR5nDa20eHR95a2bC76Kruak5cvb8OKev6665pHb6xg6rNvZddDQChvv1gpjCv4bwy+G8R/Hej\n'
                           'VnkQKuu1gTeKcaUGTVoY7LkyiZQ0mfDX+OwZv+bV6KGibLaaTTwfbJRVQDpbkdFid7AMjWd1L4aASdNmM4tpeXIi2q44HGYPJF4/\n'
                           '7YnkrZWCtLRjl2qTvOWVi69sOf121moKXvae++4sQFBkiB/7O23Rv3nncmDvocRSvXnl4ZBHyjZYdykfBqtiwaqa+IdgVcuarbk2\n'
                           'E/60Vg0fUFxFc5Qz4pDGMElxEO5vz2SsLqvTRdAAw4WzUiFnc9qsblcG0IEnkkOrQ8Xw0q7dGV6AUOItZ6VSIbdty9asPdoLLQM6\n'
                           'Tg3ooMeJrWittAnoKP4plDTVOASZqvjHKPrC1egm7/34lj9O2abLTwTu/+SAvqcH9CGWOrf0zsELzkLr6ge7L1EvamN36mMXifeS\n'
                           '1n8DSed7/BnXvBVshSXeyoAhQfYkoBp4vCeVZYxGT6S6POKvmnkH76dNtlAmzNkMyEBjZHc7FYdEu8J5tFqtpq/ojN7ylkMtX9jm\n'
                           'dYQChqG9Fx2etbSuzjlCgBqAx3Ixos1qvIb+E+x5A7VNr6X1WXPNUNeb8yA3kVk8Y8+gNYtmvTqsFrRQChmKOAQptN+mVANcOMTa\n'
                           'WIjMmnXbnMS63Qk32LfPFDKYTbTZaaDDY9PxeIbPbJ+MJ11Wr8/h9pklYzD38sHzjLwXsKS1M1PJIZTeltTNXLr07vvuLK7lfmLo\n'
                           'sx9c2H1IiVSC8cURG0IRRSxFMQokDVIt1t26aA8LGHeOajXza8gJHGd6OIY5zaxU5XR+/ydtNdNGm81shGyqg958OK2AFVgdLtZA\n'
                           'I0/cYyDeil8hVGQuvvLk3hAX67lZOuU/csNdt9SDbkuPVOJjptXX6EOg+ZN/IIZg9YwWrXBcM3gi/dMVsV4nayzhZ4oxq8MKUUZq\n'
                           'FOI8QivI6rQi5AlJ9UJCu6bNLGtikEV3EoIWYlErRhaGjo6NBlNF3mSmYxOdYKrAudwQgcgoPlogEWhxx64URKDarosvr+qqUS48\n'
                           'eSTiTq1rcecXxkYm45zVE+y5VqwekYa8EJSSNb+UUvYelBMj8dPCUy8SYcBa1NLvl9Iflcn6cPuvEG7tZhYE0aqkRMI4A4yzpzEu\n'
                           'x8wYmxkt3qZKXqdTC7ha37nZPZu55HBMqvF7jypn8aTHB7xXqzP26nXGxVQPn/wUOHVS8gCnGnuLbA1RIbPLxL9603Hhxo7K8IlN\n'
                           'k9vTI5d2cuNxBMA9L6daUAIic6AAvn9kdvmdK+1jnS1v35JEoxeOy4uTGfD5DVsT8flxtY8ofqrFqf09VPLlASr5qYZK9uuoJLc2\n'
                           '+ulBK7rhXPfA1CcpUjXJqw+j53AFKtc4VdAwYZ8hHQfqAU5kacj5Gk/gc9oEusgBIPyHdFvwA3sj2bHoWCg0culSu+h60p7w6Qwa\n'
                           'Ltc4NlmftKdxJbRTWioDr4F9/v2R3TXgN3px958B0hBeg0M3E+ajcxHUEoNrFD854MM4SugFBAsVIQW0ThBbG+BDMmMoDPChosYH\n'
                           'C58NfU4HG3qq0XAVqCZJ6jpij3hLYjJbWbmwjiO1oDQ+AvhxclMhOlx0YFd9PD65nGgcXyrPuWlHfbb741w7DBwJWTlRi7oQork8\n'
                           '4uXhBJ2Y76gQyt3FfKqd9htmtiVp7G9pQFPIycG8pKl4K0KNir8UHWg6Mb4pE1iYrzB0+0DDwMVKclomVuZZRdgBVlYj2EWsV852\n'
                           'njOCCImG+oy7l+vhdX0Rh5S3GQk0yDrtJpZ3pXtFRj5iNtDSSCcEIGzq1sN20Wow0LQr4nJnxvOS3RaWgo1CwswYsCu0GlbG1B2f\n'
                           'vP0Ax8d6njOWCY+K+w7E6rvqh9+3DaPFbSoEKpRGgjy0YSlRWMgNH75mVCgGDCzZzfbaKkJPQhxvEn44rWRixdMq0v5slDfe4/b3\n'
                           'laffZG0MYz6jOrVF3JDADUD+30s+FrM2q91E1mUHhWojD/HUVlhXqGb2y7l9R+pIK1RXoFDdX8f4Jr5A5tvS4eSYeuEXPv4X5wtg\n'
                           'yGfXrB1Ssy5rFSJC3wU9DdZuCAY+jRENJYMewCiJMUJAFLSKqkkKKne57DQ43U4DYnTaQU9Gl5kOdMbDBbC0yVuX6xvzPAqnQ/Vi\n'
                           'QqCdCbQKoH/s0w89ONmnFFSzcN/0vgNRhMrba0c+sDOG6juOFKZ3N/ddfm3dwJDoDLR9R7MmqtoPxbjeWGdNa5GYlN0ks+qR+3yE\n'
                           'WS3hsN5B3M2HMQLbCY1NRMMpv9cTwFK9SLIVCbHFTWMTkxELr/TspFMT6qGdB5KRoCcs8MbS7pNXlJ1OO6WtgL+GrgOqOoPaumfW\n'
                           'Wn1BLFglyzMawuqR1Z8N0HIFATLE9B9LzRf8Ht7LGEwlqGGU4UioHsttqipTWZ/HIzAGgyoTF1CExGK1uN3qL8lCMOBiXSbBV8kH\n'
                           'M0mPRymEkqNJXy7s9ftcJqfJLfJxHxeVHN5iO5uZVAAB3tJ9CV+IX6cgCdDryrTT6jSQpE4SexqB8XNyp+prT01tb5furGDlDlxS\n'
                           'UmYo5ngDbxDDXjvDmMxW4x7DPkt8ePdYdS7HSzm/KIeLgWApklmopjbkAh6epw2mbLCQqUSluuwJy04+AhVvYVwVDAxrMluM1vym\n'
                           '7ktQ7/FQ7wV4hokMb6mUrrv1uiLKtg7Oqr5UyRevpTlPIsDFZY7LNxPA9umSkut+IVsJ+5OhgJMrJaWqnJg+OBw+eOkVR+WNV0+D\n'
                           'RgXQ6DF8M8mMnF7Urk3arCVJrdpq/qvn4/QnGKvJaOAFSyjBBUJTJTXPG22m3fTMJIdvfreCM7t3bYlx6aApHHVX67FGRDlx+waU\n'
                           'mZ+CZxkhEyyB9SyuzcycER/7U0ZaNFSrAq9p5pxTqPifAUC4XGaPS9VKj3w4lbbYLayXkxolxavhD5OJ4A+ra202NWllabnTtiba\n'
                           'cuuKwxIn9adgitLW3StRa1hYDz6KS2PDkzGP1RPIrpte3Xs4QbKdxo2Wny/p5fhvU4N2Lcdfouf40bXRTw9GI+pu6lx3wdTfkrkH\n'
                           'igG9/DtkzTE9RhlZvWwH+Ly+KmuAwQ7mWjTDVHrzpSRyoYvzQyKYT3lsg5quQAVsNLEWj4sUMe5wLhxMcMjAAoG8z9+opq1GCy34\n'
                           'jV67XUJWPxRw+y+ppRZGE/ERObNjy5QACKzBEiEgJGQj4S3bFwKuhC9cmUjwEzMti90GRiG6Ce0G4Ol3oOe9p9PeHEwEnQ4pz1Z7\n'
                           'v0k8nSdiMPht+aZo5lzVyaVMoBoyOIem5eGCyWJaZwjBhMdkNbGc21/NyTzN7MAYLIOXQ61qyg5cev1GwW4PWYOEyRPV/NJw1D/Z\n'
                           'zsykluqp7VumvQOrELOR2K59m7wOyRMeXrlkMtAKm0Kmyr6VRTlUQsHKlNpj3StYRSdw7gTOaeB8QbNwPYDoc9Jqb49Db9oF9NaH\n'
                           'BD0YEKYHFk62FjnoJUn2u0QHkqbSfNBq4RyeMB0yCRkZijgzZw9WC6ojIPncAmdwJAshXyLkt3kCrEQ7xLjfn4gmg8hfyKasIcHr\n'
                           'D9mM+/6svugTBXUE8Y2anFLEdmJic8oued0BkcWxTXOjWyuCmmL8ZVV05VemN+7I2CCGvtp9ET0JHM1AfOiFRLYHLAu0XjuLrKKD\n'
                           'Gm3xR99+0tfXoIh14HE5I9nz2GgxCsVszGT2RZJeVuA5jonSBl6JyNmgmUsEWSzVZLORsZs8QsgTkZ3KqFzZuwNCeTwgijWaQXK1\n'
                           'bB9+61uvrLoTGLcKTLBdjyVq/uptd42Ur3lrw6+YaFp0CYIyHJ18xx2dPVdUV1d1PjQ/u6rnrfcS/+u1P91rB+y9m1iwB7zvr8H7\n'
                           'CJJTSbLATSjZVbIhArIEMNyfRujvi9aS8aCFSKC5VmbAH1Wi/qm5qJTPiThQ4r1KUnArbNBgCpdD4UIhbK/5w86xLZncdAKJzaS/\n'
                           'kId+mgkaWKkUCo8Mh4Wc1Z/ceyiTGK5LkgNju12Me3izU3ZHS0GXyypI3OJ5jaGd5aDf5ebiJt7S6/N47IDlbgXxXQuZcIy64LRc\n'
                           'qE8MDrIhBHrIhiyQTaYp9KlO3J/qxOgcznv6tFFRm9R0CtjksPkiHMBTs8lk3GnY6b3sgsRYKYAcXpuHx9hkHE8U2xHj3fTdRouZ\n'
                           'NVjzy+j5M2aSwmfMNGmpkEx9ely0iWHi7U2ZxvU3XVtF2VtvpPlYWnB6LQh77W4+EMOoeN4WFe9531U7Q3PXziLmzMmnMyenerO9\n'
                           'eBfIaFtfQqJe9p8uIOCZMFs9IyeRuKwvHGjFVl9kIBAOCEOIc/minA3gDmsm8hBOHFTakk20hmwBr928bh1BhVLF4THTLO2YlAvt\n'
                           'KJERpCKWtmS3dF8KC9YISMBJG2lTYnxLvvGW668uo+xtb/MY2aUvP/KpkXUzI9IVf/7RWakqOIIIFc8HcZz/0csXvRuu3QAYeBxd\n'
                           'j67DT1AJqqrNjq1fpcRrKbY/ua0HY+LzivIaV+UNFpOBNpk5i8B4wgG/lzVgPpfxyBl1OaMUeY+LT8siYgP4CYNB2TTTdNq9Htng\n'
                           'UYORoDvr64xy1ZH2BWMSaqyUUirGxeV9WcZAaqhRdC3aDHQ5yL4OfdZurVAHo+tDE0gJP6pOJ2bK6YY/OauqeWwJS5EkoGtrCD+x\n'
                           'OFXZO5SeVqu7GqGtndBYrjQTDnUy4Nct0HESvUp2NXCy0uSqdO9ow9q33qJjXIvLcV6b8TgmeXBik4O257LJCa930YNNnMPsdZjN\n'
                           'kbSY9DFoaku65qbtdow83ZeyKfxQtzu0t5EIoXd23xdPe0wWlzXgyflnlPzMlSuAUgmvtdUXcVrbs5jS1z77m0s6tKiVgSQj9OYk\n'
                           'xuf21Tw0Hescnl44UHHBt7Ejs9lOWqAx7YrW1OxIkqdpVmriJyZPvG2sc/OJSfI5dvMlk0pjz8lW5sDe+Vxjz4nm6HXHOiCHCDyx\n'
                           'Cs/2wOfpO1hZtYmYCMI02UbwOoqrHsRf5/kGfuLUJ7nebkwsVWT0o6XwPSRSkj3Xz8CdygMe1m/j00vC09Zse8uA3tTGVoRGvtJS\n'
                           'a2639a/KizkccXSX6eTIfGp4CWO+VkpP2s1Gv8AHQ61l/ASXman6RyYXs40DOQPCIfUd9a2zE/H6leX0XDYdtogWT0gSfLWCBFSF\n'
                           'Vl9ELwNVvTXA5qAg0aG8vrWNFKqVvjlpmwwHIbsf3Un4037/54b9GYyDvIO3Gk3mOXVhB4NMUrPIh13YylvqY2GEPbVSpC4zJsbK\n'
                           '2Tl/+eBMfW+DQcn54UOHGHrxKld+KioG7LzNLJjlyM55oVmNIZQvTQTTk4pPdlu8Jitv83vDsxV5cSw62XSYjs1NHyhT2l5QCv0G\n'
                           '+OHJaRR950Wsiaq0yMb1g2UqF0dP4ViKw7j7PYyukfnz6KMMog2b6bvduHsqhn2NglxGP+4WUGuFTzjp9O/QbPcxkFUMZPUrfIpE\n'
                           'AsQaWMK4tqUtfrrgwri3X00L/hyRIvqVs/vfRXEu29lW5jGz4fKJ8e0pGkucJiWUqInlCRmqUWm07p8IBwOvtkoIn7qZfcbiUic3\n'
                           'p+fPq+YmZTFgA5GIZn/EgejSQkaa7qScnB+NR7RZlRJQ9//i74LHdrRVOOKOg6qSVF8EeqzR22E4uT9p1Ntqubm9EMcowHlFI8sU\n'
                           '0oXxjM+OPaWxZHtT1onpseNT2w/HWeyOdw75I2MlK7JKFbU4FsXYKJbxEyg9EvAGAm6TYHIrGJWWdm0JCYqYntysdC7qbP/I8cSR\n'
                           'C/cMdR+LVkPFfQu54lJOmhlPg1yjq79F/4QfpQJgg9pGBfJ/f5eJ5iYPcS6Eggmn0J6Ld19PFbGPRZ+mU+1yIcgGXNjvEWY3xYp3\n'
                           '3jeDUDR99+TCXXd9YJdfIXNqTZDK62APMapI9gsYtLBBonPvjIm+I5HVlguIEFRtApDTTH2wndaZ2TwqYzo3l56awLQ6tqBAwKRx\n'
                           'ejwRbWVETE9e0ByaZ2h3eiwzUgb1XlxqIGairg5HMA6Pu9zqRDG3OOFL784WZ3JCYq6WnG5yXKExEhvboqZmG0pZTUmpI8r0PLo6\n'
                           'uk0en4o3I5FhzZ5bmla/19NquLeQ2jO3vptC8CC61lgT12uVbPdMTO4ouGjskNv7p0aX4uCbHC+aTcZ0Od9J+6wosDLSXkw7MNM6\n'
                           'NpYFipHRV8lERgpWW6gGSm0duWlD7th5WyvpsQjRrtnHcpn8/K7tcqxKVDt24VhKU+VYOlyWKgfmyVrzMkTsGZC6kbqBIAbqPQQ2\n'
                           'wLWrv7OWLJFpZw3Y9+CRiSAWPu75jRxBNH0n3Yuax0N/pQVShtxvP4giot3vpklSC+6E++e067cNEyk14NcWuBZJlE32wnSsqZ8Y\n'
                           '6vs/jQwc+imiGSEl4O6rmE2oHoy6D9Po01H/SfrkYvd5ZHaeEOIOMvWUCDbTWhgooxF0Q/ebNBojTz4CT05CDDBSt0yQ64Nabvou\n'
                           'XN9aJNe3rf4WF8CWjdRt55HrQ9Af0yi9PU2uT8B1EfRppO6oE6H8uBd/SdwSkYq+H++ywGnw1JgIo9sw+m+gV6HeD5hbod57NSBy\n'
                           '6j50vPtkr/cT63tvIL0fRPu6T0HvEPT+h9b7AehVqfdSj1F6/4Pdp0AnbdSkfg39bnJSD4y/2dcJ2UQ3jyJeZJt0XO53IcDQAcjX\n'
                           'TSkbfj4Z2NL9WytvQogsEFDDqILm4B76yqFwZk7Dzb4frUtpjcaTkUYUI0ugnErkTLulXAD5zKsUTgxFc0GEo1F/kjHSLrvVHRnG\n'
                           'T4jFpDOSzEt+cpIVucV9mfGmP972RjOS2wg1KsB2bzEGtAyhMpoCWsa0+ks9fUpKT1xyP4/VGwprXNsb1V/p1Jrg9+frbeTiHE7G\n'
                           'iOP+VB4hWyLOOkwAAGhVdeJI0h81GDBQ6Ay1lHobQHS2XsZ4GVVwNeEMcVbWzvK+RsSdjqBgKGEJ5TECai0Gixu57HwuUs/561am\n'
                           'k65ME+tNA+XTmnfwRBcgs3qc4CySs4hW4uxHiTr+Aj8VtLdwi8ng3RZ0OyqHUFyyhRHffQUlNmL5PQ//DdFJZvVF6uPUScpKUc1K\n'
                           'LwnAPS/yhSEWiGIU4eTJZCCYSAQD5AArlV1doj5NHSHPbuo4EioWXO8nj6Nh2ZOQ/G6/w2Azcf7YkZzsn5mP8HxjJIBoyRMMga0N\n'
                           'wzMfwwzY2v0uYmP3UxF0H7RPw72/pbV/zK+3K1o70Ii/BjTCeM0270faaUXqfixpp1on4X4/BImYya5EzbLI3tQGvY6fTwo+Ez2S\n'
                           'dKIw8oM1qTpn+Akh5ukeRfcHiqc+owSDyWQwqJA7ZlZT1NeBEu2OGtIh22CNnNwLpXDfg16fCffuCLhOEUUoj5QfkUny+7tHA0W8\n'
                           'd3BDTFXBb78JFNbJebAmAd562voDAImBXKLhZuhe99if2ZJBHMyKwWqcprlqMVSJMmajFQBUsHZgbGl72MCUpyfzxPZNXovFlQl5\n'
                           'gbq4VwxhFHvUHvYJySQnVDqpZDshRF2saLbx9qAQnirWljPpqVYpy9u8NBO3mJ6ISL543OeXgX7Tagp9COSh0c/1EuG6c5YDp+gX\n'
                           'Fk2yB0CvZ0nxu6aIF+wJCSEp4wvUCAO1QqgSo4EBr33AgKHUY4AVLBZ3mjCAEl4hhFAMtewhv1dJ8N5qJ5UYTQgxp0kw27w2nYMt\n'
                           '6XNzADbUQSz1MLpdsyoeiWQvPvVLdAhbKOeAI51w/L3MpIJxfhbEkcA4N4st6lQGyh51Op2ZUsleGhRFL4E29bPpQm+Ro9GAUs6o\n'
                           'RwWRzM4Z9R3IpElV+vvfyCb/hjZPRUraRgP53Q5MG+2m4GTEGZcYNuOPbYx6S4LFBVW9bHPErM6U257ibDRn9VX8kQ1RV9jJWipC\n'
                           'eMxvMGJkcEPUi7nkjSFn2GliWZc/aDDaGa7it8bCFkeYD01L0nSIl+zmcNTmL3mNNgNjF10ibXVEHaGNsismgoYBTdFeyEQSFSV4\n'
                           'teqFaFKFn3hT+2lWtZ8qW22SDvx+9UHnZ2sPuj6T2pB5En4+63qg8TnXZ9OT6r+km/9Sfwo/+nk08mz7b+Ff+9n25z//+WefJfnr\n'
                           'BagT78Ov9/MXPtg8dWcRv558M0xicgl6f9TrRU2E/+LUnU18efcl+pfJNwPklBp1gPoUvpTEAfqkpkkao7N1Cy0HICI8BRHDSN1f\n'
                           'I3l0L0SWpyBqGamPlcj1Yej/tR6BmnqkmdUizUEY9ws9AtX09gl0H4VXT0EEuhc0rklHPE0c1dNlRXrmyzd6bmjf7LmpMl7+u/J4\n'
                           '6Sb3TcNv81xfmal8qTz+5fYjrsdBJl+Df0REjz/+ePdZQtNW4O7bOncpnbsURiCVMRRBn0GHNamwhib6DN29n0aHO8wkpfdi81ov\n'
                           'NtPdodN7v7mu95v0qRt7vfDE/p2N1H/T5sZ9q/fhW1a/R0aLBjYWxBfQpz5UYWqkL9B9CSrb18m+bq5Ak2kbkYSoMC0+m9g4GmcM\n'
                           'lcUVVYw1MhGop1k+lg91X5IvuuPD27Z97B2XyGJ67+ELT7RaF593cBdg+NUX4W7m3t0ISqUhiUDAKNBqW7sbUz3zbvj133s3ygB3\n'
                           '2wt3085Z99a2WX2Dj4YxBKHJynK8f1hOicebvWJV2+ZcgT+utoM0QBeM6OlcdpRGRpMR0Xyrii0W0/RCkEEGForjZEukxVaGRuSM\n'
                           'GJNYnjFZgC5ywMddqBTdnTEzZqc6nmKt6B7alkVS/fxZoVjIcrVyvVDhs/m8MLeH7MZbfQ4oHtMpppuCXlBpmbxPoqJjjz4D1ap+\n'
                           'dr1XkMkiro30CZ7Jnkaw1Wyame8TrDSB4GZWJ5hOAsFmUAuKrCPYNNknOIel+nlzQqGQW0fw7N6c9g4LhG7Er2irpywLUCPGoRuZ\n'
                           'b0x+x9B9bQ6/0qLfvI1u0S8DZ7+CkTV9JNtscmozRkvaQGSdW23R9PV0600H2F4PR2DwSG29Bq7RNvBQhVzDX3+MekjP7egX6Dh+\n'
                           'DfBGWptb0lbNyMRZP91Uz9F2C6CQZFBDIXYWUMiHzrhGvwBYMruRwJLhIMYElpzVADSNon9D54OWVKDGg+/TqHocPhGhivqqRtU5\n'
                           'aTrz+ed4HqXfn/oS3J/t3R9T/tU30E9wAlqc5DxOHYm0V2yq9abIekXkfRMpvp98+cqv/Iv/rstY5GSQL9hdxa8MP0Y/7n8QP0hp\n'
                           '5yTeQM/278BxXqRydZUVvQAM6+p/vNn98eAGONF9ien+exBsY90dkEbDTpwkGuxT0H+y9kx/sNsFBZNTKzBymz5SJI9pct48jAq9\n'
                           'yQIwx69AyGCAos3oP9CsVrNo1qMnFDQrdIzbhY4BP/G/4B+5G4yjPqfXNhyM+JwwpXVq+4w+jl/CN1MbKbKI0NBmwyCPNpo6qNDP\n'
                           'zPXOKeigSvMabW+fDqCM66b/9HlnRUEf3n3rikoz1Q1zfjlqMBvlLcXsEEPLnd1D4pDfaLdZaIMt4M0k/Yx54x3bOucvZGkmu3xh\n'
                           'U17ZmRCrd27ef+dOlaFLe++8PNFUvZj2+4OtUpS2RPD1htqBq9ubj7U4xhgvD4f2bp3c2DyymAMoNzvZ9qszRoYvzub+7J5R1jC0\n'
                           '76qxLdcuKRjZM2l/s4Fx88jNG8ZuvnTu4ezMNrXSHj92dU3buxCBLPQwSGhz/+SvPjMx2EhnVOrK2sFeUtRDbaauex9GXdYWGHB/\n'
                           'cUVwYBTeePUETWe3tVeGGKZ9uN1YSnt5VwAZGKamZEYA1LL+asZrMWOlNK54EF3fom46lAtk0kFeLLQzqYmo4ArnUyjQOe7K7Z4u\n'
                           'bm+bPFtqrS3ZaCXkAazHu00e1htTOklPqRBBORQt1/n2UnLkcMvh5eWYzRpx+5ICk9q7XNHPSCL0SUAiYL8ip4foKh3nWPreZGws\n'
                           'RdO5qfiPK5OlneVV/AE63KmWJmJvztD34jcvI/Yvr0rof4NPrVDHzpijXJvkLmC1QOtwrDnYfTd4OcSa/ET9CKoWhLU5HshPWg/9\n'
                           'k/pyFiFRcLpNtlDRX2wEaYNTrsXk6WaYxpWsm8NYLC7UG5tzGIFtekwmBoWKgfwQuL8vNxTOLBXBk7IQEWgklhb28AKmo0MzMxLH\n'
                           'YzoyND3zq+RQmI/aPRbe4Qq5Q1lByitJr5BvTGfT+xJCM+4bacaTrQgXtXGAklmX5JFLQqSSTnr8w0sNcvREGEr6hhsyqgkjoWyn\n'
                           'lM4ExHYg2ymnM+BjmdXv0fP4BUqmGuRNUsnBe1TE/vuJ9NmsvqnIvcOpuvNV+lOW2nw6Rn8zc3yIxonJg+3klB+VzAqzoaYs1cGu\n'
                           'ttRi20OhyOLGzO67j5YYw8Rl79u56+6jFQMzfcX7Ni/esK9OM+ltb1lYuH5vg2HULW85NnHpdG7PfF7gEp+bGMqtdJq7a6ocSeXd\n'
                           'Hxw5fu/Obfde2ulceu+2bfec6JRaR26cnXvb0WFwmPnZG4+0KGbAF3ljwV7q+O9ZARhsfUPrTpd21hQ+OHIMptLfj1VpeuPN3uli\n'
                           'fW8z+v6Ak20D7rYOONk04K77q6QDkUl+u8+O/ROT/vElGSNfo+SwW+MpyYG3OmOi3QflTtIEWRvbfLbP3GLz2X1DWYzlViRpw/iF\n'
                           'Ptd9KRT6XPelcOp5lIsjg8NngVtk4AchZTguNAp2m93dajhlJiPzqQT4/Hluvxmh1K8R/OOzyViWo+l8ArxnEWXpn4DvzVKHQXK9\n'
                           'V3Gsvaemse6NOr29hPqRPu286NqoOtklUdeOhia19w3Ee9Oz8YbCxmkjr80a4S940+RIJ0YQVWib34bfjcM8LQDdFsGKr99g4i3I\n'
                           'aLczUid8EofcCGAMIsM+RobBd6OdveHU93GIQ45OJITDFnQeHUbBXM6JsNVnxSjbuvSypivi+ge71wTjZQkpkV/aXQb4nvqfvqGQ\n'
                           'LRi0dK6diiEl+qRVIpv24hJKR95vFUSbO+LsvslI8SCyo1L+ttvKRdT9NyvZMEeOSFND6H50UltRC2j141r5KGqntvVZpJ/OLTA4\n'
                           'N5ctTsQwndugpCG6FzPab/zE7onstKJMZ7OzZPI8PT6ezoyTt4Wgl6n/Qdu1PKhy4nJ8+0b0shPZCCKBPnQY+hSoZghKeoq6T0Pu\n'
                           'ze5L1EN65cRBrHxoeAyw+u/eYFigdBr6HtX6WL2X/DwqjrkS8INf774LXXXqBPkN94kDLv0tjG2dXtnqdT2pZsmuPszGaw1F1Q3B\n'
                           'uLazVN/WhwKcm6HZoFVZSLpigi/uSswnzHaLy+uySgizNtGRnFcGPUY7Nnnx66Lsat6YN9kY7OA9oD6DjW1uC+565Kv793/1kV3B\n'
                           'bU3WZsDI6eHAixibKX9j0yWLhHMBKH4DKD5PQ2JK73SsUdeEfoprQGivSaezuo4/rfpfY49Y9aCJoAij8T89HIONLjebBK5kASGf\n'
                           'rFFvNrM2v8ZQrzG5MWF0YrPg4TwG2iRpUlgbb3JYTG63xV+u+Nf9AWMBq7J4uy+BFJLbt0RMdgPGwKsLY4PdpGya8EgnhlgHNLo8\n'
                           'nFNr1AXQk5o2nPOQ4Q526ITkmdikGMxmGsZzHn18ZMv2JJGY/q4XxgA+rr/rRaXeir+8+hmKRSx+rKtA/3mrEk6BRI3U97QaMr16\n'
                           'E/oKPklmbRH7h84iklARb+pHoJpNtGgtt895IFE+ULfWLIu7As2VYTM+eaWlkx6cSgwU5nekZneogZGia9Mm9pprTJdcULxgzwhz\n'
                           'KVjyMJVCz6NntJxFNdUmye3wIeoHEbU3t2gTymxvq1bzjDR1MNmJ0ljkh9IVcViWm97h5ITbjbCXa6UqQjuRaAlXh1MBG0Imb1KS\n'
                           'UgE7xBg+mYpOVSaiY4GZ2LTH6/VMx2aCnWhkxDcdnXB7vW4Uqw75uFI+HM6XON9QlcxkpFYvQM/SE+SEm0gmfciLHgYzy6peP0PY\n'
                           'FNa/6kFbhdff9cCyzxgj8xG6YY2jA5tHNmMMMQKwRQQjb2GhaWywUiOAKrZkYHwkMxRC6Sk1MTcchaiye9L0obuwyx19et/22WZu\n'
                           'tOjlUpXJvG+4nqSvvobxcvkfl7ZU4o1wahgybLo6lS9srRvuorR1tRfxdyCiVXvvKWz2XqcGhEEtCRHe0HvTymBnOdsUlWa8KXYw\n'
                           '+tfGzhRiGuEEA4S0zl/0oJ2h7qOkPhXDL/E37pq4OhsoHD2Y3nb9ov2oewmb9rp2enffjp+QpPI/lRaz9QsWUA0JJQF+HzjZagkj\n'
                           'Y+LU1QuohYq5Fpq/fkF/V8GL6DWgcF5DdtpqQU0FyZ4GgnswboBgRGBD0Pxc3x+m7TLR7UPL4pMeHuFqMmbdSk8bWczUdtRHJvxe\n'
                           'j8PDGkyMGk82w5i2GT9M38MYg2GH5AiWvZEqJ4aZiLFZTozH/BMhY8YlOoJZS/GSVik0mZk60si0BD6A7B7W5DVxidREsro9XcpN\n'
                           'DcsY2002MRJtLyY5ZwAcCfgCieOvae/01Ne7QK7kp//+AvIOgHWvAFh3/l/bHeXE4iBF/wZHwxZ8O30b/HfBraLYexvAjEfyJjmT\n'
                           '22PB6lTitDcBJMbDb8E3M7fgWyBOaC8xwN5mDRXRGPz8Ol3X3gowWkqOR+1ByTV9+ej6NwK0L61lYWAWRdsRsoUBosdbV2/C4NQQ\n'
                           'PX6ylUSbS6gUlsBnjdRPK/rM2wU4Cp5hpJ4Z0s8UvYhvBp1W1lldT3e/3+pqPav7dGk5iZhaKMnMLlX3T7tRO9z9EaIxwpGfei5f\n'
                           'bp9IBbL7dyuLV87a9rlnjSvOLfzW63Wb23BQNzmu5D/L5GqqZnJA7WagLqWtx/28SqiHlIM/rq3X/eJXZL14dvW3+EGtZuWouD6n\n'
                           'yfV2ZPfeVKmgM67xdflT38kcDMXs9lgkFIXf6M+lmN0ph0JRmz2Gn0idWojjv5SSDk8m4k94uEz41Au+pMeTDZO2LDljtPrM6rfR\n'
                           'Nfj5wTrgZrV7l4yf5998yQ1xskDdBVl8rv9mXTaWhIxfRo/R3Ulk8FV86I7KK/D1MSL/AlpBL6A7NOQAI0voMQxdd1QIxtlB/R16\n'
                           'HAd790EsMsCj3o2yye6/oL3d/xZFizjY/VYCtenuN2XUJu8dpW5BL+BFskZDfYq6V/t8GP0MG6nntdmcDDIDgvnBGmXkv5r2TKP+\n'
                           '5B9UztOqwBi1Hf0njoKkKQ4MoZlMDqGHGTK3eUv3Hhx9fOofO599kLwLEsb9H31cMtlMsgYD+nl3iUHfprs3osu26+M0yigiE6xQ\n'
                           'z2nICejpfoGsZ1HPov9A1xDNJuXe7hV9qwbZX6q9LTJZUTPhdEuiY0MptZRIBBNTAVpoPyuGRIkfCwS9kg/TQXFMCGv03I9+g3ZR\n'
                           'Brhf09A0sOivme6f0egxy/034Q7+O8JbHX0Jv6pZFYVUQxxVEf5ot/vcVjS5GyXQl159EXHd54Dm3q4qkN71QLOBvBOMnsDf06xN\n'
                           'pZpaHFRB/z3c08MsZ9ZmZ/T2X0Cl935Ixdtyp34zsimB6cLKcGdzgsbNHYWg4rMBVuMSkqT6rADH+AR6ZDAIPsmgZNbbHyNCzjRw\n'
                           'CZeCv5zpfrGxvVTcNYxwY0ehuqelBDIV0T9UjYbyZciPlVj3rb0BSBvQTOYnIqRfz5+VGGinuvoi89RpnO6hTvz/59bwB3s/8n9V\n'
                           'FugvzjUGGf/vyyv5R8QJlnScugtnISIYqee0948cRytQId4B189r1/eCp3fB043Uf+j91C040/Pjn/X8+LfoZ4Pxx5AZF8CPjdRv\n'
                           'yCF+6gC1HadP89ZrzvZW+LsLYVxVG/db7T5QZWIZ6AKvrOpeWe1+QRt3P06DFxmpl9vE8lmIw+fjf9LsIUHVyK7p5pot9HbmqOu3\n'
                           'nK3Zwu/pLcRxTelmc2NhjJWZYmEiRkOllpRkF8KWcDgYd2PEOENoKNeJYHowYgOMcK8b4QglYviiRPffS0vZ9JZGdqFY3FpJpEdD\n'
                           'oelyZizMlfOh7p7f30f27OALURo/TVm11ZB1S73xdd9f5wIIhzy8D6PQA2vfJXxhVBCjUVGI9j9JDMJT1DfwKfLuZw5AhL40KX7+\n'
                           'AjfLMjQXtG/CUxdzkgeqNKt4G6k4Yfw3++P1dUwo5md8mxwBjmZYowdP8beJVpZmPBIH4y/HS+hB2qTN5/bOr6O7b8BvFz6H34WX\n'
                           'tPPnJAvhYepV/AblJLtsOH3NW9MFKSU1XWgIRniXLwvov+j3ZSUULXIeKBL9AhfCKICHuXQknPdzqUgk75dQPBDNQPkdCGlvNJjH\n'
                           'F6EP4ie1NX9Vr+K0s9yDveFH/Y5xKZqSBTHp8nHDgUgm4XOn8eX2eBGhQAChoN9WzgQDWh2Zx7ejIe1t1NqbqPM0gvrp9lZNf3+n\n'
                           'i3qDMpE9gqKqnaUwEqZ1SMk66DITKMS9UtIpxythR8Idi2M605l4MWKwcz6n18Za3JdsN1uUYDgTcIJk8rQFVembz9Z4dd33/d4g\n'
                           'QlEvH8AocjdPvvNeP0IR2iL7A7Ic8Mv9T5LFoF57lf7EGRr/+b2CzUjTriB3E359v8PPMbSF8Vyjcfs69V/98QONT3pv4oJuzBhs\n'
                           'An5dusbDWGiG8zu08W+gz9Gf0jOWrvD7HvpL5zfxl/Abu3cG3/VuwhX+LrLTn13TN1ne1o4vCJrCQWz6WbCPSZUoMFWTghUZ2Kr6\n'
                           '+FgyIIbj+LveQiJelbz5RKIqhZEaKWYwykSTRUIB7UAP0e8gOuB6uwoaYTzAhQX8ESHNSfxUJJyORflgzhVwpXJCQJXj9HJIcudq\n'
                           'CPFBPhZwpHNuPsBrWjUgA2g1oGu1v11hnV6rxkAhCVU657b5LVF5OOpM2xSosgqT07+LGZxev9PtYk3uk9vM5kwonAu5yL4ifIx6\n'
                           'AP+Q7KfhKmu7mC4Vw1FBiETxDyMBfyTiD0Rg7Cb8JrqHfmC9VG+45z2uB9GH8Zu7lvl3vZtggF50MCKkrZP1fduIsHbd910jorXr\n'
                           'vm8aEaNd973QCLyS677XGJGx9/e63RsRq1/3bN2ITBT1p2ge/saKPkvdir9G1rFWf4F3w18dhBj/Q7r++9bHPn7G+hiOnr0+9v8B\n'
                           'ItUaIQB4nJ1T3WrUQBg9s5O2W12LiBTthYRFisLaP6GIerMtFor1t1IreJPuxjQ2212SbLUv4UP4AD6AT+CTeOWll1548uVLk2wL\n'
                           'ggyTOfPNN+c7c2YC4IZZhIVxZgH8Ys+xQZOzHDfQwm/FFh1T5DiYNx3FU1gwG4qnGX+veAaPTay4iZb5pngW++a74su43bimuFXB\n'
                           'V0y7sa54Dut2X/FNXLdfckwtLftVsSl1mgYWrNYyFrfsD8XUbH8qnsKc/aN4Gi3nkuIZXHXmFTfRdBaxiSFGOEWMEAEOkcLFGlaw\n'
                           'yubiDSM+xx1mxfCIXnIc4iOjPcntYszxUNYTzu8IR0rOBA+xzBaQOcsY4wBL3DXEgNGe1PTJGXH1lPk+o0Wde9SVa4rYQmbfRYfs\n'
                           'n5TLxWvmJ+wxTvjtM7LFvcei6TkZBqK7fcbYZu0CbzPLU977jK+wPcAj1nxH3idEpY5qbulCNbonKhLirL5bYfwXSyiOZSiVSJ9M\n'
                           'A44xjhgb4gO/mxWflmqzF+yB7H4qe0Z0OKE3IVV44laXGT4+s4ec7TF6zP3eWVZ2W+d9nry/Xk1Bpj2Qd5GrL13fFcUp78iT/OJ8\n'
                           'Oa/PrERvakzcF9dcuU1fdm/TGZenGklulXmnxtCRs9Q9X6WyrLsVZfW6pdsn7Nl5Pb7HSFbKV+VJ3S5eCU7pgHvOj4SsmWMjRhPW\n'
                           'TIStcGaZJ9ii4v/bddELfSv3l/+bz8TBkA4OJl7hrrydEBtkiMTl6urF0ewfCsgVyY1VuSfZdPwLbbjOmAAAAHicY2BmYPj/F4jn\n'
                           'MBgxYAEAYRYDzQAAAAABAAH//wAPeJxjYGRgZhBiYGDoA+J9QHyBgYlBhIGRgR2IuYAyjECeLJCUZ1AHkjoMxkDSFAgZGcwZHICk\n'
                           'M4MrkHRn8AaSvgyRQDKaIRlIZjBkAslshgIgWQSEjAwlDOVAsoKhEmjDTSBkBAEGZkZ2RnYgycnICXQJB1BOgEEBqI4JrJKRgQUo\n'
                           '58TABnSZTQMDlG8E5tuD+YxAFgcDyBxGoEmcYD4PmBSDyDoAIUMdA0gtQ3P7ibOXrly7fvvO3UePnzx99vzFy1ev37x99/7Dx0+f\n'
                           'v3z99v3Hz1+///z995+RiZmFlY2dg5OLm4eXj19AUEhYRFRMXEJSSlpGVk5eQVFJWUVVTV1DU0tbR1dP38DQyNjE1Mzc0srG3sHR\n'
                           'ycXVzd3D08vbzz8kMjYuPiEpOTU9I7MEAHlzRcV4nJWdC1yX1Zrv1//+F+UiIHITEQGRm4qIiNzlDiKgIiJ3kO0tRTNTT7XNzE/j\n'
                           'OJ12p9Nu2tk4bcdxzN20HcdjxiZTMrMydZvb0sysTLmJiEjop3V+zw80tM7M5/B+/Lbe9b7redZ61rOetdb7f///lEEp5aAS1Spl\n'
                           'SsvIm6Pca9etWqbcl1WvXq4ClRlXldbKpAzKCP58rvrPly5ctVx5kwGPVK9aqkIeWfrIUhXJ6yJbgQbSSIoMh4q8uq4l9cix459D\n'
                           '/iZlMKSpNFzfZtg1+BiaZ3zevATHC+YXhubdO8yXrPutV38+bOG2l+x2+0sOz+NoGXzg7i2OWU5nnd2d1zjvc6m4f1x02+wR4lnn\n'
                           'Wee13usujyahd3JAs/dTPhd8LvjG+hYFNPu+EdA8yox/9X4efnPCDoUd8tvv1zc6MezQ6I043gg3+zv4L/M/NmbrmED8k6M7oCyg\n'
                           'eWxw4NqgvuDVwRfGHQux3j8KQvaMjw3z59EQdijcHD4xfH14R0RURF7Esoj1ES9F7ohsnuA08Y2JvVGHJ2dFn425MG1L3J74VxOb\n'
                           'k/uS+1JyUj1nRKd5p09M35Nek74nY0fmqqzk7LTczXnf5efDki6w72xYca5aiP/+Rq1TdepJtVk9rrbheFr9EcdG9S9qp3pG7cLx\n'
                           'rNqt3sT1fTieU+/g+Dv1Lo4t6i84/l69pz5RW9VJdUq9qj7H8ZoKRo9NKtukovWhhcvUFH10Ua+KUcPAVH0bmtN1z6LnVYburo5X\n'
                           'pbq3+g21ULfWx6qVuvM3gWqV7qrMUI8qteh19aS+ucionlIKOb9VTrj/aZTdoZ7Rt8BN+mrdFdRPrm4md+gfkLNLn0Cp3bjTqN7U\n'
                           'fwb36a8WXlQHdQfSjdTSpM8uylJH9LuOIaqZ/EDfqPdUR+mNHzJ9jHU+zqsfK4VSJ/UN1PyUPrqwQ81SBt3zmyZlJE2kmbSQVtJG\n'
                           '2nVn/QtqiL6F9DDSkXQinUkXcjjpSrqRI0gPciTpSXqR3qSP7vrNRuXL9CjSjxxN+pPjyVAynIzUt+o3qAn6R7R4IjmJjCInk9H6\n'
                           'KjhFt4Ax+huUmgoeULHkNN0LCXm67ze+sAccSRWQhWQROZucSxbrzqpiNY8sVaqiSi0gy8iFaEWTWsT0UshsUsuUqmpUj5DLyRVk\n'
                           'A7mSXEU+qq+jhqv13brN6jFyDfk427iWNVxHPq1s1UfhHX9FHd7U31duhF/8gHsa9Q/IadJ/lb7D2FA1gZDaV3FJbYBvtWAk2JGz\n'
                           'W1+uDYc/tddPVI7o1y8X7hdbL9wJS11b6A1LtYIx+kpdPLz9Dur0qO6se0pt01dqOlG6aWGjaEX+Qf098htRaie0nkKpfHjUX+uO\n'
                           'w6OEJtJMWkgraSPt+lDFEuWjVPYiNRW2bVGxZBxqtExNJ+PJBDKRTCKTyRT9LeSkqiH1TmqG/mZ+hkoj0/UF5Gfo7xZOVJnMySKz\n'
                           'yRwyl8xXamEM+t0PNSkgC8kicrbyW+iCfpd0se6DxnlkCSx7Sc1nWfhAbZv4AFhGllNyBVlJVpHVZA1ZS9aRC/VtyKxX9kp6DiQs\n'
                           '1tdqlXgO+Ai5nFxBNpDwmZr96JmuCjM85AYkPKXcyuoQY9TCeniIKnNSm5Rb7Wvot/fCdqgd8IDV8IAAXN2t/1SLPoScaPhBC/Q2\n'
                           'Qtp2hdGMdn2gu2svIH4ITymn8omIhdH6x8pz8Iwfy15CHFSlsaKhNgeSztZugB9014r39YBN+npNtxqKvrldW4c+aF9wFy1sq9yJ\n'
                           '2Nhba0dsvF17APXuKatBlLuNq7v1VdwJf6zdC9091TugWzgcHtJWtQ/9a6l6CZI6FEdidQHk3UB+PWpwWEbQ/MNijdrVkNpdWYNW\n'
                           'D6t1QKvbalrUP+H+7Wo7dDpAzwe4uk/fKg+R9lZdRXuHVlcpN9S1t/QJeM3N+aXQc7V6vSrSrQv2q9m6tSoe2tqrXlWLUKeraMO3\n'
                           'FX1ow9c1byC+W6pjYW+f2mHQ6YD0Lt2GOu7THyZjPCg77vwAtdh4PyJL+pgaVb1bucOi+2rSYNH3OXe0VD4P2TcrNkN2D/i08iq1\n'
                           'Y3b4HvfsYOTaqf+h2goNf5qfipZ0o9Sb+q3qw9D2Udlh9EArbNSoO2oi0QOfQ9oRvV2tx7zwBsb+cf3PmF1O6bdQVqk1G6Q2q8nH\n'
                           'wDnKAW07oIaS7uQYMoAcSwaSQWQwOY4MIcPICbqvMh5xWDiJjCInk9HwwDw1hZyq+9CCWDJO3672wHgXxpMJZCKZRCaTKfoumKr7\n'
                           'qtZjvHdBThqJ2bgqFj13s9KI8S45WWQ2mUPmknn6Fu7Mp4RZ0F6mCshCsoicTc4li3U7ZM4jS1hqPlmq71T6qgVkGVlO+RVkJVlF\n'
                           'VpM1ZC1ZRy7U18v7VD2lLaKExbTGUn1z7otqme6tGaYeIZeTK8gGcqX+EVxFYpVRuh+zxu3KVzFrCNeQjzN/Ldu7jtylu6vs8B1p\n'
                           'yz7dVr1ROWNsqdIYWO46YsBseinG1uxXZGwhH2OrbLOMrcpwjK3eikSMqlvzj8qowj3bMcslQt451H0f8zGqyn+C5yvMSC4YvZcr\n'
                           'ojGz3EZro3Wr9D3iQA1mlmuzZWa5O69PZpaKQIkllWWQfbX8MOS9j/w39RXkHyQbMTpq4NVnwCO6u/w0PFnudBCPWpAqHjXvJ5WB\n'
                           'uuag9h0VLbBPX9GXsM8dELIxDnfrFuTv01fKoiGppzxZZctMVeEvMxVoIs2khbSSNtKuX6vYg7WPzIXDSEfSiXQmXcjhpCvpRo4g\n'
                           'PciRpCfpRXqTPvpCWTHWPpIeRfrp3vJNWPtI2p8cT4aS4STaXTYM1ryJumE8zSuV8QTG6faKwxhPwngygUwkk8hkMgVrg8MYSd0o\n'
                           'lUam687izbKuRTqTzCKzyRwylywnK8hKsoqsJmvIWrKOXIx+8JcIXe6KmcpSsRUxc2i5Eb3+R8MBzEveZRnopZ24ug/9Y0Tf96CN\n'
                           'jfoGcprQ366YixTuwWoEMSsFvfcdZhAjaSLNpIW0kjbSrk8vmIPekxlnGOkI/oTek7Qz6UIOJ11JN3IE6UGOJD1JL9Kb9NFnSz9B\n'
                           '70l6FOlHjib9yfFkKBlOTsAIy1cTyUlkFDmZxHgpfQXjpR3pGH1owVH08BcLzqKHhVinlm2UdSpYSBaRs8m5JFYP84bJ6gFcTq4g\n'
                           'G0gZ2cdkZC+QWfPmnGNqNfR+oh4j15Db9LuG59An+3AV43Hua7LKRLpRt5ebZTyibtjibJB9dbH6n/N3qnnk65iRMduq6KLl6qAK\n'
                           'mtuBuBA29xjiQibuf49XD5GfY1H9FCJFtO4s2YjWdpa+LLusWZ7wwD6kF+q+BQES4XAVe6dZrpCqSi+gNq2y+sQi/UuJOSWvoTaX\n'
                           'cRWz7QKjzLPgMeVSulN8Jr+7P1Lkvy0jBlyob5YeEgvMPiMWAB/VPyIHkWLORbT3yxJ/yl4rkQz0gQd9UBqM0SJr3lRlWxCHcfLR\n'
                           'fDtqeWr6J7C6b2m8rAmRgxrjnnplndMiUou/hK+7lpZhz3cZa4tNSHvArkcV12NI71Jjisqg899LX5T12FwXeP87ha9Jq0rzoN8R\n'
                           'ZQ+jhb7qiPLMn4MWno75Di0Ufqx74CNYoTFuV6MfRshqfn4H6jh0/l7U7obiDqZos3hGSYXUsSQSdewpnog6OsyrESsUtYkVZh5D\n'
                           'fW8hjTrOz0Mdvy2eI3G+ZDlWT73zz6GO70Ay6ji7B3XsLfGTOs5JRh1dIPOUGoKrKzEqD893xagUmkgzaSGtpI20638s+QQrj9b5\n'
                           'y7HyELqT2A+MXIb1h6QDyLFkIBlEBpPjyBAyjIxAxLeqSGWfX4IeHwc5U5QnVocxKmBmPvYYkhNLTuOqMU6/O8+ISCmMJxPIRDKJ\n'
                           'TCZT9H4wVYXNX4R4+X6BC+KlMF2/W3wAlv60cBfipeRkkdn6/ZKJiJfv42ouc/L0DTBfjSq5i5XHbUgrIAvJIjW8JBm95DYvBuNX\n'
                           '6l+sb8A+88gSNaowCvsNKVuqz83MwspDWEaWU34FWUmNVdDehkgsOTVkrT4G+XVML9Sflkj/hxZ3YeUhEhbrJlhjqW6d+zZWHn+D\n'
                           'JR8hl5MryAZypf4CXKXPoYaP6uMou1p/A5mPkWvIx/XH8zqw8pD2riOfhGctwxg4j7o9g9nACC+Lgg88i822C3xtj0Ov+id9aV4T\n'
                           'fO1r+Owu3TvvdXjc76HlTRUAC+zTp0Y3YVR6I6dRecwPgN8hdsqomBmqmtXIeVUyNqYclLEBHtNt82MxQi5C1yfs65P6BtKnlCda\n'
                           'vQJ++uHMRfBToYk0kxbSStpIu/6n4kD4aXvxUfip0J2En1r3wU8lHUCOJQPJIDKYHEeGkGFkBJ9LRKohkBytgnKeh58G5OwUPwWn\n'
                           'MieWjEN/HoWHCuPJBDKRTCKTyRT9/qxm8dDiQ+KhyEkj00l4aNHb4qFIZ5HZZA6ZS8JD0V54KEb+LN0LaQVkIQkPheTZyn1mEzxU\n'
                           'ag4PBeeR8NC5r4iHomypPp+zHR4qLCPLKb+CrCThocVp4qFI15DwUEioY3qhPjmrQjx0Tg48VCQs1sfmecND28Bl+sKcUniocDm5\n'
                           'gmwgV+qL4CqmH9WnUPPVmLV2wUOFa0h4KLSsZXvXkfBQ3P+0/nqOi3goCA8tXiIeCo3b9J+Nr8FDL6PXtutvUDfsXOd6wEP/gPSb\n'
                           'yh/S9unPCwrgoT6wBjy0eD08dBKuNisv9OMH+mxxKXxTeEx3zAuFb36Dun1C+Sd1F7SfUuNRE+zvEcnLlUEFzT6mjKSJNJMW0kra\n'
                           'SLualNkGD71StAMeKnQn4aG5vvBQSQeQY8lAMogMJseRIWQYGQkbrJVZ0zhRZs3MS/DNIKSnYkY8IM9pwDjMHTvUdDKeTCATySQy\n'
                           'mUzBrLERvmlFKezbZu+VfRuYTmLfhvxMprPIbDKHzCXzIOFFeOV1sIAsJIvI2fp60Wrs2CRdrLszr8ArhdiloeYLyDKynNIqyEqy\n'
                           'iqwma8haso5cqDtnz5H9GcpiBVu4HD54F5KX6UtznOCDwuXkCrKBXKmvotWr9Hd5jbJ6QetW66NIP0auIdeyRevI3ypfcJNyg+Rt\n'
                           'tDMiICTs058aY+BHwwufgwd1ojfvPUmQ9DHlhX4/pSyolVJ27ucXgBGIWY2F9RJZCrei94LS30bv+RccR4z4Y9Yl9MO4wsuw+uHc\n'
                           'Clh6d9EWWHp34R6M8GGzlmGEO896GyPcXHgao9qz4CDsJFer9O5ZvrDNEZRdqN/O7cT4DMb9K/VfcM8q/S74qN4PvU/qm7OewFjC\n'
                           '2gtj6UZhBloWURQvYylrC8bSR3n1GEtfFnhiLJ0Dd+lbufJc8U8F8pR+9KwotPvgzKsYSyMKr2IsuWI91KTCGe2HQU6zGjHlO9ij\n'
                           '0eACSwiP6Suo28f6bEGsjCjcc1K3ouwpFVggI+o3sMpQ8eY0RFrdjRzsI/J94T3dswLgPd2zXkKbvi2YiNa0Z59EazpA9MEseQZ/\n'
                           'raARNfqucI6sI/XZmV2QcSG/AWs3lXdSVqSzGrAiPY80Vo24inXRrLtYkV4reB61GQZtp/TtgssDpfexdBRLv8jSUVJ61gaW3sfS\n'
                           'TVIa4+jn0jtkn8mVtshoEBkzOygjX2Tkd4iMmdspo4Ey1ouMWVsGyajCqseAaJeKeU9oIs2khbSSNtJODtGtBQ3YNQkdSSfSmXQh\n'
                           'h5OupBs5gvQgR5KepBfpTfrovplF2DVJehTpp9sLfLFrkrQ/OZ4MJcNJrPBmHUN0upSXpiYwZyI5iYwiJ5PR+j0PK+z0YUQjdlDn\n'
                           's+zYQe0xlGAHJZymr898WZ5pzPxJ7dA3czLEC7PPyjP17DTY8kxOMHY73+ZFy9OHHH95uu3hp45QcjNzjjN9ilRqJfrGGS3oyDND\n'
                           '85GcvdD8CRijr+S7Q3NTxm5ZX8Oi6Mn8ZnkGn9cJPZ/jnoP6GrypUV/PXC67Ktx/RF+FNzXr3rzt0HA9047YD+/N7ZFYnHNBejyv\n'
                           'Bz3rhNo7SoTJfR7jqjcvlNLzxS9y4qHjdNpr0NGOWeWgbkUOdm554heX8i5Ah9zfrHvy4tAWScNHMnqxG/PT3bmJYj/kTdEfIB2j\n'
                           'O9Py5Jlt3hNirZkvwVo9ufJU5WJ2GzScnLkbGr4DG3Vrxi5o+CznIjTcytwLDUJoyP0SGj7L9evXgFZAQ+4x0YA0NMxooQZvaoii\n'
                           'hleoYQs1DKOGLNGQ50ANG6mhgBoKqGGtaMhpVN7KT3nnYQeq5sNPpqi5YIyak7MesS8mT55K9+buQqTzT/dHpAvKu4JYNiVXdmaX\n'
                           'ssvUG0pl54klESt3KYfcYNTiu5yJiE3pKLVPt2TGYpxlQ2ajKsq7hNhUkNGB2OTj8B1iUyz2vx/oW8j5kDyuAiHrFDTvxn7XZcZF\n'
                           '+cSYsXoIaeWo9tOdeTGwyNFkF/Gc7A2wyJ3sV6UWOfvR/nNZa9H+zjx/eSKSLU/Z27KktTfSTnD//F7ua+LrWYfk6XxusdqkP4Ps\n'
                           'HfpWzlpYsiX3MtpwKy8Pko7liKSutB6JEkkHIelibggs+Vn6HFjy64hwWPJyVofE0ZxYaLgIaUNhT5XTDT1dSSXQcwOUmnlw1ITK\n'
                           '55RZFRJ7cltEKvKxc0Y+ZOS6yx48N25AxtuU4U4Z7iIj+7TIyLpCGd6UsVNkIB8ysvazHvLJrMoJHJCxTGQknhQZoMh4njLeEBmZ\n'
                           'ZymjRmSkUkZ2ImVspYy9WD/5Ybzvk080UOcpuheEzTKHyahKWaaG4/qPifLJ71s5L+H6/5FPDbFY3ylzRo4dPnob+fDRzG5obc9e\n'
                           'Jk9UU8Syp1DqoG7DPY3wZhkFf8tcBctey8EqUF/NdoBlW9LuwqayjnRBFDuXkyp9l+kgfZfoy3psheyerMOQfT17uzzpz3kZso8m\n'
                           'fwfZN9A6sY189nshW2S35sDnyOO6A3sHtDRrIzR8DznOlH1aZGNMiuxQyq6i7ETKjqbsjZS9WmRDs8h2oeyNlL2RstMo25+yQwdk\n'
                           'r6HsPJGdcYKyL4vsLPG27uxzItv5jMhOyaJseWp0M9MTsm8g0jRjjdYN2ULIzmyG7JsoKz3QnrEKGt5JDYaGI1mbMRr+lnJIImhm\n'
                           'C0bp9YxOaLuR0SjrcNhytz6TdFx8O0GeG36QLZ+Q/5C+BNo+hQS0JPs4tLVldUlLsuEJug3S+vXIjPpOShP1+FFPCfVspJ7nqGfO\n'
                           'ID01oif+VdGT9Sr1GEVPtjv11FDPFuoJpJ6Sfj3pb1BPsejJ3C96kjupx5t6/EVPepvoSf9E9CT2UU8U9USJnrRXRU/WHtGT1Uc9\n'
                           'AaInq1H0QFq/njjRk9xBPfnU85zoydgretIPUM+mn9uT+KLoyUgWPZnHqSdK9GTuoJ4XRU/mQeqZQz3P9cfvdF/xgAy7xG+kEb8T\n'
                           'QyV+Z5RybKyS+J0uT40uzpCeOQkifmc+J/E7ebPE78xwid8pL0j8BhG/UTvEb4yQWFmnZAbLOgU0kWbSQlpJG2knh+iWJHkvQehI\n'
                           'OpHOpAs5nHQl3cgRpAc5kvQkvUhv0gfRoAXrFEmPIv1gkWCsUyTtT44nQ8lwMkL34Z5IfT79qqxT0g7KOgWcREaRk8lo3ZgcKFbM\n'
                           '2CTrlLQGrBbeTO/FOkU4Tbfz8/fbkLNDd+P+3frzGYtg0U+ny+fvl6GlUV9NlohwMnM9LHoz5XVYVHgcPVDP9UMw9mEGfSdxGSwq\n'
                           'NJFm0kJaSRtpJ4foDtBB3wWHksOY40g6kc6kCzmcdCXdSHeWGsG0BzmS9CS9SG/SlxxFYiZMPwPrStqfHEM5AeRYMpAMIoPJcWQI\n'
                           'OZ6lQskw5oQzjbUjJEfCKmekT/jGSCvfGGnlGyOtfGOklW+MnEhfiz45Oe0t9MmPM/ajT/4j4RX0iXCa7oW0YlWSelzNI3erIelv\n'
                           'oU++xP2YfTKKEe2GZKyRz9PTn0MPdKfD49CyK5iRovX3M7CO01fSdkL26ZT92JXdSX1D9sKpG7Ey6ZkRKE9lU1+Up7KpEoWa1Gr0\n'
                           '+lspspa7knIFK5CbiTKafkgrktVpQoGMV0j7QLel+WLV0Z4mq8YeXFWqHqsLiQs98Weh+XhKPDSfiFsvETvlOFr1euJEeNed+AZZ\n'
                           'K+AezKNIY3WKezCjzXhC3vGYESOjdupe8bHk7TJqEy7JqAUxalPtsgqecViNU3n6zowG7NLvpp7ALl1YSBaRs8m5ZLFuQQSeR2KX\n'
                           'nmKWXTpYRi7UHZCziOmlfKK+DDY6gf22cDm5gmwgV+q+ZNmD3gGxGo5fjv32t1NzsN8WriHXsm7ryF2wdRRa+UPSXrTyZqrsODvj\n'
                           'ZJV8fYasxG/MKEVbW5DGTJUsM2zHjDNoq9xzSt/C/Q6yEpm+ETbt8AqHTTtS1ohNp8la8YdkT0htS8qTdRbuadTdMRWyzkrpkjVI\n'
                           'TIbsRdHzshP8IslJVjCpr8qaPfaqrEGSY1H6ixi7eFIK31QAm/QVJTOwLfll6dtYeaPJaWDP0QqfwJ4jZTvkfRz7OrzqiylnZW+T\n'
                           'LM/xb8WbpW+T5NO1T3H1TX06WXr1m5S7EjkSEzlLFqClt1O2yH4gOV6icOIqNRIxozX5J8QMoYk0kxbSStpIOyl12cK6pLEuqazL\n'
                           'eqlLUqfUZfouqQviqdQllXXxZ122S10SLktdUrpZl0ipS9Il1KUzLlYVIh51R3fI5wVJdfJ5ATiMOY6kE+lMupDDSVfSjXRnqRFM\n'
                           'e5AjSU/Si/QmfclRpJ/unbof8UjS/uQYygkgx5KBZBAZTI4jQ8jxLBVKhjEnnOlIBJoORKKbiT2IRMJJZBQ5mYzWfwuSHcG5hAvi\n'
                           'X4lrMWb3pzghEgnj9O3Yc/LmBBhPJpCJZBKZTKaQM/TNJPgRmQ7ryk6oG/mZzMkis8kcMpcsJyvISrKKrCZryFqyjlwMH14lUSXp\n'
                           'JXkLIbECvX09Wp5QXElOk8+OktJkpKW4yxtDuKdJn0+WNevV5Dewm8XsmhSOdh9LLEO7P51yAj50MWkD5N2d2iw+NC1aRkziq5B6\n'
                           'YfpySD2bJG8gfR+/RqLhZKu8/4Krp7DP8KC8vnh5GvBJwusS+xLCaccceYcisVSixdQv5Q2kKU/JExTcuU+3Je6EvJbEo5DXhqtN\n'
                           '+vT0HTKPKtW/A0lokR1IVL7sQEDUJmEYI6e/7ECmz5GRm3hJRi7ysQOZ3inr20QHGf2ItzbKkLfteqICIOMWuFO/H3NJRn+UfALY\n'
                           'G79WSkyXZzcG/HeDvFMMmkgzaSGtpI20k9G6e6q8w3cLnKo7p9fDV4RukDQizh2ShCbSTFpIK2kj7aSP8kC5CfDS1fJZCziJjCIn\n'
                           'k9H6Vpzs5nrAGDUsMRg6u2NOQqdwKHTaYsqgU2gizaSFtJI20k76qOHTL8pT5oS98pQZ5JOPaZflyUfcXZEO28SSFnn7M75CPj2e\n'
                           '+KX0BThVXwdjSSPlRFNOdL+cyatFzvQiuQJ/iSUjEOcuT3wRcU5oIs2khbSSNtKu35/4ijxZn34V49dpuh32scbFwz7CSWQUOZmM\n'
                           'VoFx8s6Tf5zskkZDwlQVEtsHzcJUyAnBqJRonkamk5lkFplN5pC5ZD5LlZDzyXLmV5CVZBVZTdaQtWQdWc9SK+mfq8hHSYzWiath\n'
                           'V2mf7Fd6pssTNCHsPv1FsTtIn4wtEJ8ETaSZtJBW0kbaSUiKuyKWn7YEkm5OXwVJwkTE82+nyqcWQndyDBlAjiUDySAymBxHhpBh\n'
                           'ZKR+z7AGsfSr2LWIpcJJZBQ5mYzW/2p4Au3Za9goUdTwnERREPaf9rrYH0wnM8ksMpvMIXPJWWQBWUgWkbPJuSTWN1NekPUNWMqc\n'
                           'BWQZWU5WkJVkFVlN1pC1ZB25ULdP34r1kKSXkst0z7SnsB4SLidXkA3kSupdxfRqfcrwPFZCwjWkUgv55GkVuYJ8hJwHOsGK7Vwb\n'
                           't3Nt3M61cTvXxu1cG5+P6YYVv5omT1RPT1oOKwrz1KRpq7EqHh3jj1WxcC1z1pF56OnvJ7Whp4Xu5BgygBxLBpJBZDA5jgwhw8hI\n'
                           '/QX6e4I+F7sXdRROIqPIySR2wDFXUcf3ojDS9TuTPFFHYZy+gavTyXgygUwkk8hkMoXvTqTqbmicoTti5RMrYTqZQWaSWWQ2mUPm\n'
                           'knlq7NSXVL6+BQmzdHdEJDxGWEgWkbPJuWSxcp/WA8sJS1hqPlmKERQj7xeDZWQ55VeQlWQVWU3WkLVkHVlPOYtYdrHunDYHPtQO\n'
                           '+yzTN6e8DB8SLidXkA3kStZqFbmWbVlHemAldm1iAFZfQkfSiXQmXcjhpCvpRo4gPciRpCfpRXqTvuQocjTpT44nQ8lwMhUx+2x0\n'
                           'PmK20ESaSQtpJW2kXb+F9fAQ3avk7T2hI+lEOpMu5HDSlXQjR5Ae5EjSk/QivUkf3RqzCnWX9CjST9+KPIYWSNqfHE+GkuFkBAbX\n'
                           'E5hDxqBuU/muWyw5DfnD4Km3JrwGTxXGkwlkIplEJpMplDZD34jZCB8VppMZ6PVh8FFJZ5HZZA6ZS+ZhN/IT/EnSFWQlWUVWkzVk\n'
                           'LVlHLmUN17LsOrIYvXFs0gH0htBEmkkLaSVtpF3/a0QcosGNSCdEA6E7iTkn6kvEBEkHkGPJQDKIDCbHkSFkGImVdIynrFSmNMtK\n'
                           'BZxERpGTyWjlHx2LOWjU5KOYiUdNqcJM7I+axJJx+nS4J+wtjCcTyEQyiUwmU/RXaEWqGj15J6x+Fuk0Mp3MJLPIbDKHzCXz1RDU\n'
                           'cxZC6Vl5ew8sJIvI2eRcsoR3zidL9a3JJZg/hGVkOaVVkJVkFVlN1pC1ZB25ULdEHcKs7xnVgllEJCzW3yAfPYkWLUNOD+KAcDm5\n'
                           'gmwgsUqI3imrhGh5Ltoy2UHeFJziLW8KgmvIx/UV5K+CF7RN2AsvEJpIM2khraSNtOu2yQ0Yk2dBB707LBq+IBzGHEfSiXQmXcjh\n'
                           'pCvpRrqz1AimPciRpCfpRXqTGKWT3TFKJT2K9NPnJx7EKJW0PzmG0gLIsWQgGUQGk+PIEHI8S4WSYcwJZzoCLMVM9VqU7O/+ZdIh\n'
                           'zFTCSWQUOZmM1s/gzin6H8AYfZ3z1f9Cfiw5TX85Wd7n/Qw1n07GkwlkIplEJpMp0OuOWevzyc3wzQ8mdcI3hen6k4lnEBE+DHWF\n'
                           'h0pOFplN5pC5ZJ56DPfM1OfQinz4Tifmrg8ny5tAwkKyiJxNziWLVUVUKuYuYQlLzSdL9ccTY+G5wjKynFoqyEqyiqwma8haso6s\n'
                           'V5aIq/BZKbtY/xWtW6rfR/4yfQR6HyGXkyvIBnIluYp8VH+Hso/riyi7lq1bR8qq/+vhPfBWoYk0kxbSStpIuz5kcIG3tk3cCg8V\n'
                           'OpJOpDPpQg4nXUk3cgTpQY4kPUkv0pv00V8gYPkyPYr00+2TXOCbkvYnx5OhZDgZQUbq/zR4wMu6J0TBy4STyChyMhmtTzs6wcv+\n'
                           'Nkk+yz1u8IWXHXB0h5cJp+mzE4tlb8A14HKyYoO8OWrQHZHy/EdoIs2khbSSNtLOb+c46CuRNfIOEuhOIqpHmOUdJKQDyLFkIBlE\n'
                           'BpPjyBAyjIzQ3SGxiNu2cXWyd4gIRMR2QH4sGae/mbAdo0IYTyaQiWQSmUym6CsTtsi3xCbMkTfjwq3yZhyYrr8Nb5EnIJCWyZws\n'
                           'MpvMIXPJPPU/JjjJvmtiqkTvCd0SvcFCsohE9I5cJdEbuorlC1oYD0Ls04LlzTgpW4rZyh/jQVhGllN+BVlJVpHVZA1ZS9aR9co5\n'
                           'YhHGg5RdrL9H65aCr2I8dKItj5DLyRVkA7lSd4Gr9PcR8n3A7yf4YTy0oJ5r2a51ZBl6+/r4bvS20ESaSQtpJW2kXV+PcEFvX4t4\n'
                           'Db0tdCelt/3R25IOIMeSgWQQGUyOI0PIMDJCd4GYycO64M09kR7wZuEkMoqcTEYrp5BQeMSQCHnmOjQiGX7hgpxYMk5fRQ2nk/Fk\n'
                           'AplIJpHJZIq+ilakKo9xB+EXPyAnjUwnM8ksMpvMIXPJPLUx+G01E/Mn1vjKFhYsfhEeJX4BFpJFpPiFh/hFxF74xWLomkeWwK8P\n'
                           'wi+kbKnuCV0PvxCWkeXUUkFWklVkNVlD1pJ1ZD1bsYhlF+tW1G2p7giWt3l7UIdHyOXkCrKBxNweflnmdrTiUX0TclYrx4hizO3C\n'
                           'NeTjug1y1rK968hyWXuHXZC1N2gizaSFtJI20q5PjzsOTzk73heeInQnffhm4RimA8ixZCAZRAaT48gQMoxE3AMjlWugP9Z8zuPP\n'
                           'Yc0nnERGkZPJaBURIJ4SEmqHp4wLC4enTAgQTxHG6RPImU7GkwlkIplEJpMpZKryHd8LT/kU7Uoj0/Wp0B5ZaQe9AH+RnCwym8wh\n'
                           'c8k8tQG1nYn+yYG/OAVsgL/YRi+CvwgLySJyNjxCVoG2sOfgL0uDJY4IS5TT+GPwFylbqs/jzgVkGVlOLRVkJVlFVpM1ZC1ZR9Yr\n'
                           'n7A8ebcWZRfrk+OXwF8uoC3L9PmQNviLcDm5gmwgV+qvwFX6AvioPodSq5ULSj1GriEf16dDCuAv0t51pFJDMZs4ylOjcRvlqRFo\n'
                           'Is2khbSSNtJOYncS4g4bqPHxsIFwLXPWkQHwwo+NzfBCoYk0kxbSStpIu/6D8Thm2Z5xqej1lrFz0OvCeDKBTCSTyGQyhZyhO0f3\n'
                           'ob+F6fprB/m23LWQ/ehvyckis8kcMpcsJyvISrKKrCZryFqyjoxEa5pN8s0JoYk0kxbSStpIu37FIFHQfZwHfNtx3DmJgn7YRSpP\n'
                           'n074tjBOXwrcjVYK48kEMpFMIpPJFOgPl/gX4iTxD0zXZwK2SivHXZUoiJwsMpvMIXPJWcoheBN8WFhIFpGzyblkOe+sICvJKrKa\n'
                           'rCFryTqyHr3rBJ+8FRAPz/kf8JxA6Wn1pfQ0aCLNpIW0kjYSPa0uSU8HlcCmnt5n5Kn0uGXS62OWSK+D8WQCmUgmkclkCole95Pv\n'
                           'eAjR6/Y8sUfwJ9LrfvIdD2E2mUPmkuVkBVlJVpHVZA1ZS9aRSpVztbWOb+3CA7DKNJIm0kxaSCtpI+369dHPiQcEuYsHBJ0VD/A9\n'
                           'Ix7g1SEeAMIDAnaJB4DxZAKZSCaRySQ8YFSoeEDwMPEAEB7gv0VaHHRFPAA5WWQ2mUPmkvCAwL3iAWAhWUTOJueS5byzgqwkq8hq\n'
                           'soasJetI9L1/nDy3hlXsA7+tYiRNJH+bRaKGvD1H2kg7KU+nhwUlooTQRJpJC2klbaSdjNbdY2UPJpyqW4O2Yl0sHIce6QqsQ48I\n'
                           'TaSZtJBW0kba9bdjrPIZ5VgX+VwSdCSdSGfShRxOupJu5AjSgxxJepJepDfpQy2+TI8i/XRPwCX5XBJpf3I8GUqGk5H6pJ9RVv+q\n'
                           'TT5rDrwo76OOOSOrf9Ulq39wmr4WOAd2K6YnLgXHyLdj1DH5dgxoIs2khbSSNtKu/zFgiay5Auyy5gLjyQQykUwik8kUcobuCBRf\n'
                           'E6br8z7yNnrLqD55ohoovibMJnPIXLKcrCArySqymqwha8k6Ej7y/92abRhFaM2YOGkNGE8mkIlkEplMppAzdPvYELRGKK1xZ2vC\n'
                           '0RrJySKzyRwylywnK8hKsoqsJmvIWrKOVKoKrQlTQ5Ty3yrvdIOOpBPpTLqQw0lX0o0cQXqQI0lP0ov0Jn3JUeRo0p8cT4aS4WS0\n'
                           '/na0vG1wBYyBid+GR53zL4NHCbES9s+TlTBYSBaRs8m55DJsdzfJt1PB5eQKsoHEutTLLOvSMSfladOYs/K0CVxDVsi4dL8s4xI0\n'
                           'kWbSQlpJG2nX3/vXw2bBxhjloBxHr1VDyWHMcVTB8hyYaWfShRxOupJupDtLjWDagxxJepJepDeJle3oFthS0qNIP7R4DywqaX9y\n'
                           'DKUFkGPJQDKIDCbHkSHkeJYKJcOYE850pP5+dIn0hrd8TvcDGKO7/NegN854bUdvCKfp6+AMpXxc5JenwHQyg8wks8hsMofMJWcp\n'
                           'J//L6ElhIVlEzibnklif+cmzH2GpchpTrBaQZWQ55VSQlWQVWU3WkLVkHbkQoT5eLWLZxbDkWniKi188PEW4nFxBNpArlRu4Srmi\n'
                           'Jo/CO4rhL8H+8j1m4Rrycdj/tMwejHDZYBw86KZfIDxIaCLNpIW0kjbSrlv8DsmoG5Uhow50JJ1IZ9KFHE66km7kCNKDHEl6kl6k\n'
                           'N+lLjiJHk/7keDKUDCej9fWRzfI5t4/sZtSIRejna35vo5+F2E/4pcl+Aiwki8jZ5FwSfeUrnzEJSzlrLiDLSNge9yxiepkagnse\n'
                           'IZeTK8gGcqVyxJ2rsOpMg72tvs/D3sI15HRY95L3XVhXaCLNpIW0kjbSrg+NCId1Ld57YV2hI+lEOpMu5HDSlXQjR5Ae5EjSk/Qi\n'
                           'vUkf3W3AvMn0KHI06U+OJ0PJcDJaDfN5BWsqG1oZg7bGYU3lhJxYMhUWcpDnQCMbJMr57JIoBxaSReRsci4Je4+qEXuDJUp5t8lz\n'
                           'IJTFGnfkQYmBIy9JDASXkyvIBhIx0L1KYiBmktXKDTV5jFxD4uIGWfdMVcp1u7zHAOapOG/5HDHIowA6hWuZs440OpbJ+Hfc5bQd\n'
                           'cWakuv/n5ase+tN3XFfzv32e7vqO857+XJ+JD9xz16cRlTipf/SZiDSueTXrG/fuxfXrPqcflDkofc2r/mH9+or3S/pH9yUPlPmD\n'
                           'z8sP1+3+tZv414J/8h6zp1eMvu0doHt9g/VF1KnLu0jfkrp41cunY/rjn+WiXmyHbsI93V6++irq/4X7Sdybcf+eduTd9mnUd3w+\n'
                           '4fkNpHt9kpm+DR23+9upex5qo+jtoy3q9U1v+IPz87rX89UH7rnRXy/Rp68479HXeR7Tf1XKeLrzvs6fbcnzH3Fv58C1Xrnms6b/\n'
                           'Sn9f/Vd/usdr3y/yWn9ZTjeLHQb9OT/YH78q++a9egzK+0Ha8VDeoYf8bGi/7ME21Hfxr8Pt5Xu+xjc/f01nt3fqA+ff9PfT/fO2\n'
                           'e35zz88G+9u9evsG/yKv61fs1OVjfCDD5v0S86891Pc3B/lYa38/MX1noC0nfAp0+0P+/W/eOx44v/vg+cNjjve0/Cz7ft65X+nL\n'
                           'PQ/1ndWr+OF7eF+fd0B/6p49xAd+fcwPjPfT+kfpy3t++3Nfw379Y/nuPd0/l9fXBvtEf3/oKxh/fQ/Z8X2fql+r5//7b7A9fhnL\n'
                           'HtbZ/yd1+aWP3v8b4kb/0bcR/264L9G30e7en8vrAz/7G+zRyP/+ye3l/rHvfEAfgU2H9vsJr11HO+/5QR9kdYos5739VyWu9Pud\n'
                           '7npozPe4rr6Xp29J/zi/1N9PA3a+NiDzx182QXcMbu/Afdd+rtP9+5qkD31e+6WEe7b8lbHT8yt5P/7afYPaY4FNhwzk3+q3GdN3\n'
                           'ZLzI+UCbfqUt9+574Pyrh8bO1Xvx+0Ef0Hf+6xh2r18Gyvb7ZY/41C/HGa+hj+/NCypAfGgg3vf+d7ES9w3D3NEm993TKf/1Kbgv\n'
                           '+8S9tG+MPolx1nzvnoE/34H43zYQO68P8sPeB8dR/989H2PbfOGrBYOv6usD8q7DJ7vv97evbhkkF32FNjdKzEW/y7h/VV8eFN86\n'
                           'Buoy0D+D7a1bB6Xv9NdPd8m4eigO/tlXfLDq4drrq7BXT38/c244hvHYOXB+Q+rS3x7xmXuxE3YY8K2Bax+5/byGcPT5RH/ebxPM\n'
                           '7wNj5178G6z3ni//PEc82L+Sj7q9/V+sT3Z7G/Vl6Pb0dtVHJB4j/h8cmDve9d6BNYX40Wn9L87bEYs4n+l/dN6pz8P++xCrg3zW\n'
                           '6FbGKVesVQJkfdVvvwE73rln90E2HjwH9Q3EJYnXfQ/Z+7ZvzK/W+e5gv3zoWl//+ufBv1+Zd74a7HOUtZn5rQ/F+fbBc8OgeNA7\n'
                           '0C/tGFMdD43lt9wesLfu+vkcfniy38dgr06swzrgK3fvrb1kjdIf7+/5/P1yGOuiqz99L17J+SAf/wFry3ODbIs66r4BPzqPa633\n'
                           'bPPg+gk+ltwfj+Rff110o/ip63H13/792rruofVZf10fXLO4PjwH/kpfXvulHP23X1kPPbyGsAyMqVvoGxmPXb+MefrbX1nbX3p4\n'
                           'jMF+rz083gfW2lcfkjc4hrT9XG/x6359cs9DZXY/NDfcGIh7QRj/3QOxLcR3tf4GPnNzoG7TB+5x8fW/XzAR49Df27X/ZGDNWT7I\n'
                           'djZcd3E+IM+alYHPnx2wQ7Urd+w1h2OnGaJ8sK+cjP3WVJWiItQMlY69Wib2iNOxQ6xTWdhtL8bOcCn2eaVK3pWt4a+Ir4PEwYf8\n'
                           'OeJwVa4PNNRNmQYdftAovwXmjMP2wHHvz10Nxa7ZfP8YaBgO7KIfOOSpuwsOsYXh/hGIfeMYtO/eIc/cfXAEoLUOPIY8cBgGNHjy\n'
                           'Nyh8lfX+MRYHtrY8vCBlOFo5jja0DJR0QF1NKCffW3BX/MYC6mmgPg/IGoX0aNTPgBqF4Op47OMNKgyHCTYPRzoCx1AVicNRTUAv\n'
                           '2NELsbDgNBxOKg49YsWOPhV2kH4xol9ywTwcbmomDmfs9PNxdZZ8moH+msvfuZuHupRgH29Gj8lzk3L0oxE7+nrkLOLTk8U4hqFP\n'
                           'l8J+y+SJCXp2DWr/OI7h2JOvk6dDavgGsYwH6ULmk+tJf9KNdNyg+AvyBv7jLh6t3asuGnwN+YbVhr2GQ4ZLxnjjIuPzxn0mD1Oo\n'
                           'KcdUZKoybTCdNRvNeeYq825zk8VocbF4Wvwt0ZZUy2rLc5bXLJesw6ze1hBrvDXNusT6AmSPV0+qp9Rv1Qb1tNqonlGb1LNqs/qd\n'
                           '2qZeVzvVLvVv/B31feoddVC9qxrVX9R76pB6Xx1WR1SzOqqOqY/UcfWx+kSdVl+pa6pFtcMev8OC+ku1TXcPOa526+N2+SZQu6lL\n'
                           'vmMzRH4xom2ofNvugsMB2Pd3arzDVrVTd5rk963bh3qqfSj3uvzCMNJYhQyV37eVX9nF6DecVNd0z5DlqkXfssTAOr9TXg6dKN02\n'
                           'RH5HtMUhH6U7hs5BuVum5+T3UEApMRElbtjr0P9PK2UWTZ9D4pv65hAn+Qa/kt+dFDbpy6Zi1OppNdx+FdZQQzyhQ8bgbn11SA9K\n'
                           'dDq8Ir/LADbqGw4b5ZcqkT6uuxzK1GnmGFHabpeW/83YBe9+mtbYrc8Okd/M6La9zJJ5KNmKHCf1NMqGQ9dIY7P6nf4K6W36HPwO\n'
                           'rYLlduu37E/Ir/A5vCBtAw8iDL0t3zWyvqialId9mTqvrw/ZgnZ2DelEO9sd1qO+BRvkaZHoroCkLrv8VsJZtrnL8JK02S6/LNFq\n'
                           'l186+UbJ52rbdI/tO9z1sVX6q8tef98y7cZ43PU1aIG/KNtPqPNf7cnwGGXaDK+B96L+0+0XkPLbIJHrSd2pCnDXLVOVegZyX1Gb\n'
                           'oKVY7dLvwJ8P6vOGF9X7eqvJXx0mj+jfG59Tzfp141vqI+Yc19tMReqUft+QBamxHBeZ5JIN8rng+3qLoRulhR+RFvUU5oad6rf6\n'
                           'a9Rkg75qk1/bb7LWq2f1DVsUvH0b8gIUf5vfFiq9azw80KJw1PVz612pqyFNfhHR9pTa/dM7dge25c/Q+pQ+YdgC2ecNgZD9EXKe\n'
                           '1gesF9RGfcy+FeX22/Kh7U3wWd2EezaTaJHhMur3pJLfK9lmlJVR2Aax9lP6imUJ5F20dEDeNVsLSr+vglG62yrfRvsMFlKqdoN8\n'
                           'A+1J3aLekFpbt+DeW0g/rS9D9zP8nehn2Uub0WPyG9jnlXzj7jNDvXqHs+S7/A6HUjNptYPMa9Qdtt3i6xYHSm+FTz6lO809qE+P\n'
                           'bQ90dEHK07DWHuhoBWEriz80SXqzvoE734GMlyldolPIgPT2Aeny673t1kOU/rXlBKT/YO2C9C7TC5DeYb4svxZlfgXSv0L03aT8\n'
                           'cc+z+gqubtbXkPOOvoyrkG7dg35D/3LuCdigeLbavIG9uRWjwMj/7pPfIO3/XUzes03/niWe2CCfG2/Tryv5pp7wA/0ZrPyhPokZ\n'
                           '42PdbvPEXY/Tr+aTJYy9zfqvkHYcUULWCnMH8s6oC8wTPbORNwSt+Mq0mzWIZQ3kNzZ+b4mS3zxF+pDeaF0CjX+ztkGj8GPdbb6E\n'
                           'a09Sl4Ge8LS+YJRfotmm5LvEQimxiyV2ocRN+b6hWst2NaP3pV2TB2p02XhVfr0FNNE/siDtO3O09JepBPcjElmOY556Cp7iDfsL\n'
                           'N0BiMrztDOf6RNZkzgbFu36wPIG7rpqNvMsbd33Eu6bwrkpqfUp3m9pw5YKhnisKzlKWjbIismzF7Nf/f+uQNYisjWxcG7lg5h4H\n'
                           'ebI2Gqum4AjD3JyM8xlKfqlHZuJYzMDzVYJaoGpVDtdJszmbzsVaqX+19DiufYGjUlVhBpLjE3VWXVF3DVYcLji8eQQaIg2JhixD\n'
                           'EY8awyrDE4athpfNVwzbDbt57DM0G04YzhkuG7oMd41WHi5Gf2OMMQNHgbHK2GDcYHzB+Kpxh3GfsRnHCeNFY4fxJ5Pd5GryNS0z\n'
                           'hZviTXmmMqSeMG02vWB61bTD9JapyXTCdNHUYfrJbDe7mn3N4eYYc7I5x1xqXmJeb37BvN38tvmo+az5ijIZUo1NxpfQVyZDnukZ\n'
                           'FWjIRyrYtF05GEphuzwZUYZZpl2worw3MoM9sJi5M01/b4g0PY/Un4xNhk2mTqT+DtIOmETuUqSaTBeQesz0jCFG9VCOyJV15RhK\n'
                           'eAt3vGE6gNSrSN01vQX/+cDYpBxM4mvpHM2foVYO6gDOs3j+b6bt6O4mpNp5p8wyyyitATLSTEtw5RBSbyHmmwzbTX9vPGNsQeqf\n'
                           'UZ8nTHlIvUmJslvwZrlnUauj6GO5p9H0hJK8PSi31bgXqRmixSBzVgbvToCcYyYzUjVIlRj7kHoFqX1Gaf8bkP0WpCtVyrufkBbT\n'
                           'cqm0XK7kGkcb30dclbsCeddvUF9349tILRBtxp244skrU2AsB6PE16k8n2G8g3PZMUTyvNSUgHP5JbCxPE823lKRMg4NkcY7xt2G\n'
                           'Tvbwj/B50ZbDe1Jw3cFwCOfTeO5t+El1K2nrCGoTC/jwyljRZpBfDXLleRy1Sf858NzfeMuYZ1yPlBPuXG7YKL5jVLBMLHrhj8Z3\n'
                           'MIJE70T23L9Tuh/Oo3j+F0pHjFDjeb5bpBuk55P74zja4mCUnVw0z//T+DnOZUU/mue7jHcwvpyQ2mv83NBg6EJqD7QfNxxE6ojx\n'
                           'iCHYIN/+/QOsHa/EurOlBgZ55hjK+leKJdR+nIfzPIjXpf0jeD5Zaqik/cN4nsMaSvttPJ+IGoYYpP1+uLNMSftdcfmEAe03TKL0\n'
                           'Etw9kvX9CVdCDH5IfYdUvgF7C0MMUm8bHJBKoy75TCOIsheILiXPGbwGeg3WMEjMn8DzCbxfPGsSPauIuW9KC2Rtpnx5buD5bpwn\n'
                           '8dz5fqkYlopn7jCRreS5QgrPLSwlzwGCef6/xStZKoKlxnHGcOFuSSLvMO5DPRAdDaLTYDMM4TtTUlvp72j2lsiUKD6rv7d5LjKn\n'
                           'U+ao/tFtbKRMpeJ4bkf5SPz3P1hDubuQd6fx6j6TGvBsM8//w/T0wF0JvKtsg/q/NtHOPwAAAHicdVRbS1RRFP72OdNxHM1bM2WW\n'
                           'NUoPERER0Y0eMi2CxiZkqAwKhrGimCZRg1K0m92v2NWw9CEEw8qyX9BTT75nVnaF7hJE9+zba86cccrYnHX23mvttb699rcWFAAP\n'
                           '7qkYzLLlgRC8kd01UXij4boY8hGjdi7cJeuX+dFcWhLyY1VpBWXzypL1lOXBgB/bKoLllCGtbQ5VrKQEhofpFVAw4MIYWEjnOgOZ\n'
                           'osmwNaZo3Ck6T4ru/6fSHN3YcDhah9URLddFwrWbsDES2V6NKpGxzTXhCOqjW7eEsTe6IxLFIZEndtRUxdBSHdu5HZdrd1bXoqNO\n'
                           'zzsZxZBI+ssVmU2po+qYkPvoWbro4qhybGxamuIhE1myGicyfisvfJipylSL6lQDasgIGNuMu8Z944NpmUvNY2a32WcOufJdF1w9\n'
                           'Y6bbCNz0dQplqEcDvxDlYZzASe6dxhk0ogl7sBf7sB8HmPeDOIQ2tOImbuE2buAOruAqOtCFfvThKZ7hOV7gJV7hIQbwCI/xBIP4\n'
                           'gq/4hu/4gZ/4hd8YZujXeIO3eIf3+ICPGMInfFbpqoBofESlsRVxKCziMBDkMLGBw0VMjczQfqKziKSV9m3EMJ4oOjCR+e1EAfF0\n'
                           'YZKgnEycdzCF6PrgJ8pX9Pqa8WYx4ifMw2eO+fiiFBYon/KhVPKr86KotZBHlk7BNMzAbOI4gvOUR3GB8hguUh7HJcpu9FC2o5en\n'
                           'LCdn7dxVjjeLqPXNgpwl9hbbL2ARv0Kl6CvljIuyUNaFzjrpKU00neLJJBdmYYmNO49fgdhawpgg1ui/UiqNFgrX5INtYdonWpwd\n'
                           'QzwvdBjqFq6ZWI21Kl3YR49KOXcwqMknP/OFnX4wkHhQYq3kbl6xVfa7up1ZYpW8l+hUguluYbYhb6D3dmE3ZYAItKxMOTlBkDcx\n'
                           '6zpXif2Z3PUQlUaRhbNEf50WLfLfQ70L5+w97b+Jr2ZJdXn44qac1/mJIx0rNpqRiaxNdjR6v5G1Ea/SIvI0mb0sRolXV4NEVNQv\n'
                           'EiYnUHrtvwsPhOVXJD9T//LRjV6pEG1HZjFNPs7c9tkCh0mZzJN+d52rOKMCI17rCIqJvVjYMof1bghv26ntEQ7roW+i2AfOyMoS\n'
                           'fMkXy0t5zTzHwvjHwrBXyXt4pFZ6RTeyOgysYFZG6zat0mHapcf0pXSVUTqIYNG4wZ7Qxmg3WfsZrPp+MvQpaz+XlQ5yJTXuYWbl\n'
                           'KOv5+IjO1ybdo0e6R39KZxutmxns1vH31x3JQ8wdjKu7ULZ0nhwiH2R03XkmSOeZKp3H/wdyRgyWAAAAeJx1y+lOwkAQAOAtR7kr\n'
                           'lG7b7Xa52gK1UFAoFrUC4q3xGfzha/CKPoMmRv1h1MRb49F1o//8Jjsz2ZkBHKCk8M3AL/qX/clymMM6DgPss8nJ6dn5xeXV9c3t\n'
                           '3f3D49Pzy+vb+8fnF+Ai0VicTyRT6Uw2J+QLogRVpGGdlKs1w7QaTdtpuZ1ur+/5wXh6cHh0PAM8R5Y8hvcxbjQw1dK6I2p7pTup\n'
                           'VmOM1p/w6z2jRg3qa44zpzJpJIoVUqA6CNmM50EbFYsik8FljJvzCzoliTAIAtsPMNE7y5JKCCnDivJH293aIajUpr1qKLKaShqm\n'
                           'kJN7tZIisBUhISt7EJqm6xpt17Hq0YiGuFwcbWqWtSoNp3JWytsKgUNPK7ETf1FRw2B0w1H+tzEYA9+2B8CVvgHjUUD5AAAAeJxj\n'
                           'YGRgZOBgYGJgYBBhYAWSKgxM5ekZJYxAZmZJYg4jSJ6LQYpBjcGIwY6BGSjMxMjKOAFI7QGyQcoYGNkYv8DZ7EwRcDYHVA2QBzaH\n'
                           'AQDyswf1eJxjYGRgYBBgYGJgZBBhYGHgKE/PKGGcwMAAwkx7gHJACUZGCJ+RCYi/ADEzUC4CSLNA1AAA2+kGfAAAeJylvAmUXOl1\n'
                           'Hvb2verVvu9L793oBhroBgYDzEoOSdFDSyJlaolkW7IoOXEsWz6WfaS4q3uGVORE8rHl40SOQllHtnIkUxITkYkUyqRsckiKHGKw\n'
                           'DJZeq6qrq2vfq169PfdVdwMNYORjnzwcYOr/q977773/vd/97v//bxAUQRAU/iDYJ9AofEaw74d/7MgLyGvIx5FPIT+OfAb5OeTr\n'
                           'qB29hr6C/gP036NltI2OMRTjsNewLewdrIr1MBUncBt+Hf8s/vu4SawTLxN/l/hHxCbxT4lfJ94jHpFz5M+Qv0c2qZvUL1L/hnpE\n'
                           'Fak6NaB0epX+RfprDMpwzCzzGebvMr/AbDCfY36N+VeMwt5g/3v2H7LvcAS3yl3nXuO+j/tB7vNcnb/Ov8b/Pf4f81/k/4T/c/7b\n'
                           '/G2BFH5C+Oc22vYjtr9p+59t/9L2m7Z/a/uCrWir2W/a/5m9IMbFHxZ/y+FyXHf8muNfOT7v+F3HHzok5w87f985diEuxvVp1zfd\n'
                           'afd/495yf9ldchueNc/bnn/nyXunvR/1/pr3vnfPO/CqPsyX9S34Lvqu+l7yfdj3A74f9f2U7+/4ftn3Z37Cn3z8Z9X/Cf+n/X/T\n'
                           '/7P+z/l/x98MXAncCHwq8PnAtwL3AvlAOdAKDAJqkAjagsvBteCrwTeDPxL868H/Nvi54G8Hi6FUaDl0I/R66OOh/yH0y6HfCX0h\n'
                           '9I3QXqgZ0sNM2Bn++fB3wvnIX4n8dtQX3Yj+dvQPol+OfjV6K+aI/VLsc7FfjX09jsffiOfidxLRRCYxn7iY+NnEzyV+IfH5xO8n\n'
                           '/p/Ef0rcSewmaolxkkraknPJteRLyQ8nfyPlSPlSkVQqNZ9aSd1MfSj1ZuqTqX+T+lrqTqqU6qe96YvpF9M/lv7F9K+mfyv9B+nb\n'
                           '6U7GlclmLmWuZV7OvJF5M/OpzI9lfjLztzP/OLOZ+fxLyAaKMIgbfGiDmZ5GLg97F5Hp3BaeTu/tbU2++wR8l57PpjLT8Vi9VTos\n'
                           'lzreuaWpbCaJkQyNowYj2sjUkWnmkEyONP3RVCqZ45MJvzvUH65cz2YzOXsmnUkEze2jR+94vX/x3t7WyagUeC+KYqieQY2ne9zP\n'
                           '9VDP9YSe6yGf62Ef9/ympeFN1EQoLl8utjq93u3bt+7tOxLpUDjyRqx6611Zuv/g3m5dEkOxWDRSuPvdd99t1vcPHj7KF/abqOgL\n'
                           'prJZfmYqky8USl25j1RyG0wymZ1f2ts/OMhlms1qqVg8LPVR3G6PrEzTdKvVaLRbrVZ7aSmTmZ7OxoLBnD8Wc9v8vV63p2NOMBTi\n'
                           'dP7hH37xz99958TWvwJS3rxw8cbV9esffvPNVy+url5cWlD1ZlvTFFXTjL6islOJ7MUr166tr19bnFpOjCUJdWcvX7tyZf3iVNqL\n'
                           'q6qGczFkJrchoOPhGKVwYjDATWNzOZnkhuO7d/f3QVwENSuVam1mJhaLJ5LJTEIw25X9/XKzznEcS5vyuHZwcDpLb4JM01r9KJ8v\n'
                           'jMfb9zso5kivXLwUxTVJRkUW0zVFGg4GA0nRECKXC5A8b5q63js6Oioe9ii7PxjwBzNOBt2kULgMw3xr8lzamhGsAfe8PWn/KLQX\n'
                           'V1+6sRyPBIPhkGeiti7Lqmr0FHX1lZfX11944dq1pcWLS5HBo90SjjhzOar+8EFTxvDNeDLBj/Xv3s1P1CsedgxjaSmVymTS6bSn\n'
                           'd69xps1PWaMu47Hwf+VIeNnnq/7XDDcZ7W/DaKuivdWqd9TFF29eWbv6t65T9arX0+93xszatWtXryK9arXKMorWgEkey4qidccK\n'
                           'GGUjdc6jbE88qtnqrKxMT8NAlj/x5+V46ynfv008Gw3Hz/VsP9fTetwzkT0RN02DEFdffnltbf37lzCQ3d3rNxtDcmoi/aXLl+dn\n'
                           'QfaW+kT24HnZTZUkXZmQrh8dlY/L8E9lcRHAK5VMfpDsP2/lMrXfGw0Hw7Est2u1Si03W9w7HJiImAKvS1Bqv1ne39s7yBfe39kj\n'
                           'CdHrFHieQ3CeERA8lyN4kcTQLQwjyNy0pg0r+Xz+oNTDuEA8Hg87mE63C0KUabp8pHmClGEYOka8daLxL8HoL6aS87OJRDqdTCYW\n'
                           'MqnD0vsPSkelia5rr12/djJNlqvooOrV9VdeWlu7Cn5+WCo/yheRaG6DPzhoqyNLyTTgoG2iY7V21n5K55wNfqtJNttTNngRpIhe\n'
                           'XX/9lbXzo4KBZeVkVOTSZJSOIX/gU5/2AuzSc0j6XA//XE/8cc8PgjSzb775wz/yyU9+6lOvL0/5KRQn3YnFy5cvX7ywtDS/lA0F\n'
                           'IIgi6czMxVXkr+Q26IP91rjOMfhmSIxnll999dWrS/OZRCyRiCdtrV63acl4cGrxCd6daveUTdcvoTRrGLJhRiPLNz/08Tc/9Mr1\n'
                           'lWQ4mUoYiKai3kAyu7Jy5cQ++PVryAKY5FnTgoFE8d0Hpf393V1oF6ojBKN8kcSVVTCZE6U5otc4LpePj0/NeCrTyyBTHCChowMk\n'
                           'aKrekdRrVz/06gkmkCiOp1OTeX52uCGDnwTmTDJ5Mgeft7RrJdMhp8vtCQRnZmdmpy/OzmCEZpBUH65hpd27lMoE3S63XRS0evWV\n'
                           'l1595eaNK1dWLixeW1kejLoDlVMNCEHD7M8jl3MbL5s/Z/6s7Vf/7J13vnPre9PAA06mP+kSIo8OyoDt+znO5/RGIpl4JunCcvzB\n'
                           'XmU4fHE1OfkhkUx4afRl85+Yv0j85re3t790IudnQM6LZYc3lkpns8l0amk6Iym9oYGo1tidkRw3kGG9dnR0fFzdPSw7HbGwzcYj\n'
                           'XE5Av/wHv/P5zwf9gVM5Uk7HbLVWm5iEf/nm933609+9fTBpkRMDoc9k/hH3lJ/JgML9TrNaabQrR/W+pEj9flN2Tl1auZDxYuP6\n'
                           'nf/wx1/+k3feP0LKgPzaoN1sj7TNMM65/ayhI6XD4y5qc/qD4XDYx0qNkdQ+ema8u+VnPb36XM/ucz2dxz1/B6S8JO0US83hWB0P\n'
                           'BsqgctQTEGPYbdWqzc7QQMn7u5WW4pq+dHE5JDfufvVL//ef3ip4xRyIzB4bDCd6LFk3OZKL2MbD5kSDoCrd6DSOTuQPXzuRvvze\n'
                           't7yB8DPyHzyW5H+1fEtTx6PRcDjSCBNDbbZ6vdaW51+4cfnK2t9YJ2oVj7Pba0uUY/7y1avra3r7uFJhKJxEZB1VZYBrnUNVxXfp\n'
                           '0qUsD9C5wQGfYyiSwBAT+8/wmXZ3fj6ZnJ6ZsvKP2zCT8VhcGlR2C6XiwcHIG52a3nqM5etXl5dX5qZj8fW/9uEbEzhbXb+6snwu\n'
                           '4nuyIiyuvwLp5erKfDbNdrvdvhlF0rkNN2p0C/lKbwwaDpcWJzkj8QyAOs1CoYcTPr/P5xMx1ZDqhVOL/QKMfu1ZZHnjhfWrL760\n'
                           '9sLLL6wvXXjjMz/0ytr6+voEYa+ura5kTQg0OvPK5ZUrVqg9PdLsQd6ymayYw4PtYhc+j2V/JmH5PRIOB4MBsOqw/Aiu7a0n2eSG\n'
                           'ohvqsNfuaWIkEg25OHTY6fTb5d0HOwfleq18VCjW+iN53B+0ZNf06spyduLmX/3jL//pN++XgWLmXJab93HRbbPZBNEDCJhKbZIY\n'
                           'ZowldTNM8BN3Qg72Dzvg+oFIIpEIcuD6w3r+ZBb+teUnl+Yuv/bSzctrH3nltY+9+ZErL7x4eWEOo+0OjvclE8svTnB0/ZWPvv7a\n'
                           'uUQDE8NOr1oTs36JX5qbD/McjyFeZD234cQYNb97cFTqjdodNRGMQOy7lE5bU/IPHj588GDpAzN8zmnk8zBZmqYqY3nUUcaNUxl/\n'
                           'zvIUjzsY9OlEPJMOe5yEPJYMzoP3O53OyOQdLjcnTGVpVEWEeCaTjSWXlxbm5hfmU34kBZSTpkzT4wnG4IqISPfgzndu7dZ6kmFu\n'
                           '+nUcRQcDDTwpLyGMwyE4RIG3sfhbT7De5RyOmk01MTsL6D0zn0kdVw+K9fpRLOP1yTIi5Dbs3W7jqFAoPqYuXDLBSXqhWKh2uydP\n'
                           '+lsWhtq4UIDnBV7r9FBdkZUxOImstobS2uWXb6xeunjxxqvz1LB6VAIuXSw9PMgjPBQRE2Ts7e00NjmKbN95/35pguPeg/1O78Gf\n'
                           '/+kdyeN2qqX8WXp/GhH6/HM1z3M92nM9jsc9Fh9eikWmUgmxs30nzy4pfV1HDBMjXn3lEzdffGE1nc2kp1IikH2ToFidopFsboM4\n'
                           'yG/f/8NXzZ82V82s+Qb770mSbZeBaR3kvPmSbFKeF9bWVl68hN375ru7hYODM1byOcsbe72xYmgGiq9d/uhLLy7NRv0+TyAxNaVe\n'
                           'W15IhIJBrwdtHBbyxXKjU253acrucriCc03VxClW9PkXUMSRo0n+dLzUwWEfpZxT2Wzq8vd/5mcMg3alFxeXL67id9/5i3fv5Sc/\n'
                           'chwUihWJIcnCvb1CIX9YJE88759YMer1EzSr2qiBMex3EZyE3PuR7/tQVuR77UFrrAT9ifmlmRc+/OFXrl6fncp0+4N+q+aMR5Ze\n'
                           'WLu2vIQs5zZsyZjHM3r4sP5gbzKacFDY3m0t2+m8pTk08z1E9omOQCIJkSIkU9FQZHs4cFm+dGKXfwRyvNDuFo96/W652xsOgZTO\n'
                           'zV5bn81mI0GvP+j12USfzRgOZVXR+5oh2iPzKwsrKxcuLCxfWphDAlDuTVyy2CscTmQIHhTAYhovOBlNUVo9YnTw3u1HB6cC7TWG\n'
                           '1TNnfpovSoEzz7gMMgV148+/9a1vRpM+32iEmp/4q69cV7t7e+AhUm6Djd6HoSqNoaLk2Ievf2gpFfTzLHvyvH9g4a+hmQzPMRRF\n'
                           'seN+qQiBL4/6arPZLB0UjruypshQN451c8xGp2ZnZ5N2dnz88PbdvQaC5nIOQ3PHAnbBPg/5JigKJLbJDNDuu1/60r2+ueljrbUH\n'
                           'pFjsmEiPXVxczPiIbqVU3HqqtkRPa8uTduyZduVxm4T25jPf9p5pM4/bf2Z5ceewPMBxvPawHghEHFIVTCHJ8qA9wnAMI/WRrMn9\n'
                           'VrPVajaqfTKwNDs3NzcbFRArgxAkxtFRQm30yDConUo6lHqzIWlCKBI1YPLKPaSTy7l5F9XaeVhRDN0DNwd4F4ubOcJUGx00F3YG\n'
                           'o0G305tdTrn6uzvbPQwZy/08ZEMFIzajbheLQN5UuFA6MzXnwSn5IF/DQ/GoTWkU9p/4/k2o/2Px1PTc3Ew2LAK8MpBm7A63282q\n'
                           'o16rUT0uV6r1o0ajpVBkR+YC6dnZbNBB9st7j7Z39hEMWIPZ2N4z0q//+I+vi1ukociqbm5mUIIa7HzrT774f9x6+PDRI103UeTu\n'
                           'vbLuCDiD8TigdECkxrdP5PhrIMe8auA0TSvdYwv6dnbbCulLTmXTEcGQ2k2oSXVFksBXRrKCKLlcDEX1Ya1aHWmaiTQLhUKpMcZc\n'
                           '2cX5uYTPy+FGjkQRizOfYuXJ/O3DnSfz9y8tzXFTHo1GnWolX84X9h7ef3jn0aPd6qAvCILTaQczgDnqVRyCAtFJRVEGbSDjiFsY\n'
                           'ATQd7JWPuMaA9CZnZmYyCJvbxE0Uso2AYoK8e6ZxzlEuMARpc3ueeHB4gI7f+8pXdmVkYcGnDoadUqFYLO49elTqYgsn9vj7VjZ8\n'
                           '0G12MJfLFc0m3YIOBKhWOBqq3Vpt5+7uwbe+8vV7B512aZvU7NlsVhDxfhWiPt/BESrHDrZLUBzvon5xc1Y1hd5RU9WNMdo9uPUf\n'
                           '/+Lgzp37u5jS6ZdKuxU6FIlE+PatP/qdL3y3dDL2D8HYcwbFMQwjhlLZ7HTchg7bdQzTNJwC+w+GMmqLTU/PMFDLNxDZ4idAz8aq\n'
                           'piJ+cNKoy8lqCtCyATYeyEg+36ID4SBMYv58XN6CG89HFvpM+zvPtA8ft/8nC69tXsjzQQdDaiYqiL741PxCPDw/m4n6vX4BVZmw\n'
                           'm+M4eyCeWZzNBOlxv12ttwfjMUJoCsojkdyGw+zUynvvv39/r5DfPyjkC60cXize/vXXzE+YPpM1M+ZPob+7v2kTPIE0KJUIAatS\n'
                           'vviq+SETMR3mx/Ffv10s5jCCPKtmftXyJw86UgmSpO3BFEz3/FTUR7YO9naKx9V6dzQeYyZMYr/f6zd1m+h0uz2eWEKgpOr+wwf7\n'
                           '5ToSyFKABNNhiKhciBSgXoxDOxbweCLxeNyh9hpf/dKXbneMTXLQHIzB1cKG5om67aGoiICELrRtsfViz5T2u+65U7n+F0uubvXw\n'
                           '8LBoZaJCta/x/uTU1NT0NPArSRp2G8elYrlSqdTHGBoKhyORWDqTikWcLIVRdrvd4XQ6eSdpthosg2tDSzgX53Q72VG5mr979+7D\n'
                           'Qpd0e82cw+7xLczbDv/0j3739sMT3+e12s5+27v6kTfemOU3RaWi+uL+IBgmFXQIFPZMZHpO5/cHrCrQnwR7J7MgZ9LnRIxAwCNg\n'
                           'Wh+CddADOtjVULdX1TDODXflHMpAGfaxcPwkxESO2HQIbgIl1Erj/fffPziGoDXOrzcePx7rJ6G98l86ls/vDwje6MxfMmbwuTGR\n'
                           'WqFQM2na2EKe8mTPU569/0xbfaZdRjKn7R+H9gVbMBSOhGCiAm6nS9cA/WiHK+R3uyipWYXqrlJrNDsaYhcHIw3n4N4cM+hV3n3n\n'
                           'ewctZTPm9HiiQObCvmAwyHYffONr3757dFy7/+DhYX0ISfjESl+YMLTGcbmtiy6vP5JOpzOZQb/X67Xr1ePqcbPdOW42OzrHplKJ\n'
                           'WCSZzabDbsZEaYg5JxQpHo/Ak15t1Gm2WQaRfCh4H6AzzjsQI5cTFOP4qN7qdXTc7kBzLrvXT+3+8b/+3/7o9x7niRw7LN/92t7a\n'
                           'T//0NXEzQDIYzRIoikoMF5qdX1i+OBWzIW63kCNH9WYb95zgyg+D1AvRaDKTiYcjsWQymfKIhuZzizyuY73+oNduVI5LlXrzqFFv\n'
                           'KgQOZt5wKzqO/MW/+z+3aY/3xC8Z1Nx04mLI3n33//ri7333TKJTX81blhk0yuXy4f7Ozs5+uS2zHqvgSiYn9mlVSkfluow7wwCc\n'
                           '4FGKbNH/8bDbAT43HGF0EKJ7GVQhZFOwi16/18bygrWghPMuB62rmklB8nF4PB4vg3VaLEOY47OQc3HSScjt1jUxEKLAdDOzS3Gq\n'
                           'VqxA505lzFlx6IU4DCa9wwffeVitHD/2xU3GGQ+lX5tEIsNxpnv29den2E2HMfjgqJysWzVKABn721ZBW2yMaG9yGmB/BhgcMBh5\n'
                           '1OsNIEgknAlFUOA7GCkbAGu+gE/ATc20crnIgTI2RKkeowi4A6I+o8h5mUNTMSR/e6f2lMzemezSRz/+8SXbBwn6VMyopzHyUWhn\n'
                           'ZBUhCAI1DH0MZgdKRocy2al0VCSlw4d37tx5/6BpUQjC1DUgKjiYH8u5Dg+rQwMTvOFINCDixqhRLj0Vt99+zB3Oxny6/Y1n2nuP\n'
                           '238d2st9jqZOhEIwpN7onAg2aJddDp7WLEvvF2TC6Q8EvfbDcgduphmwr2xJSOuI2+FgcWzLz9wBhD6RsLd7WKwMDX7ucrNyeD63\n'
                           'Hj0e+bcmO14sR5IkxfviyahLQNuHB+CRksHyuGGOBypFqBYD19SOThF2kcIciemZ2ZmUT8C6x8CrDg7tXYLwplPTXhloTwfpwyxK\n'
                           'rXYLUpqEB6fnFpIuF2T8TVKWVLXd31yw7ImYCGpnGJcNeWzXcDge8/EC2i3lD9uE1x/2c0pt73yeAoDpDgdjqdtoNGpj3e6QIEWN\n'
                           '1RYEDMOzoARGcKIowhRBjb50YenChfWLF/2i0S7twXXU42UhOr+wuLAwnbR2T9zptMfoOkJsp1l/4lR00B688dprGWaTIGmcxDdj\n'
                           'hhFamAGISyOJRBYyqYdv3Lt3ryVOg8uEIomtc6tt0XgSUgVQ5amwHUdJG9Azp8PtjWQXL1xYvLC8funSiQ79brtescC4VK83ZZJo\n'
                           'je3JpUvLF/iok5bqRSBnBYQB4iy19uqhj/3Ij14R0U0SNVVZ0TcZQ59bnrXkyU2l016zVy3s3v7G1+4+ZtH33u84Z6fEALDoRDIi\n'
                           'YsM751hju68QdrsrAF4SicVn0+nDw0qt3qzmd/b2ygNFHg6GwOa6ujMxMzO94Galyu79e3sla9vOZqhy24yszF44GT2TTscvfCz0\n'
                           '9d/4ja9DhYVSDKnraL5Q6ctjc2FhIc5LZSDCJ2P/dzD2FclaphvLo8FwNBr2nwDDGFiE1+t28piCAa3U+u3j2pA+pSHWTHkmABAx\n'
                           'Cvn+sHduqgL+KPwmzG2Ko1Z5e3s7X8of9Ul/NH6aqTatOeEwFYgMLrgtHE4nwiIJSKzSgtIFaYYaxbhCoZCD1LrdbqdV75K2AHBH\n'
                           'j28mG4N+t4AgrlwujDOsy+rmOJ73R6NRpzY43t8pNbrSUNmMGBCoQK6bQ5jZJmDicV8xOR7FKZohz3LDjiVLxMPzvMU7l+amQ0E3\n'
                           'pB7I0JoioaQ8ZsMhaiA7gdPNLy1PAa2SGwpiCe1jULnXbrcVnFsMwBXyuygCEke39vA+DFZXeaeDgTDFg4FIchrun51bvLCykEC8\n'
                           'uZwPCGoKehKhKDwpm/Wh2rB9bHFTb1jc9Nj8omJAIYaoGu70OZ0uOwi8ufK8tqPacb15XKgOEV60MwbaBtC/895+t1AcsCJm6Cf2\n'
                           '/piFrpkUooOlUxNakEllMomrq16b3h8CxR31NYwWaCSeQ7ico1A4bo6YQGwGavOluSk/t0nbUgszAaVQyKEEt/V4V/4mjmqg8BAm\n'
                           'rqNjTjcUyJTNmQTam8yAA2QjbkaqHkDG3dmmGZZlGYYXRRuYmjXGx0emYdpNUyNgtluV2lA3ERIYGsYHyHqxVnniTq5RpzVExIAn\n'
                           'DvJkA8yo2UBz3l6jVt4+ROIXsr5ACKj+aZVGn1RpO+PzeaYITz6P8Z5n2vvPtEeP25NVL6Nb7QuJC9evhKHyHI4kYJi9XtfAna6x\n'
                           'bNKiO56xqKi1G5+Kev0BD62NKqUuCWA6rtXrLQnK0FwOi3z4516CZ//8R2KbF3F7RFB7zWrl/v37+WpvCOUQYg4b9WprZGIMBJ0v\n'
                           'sfqJn/ihRf3+7QcPHz4sNDrKW0/WL5TmcZePLa0tetBOH0UximEwSOng5P1+13g8D9G0xaasyU4EvUEH2rH43LHL5Yg6HG4/BJFf\n'
                           'YAU7ow6PD9s4FN1SrVZrDqwMC7L+PUvWX3gzuUmIDrU92HRQIUHrN8/Pi1tqNVsK63X7Az6fb+H1H/jQTMSVi/RNXbQZEiYC8c5e\n'
                           '+8EnWuTrrdNZmWQNNwf5we4PTM1GlFprZOUylCKq9YEpuAKxSFBkcalROmyCUuW9wt5Ovs96KODNpjro2UWRsUkWULcHA4WwuSyG\n'
                           '6mddEXCE5aUbS+agXK8CWlclBMPQTXosmam5uJ3Y9A+bRxAit977zu0mO3dt2QrjSCDs47ZIufLgQUV++wQV/pkl4QsXZmZmLt/8\n'
                           '8F/9+Edef+nK4jTU1F67wyG6Ag66PUDExOzMwsVLSxevv3RzPSE6XUGPJxwPAJsOJqZWrly5Qr/00Y9+6pOvIxdyG1GDFgNAw7LT\n'
                           '8/MLGb/NTow7lUK+WCpjqI3Btrwky4YuXr9y5ZK7fPs/ffe9O2DmfGW4yWqjAQ81QyaIPsVqBvDQ8x7bedye5DseMQwUIRma43WI\n'
                           'TmvHywo/4LOQ54aoKQL/93qS/sxrn3wZwnVlDZDI43SjGI6hwWA4zIcjXiAaikpxFt8OizyDaWa/lM/v3Lvz3nu3bt361v0H23fu\n'
                           'Ptwv9jaTKCQLxOyX+/5FrzuTmQOEmQK+t5IAkFmYn0nF7ZuEriiKcYIcdywJTyp9XzQNGWlxOhFwMpihqYqqyQihy2LMF126+dJL\n'
                           'r764MhcMR0OO+fm5haUFCgcIvrCwsDQbn3VYZQtDAgUnHd7pWdHhi03PX7506dLl9WvXrl2ey3hcCwszCR8yk8sFJmg7N58I+iZ4\n'
                           'm4y7KbXXqReLmwiec9E8Phy3Cvn9mjTsVXf29svDHFMsOi/OAglWP6Aq3Xy+jjzNJn/wWDdQzYLPpWTASaOgmaJNVBsj7kDKqr/W\n'
                           'l5cvX79+/cULs0H/8uJcNh6M2MCtbRxDe6H8EkOxmYnCFy4uL84vZCMwweDhnokagWDIWthIhHi1U29UIW0g+iYOGUvPIb/9kvn3\n'
                           'hd/snC+MRBzmm26U9yqV+sH+3tFEu8jrV136WD6V2+IBUUPnXW6XaLPZHAJgtMfroFAD0LnbbPU0LOeFXDcyFHs8EY34PXajW6k2\n'
                           '+hYBWYEbrSpIt6aUJQgVQrY1qN//xjf2u/BRUXECqdUQTqZFp1skRq1GbevJHg5Kud1uOw0VEzinZGCOaDwedRHj+nH5qDJAqFyO\n'
                           '0yYMZSgpupmz1+vdfkuBocyRRsj1kyf9mLUXYsMURYb6LRNg1aP8gY23kaoyHgKFN6Sh3qhWNXcklbVqodnZiJVsUNGbo3uaCxzW\n'
                           'x+ccVPLiinX5XTxFUWMUgEOrVsesJ+h46/EaxxzQxjTgQtLLwzSNJ5zFybuiGeibSoY9ImNIoLSkU0gkZ233AQChm7ypw2WYSLFY\n'
                           'lzZpSrTSt4fdxIBVnmgwD8/2XF5bu7R64cr8LEmrwMYkpBdC5nMb1NqFk1MAdDJhR6ivfqf6ZPf/kmEQvMPhcIloD0lOXU+OC3nE\n'
                           'ABZy/ODdPFDP/Wof9QdDkXDIiVoMb6zoVjpymroyHmv6sNIlQZRMJhjMhQBbezV5IHeOCvl8R9f6va61jawAvT31k39h+be1+joa\n'
                           'ooLfOm0XDAZJpbmzvfPg3t0Hpf2j8uHezp27j7Z39moSEUxZ+yZQv1AKjCwrKsFDack5A6EgfBBZBM1tXkZxLhqL+wSeo0kP0Bs3\n'
                           'SmIKlOXdLnghz6s9bVSFgqapYag8lhog0RD49BZraBhOUJqCoifItw6yhQrFh+8BQOnI0CFwDAv321jm9rvfi4IjbYD5XIgyGCRz\n'
                           'Nq9vMPD5AaAQ3xe+4N56cm5qY9W0Q3VAEJzT7/fbaRpImCzjYiiVgiyfzIQofXAMpPKwJmEUhfQ6w4PtHevhwkEegoZlBdHGUuhm\n'
                           'FFi56fZ4BQxBUcQeSSaifjuFSt1ms9mo9TaR01z41oRhoCR4nN4t7O0f5IsHNYWPzwIwZhNeCCfWbrMxqC5b+R2SpKEQ4fmF+WxE\n'
                           'JOXi++/fe5hvI9b4CdPQpC4Qzw54nzzI5w9aVGQ6E7aDFdw+0fLCoKGOJVlD0KOjPuOOT2eBqflZU+lUz05bXAdpIrTa63YOdhpQ\n'
                           'fBR8kURCxlmas7t8wYDDqn5Eg+awwh4i77y7Xzg8KpVy9HETClI7f5ajNiydRrox7vV7nWrxCApVBQHSLUAV6PDHMqkQ0GhGk1r7\n'
                           'u9t5mFdPOBzi8UGj1dZ4bxp48rTfSug2FLMo8LDTVUBqc3NOHw/HOkb0uiZH4igSizrwznGlclCRMX886MC0FvhJHX7COE4lmViX\n'
                           '5exuv8/nAkaBaIDDGulMZ9JAhLMxamSdSNs9ahMsZUjjMcrZQvOrq6vL0wEb3i4cFKt9DEHY3AaD0nanQ+RpbHNFVzQMfIPCCRSh\n'
                           'oXZxq4cPdqrj0bBZ75k4ZuTzFQmhRC+Ehk3ptCql/Kk0hHXqu791GktZaDjanYNHBwf7gmEEQqFgiCK3Nk6DvELnCCvuT3f5JvcS\n'
                           'Z/dOWuZZy5q1MDgfR7tYunB4+OD+7u6eJDcYlqGZHc/+zha1djGdsc7zMhBgvDyJAdrlHgy+4nB95bx047NngtrIWx842qRlPNVS\n'
                           'zlp2aJDHRNS0TqVgFSRw+mzGiix89tPIT+Y+e74nuYZ839M9Nz+G/MRZzxz0uBW13YEasOkIgT1DPr/TAd5Oj8CJq0dHvRxtY62z\n'
                           'qcjodKSfsFZbDYTkBJtaKTSJaOzGvKAqTnEsD+rHkFMOq0PC4/Zax07MQavV6kiTlTqC4caVcq0uiYFAMBrxejUt51VlDUNU4MU6\n'
                           'w6CoUa/XR0/2pt6erNJInd4AJVw+r9cpemxav9FslsutlrV3oGMDaDXbKu3xBsJQVxIyqNIbo6TH7XbGAi6PV0QQOrfS68gKCvGh\n'
                           '9If1+tDKPSPFOoRbOrL2wiCfjEfVesO0CSADPFHG0C0WHfeH476OqP2T/LFsWX4k1ZutVs7u8PtDQZ/X5wXLeZFQjtZIsiuNZW8O\n'
                           '8qYk0ZTG3brFnVrMehdhQ6Ahh3AAT92uAqhMxGJekdvEOdEbO3n+BfiVj/BGQA2OlPtjoHw4ZbQ7PRURcrbpGT9UX8gYUcaaaWzi\n'
                           'hMd/epbImlWU17Y2EP10PA56cFVFzNyTPmsXdwvG/exjXfwDGcFxonx01BrpwEvVYRv4fhdpW0vRvVa73Rog4bDbzm7irN19dtpq\n'
                           'cqcyaNbqNYbl0HEPpmwgm2BSA2nBnZTdBdW0gBwdNXvSJi71mmfI9z9O6llFUjW1VR32j/d2d/JtjY1kkqlMKhl2UKoMYW8tZTnc\n'
                           'MJsRSJrxaNjr8dsRDpNlmRAgd+ExB1gjIcuKoo7aQwAIVe5XrORl0oQCyeuoXBlA2tp0UjbRLnC8YBPA7qJNV+QcI7rD1rKJW3jr\n'
                           'iUS8x+92uRLZYHh65eLqUtxF9WrNRr3R6huM2+dxQQnHkQDrI8jV3W6725MVCbETAvgjiNXp4F0TseUSkMZIknPyuoqQtGAdqHWj\n'
                           'skoznBsmVCBMfdOp9Lq9gVVEDqztkz5O0Tmm2zza3t4+ag4enzRAMBUZ5U4jYAraTlWHBIeamiJBWQwJChnmRGvtZNjrWNHVA9qm\n'
                           'nbcxSgmi0+fh/XaMwDGCZBhP3BEPiSJPYVDtSKapMzxDGkq/1Twsdgp1CcBfM3Rk1JDaLRBspIHr5G4Ar7IHOZ/XxtOINuq1232p\n'
                           'LZmarivDbre829itQL6UdaClw57UbbW7cB/N2Tx+LmiHiuVEozdAotSV2dnZeDwUcjjZaifg6EAaQGna6YzdWGb9yHRKRlK5hAMC\n'
                           'sVTC8Wq10zn5i+OlkmE44AuH9cXWOQTsij4D4XO4WkZc5/sHWlCAgN/AyupZv4Wzb7+NfKB9n8Ng7QxnJ1HFyOeiatKjnY8z6zRy\n'
                           'Qh7StnGftsnjcLjX83gxTBN98Nfbb0HW7Te9WxtkpUKSh4e/An9J+JyjKhXE6th6HJkoRW29/UQLHOmPQEjcVi7bzmsnS70h0ni+\n'
                           'X+D6Q5iy8/3nNbNZv1m7cvUa8ktAye/ePRl3AXq5wdBakxwBbx3mWIJ3A4/1O2g0B+zgV4TB4OjerUMkurIQEYTT51p3BTmWYxm4\n'
                           'OJY1wI3q5dLhcVsyjMldghBeWIkih7fulQaD07v+Idz1IssIbt/kOKIvADVxwue3FvWCkahftPHaWJH7kzdCWk1FHCui1mo2rCMi\n'
                           '1XqvP6YgxDaC+fz7d/O1TrszMCjD7CuUzUYjpic7NfWWn0Dl1pAJeExQhiAIufpo+7hVOhp87sn4BIkokjSS4BrVYaTJ4cnhoNsZ\n'
                           'GQjq9Lq8oRiEbSyecBtet+GIJ5IJkDKTioS8J+MnEvNLCZ/D6RAwFUNttALuj6CNnUfbb/k1g3ZxUqWBAv4DAaL901NBVyRkOxnf\n'
                           'eoeIDQRC87NzvQISzm3g3a4ofvbJdziOdnrd2WuT70Sx2/3sY9/IAeCdX2uzQ7p5+8npEGYM+VFGaXfQw3M2hrLHImGnD9AYo0Vv\n'
                           'cjoVDIR9nsjC3Gwcnm179LA6UHUUnsXgwFedULQ9eqYPt/rOZZINjEMCOfTRWd8kT33gqIj9uQFOHvY4fjDrfBrycOscukHV0tDs\n'
                           'dvLYMAsdlh0ipZyojAVOxgl2MBacLIZr53/fbjbk6oMHeeO4TAx3dztIISdSzGBE65okMANwQ504/b3Psqwqjbt0NOoEvkRLikA0\n'
                           'cMJ2/nuXVi73GIEHjkJL4lhqEWh760ncsM32/i6K97pIPvdPJ73sJEKJfhdw+GR2v2KhrkBpI8BjqJwkmmjvbO+Vh+BfgwGkjc5A\n'
                           '06Ckg2IQWILabdX6lGgjoYQcS5KKsTaOoYxeuG8542CokUJXZUSXy8NjSu3g0fb+MXKcu4lq0rDfxUU7TSLVe999v2kdHBMoDMNx\n'
                           '3FTV9v793abN7Z+/ejlN9iUDJwnUJGjIpqTosQukFtQ03TRNhKCpdrPV1xAxm81GHQYkkVNt/+0kdyC6NOiORh16POgMEYKHEjQG\n'
                           'dVAPaNWwaQrR+aWlpYury3NRCIzsxauXLywtxRwOvN+VgOCzqhMlcEKTVZ6jSJYwVM2ifgKMixkaCqqPDDT3oiF1yg8fbZe7XV0f\n'
                           'QD1VgVJ0jFtbogIkOJPjTc4DIGE3+gAtVRmzMrjHRyGKdZzmdMU9OfGFdmekaxpCMm9+PJkMhZFXcxukDKlMNd9GS0cnv7xr6cVQ\n'
                           '1lafM5CcX1pcXFiZ8VoLO9Xyvf/4H7793mFfU9VxrzmA/DySVQ3ykNGtFx++f//+vQd3djoqG4jORGNTS0szi0ECij3RZ3e53W6X\n'
                           'TW0fFvbztRFpCyTTU9mIA7Nes5nCaNYFMOIXeJbg/IlEIux1+4JBj52jUNVa3JaHrb5ibF7Tx6PmYaFQtbK6OqpOTDEAQ8tyuyWb\n'
                           'BInjlGBjIGiyMUhr/Xpp5/ajQm2EC67ISUz975N9HmA5go1naRqRpLHDMR5rDB+anp6JiZxAsx6R5xjSVAAYVZThBIdlW7ed53gb\n'
                           'FIsOh10QOJawlk9MHPJJ7uZ4csmKLI10fTzudhvHQOvrEiqIdpsgkog6rtebvdFYNTFr79EAKtJp1q0jUNYShMIBWZPA3UeDx/i/\n'
                           'P5Hz8dDnxHk88hNx1CaMbZ1LHyoqaqqohvMMTfHuBZfPzetgnFKlo7VaOoEHrCLD78vEI4rHSZqM3mg02oYY9/ksPZ6I9kTcJ5I9\n'
                           'Flcey3uHO4VapVKtWxuUvb4+PjooVGpz3XK1BzHb60nNgkl2jo+PSgQOdygKJA9IIkNp1Bo0ikcV5IybfGfCKFGDdTldQCoT8UQs\n'
                           'GQkHQxb1t5ZKSJbLXrq8ODM7PT09lQl6Xnn5Y6+8/MK19bXV9UsXozFPIACsNx21rtiionQBQtxOAlc0v1ewE2LQOk3vj4dDyFIu\n'
                           '0qL4frF4///9I1GAhIfjrRaG1dv7hTbQ1F6O67Y0gAbBaefZXLbXYykaRa2ftdtAsZrf/db7FeCO3W6rQ1BdxeKjnU7O1um04XLw\n'
                           'cCeBd0587AVrxcLEOJDe1NVRv98f6zrB8oBg6qAHxZ2eywV0RepDSu1bK4hIrdYdjq2KQFNO1yEnLCWA4LPIbA5vKX7yqbV2D/Li\n'
                           'aUabYKvXW68Dm/ncE4wW7UfHor18jAwgO/b7kBCRMz4yeZfBpBxuqBlCHp6kKRxFMAIznJFgwOd32ezNZu24Uj48ePeRMpY13YAy\n'
                           'Y9SwDgQdNyzZw4oyaFQkD+RJv9dGoFq/Xq1UyoqKEKaSC8kGiWhKeb9Urfc1lLR7/eFAyAuJfqCcSvCeNedqv16pHhcP9ksNaSip\n'
                           'qioDn+kc1WHsZnX/ew9li2JrslUiW2fKKvWBhgvg7x4vsC0c0aes05qGzAMVsnGc3ZMMEiZQfqDliMFOllZEUYDyL5e7SYludnC4\n'
                           'n98rluqDsUbwNpfdyUntMdM93Dms1DpjHeUcLr/X55JrLQmiS2rVZKif/S6oP/VxslOrHJcP29S4qwhOr89h4wltPKiXinsH+4cD\n'
                           '1i1Sp7yRn6wXcKR1sAs5ZatPr1T8DWstgKYYwG5z1DiEK18YIHx4an5uJunEtUFvwNEMS23v1QEURu3DR7sIlQOQnDt/SNVa7KuP\n'
                           'MdfUhcWFuBMCmYDqlXHwptptdOSz2Jq8M+PqdeFB/XYHpMYNud9t8AILKYex8dVWSzJI3mYOq4X9/f0C1IGkKwSMLuJlgZhe6Qsc\n'
                           '1DHDfp938ABbvIPrdCAP4gwr9Ft9mLJ+Kxr12+GpHet4x3FHNnC7P3puxe0Gy7Jur1vTw+mox65NEg8CiV0CtDRwYn4u47PbZ2cF\n'
                           'Sjf5oHVuOOibnp5buLC0OL+wvAyuHzJxymYniGDQelXFwxjN/YcPdg4bnZFm5uIEIUF6k+VardcqHR42VYT1h/3BUMDj4BgaN08l\n'
                           '+RmLRzkxbPOC3zlQEM7ry65duxi5sra2di29fjnisIcii9NhKMNtDKnjKG6owBII1jryhpE0nQtD2qwUi8VCC8cbjT4pCMMhGgqF\n'
                           'kmmRRjd562yQIGiNBoaj53e8DDCRpkEJK8nNNtTChmB3BqLhEK/3K6XSUa0BNM4RzmanYtZSbNQjiLG5xSmfSMlKq15jBQZRdEqw\n'
                           '+0OeycuoIm9V+W6t3xNFRqoNjM15FNH6hUK+AgBDMirMwX7huE+I4hiKG1MMwlSmrDW2bCoed22S8hjy0+n5Revs681q7aBQq1N0\n'
                           's0lQdw8qQPElzcikrmdioaDf2gJxjY4BooYDqTkas7Q3M3fpxsuibXpGtE/PZGcyxHI2bdWOrmTCrRxXKFpRgsFe/uSdAfagODbB\n'
                           'ejbazLF3vvr4fQG39b4A7gkGFYWCum5gO/e25Aes4+FPtVpnrckbMmqjUa1WEWX/uGkijtRUhEql0umMPZNk1DFB+Z2EBSGDbrVt\n'
                           'QVqr2WoPtk5mNAS1+eMJ7WAfOKGDkwn9S9cb9bPWEtB7r7XigKHgPCf/AQeyGl4q5UdYEjily+NxsdTkg3tmw1NGQua49ODWfWAn\n'
                           'yzMhFmHC0+fq0woTVZFkDtcq5Nl6pcOqelE0B8VOv7+Fs2yz+bknrBsGtF45mHSf4I4HemmOHYxsgqxs0RTV741G3NkKG3/6NLgH\n'
                           'lTsnPuGy7oC6ylo7MbfQSGQLLZ2dXLO+2yAJwkC/qW9RNn7YD6KVc99RqK7jyDVii+oPeduxeSa1VY+9vYG4T2RKIIhoR1DCepXY\n'
                           'ekHE+rthA7JrWD2W4RDTXrSu4OlVLD7Rntzf1xEc2yLHrZbLOT4dwcqA2C195XMbyPYvn6sBydMacHIqxC6hYcgOgISqbhomZlUB\n'
                           'iNI+LhYO8kc9DeU9UMdH/bxdYGkGCKsgiNZxLJedlLsdcBsB4cVgcnpmdi4bhGTKmT6kAjBmvdoGGKUpyng08gBXc/KM2oA4LBQr\n'
                           'zR7Ce3IJlCBJBggnQ1rvQsbjybjfQ0kN69V7iFreFz+xTBGk5EUZj2CIbsGGCQUMkBQoStRutXRYKB73DdzmDYWjsYDNYbd2dXib\n'
                           '3QYiOj0eB630uu3OEBWc4fTs3PzCdDgU8CYhgj0+qKGjkXAsFoJgUBXF5H3h7OKl1ctXVrJQpJ5TxNgM6v9/9PgvUfX5lZa/7DNz\n'
                           '4p9vWc75/LcTjzNxXEfe0Z71xklsoltPP2fLcsHnn/NrE5yWBqypW1nJxE0dARpGYqbUnHAOnXYBYfbYSdSw3r8D1zJQmqYpAlPa\n'
                           'tVq1MTQYN+n3+31OZiuj2GwqSpEoxlImYr0zYupaOh2gEfl4Z2enqhiEM5LeYlGGNEz4VjdyjlTKT5lj60BaRdZxRzh14g2r1prx\n'
                           'XBpQOLN0+cZLL18RGdPQWHconZ0Kbfk7nTHCAVw5ebNz/vOphiFrncqGUabO+qdms9ktrtdr9Egx6GRF+vxvPAjPOJIL66uzC/Ab\n'
                           'WmRdQZHs1bqnv5kgyM7O7u6t7WJri37mDLrFcjG3g9r0kqI3mJqZmU4GfE7gNXaPxSHCW2FZRlibKwyJO+q1M4YcDIqCHQLP4RRD\n'
                           'T3YIvCFr5YXCTFQbD11OxiLKTl9oy9vEBIhBv/X/FImLKFi/A2B/ttIgTHgw6nFv4R2v96z3CvQGUAQqU6CtQFRIBjLfVCoBOTbq\n'
                           'JLYCTcxUpeGw22512hhmlbiQ5VUoeE7vn9gd8q5pMKI3Eov7Qh6bwHsi1hGH9BakxFB8anV1dWE25X7yOek+b1OUsuEqKabms+4t\n'
                           'Dtgj6ojMZUOx+FNzg6gS4gqnA4ITfgOxmZ2LiIiOnsdTURh2UVdwi4LCKD47e3Z2dLKv5nWSUDSwLl94anFhPh30ODmO84cCSSjp\n'
                           't8DeMxevvvjaG2+88crahflMau3K8srCyqXVC2uX18/pGYglA34Et7ls1uIkxjGpRMjnBxSMbeW8HONPJxPxzPzy8vLKpamIC+ox\n'
                           'njyNmmtwd8gEK/cAT3WcIGkDC/h9gaALqjC/DdsKVazlf0kaQGnUbDfB0iQFlsaNYessSiMW3qUX169cno25AHDDW3wm4+ZQKMVQ\n'
                           'zp05bwnd5cO4gHeLIkQTinT/ucySQ146RfmTVvap1upTre891Zp5quX5z7TOnmlFA3M6K/CwZ+Zlsk6OIeGzdXLLs31ao1SuNIcq\n'
                           'bYPwRTUFczlEEiooD4oAEmRnl2cuLM/Pzs7MzGQ9Tpj9/w9LOOKqAAA=',
 'lora-normal-latin-ext.woff': 'd09GRgABAAAAAFoUABIAAAAApdgAAwIMAAAAAAAAAAAAAAAAAAAAAAAAAABHREVGAAAshAAAATYAAAGMRylH8EdQT1MAAC28AAAN\n'
                               'QgAAHARni2+WR1NVQgAAOwAAAAGgAAACvoSObg5IVkFSAAA8oAAAAN4AAAF2ZRdpdU9TLzIAAAIIAAAATwAAAGBk1xJpU1RBVAAA\n'
                               'PYAAAABZAAAAcuiR1ahjbWFwAAADxAAAAeEAAAJ2Me7yFGZ2YXIAAD3cAAAAOgAAAESJ+2mSZ2FzcAAALHwAAAAIAAAACAAAABBn\n'
                               'bHlmAAAHrAAAIooAAEFQroMPUGd2YXIAAD4YAAAb/AAAMnC0t/YPaGVhZAAAAZQAAAA2AAAANitSL6BoaGVhAAABzAAAACAAAAAk\n'
                               'B2oCRGhtdHgAAAJYAAABbAAABAAUYyNWbG9jYQAABagAAAICAAACAl7jTm1tYXhwAAAB7AAAABkAAAAgAQ0A025hbWUAACo4AAAC\n'
                               'LQAABOqNuLSZcG9zdAAALGgAAAATAAAAIP+fADIAAQAAAAMCDIwKF8BfDzz1AAMD6AAAAADhjRO9AAAAAOcy1g//h/7xA/ID9AAA\n'
                               'AAYAAgAAAAAAAHicY2BkYGB+9+8dkPz3v/1fOPMnBqAIMmBkAADClAeyeJxjYGRgAKJEBhaGAiAGMpEAkA8AE8oA4gAAAHicY2Bh\n'
                               'CmecwMDKwMDUxRTBwMDgDaEZ4xiMGHUYkMACBoYaIMUF4ztHBrkyHGBkUBRmfvfvHQMDyzZGNaAwI0iO8QvTHiClwMAMACRkDKwA\n'
                               'eJyF0jtLA0EUBeAzs4kKSRHxxQaJaLKSGBMfCFERI8EiPlAQNWChINhaqGmsBBEhlZW/QbGyTmsp+COCRTqrgAEznl03EPdBio9z\n'
                               'Ye/snZ0d2Y95eaGaLlVkXerI2QYs56w9aBJ5eYak5RszfrQwe8Mw7MyJXa5/s1I3a5q0UxNl1TLJF/a0FTzNyiaWnLQosh4yWovf\n'
                               'dcV1nXJY9vSMOXmDYZcvjHWj1dDrJK95zn5Okf4ngAmXQaRcDjFlifnKiBpiJplC3FOefSVEKfSXqil0JChAfRQXuvrkuxIiqJ5M\n'
                               'UmefTUT4/zo9UhYj8gSGyzZtcN8+tEukxCvndPrAgqc9zrnFkJM84L660MbR4yQjCHgRCslO7ftunikaWMMPCqKk7mWFWVUNCc44\n'
                               '4rlGEZSLvPvte1NBkbZoh0ZNAFYoS2nKUNHONvN53K7LgHpn1mmTjh2907Rq1wat0764Q1EYCIkHZH4B/VayQXicZZJ7TM1hGMc/\n'
                               'z3uOFWOjbC7x6z2omGW5nlMSSyNnoeXWWa5hGJrr3DZyCeXSpBVGchtzqQglchlFLrHxJ/Oz+Qcbm//8cX7H6/ynnu15vtu7d5/n\n'
                               'fb7PCyjAZbK3qRJWt8o3ms4kuqDEK7ukVMrknNRJg7TLB/kmvySkYlSs8qqAKlPPVZv65HK7Iq0iq8r6o7Wu0bd1o27SzZ7oUAiD\n'
                               'leQwo1pqDeONvJev8lMc1VdZnRiFhvG7MwOc/aGMsC7iv3ACzuDgD8fnjHV08HvwI3y5AfY9O8mOt+Nsjx37ucU8IZ26f7fFJymm\n'
                               'pkiqpEmm+CVLcugQYvpIVsdT3Kw1bq02rhQQwTq6soFubCSS9XRnEz3YTDTb6ckWothmnNxBL7YSwx76UchA9jGAvQyiGM0BhnGU\n'
                               'BA4TxyGGcoR4ShhCKcM5xgjKSaKCUZxgJJWM5iRjOMU4TuPjLF6qOEMy1aRxifGcZwIXzcaumDmvksF1JnONKdQwjZtkmtmnUstM\n'
                               'GpjBXaZzhwBPmMtDcmgil8fMoZl5PGI+z1jMC5awgnZW8Y6VvKWeVC4wmwfml6xhFvexKKI/u0nkOH3YyUQu4+cW2TTi4SALaSWP\n'
                               'pyyghaW8JJ82lvGK5bz+C2oujaQAAAAAAAATAFcAYgBtAHkAhQC8AQUBEQEdASkBbAF3AX8BygIRAh0CKAI0AkACTAJUAlwCZwK1\n'
                               'AsECzQLZAuUC8QNGA5oD9gQCBA4EOwRHBFIEXgRqBHUEgQS5BMQFHwUqBTYFZAWkBecF8wX/BjUGgAbeBuoG9gdkB54Hqge2B8IH\n'
                               'zggjCIUI6wljCW4JegnICigKMwo/CkoKVgqnCtYLCwsWCyILLgt1C4ELjQuZC6ULsQu9C8kL1QxDDMMMzwzbDOcNPQ1IDVQNYA1s\n'
                               'DXgNhA2wDe4N+Q4FDmUOcA57DoYOkg7ODtoO5Q7wDvwPZg/CD/kQBBAPEBsQJhAyEGcQbxB6EQMRDhEZESQRMBE8EZoR7BJEElAS\n'
                               'XBKHEpISnRKrErYSyRMAEwsTYxNuE3kTpROxE/IT/RQJFDwUkxSfFKsUthTCFSkVXBVnFXMVfhWJFcQV0BYwFncWgxaOFpkW5hbx\n'
                               'FvwXCBcTFx4XWxeLF8IYBhgRGBwYaRh0GH8YixiWGKEYrRi5GMQZGRklGTEZPRlJGZcZohmuGboZxRnQGf0aCRoUGiAaZRqnGvIb\n'
                               'CBsqG4IbixvLHCQcghzSHS0dZB2gHagdsB24HcAdyB3uHgQeHB40Hlsebh6BHp4ezR7zHwAfNB9LH14fdB+LH7Mf1x/8IBQgOyBN\n'
                               'IGsgfiCQIJggoCCoAAB4nK17CZgcVb3vOae6u3q6e3qrrqre972nZ+me7p59yyzJLFknk4QsBBIxLCExkdVLWB/oFRT14kXgahAf\n'
                               '4n33iQoqKCDi57sucONlUVwQ9RkEhEgMS6JMz/2fU9XVPSEJhE8+OtP1q9N1/vtyzilEUAEh/DP8OuIQj1DREXEkio5YAX+++s2j\n'
                               'R/HrVUsS34PIwt8QIvvIARRCGYRipUK5XBGKgiTx8EWMlcrlZCql5w0Gds0VU8lkKgZXhmBYtP6X+3mjiziijoNJt4GPVd+O8Wbe\n'
                               'lRK4P02YZTMxieZIuCtBOub/UxyRMcEtERxucW4xnO/2O+gl5r4X6g/5uwILCwod3B0kiTBCyID+tg9p6MMaemyyjl6nojw6hK5F\n'
                               'P6J4dZ7youFvYJABfG9deI38G3kcxeEimYxFrUR0SVKxUK7IVhKLtpJS5wApFiQ5VRTJVtOudaXN4+mll08O70t7c9u3Zaau2NiR\n'
                               'm7t2Xdf2Vn0ZP7dlR3724sktN6/s7RJ7h+TyWVdPTVx/wVAwVH4RCFNm4/bDbG3vYT6cqpTLkixJBv5dp67+VtrnCjgwpzfLpyQD\n'
                               '+wKXOoiZ04le68KCShGVooHJ5Ri6DSENv0vD316E79fwgziCfgScVYC975KHkRvlEaoMkJKjs1wBYyhVCkFgEXiLVFwGXpIKxQLc\n'
                               '7aS8GwxiJennCHbGna+c8dmdve1bP7mleuwOTHz5kG743KnM2CcuTAS4CAlVYvhrroSNWUZ23f86Y2zfWd0X+5LNGLev3bvkzI/P\n'
                               'BMtxoI5RwbgxKzaxi9IsKLQRA7ICytWu4ZsfdSAklCIifs8UC/ji6lffC9V4RTZbffK9kU4tkdI+TB5ilgGT8bwIs1NJFvlIqYG8\n'
                               'iBxjt8FyRGYln3F35pZh8r2WoXjUMP92jTb8e30k3p+cS4T5h3jwp5akkXAHYWIO+0Z7f7BYqPf29ovw11vM7MdzT6qSHGY+Z2N6\n'
                               '/hu6melfwR9WcZDwpjq6Xxt9EP1/6nUqfp2GH0K3KPgCobxq+Bu4DekBH1w4TH5OHgdN/TebLQ3WNgDjDOjJ+jWb/Ull9tVUcm2A\n'
                               '/hF8uAshfTSZVD2IuVCslTT4WLlS6uwsUSEWRYqKoFGIX/ja7bfN5dZduy4+OebXVeK63i09pc0T6dHLVvh6e72OuOMP/qCF+Oxd\n'
                               '8dBq++znd07ccOFws8fRfnBwXWvb2g+Pb/mXWZPsuNzd4WaRLJBJmT5nsVqofzHamBzdqhyfYZwo+MMafgzd2YDfpeFv13CIX8Cj\n'
                               'hh/B1obx+zX8IE4zf6T4ayATDvUhlAALf3+SeRr7q585Dek8mEs9cRoCqtn9M2D3vZCJGu28KFI6IqXGS4fLoCYfGFjSi+qlFkV+\n'
                               'T/3unPpXQr/Azept7Otim4eMU47f/WTjVXWdL9XMrujIb+l+oV7S2J2Af14AOjk0qMaM90ltgnx/ftV7pJhwudT8sfdPt+qDzzBL\n'
                               'C6mWdjuq43dp+NsUV/SB3cCnD/4ez4TGLXY3EquQT25/Jyka0WxGsMm74clJFGMzZvEKRokHZhpgPhJT8vvrKn3YzSw7psaUCRY7\n'
                               'koC3sZii4IcWjikxpTqPQyymKE95w0GfwsHoNQ1PeXXhd+AfeKG68BpeB7RA6JWZZ5QrZUlk8R6SLjCqeENEpDEfZLDD3x4UJY9A\n'
                               'iMHLBwOeohebIhHztN0RllwhTEI2XbPexGPc2Y+/JrdITALevL/60E2X0LqEzrebSTvLqHv7lZrtU4kMntD2i0BJxRBVLnmgTJaD\n'
                               'BDwX6E3RYos/of1PXdGcdNlCtl9kR/qiZwfizt3JjpR4uSmSdF0qJJ0dJ/OEL/3Q1W7HOBPhpErlDkdevqXQZon4854vevJm/Nxx\n'
                               'FnU3s6gWJQrvRor8KS8qChEKPVezJ5IHHgMn4pFaF5V3kV/sw+S7g8NRwwmorK5hGWz5+gNIrTryUE8FUPrUT28opU40UfX8evV0\n'
                               'yknJ0Xr1VJuf/BCqDaiQcYpWxDAHDZynouULXsnBGceMeqJrrV56AnLwi67sWH+g2eFxpqfnj56SIlXyeSb5NlXyX9Q8vBF/GrKG\n'
                               'G6huVzXCoQjUaqXECSJZndp2PFf9+glo/GPX25Vq6F00hFE3+PwBmAvm1GPaIAgulxpPIOuUhFrWwWDdRaGRBI6cUf1Qk6MJc9Rg\n'
                               'vx3yGbE96rgEX9LsgdqJkfNAwk+InbgtsqU66ykoycUHtPzeEbXTi6oJOhD8k0by5n8GEmBUgd2006xzunQ1luXvjcTG4vy0yeWM\n'
                               'DSYHWlVop95XUuP5fqbtbrCCA0zbJdUKfoeoj3RXDzMNeNAkKCSqhToXz9oOYLZShEBSOV3tGNJtsssjYGuT2cY7LLhtQn5vwjgc\n'
                               'lZx+jEMWoicGE+8YzH77/i1bFk5bjWo/dQiqHAGlaO1X656U+j3FyvZamRMk+NNnfnRtOrvu2vWbrl+Xy667Zt3Apv5QdOSsgYHN\n'
                               '/aHQ0Nn2ofOvGR68+oKRkZ1XDQ5cvXMkU9qwszJw+fb+8oadXZVLdwzVOqBDLFv1qBXdf6E63qThh7GD5SUFv1PDj6K3GsZfp+GH\n'
                               '0FOQmXQov/A18irYJodklENl0JmMU4l34U1osMlt5Wq6HaN3YdZbN0lyJPr288Hou3JPnm+wREX63H+D9ItopLFnkSUWOCIGQ0yt\n'
                               'OSvQzza2LUUwNWhclP6X5rRChUtAFzOFyaMtQ1B6VofT44Fzb12dnbtuY2A0iO/QWplHiI7kq//PvyRQ2jKexnjsshWdPUpzo/st\n'
                               'BB4DDkz0/sBoPOOObRM37BolTXy9tblTykpP4o82m/Jzl89suWnGrkbwD5Pvgc+MH5dBymWgTJQMhnriVfOuIZqifII2RK6mBqgS\n'
                               'RCgdaoGya2/PWZd04dCqaVdQGHWEs6F9gZS4pDki2mMOTCxut4WvrGkXW0ZbIaTaA8e1uITg3Iqu1Kohu7UlcL4v54l4OyPnixUB\n'
                               '48doIsakBW8h4fHuZHdSCJbij2IC9sJ4AcuhvKz6B3AjnCBpni5j8skS6/vhEd++aO1C4ZdGwmGlDllRq0NAoypK4+DXWR3SA/5m\n'
                               'BmulHsV4pK2PHOSAeWqoKTmWKiq9EO31U61c40rMo1x6undgpH0ml5weSFR2TOW3JvSdhpR+94rUSKp9Opec7E848yv6k2dmdEX8\n'
                               'Yvtcebwt251zOVKFsfbKXIfXk3tm/cZAVzrf1+JyJDtG2719lZgYzP2GehKjDTRXpjSfNnVcXU+nSehbDYtGp0Mzti/OSQr9VBNj\n'
                               'iiYSCmqjEldRHr2OPo/qo+/SRr+tjAa9NY4+gj7D9NYBoz8M+avMuvtURZNCii/RApmnizIuEBOvJC2OCibCc1R2VoL/Nb8q7HX1\n'
                               '+TMjqc1ne64R0oHvT41jsK6bQm4dlksbRjCHH+ue7fbHB1fYQyHRLiSnu1at0uHsV71xJzRnG6qfNTnlkDsYqsRxtv2MiUxsAZFI\n'
                               '11SuvKrsAwolUOG5QKGf6Y6PcY0tk8CDLmOViEyWYKnSuRZmFjPin5M+Dn9wsDNhIBMG/FLv8hSef15rnMKVKP47nt3w1FNgG7Wn\n'
                               'cyis9J2Vk89xK94+cdJZBnKpL598ItAAm4lpcVrR4lqGghbPZXXFtKrFe5kWJdBXI34EfYnpKwT6elKp+AQWSFw0wNO144b6gedd\n'
                               '6nKn1jEvRAIGW3bNkqUbc5jGmpjzOxB0MPEPfnBq5c5h+Arh53fkdn/C+nbXubOF0UuXY09jSfDi8MWbStn112/+qXcCggjOUSoZ\n'
                               'NSxbr1Kz9ROojj+s4cfQ52o4Z2RZfJWaxa9hWVwZf6eGH0VvNjznOg0/hJ5UxxMqBQ1/A73KVriU8d/X8Fegr60/f7+Gv4oepH0q\n'
                               '4hfe5P5KHkFLwfo5Fq2pAA0G8Hb6f3GAq0B+LQY5dgVSBqDcIGcDtRX6OwPPYf99Dpfe6rce6ZHtjrRgDdiI3mwxcf5K1hhuiiYj\n'
                               'JmuomWsSzd6IaDMabCZX2vXTaCootq5rC94KtZ3RYfykibhK/RIGoXOtfSPn9een2xzJeMi04ctXBiPn7N4ezK9vC4xEJ7ePdMiO\n'
                               'lAPTkTqpb+Cj1WPX4G94Cx5PwVOdoVGP8QZRbyla8w/griFb/WMY/d/14PiP4Zkji6Omwj+Ng2coKzBYQnX8Bg1/E4824Ps1/C08\n'
                               'Tj2O7XlcBx7Xo+b8Sk2UdPWCZXsmOypKRXJ0k8bAuwwuV4caRn5BI8VXPR6dPQgVd2u8ybWyySVaiFkyrdXbnCYh7Xq8YzAWHQwo\n'
                               'kYWFjj1YSJcFyqu/I7zPGgw5pIxwp8kXMDEBcANDQxd3Ofv6s/W1A4VWxvOZSuzfWkdvUFHgGH0CMXxhKeVMw/+KfoDq4/dr+FvK\n'
                               '6rSK36/hf0FnKbs/x41/FV3FvCsHeIH1RiC5crmWTiCUithQ64BzXff+kzUkLPT2Qmf+WvVzUtB+ZGRD1NC64u8/lPOSjiyfOxCb\n'
                               'fz6csOrwitknqGWz54Jle+j60smf3NBJnmyS6h/qVniSCRvXJMBKlLlpZDtHieLjSEP3qyhdTXuCrRNHF17DfyY61EFr+AhzpViU\n'
                               'Fe0yKzSStGCEIiTFGscyVBw85NrawlPKSj2TtpHJTriNN3GERFe0TE92bzy/YEm3BPqtRr3LI0rFM7pnV4LpEAjrt0anBlOY5EOZ\n'
                               '/iDGDq81mhortC7JiXggNgAlvTtgFJssIRxwRcvhDVsTU1NJe9gFBpR9A9uCHbFEIuQ3e636MuWL0Q+zJtF5jNs/j0U0NKahLxc1\n'
                               'lDynoYeWKSihElBRGqmfRnqwjQyM/itIJr14VwFYjxlYE62VaeruHQ4v+dCS5NjWnq41rW7ZIxqajOmcdXRzbnmxbc7t9S6bsffv\n'
                               'XdV59orWaFdECuFIs0lscsv8zh1LdvQW4q5sp5typMy7APTsYvT8Cd2NNJxxukvhaVMdNWnoS3WUPKs94yB6lO18ZSHLfJHjkRkV\n'
                               '0OhxK1bKKijVsFzLyTRrF7UFYGYcKUXXgrIbBqGFLG9czfqX/rO7Ry6ajAwLmKq6pd3DB5jSP8lB+lltjSyBKOruDhYmk4TEhkm2\n'
                               'caHr7v49M6v3LXWYP2YPMH0bLfz8JarubR5LKNGR9Ft8dhx2Onp2jPdvrdR4WkKOoCTqonsd+vfJB1vRJ6dHvhGP2k+bZpLMZ2mM\n'
                               'ALrxW2BfXhRtpBq6NH1tTwaMiisqG484OLZraHDPVHZZV7i6PzLZExrucrh90yv/Y0FsT/XM2IcvWTV++ZSvsqbLML13UErKrmxB\n'
                               'whvjS3Jj1CKU2X4PFnGx4idnayizKQV9eWV97LMqSq3nflTHH9JGHzpHQQnlQxv9BroO/IegPIx+Hfjz0FVGmZZ6iTJjhU9pnsTU\n'
                               'EAN2/56b7A7jrTg62tm6wev2T0xHh84dHNw9Wpy0LEiddsbXzJ7B9hhla2Tv9NQVU6mxmdhoDigILiD8AMxlQE8xOtk14+ophass\n'
                               'tZNY9TDpJkPQYa1CW9lKGJN4RVn8rxsNI67WdhnU8EcvgHRahtQWYJRGjBkTBAFB7czUkIADZ1xYCORc4URXS2tl4KzOyIjflGj3\n'
                               'en1Gwe6QOI9f7w70bu0S/K5EK29cPTZzYW9uYl1+bmthrsvX6fYFNw8lOjzeYqrc6y9VD6cHIqG2qNGcCMX6eWl5Z9+GDsHpb/H4\n'
                               'ZCikXTYdOPFArGt9hz7ucTdzXHCwnB7MSqmhXCJlw5jTOTsDHb34tvhAqmW6dVVf+7IMyEmRCLWJKxWbWI1qKJOegr48VEdNGvpS\n'
                               'A+pUUR69ho1Iw5kFXala0JeU+AN4AWyCQ210z0Ov7UvSJUl1+wUsv1SqrR0xldD4WhRACRx8cdQ24qmURRyovrh0U4tbcopGg960\n'
                               'NL1k3DvVPnBO39hFE9kxj1kw+vHA9mSkzyUWcu3jycTEmbnU/bmhgBzC2CY1mVymaHDtzIeC4cG9M7P/NCbxTfM/W3Z2AbfH/diQ\n'
                               'LvnKZw0P7RigfY0XnLYb4gwEnQRVNmibVlH1/bEC2zdqjDhKhy7XRuCd0HJWehMTEuHsIfvjIbdeCTMdEGakSq9/3QwUTuwW7TVv\n'
                               'nJvDOOqr/tIVohVlhvWfv6yHmeoBIeDcufc76m0aU8wqjRxd16YRTXh/lJrxhqb3TCsZzKXmf336BIOdMJlyT4CdXM/s5GV0Nfqp\n'
                               'Wq91c89o+EsLT6Cfgg6gmkJHcZX+rqJwdqIA3wKkEy1+1wX6xwZSLqhJDajQgXpF5gf/rPjBLygKlowdLNop6KFfK5Y9j3XMsima\n'
                               'RAczbK/xTVp9HoRflLR7BvTqY/QX8eph/DR5FjX+IoVuxh51v76H1fD3VA+jbwJnMXATVmoV62v0dCF+MZ+GpkxSWXy3BIImUtdM\n'
                               'YY4trwfU1fXsUAQ/2ZCYFjZf0kUphdmwnnnzzYzSvz9Ys3AnWE8frVnfOS3bjly0GcmxzchUK6lvRcZCsg7Xk2f6coffOvqtaG+H\n'
                               'c7nLb53Qe2Ipx0Z/we/NRJozoJqw/R1WkrrK4Wvi0kEu0SqsbvI7NhqiaX+wJx7vbbGQjzXojdHLvQ5cfFqpdDsrFK3OUy409Mhu\n'
                               'yhuV9iHgrWY5i8xfqBEfpWtCmjAx0UynkcD5SxpoYM/lfgyz3aJWayb0E/BEuqd9Jqu0ksfVWSefHZsbS6m3TkTL4oLp6VNSVp2n\n'
                               'HKuUgRz+XNtr386qpVvUPcF72Z6gzNauaOQIKnuC3MnplLF89ETEvdD7o+7qhSelCbSQYGecdKi/ZmGVxgkgsyrJV1wUqUpJFr4k\n'
                               'l8irOHVwCD50+rzE05ZUKvUG1q3EaqjS4UpvfExWA5Ti+mGHShDvlKxCsCEOKbF2PcZxv9FlXqhHJ4VaWonfrur2+yy7MZzbAl78\n'
                               'zMJBcgzqjtsbcKKOh8x5CUPBHodZfXT7onXNBORCA8hi4vhdOalIl/TewXTsFAKjIQEvU2OC0cb7/U14kQweP4nEOuYWbcfpiC7V\n'
                               'H8OXv0MaJ5Nh9Zc0ooD9QMdBwsCNja5SNtTgtSqvrG0s0LwdH9+zZGTPxPie0SV7BksDPke8O905EoqO24f3Tq7Yt2zJnmUzV06m\n'
                               '+7aW8usmsn1bKwO7xtW+BmahkfpOJVJfWEeHVZRHh6mEaziLcsroF3fVRz+koYf20Moks/BNQEvsdCA9E5LCMvcuXFyUwNe0PXcy\n'
                               'TqZ85AOh+V+9Gz90Vmphd6sW9mWkUPMaNw3STKFuuiPQ2NMUFzcJyrFRdvCW7Qm2cpqQi0Bq0oDF8fP6es+b6NsIHfWWvuxY0V/9\n'
                               'TnCsq22tx+ObmIz2bPPjwIZCptNnIo5wIVbo9foHsHgQC7lkeVDVR6WY7/d10daiVoJ3Flq70unhlam2NUNxhSFcSC7Jkhmk5Gn8\n'
                               '70B/23F5mlVyUmONnUxWknBHbszdzE5DuYgZei9s6xyO+7MmySl5OU+p1anY8xOaQYJxOkz2trinPRyMGGUHjkjY3xF5syESKtRQ\n'
                               'KX9FlfLVSMOZv35F8deKkq/nKe0aeqSPctQJ3czdwFGZnRdi2zHKsvY7t2NiDfs3hDJ5rLDco8saQiQ7kvQWopFyKNhXDNqTI0Xf\n'
                               'CIBh4i/nWjtTA7Hk0tbiCrvPEfuPzHDcEfP5E36LxRvvTIqFfMDpSd4bG861BkOZoNWe7M4XRkKUXoUyyt3/ZfT+6YMaynhT0JcD\n'
                               'CmqjXKgoXcu/DtVHm7TRLymjQRL10SCJy9RMiv+ZHKUnXpQYzoFeacGyaHGkdlpW1WsHVevq1au2SR1x0eUWCMd7zKGotR6hcQfJ\n'
                               'i7uuskW8gheHzAYL32SMlwPV5poiMRKByivJVTRDsX5S4Et0dVgsijyneQP3otyecZMZbzlnjN5zD7FFff4OwSfl0lF7c3JZH47i\n'
                               'HE4MJW9MkerL+cFw2C9FkoKexrDa8znakdPqmTv5LCHcu+ekE+FALlU98F5m45xQIWQXVwinmBXnGiqEbSedn5Qaq4TbT0EIaFkE\n'
                               'mwCuQcv3My2/fj7VvQi6b0SPbGUVIsTOLqhSi+qpuUV+7XDRo3MVRyPGLVp0WSgvS2DOEXOEcikzNKTJMZFwzriTXdLFwThbaAmt\n'
                               't6e3rv6G5t3VA3NrMc5Dx+aO1aDr7T2swnAEm0N5WvVRylhmeFDJDHtQDWVeoKAvb62h17J88aCaL+ZRfbRJG/3iXg1l+UJBD12M\n'
                               '1CpzFFe1Z7yBy/VnQE1Qw19BH2vAn9We8upmKk/DwjwXxq/TEzsyR8toZfeDLjPUXragX7TCm+O5GB0HFTj37LW82UBKT+eb7K1G\n'
                               'u7FJaNqQ+QB8gfQ/wluber7qjUhWw83pMw0Wi4F+tnD4KjEoGblMEPe23+jucPsqftxUfU5qlaWc9Igrbqa3LC6/s3oxdjhjMYcj\n'
                               'FnNW/0LpZ5SyKPOYEkOxE2k4k5mCv4R+VMfJrzT8j+opGWU80vAX6HNAEjqohiwgiSLdNTyu/6Hs0y0NKoIYFQ/dCCIVdSeDs5LL\n'
                               'Qi1uwe3AnNHiNzfHpDu8sq79gC5r9F0kZ0Wjw8GP/VsiIVwRLPRVDwdDziAOWzheR1yCtL4fL+8asZNMkOvu+fvQFQNSW0Kvgwg7\n'
                               'XKzeNXtRP+sPKW2Mx/9UouM6DcWvqyjdm3gF1UcjDX9BPcHNcPKK9pS/lOrosxr66iyVRhr+eQqkwfYlMNV+lO5vq5sHMiv++DSW\n'
                               '7SHTQ4mM0xCy4I9WX2h2Cd/PtrsNAUsGf9CVMnCpwdR94epNdredS46kv8VO0NMnMz0+oebCG5GGM095QvGUkfroZ7XRB1mdQmrn\n'
                               '9KFbba2duypXEkrtwcdKRX7xSaWKPsjhjy//yFweCs8iSU+c1dt9Zh8fL+ujq1bHNly9Jt2+/rKVpbUDMa6awJH+dba2DVcsN8tm\n'
                               'PLp7VUvLbN9vy26vuW/7R4ZWfPy8vnTr7K4hXfcFa4tAifqGAPKxE5gsBSkbyyc+KAAi5LkUHp7d3d0yubmQnhrv93kzlw4V1hR3\n'
                               'nO/5rCsV+BvbgfkDnh/Hn6ts6S2vqvic8UpC7BrUjgW4k04dXjF3IFb9DXtzQ11/pG9VCY2rWepiFj32FI3GajQwNdK/SnHwdN+q\n'
                               'jFuyiWbJ0Z3onooP55ucTR+zRkzf6MgbQa/7vqYz6cfmMt3nQCvRHZCCGDeLFrfkly48c2xVDGe+RzWNp4bvCx8xmPR8z6besQuH\n'
                               'gaqhhdfQN9GH6JqQrHgUK7kul2Nx2ROJ2xM+XzLp8yUoByMLM+hR9AHkopXvAKltAqk/MVzsM7ttOt5iEHwRKRYXIve5rJ2DQY7z\n'
                               'i/5gKelZOobwwg3Vw/gmqAv62QqG+msmArqLy1X4SrG+gxKFsi/JQzwr0hNhvFXXIsZEUXJJHO/Q+2MusxFaI52OW6dfb07PDNlT\n'
                               'AZdLlHU6p1EOuyy6m7mb4TZnMEv55dXDzbLd5Q1KOq5z42U3LvOBzr04t+yiMbMs2AHnCCbR3uVtKRKdnEkt+9Q1H+ihtj0CnrcU\n'
                               '6OXRz9F3qVUvvAkZ+euAJKgt0bMmSdoAMxnw7AwVqDKmnAdXErLBkEhVZEzalzuaNy4p9sQdMz23pHyumFjKxIbcfmF99YfiXmIv\n'
                               'tYbX4PW7z+tt7xqJbhvOf2ljIeMZ6KqeuXJgYNqw9Ox7XXvTNLuCBF+A+aGhEsCAlY1ug1L605RAl5uVdkR96a6sNiZwA26DHP+q\n'
                               'N1ksZtGcmIzbo7IctScmE0ZZj3nJKbh4opeNACh34pMJGGhubjJUD2/+zgPrfWsqvE1PiMMp2AnRW435fRVlZGVf3miFO3bB6aB3\n'
                               '+Mpq3/oHvrOZrqmD9wXIT1AF9bL1XNX6SyxAq9Ji8UDroni6esReO6ntmpX0YgI+ON69YyQezUy3lyuukfLI6oyupYcLbO8f2FRs\n'
                               'jznCuVhxIDA9NLk6kPAPzlUfxceqRnzMHl7SGR/261J9gVh3ydfb0bO1+6/T6VxmrKVlys81SwEpXKrE+geWT+HxtSnsS5LoufAB\n'
                               'aUMRhv8GkaNb3TUvQZRgn0Vn8CsiTz90bRGCSSqpeQVEmfGkn7se/tOORj8G/2EyfHaFiAGfJxxJTe+dZqfeftTe3p6Gz9bG8yri\n'
                               'ePtYZrx9vPqaL9nce+4S4nW5Ai3Jju2zEEhY70SC5BGwxjLqQQOL36qryZPGutr5PaiyhFrMU7tUHhKmGBH12vG90u6e5Zcs8Q3v\n'
                               'Xa+TTJhA5W174w7BJ+Rn2rytA7GYj/vSZz+Ld1RvPe6wHm6ZG0qtnWrFn1L28nEe6nWcn+3JDrfIwVL8L9mRDEYNp5X8dB3gFKeh\n'
                               'MFB18hNR8/eRifkH8UfocaXqzKLjSjex40p4OIvB/upno3jazQmlhKiHzylOSH0Gb67ehTevOekpqf7c9uyf4PPjkx6VgtixFOx+\n'
                               'BOzegH7Fzq5NAR1DQIcB/Zr19cvhuh90Z0C/YT2aH653sfvPGRZf/9ZApdZHtuEJ8iuI1XJtNUgJvY1hGIuuYEiQ/MHvqn/JtqjH\n'
                               'E4t5PNHaX/ZGKzkL3UaepXFfaPj1NjEcEeVQhJylDcYoR0bRAQ4hE4wF2y6z4wjyfbsFvVnHufzWWTJ6njPo4kgTL98A4/Mw/mdk\n'
                               'QRmvnV1Y5p+1+V0E8pSTjMo3SLyRcK6AAHwtJdP4As6Emug7l+wXMj2Cyivf4KePCZdZEyYeN5v+EuiyxK1Go76ZTHuvs3K2Jlnk\n'
                               'Nzuv8jeZ9C6vDbHZJ/A2eBpP+6UYPKQo46VXkqs9XyC3kImd5wS+cBcb1Q+jCB0FM8rFisw/dotPGdZ/V3jnrsA9bNQmPEB+T98I\n'
                               'pTlbrRZoSL/fW8o1B2x90Viv1SeNkU2ezpTNn23xW/r6FV31QKtyDNnoG1Lst2pQpqylWMHBsxWY/e58AGN/q9vdAkk7kBedslsS\n'
                               'PF7SI2RCwbxHSIdCeU8Ih73hFMYRb4D2uDGyHe8F7YnAo7IJxnZMlWBPKcR77X3eUD4uODPWYHO/P5yNS1LKQn7Q0erzCTJ9jRv7\n'
                               'fF6J8XgVLjPvYN1sHjeRq/q6qCQvImU8SV5hfW4neweAxWpeqtucajaUlV95mk1Nfo/TR4hOsFhEd1uk1CU7LU5SdrrNRtnkCgtm\n'
                               'zqi3WJ0uR1gsBj1Ba5PNCDXB46SCKtDjUnsB0UoyTx8d8Io2fdOYvYVzCum+Tr8rFEmuBKpewo/g68kw3XkRSlA4FSG3vZTMTafH\n'
                               '8SPFTn+kjy6lo8mFpej/LHzjHXWNEAgKLn/wgZAkheiHjt1SnUc/XnhWsVfaYVfo0Eu9kpXOn6vOa/OvoPJasKG3YHY3q4I4kImB\n'
                               'GhlfrkX8osGbizh9cWs00OWzJhyheGZw5HBEbxXcNpeFN9kvWG1sigeDWZ9ir9BDW5GX6lLxRIhG9dRnMPxre8/Q2cVYfzzhcUas\n'
                               'DmGoOt+dzy0t2byWVCkSStotTneK7qRzRjzD3aBEh0afLjb6txSOSODfn2d/g2HOmPD6EgmfN1H7CxS1QHXxBrf/OH9//lOSRc8R\n'
                               'R0DYR45usHpFHWcmjkth5gFOh8/h7qz7r3Sc//7QeqE1ZjIQi+lNb78lZjPqDRZO5z2nmTjNslM/JJzvMlt5UTIxeXAW/BXuYfrm\n'
                               'OPVMcMyDD0j3/LvrMc5yU3T9GeFP0VVxLoMnuTvoe8GL/NJKvh3sytu89pFkcsTus7VWuIy7NWIRIxHREml10+ePkik8rcQHoSjz\n'
                               'NET8lFzp/yDZHuJMd/m3bg7QUbPkKL6Ou4tSgVNKENl59ZWe28lnyNHZ2cAnbqLxXY1bBvQi647MZA67yKdp9//bn8N1LcZAn4TQ\n'
                               '/wC4wbkeAAB4nJ1Ty27TQBQ9k0lLCiFihaArK2IBUknTIqEKEFKoqKgor4IK7HAS47okTZRxCuVD+AA+gCVLFiz4AL6DJR/Amevr\n'
                               '2qYLJGSN58ydc++cOdcGcNG0YGHqSwB+cWTYoMFVhmto4bdii46pKa7jkukqXsCyeaB4kfG+4jO4Yz4qbqBpvipewivzXfE5XKkt\n'
                               'K26W8HnTrt1V3MJN+0bx5UKbAZr2k2JT6KTGpv2s2OKC/aK4job9pniBnB+KF3HW/sQmJpjiGDMkiLGPFAHW0cUanwAvGIk475A1\n'
                               'Q0j0lPMEB4wOhNvDnPO+7Duur0qNlDUdbmGVT8zKnjFHHx1mTTBmdCBnRqw54u4x+RGj+TnXqSvTNOKTkH0NK6z+XmsF2CXfccxw\n'
                               'xPeQkS3mHoqmx6wwFt3tk4ptnp1jnxtTz4h4hhvc6fLZwG2e+pq794kKJVV24UQ1vidaHPV5FUGp6r8rJeKcR6lEhuSNhfOOsQne\n'
                               '8r1Z8qtTWT3hiCX7oeRMeYKjRwl1hOJaj4wIHzgSrvYYPWR+eMLyXTvt9999HFQUeO2xfB+Z+sL956I4Za9C4ef3y+pGZDnt2Jx4\n'
                               'KL4F0tVIsrfpTMBbTYVbrrxTqbAid6m6vkZlfgQlZdVzC7ePOBLpRV/8KX9doZzbwzPBKR0ITvnhWNU7NmXU8Uwn1XJnVnmDLSr+\n'
                               'v6yX0qvsf3wkbiV0a0x3/JeR4B75I0bzeZu8UG+6K38Ye/wHwe2/1QAAAHicY2BmAIP/cxiMGLAAACqDAdEAAAEAAf//AA94nCXQ\n'
                               'XSiDURgH8P/ZMZt5xwybka+1CyNrSUouSHKhlNxJyY2klVwoFyIXyrXIhZRSUlq7UEru1kou5KPkzrC9vpnv1/fHf6/z7/zOOc9z\n'
                               'dR4ISNihL8FTeGBAObcRAiZYqAIrtcFJXSiiJXBTD7y0ghGohI/6UU1rUEvrUE8b0USb0UJb0Ubb0UE70UW70UN70UcD6KcDGKRD\n'
                               'GKYjGKVjGKcTmKRTmKYzmKVzmKcLWKRLjMAygjSEFbqKNbqOMI1gg25ii25jlx4iSmOIU5WRSDASGiNZExyGGcnJqKxr+lvRdfx3\n'
                               'Gxj+Ccn7zt7+QfTo+CQWV0/Pzi8ur65vbhN39w+PT88v2uvb+8fn1/fPrzDIFGOqyZxmSVesGZm2LHt2Tq7DmefKLygsLnWXeX3+\n'
                               'qj9+GFFhAAB4nLVZfXBVxRU/u3vvzeMZ4iV5eXkJGBBjiIhIYoyIGmJAhLRaJpNaikxaWsR0Ihma4hdSTTV8qOAgWsQM1QxQdCKj\n'
                               'yFDqMAkiCjKOJQyjQJkxI5+TYqQSQyQfcvvbc++7770E+4/tvXPPPbt79uw5vz179u57JIgoSPfSalJTp/20gkK/fbz2Icp5aO6i\n'
                               'GiokA63kOKRI4jHiymJAmbhsVj9QW0OjmOYxnbBgbm01FS2oXlBNt0NK4hbeW1+C34I1CK2BkqkotTi1NqsNLQHUBfC2WTYr9V62\n'
                               'Q0sfoy+oDdwxPIIlJQVFIfgRNBWyQ6iA70lUQXNoHm2gJrQNoUwaDom5VEsv0qv0Lh1GbQNUT8LYL5I5rBClcOQMvePsSu+gd0Gn\n'
                               'Q2Ku05q5nd9O1mbgtZztWcH0WaYvMX2Z6VqmrzBdx/RVpg2ex3OdvaF6Soen+fZhGsp0GNNUpmlMQ0xHM81lOoZpHtPxTCcwzWda\n'
                               'wLSQaRHTW5hOZFrKdArTqUzlUNJIDT10ZYByKINnsj3cT/4VPuP0hA5FS05HRrfP92Zs4nerPZXiLmd/eKzTbec6X7n1uj0q616h\n'
                               'fhp0uXXOd/HtXl1f+lqnV9uky/YBf5yL6WsTxv1Gy2ZWxdme5VxKc3V0xPXrc/1zPvfs68ks9ewc5+r15NDuy/Z47wvhQbY7XeGs\n'
                               'QX70eP7aGWdcrGIYxtrjcUhPdvpst894ez8Nt+t0u/O17m8vi8nCp/ZQMr97IH+V3eS02XrWaygYsSC7xm2PG+ss5vC7GFbORZQ9\n'
                               '7JyvtZ4o9l5dJ/D+d+iQ0zsA3267OaEM+RjesP9b3e5iEcUt0Q67OL7e6UD/s6FZXKi2J+r2BPkObYPHt9tbnXYde/Zit8YuI/Kw\n'
                               '7dH44H1K22OvhB5vru2V3ntTgt4+730hs3yQjaeBTW9kVkLdkWgMePHyob2GQu7Y8e3MR2Ona6Bm1J2B7v6wZ4uH+b+iNoRdXz5K\n'
                               'xM1t92SjWHRdBttTof5B66bV9cP5zl+Hr8Vj4Lb/0Fp0MYzGgF6/sXiIxbjTr+u0bFyO6A2fidem12V0zPj+XHc2lk/8ugHz4uz1\n'
                               'bOiPrsHB8+bLdifmosvK9Hn6EnLFf5HvyHR9Gwa/wlibbINev4m2O3ujOc6td97VuQf7h1cXa/dtXeP0RbHQvNadXumW9duL6x67\n'
                               'ybXXXoanDP08PdG8o9dCnN6vw/3aNzdnenXRPHgulgf9tq/cmOQ++mkNjyVyc2J8O/PR+L6Q6AvXfXuZPOjHjBffvTpHRS+91nS7\n'
                               'J9sdixvnAtbyN/Y6N19Ari9Rjy/n5xPInEcOOp0pY3E2+HK67JkubtF4jbc5xjt9GQnrNJZLXLlYuyffw2vAlc237/PreS3EjxF/\n'
                               'ebnyAt7D3bm+nKzTGhtL53Y8h5zzmalcPp/xnI/taXddOIe9dfJPe4+OV+T/HxjfPuD6AbsjOjfouIrKeu+I9ilSxeUI9PFat+cw\n'
                               '3p06tnWfzFk0GQ+3R3hNYe9f4++Z/djHTuKboCctus8kx9vg269tSXLLTmtaP3L+b7DmsxJlOU769Z4dzQc+Njp2z8XHVxSzSJvX\n'
                               'fx3LfJyY82LtXnkn4qgDesLIb2021oNd47S6NiNnWk6vnitgtwv7ncZ3r73JOQl/W7FOb7MX+XuUCTnOF9E1F43d6PjuHLLeHnvr\n'
                               'ZebHjbmg65PzeegE6vYMavf9T6/0v8lOYv2c13OjvyNYdpmfT7q9fNKOecGeDrnoPunt79jfBmJ4Hti1u/0SfYjp88ucLxGjZ+PW\n'
                               '6vjo3gOsovnUv/R6SszFse9FfN/E1r4XC5iDPo1JYlzjuyax7H+zXSZXdcbHQOI3G2wp98px+V1/Bw/8ZvOumeGOQXU/8tLx4OMX\n'
                               'sXfExU7y5XvE4t45nPidNkj3/y2fxF//22+IxGtg/PyIS9CDODPqE2cSTo9DcBobilNYKk5fIe+UOBrnrjE4b12P0xZOWjhhFeJk\n'
                               'dQtOVHdQMZXgTDUFJ6hpdDdNpxlUhlP0z2gmldPP6T76Bc3CKbOKqmkB1dBC+j1OnIvoYXqMHqfF9ATV0dP0DM6Oz9FKWoWT58s4\n'
                               'Nb6C02IDrae/0Gv0Om2iv9KbOLW+RVvobXqHtuK0uo120N/pPdpJLbSL3qfddIBa6aB3GpZ0E5+rDfbKgF9D4JP2KxWeheBxJu40\n'
                               '9i0N3o2GVC78M+Hh9agdj3sEPC2gFHhaCFoEX69kby34WwINpfA4BJ/L6Ar4OxOn2HLcSfB5Fuhc3JnwuoqugufVwFV7H4D/tTjD\n'
                               'L8I9Ehg8TNnA4QlYWoc7zEiEgcWzOFk/h1sxJgqovAj6Mu5RQGctfHgF90igtA58A+5hQOt19HoTtwRWW3COfRsoJQOnHXQNY5UF\n'
                               'tHYCiRagNQR4HaQI8DoG7zVmV6PfjYyayaiZjJpi1EQcaopRU4yaYNQEo5bKqAlGTTBqglETjJpi1BSjJuJQG8qoBRi1AKM2jFFL\n'
                               'Y9QsRs1i1CRHjYzDK4XxSqHlwMtgvIKMV5DxCtFLwMsAWg2gGp0kjiQZh1GSj9F7mN2B6NiMTpjRScc6ubFOrxbJ1GA6neltTPOY\n'
                               'pjHNZ0pMJzJVTJOYWkwF0yDTK5gOYxphGmaaxTTANINpOtMQ0xSmw5mWMnU3upF1NOgXowjmTPAvRtJbIcS/GZn+r0+Cf8PSfURg\n'
                               'MTARgXrqResYjgjYDlwNjoYAdGaglInoTUVEjob2a+k6xIWOg1F0A+LgasRBIeKuiG5FhNxGk2kcz30+z30h3YO5vxUz/0tEx/1U\n'
                               'SXfRr+kB5I4H6XfIHdWY9XLM+h+QPx7FfM+mP9KT9CsAWo8IWU4v0HxajTmu4TleyHNcy3P8KG3AHD9Bb+B+iue4juf4GcztB7SC\n'
                               'PqR96LmfPkU/PcevMhrr6QSdRK5pFKViuigXc8R8sVAsFvXiBbFObBBbxA6xW3wiPhNtol1clAGZKnPlCDwT5CQ5VVbISlkla+US\n'
                               'uUyulY2yyb93ye14dskDsg13u7yoUlUAT5EajWecKkqqUCVJFaBlaraqwT0Pz2PqabVZrVHrQbeqneoj3AfUUdWuOlW/YRlhI9eY\n'
                               'YJQYZUaFUWlUGbXGEmOZsdpoNJqM7cYuY79xyGg3LprSTDbD5ihzrFloFpvTzXJzjjnffMRcxvdqs9Hcbjbh2WXuNw+ZJ8xOS1rJ\n'
                               'VtjKtSZYU61JeCqsedYKq8Z6EnSNtcHaYu2wdlufWMesU9Y561JSSlJ20vikYu1B0rykeSREvmogJW5WLVadaTFXbz1irdGcbLYe\n'
                               '0mtBLJXNconLqRZZa7Qxt1FWqSrmGmWl+Qm42WitMHZrDj3KuMcU1SC2MXe3ahFfGhuYaxSHzXXM1YtPrRzNyWaxh+Weks1GgLk7\n'
                               'ZDPyAnOqhYLGfPBj6nR5BawO8koYwuWVqkWdMqYxt1EdkweZa1QHzQLNyWa1j/Usg8Zsl4PGkBFibiMFpf7WK9C66A3VYOjfQhS9\n'
                               'pRrNhcY3zNVjJpZoTjabc7zW181yYz24I6xB105ja+6HNSfUe5rDyEdZ+m/gDvDIz+uRGfXnYY3rRTb3+5Pv1dA6D3fP/6WqHv7r\n'
                               '74+ruWWV3zOTy5NYp/Z/kt9yJ7fYsOV2NY65japA7NAcbMljvSWqxchWKeDq/LGv5H710Fggu5irpzyjTnM+evXqA4yXwxz2MaW/\n'
                               'kK7R/aTAKPPFTOaWqzlGpeYwXjn3+wmQKhAFzC2H1hLN+VrvVNvVbMPmVq21BLU3sTX50NDNMvnwpwNYa64RKJcD2z4lVSlbP4pn\n'
                               'sE9dowq4nOyW5RdqtDjMXLqKcIvJenPk92q7bNccdDTJc8wFoTnIrUfVWon5FxF5HHZ3a05JypP7uO4oZctDzGGeVKXmRJeH4nU8\n'
                               'cqfocpGmTujPli9AJgBdxaJJc9BVKBczF6Sxci24oEqFBr0LjObd4S62M4CxglLH/7VcniHfl4flTM2pf8hPZSdG+LP6XO4RpeBW\n'
                               'iS7JsUar5HH5kShmrlnulDuZOyq3yizmjsjN4hi4paJLHOQeS1VQ7JPJ0DxSdSH6OjUnv/W8msFerVAfy3KuKXTLyJilkFW0HtxE\n'
                               'bslhOyfL78XbYoXmEAabhPZ/MsZqIBf949h7GjUH3HK4bobSO9dm8KneDCGepd71ruLytfJ7CooilEfw2A7K2SJXc0AzJMZpzp+F\n'
                               'KSxzGjJ5Qv8Dcxoy2SLAXBDSOZrzpa/nEfLkcbGIa0rcMiyfR5+Bu0cliYXccocn2SzKxHzNwacScut6YJ2WmerJHIF1j4Bbra2g\n'
                               'JZrD2Nn4qtF1x2BFCnOX0Gs8+t3C/UZiHrKwf4KDbpt1j5SXhMW6b2aZdNmB0pcoT3D7yCN0htsnczmIEcdyucgtw/ssLo/z2o96\n'
                               'sZbLsVbMtSV+BhmLshDTULYgJbhW4JsCXxv4zirlL5RTdI66+V+wFNLfLYhblPYA0wkcT9vA3c5cC/RMZy4A7wu1FLx3x7+Vx5/E\n'
                               's7WNx9e147n2dq5tQb5wa2/g2rvr6D8XCEI/AAB4nF2Rz2pTURDGf+fcNtHQliQNWBFKWoooRim2CP5BipQiNSEldCMFMVyCKDdt\n'
                               'qOmi2+4FFz6AjyAu1CfwERrwb6t37bLb+J2Te5u0XGbume/7Zs7MHAyQY5P3BKtr1U1K4f5uRClqdreZoSQ2j63Vq2XKjXpNHvp9\n'
                               'xoUbLGPupDiTxIFHMs1m1OVq2HzdohKG7Q63o50w4l5ne6/NStf5NZ+B9xfkrf6Bjwa1BxWzXFQPr8yiWbc58858Mkc25/NcluUa\n'
                               'BdbZ4CNf6HHIb4445g9/+cZ3fvCTX5xIW+AxdT7wWZreCDfUx/7GgAkqPEw6Kcpm/G2uO8MbP2PMP/HGHHgj4YOB3nROEcu0zE2T\n'
                               '1YbHVHlSPee5pOgys1KXmVf9Ba5zhRv65rjJLWGLLAu9w10x91kR+ohVlrSzJ0JrmvcBDZ6K2eKZJntOiyoveCl0uJuc7K2f3qrz\n'
                               'ONmoY77q1rzMCikLi/10xmudOuPf3SQf6j09pVFaaUpRun+jc7rloaKoaocjG3cv2xvZ+1nlWeZ85kDp8KLvJ/4PwQdmMHicfc7N\n'
                               'boJAEAfwAQV1/QJFUBBU6laF4nea1JO33noy8T18BF/WkxebHtrYpjOz4epvM5vsbPKfAQ2Ig3WCHPUs0PH2sQ74xs4eD6zV7+V6\n'
                               '+/z6/rn//oFeKBpmWVTrDafjel0/6IeD4SgeT6azZL5Yb7avb7v3jyNnUO4ZDA3EMykSx2m3qwzi2FAClO5TslyGYeiToEXUgs05\n'
                               'itjMJlbOJUPFRNzUSaVSUqSss6aHJmQlZZZlY7QYcGhfUxpT5LGIl3BzPLXLaghiWSh3hLBGL4lti4eeRO8f+PUlPwAAeJw9is0N\n'
                               'QEAUhL95a0WcnZxFAQpQh6sTEsdNtKEgZSnAQ7KXmW9+EKLCgIbo2mHHsiY5bmneFX2vaekZGAlem6TT7XJ+b8h0Zw42ZS6+T/Bk\n'
                               'KuHvHxG3B/IAAAB4nGNgZGBgEGBgYmBkEGFgYeAoT88oYZzAwADCTHuAckAJRkYIn5EJiL8AMTNQLgJIs0DUAADb6QZ8AAB4nK16\n'
                               'CXRc13neffs28+bNvu8DEBgAA4DEQnCXqIWUFC+pXdVxnOYkjese58Qntdu6TZPwAVQcJZXtk9pxU58uqU/TNHEaxz2WZJ/6HDmk\n'
                               'LUvURlIkAWJfBoPB7Pvy5s3rfYPBcGZESbSVi/V7c+////e///2Xex9AAAAI/AKoRf0X/rXBXxpwBjwKfgF8HHwKPAteAj8Fb4FF\n'
                               'RIuYERfyceQ55OvIf0H+J/I3yPeQ/4dcQa6hLGpAHWgADaNH0c+jz6NNjMR4bBI7gT2MPYH9IvZL2K9hX8b+FFvDdrE0bsQfwf8V\n'
                               '/rv4M/j/wWPECHGMOEk8R3yP+CHxY+J14hapIZ8m/4ICFE0J1Ieob1D/jfpf1N9SL1Al2kGfp5+k/xH9SfpP6P9M/w/6r+jv0j+g\n'
                               '/55+lb7BBJnfZ77EfIX5BrPEbDJxJsfUWIRl2DD7NPtP2X/O/h37A/YK+xr7NodxHGfknFyQ+xz3f7klbpOLczmupkE0Yc2kZk7z\n'
                               '55r/rfk7zfc1P9K8otVpf0H7Fe1/0v659or2mvamdkW7o03xVt7L/zr/Wf7z/Nf5/8q/xr/Nr+hQ3eO6D+v+se5XdJ/WfU+3qovq\n'
                               'UrqSThaGhaPCvxO+I7wovCT8VI/rNXqT3qUP6Uf1n9LP6/9Kv6zf1icMA4ZRw5ThlOERw1OGjxk+afh1w383/KXhO4YXDS8ZJCNm\n'
                               '5IxGo9MYND5ifMr4MeMvG//EeNWomPSmMdNvm74Iv140A/ND5svmvzHfNW+a98wZc9ksW2yWYcsZy8csn7P8nuU5y7csP7FsW5JW\n'
                               'i3XIOmV91Pq09V9b/6P1L60/sN6yblvrNsZmtXlsA7bRc+ASAmjAAIBjCIqiWNK47RaRwNrB81+CFjLCsjSrYZqjAZ8vFPI7HPn8\n'
                               'XjS+W/Idmx4bHYoMDIT3MQRnOb1FAGHxkjYUCvnsimJ1BwLBgF+0+X1Wo6NQmjw1MDA4EAJm883Fnc3N5MYbCwc8CMhjHo58poUo\n'
                               'iC6h9j7M9WFbB38I4sHbN1NNhfdPTEzY5XIxX2TxRrVaLqmtXKlWYxvLK4UCKIkGpbixubm2lSd5u9vtDg7wJDJPIrA1m8o8QmhE\n'
                               'oLSl+meQ7uQD0WWk5G5KYY2sQj4QC04pszShMxLV+M5em9vBrIxwfPcspT5c7+BfhXhcSmZk2JpNUJSkoydnBu12uyfgNkizszMz\n'
                               'A85A2EemV1dX940nLzwyOwt4kfP7uKr82s2NtbX19Xkys5WkBYGeN0UigUAoFAwGvWaQKac2trbLNNEnGd/mrK6WCLTi5Rb6DETH\n'
                               'OM7l+hll0Yq6OM+nfg55Pq2uS6GQq9KzKmk5E4vFSErq4c/r0ulkrhE5cw72yRZMJoCKunQymUpnJyePHIGUPXZ7rzZEXSoV39na\n'
                               '2t4pIJiW1+nSPfOPQwrdK4H24f7Pi++KD/QXa+vvAIXa6KAvBfFB3y9AfKKUyqj2ViwWE9Hozk69vrq4nqlLnG98fNypFJPRtdu3\n'
                               'by/dXX7z1i1ZprU03MREtVyrIaAmijinI1BkAT4ixSONRmlvY2NjfSePsjav1+sU6EQ6s7MTjZJkdEcy2ohms1lvIpe7Z74NyXTP\n'
                               'pNGHd/ow3Yfvjf+iGn8SCfEDzeiZDzKj34USnO41lbm5C49CI9mBLRpb3try+cZHPbC53c4hn29r6+Zt+EnL0qYempsDTvFSr9lo\n'
                               '19dLNKbVHmKuhcfGDnyfttU3vt/GB6v8B1CKszxsH0QSBIoibCWTW+ADiNO9zgZIsNfXHOJTELsPhGsz7xMcTPXx6VHRM50IA/+Z\n'
                               'AufAfA8fBI5+L6zpwxN9mOvgViQYcmswDNO7w8fnTsxOHYuMBqETdnv94bFTpz760V/+1NOwzYIPiaKNc4Ymzp8/PxcJB71en9ej\n'
                               'a6xuxlpKI9fX0tUES/XoxwIHPXNv/e67dlM4TSNAUhS3e/LcY0996NFzJya9dp/fj2Cgidu9g+Gu9XPf35R0utfvbK+traxAvBkv\n'
                               'A5S0uHwzU1CrOoRi8Xwythu73/q5IcFuvfg7+CGIvfeVF8qCyIri8wHH/YU58JZH/G3L/SeQUvi9KRmJcrbCmNwmRngnUXsvUfDO\n'
                               'OPgJNd8IWR12qyU8Ctvg+8ptKzQUlKBxVJGl4v02Q98cDrTjhSO7tfVEB1+EOCjLkcj7cIbb73U68iAc1RhpSZ6cHT1yZHAwFAqM\n'
                               'HzlSr+fLitJoNEV7rlJxL+4kE4l92JIbsZjRGPDodHrAiRryS//hm9/6lt1qbe+qgF4Yfvn65sHO/sJvfOITnzhkTLQYk20t/t57\n'
                               'cQy9G8dC9PZbd+JFuRjP/mzMhQPm75bVyJBat66dHfxNiCfq+9Cvpat1hmFoGqBAaRSSyYRer1d+Hp2JIb0jAOPIqMdlt9hsNotF\n'
                               'yC1qNB8fAj+7MlsyPqZ6lVQqW1BzPpj0VUr5bDabyaTKydtXnn/++Zfe2knXhCBMEQdNalz/qgVBgM/nsXIog2Q31tfWo9k6Kjh8\n'
                               'PTqJwZ69UbUXV/pwvoN/A+LjWbaykk7nimUoUaVaq5YLuVwum01XUneuvvDCCz+6Hs3U9aFJaIhmJL1x/dqNnUw1s5OARDCvkEK+\n'
                               '6n8XGbuXsMXtOdXXlUqFOntCbSAf399nWYSQa1INMi+V60oTIAZjPp8tKZMPnYd98oVS2WJBMExqaANHJydcCF6iEECqGVgilc6N\n'
                               'jPj9R4YG1QyMbSrQv9E0SeCoCBDR15WD8bzWALOwxZWtra31aE2whQb9rsCBVF9/pwdmB44OTz187szMiSef+OiTMydPT4+OEoLJ\n'
                               'zPOuI0emWht3+uyF8+eHw04WTgBYpulHYSI6e3QMnOh3U/omguGl1bvr0Z39vOSzu6C9BAvZTEPauLO4eCcCvW8gAN1XvVorZ+vV\n'
                               '1ObmZolmGg3pQLq//oeQztiWzsZKpQZvD9h584MJGnkQQd+xzgdWFoAsuq1uqoP/pWp1JKgrnAemWQat3e4ODg0NeU0Gq8NikhDX\n'
                               'gEPPo7VarSqBciqZyWRKTYYXBIYJhYBXNBQbuc2NjbLCmm1mq0Wv1dDovE1pKorJZIM5jpNXSrHl20sb8WyuLCvzuIwhSLG9Y55V\n'
                               '9flz8rbQtUJdY/VZMY3x55BD15LjXbTlgwS7tRXqw3Qf5jq4pc1wcNA3e3J6JuyGbmriqUAAxxvF8ZPHjh2FbfJorVau1OuSZBid\n'
                               'Gz977tO/8rGnLl68+PBcBBwVRSdlOAKzCr9NEJR6uZJ9/a2767vx7ObcqSBeEOlg0KFBk4yVn2cXGS1HUloNhR7Wtecgb0+xlEpJ\n'
                               'kILP5xpyu3d2bi3FYrveAau1XhMEwIqaXDIKjeUwn2P9PrYib25txnM5EeTalC5ASoGNDb3+/agJNQyrPQjFAz2xcEhvvOjFaAer\n'
                               'vvDoiUcfVgPz+cdGqXJ8L9ZKn5c2Nnje49BodTqkWMKBug/Vpu7FE4AWzetr2fydl75/vWwy6qXt9cMNRbc8f27lbnKeJfH09Wpt\n'
                               'Zw223kqP7pOmF5v6cK0PF/sw0of76Rc6+M9avrgskxxJkOSJEx8+f+7M1MSI22oxO/yDgw600jx++ngkHBlxw7BnMoLULqyu4un8\n'
                               'Xi5HUUaj3u4NhdmMXqvl9SbDODCLFM4VdmH5tC6OrG8XEBYl9XAR3ZMf+cy/OI/Gm82cpLNSBv/ISGRyCn/75Vdffxv2bQX8re0c\n'
                               'zdE4/uKP12Jr13+KH+yLv/2HkNDckZCT03sZRGPWIPQHENb5DmHfZT/LkEnv/jX37d9D/DsQnyoWo/FKpZysVBsNnGEikbOnR4dC\n'
                               'Pp/PbjOYXJLURABWQ1Gj0R+Zmjk2MTGptomJ0eNjY8AvXtK0dsBWfnO7NSfz+mZKUgCJ1CQpV+Xeur603nquX19NliqZeEo7drKn\n'
                               'ijw8IfL3yEj2YUsfZvrw230Y7+A5iJ2yLJR//Oq1a96gxVIuY9gTT5493sivrysKqMNg5D43fHtlbW0vWarXRWbx0ccifruVY5gD\n'
                               'CT+iZk7vTgEvxzb36gRP1JF3EjPfI3afKuFAVh4O65a91MF/rNrh9k50dzeerjcajeI+TCK2NvfruFutp916qlksFusAISzWdrPY\n'
                               '9frNGHCMjoS9FjyzubWFwxFw713C5HKpNG+neEGvN1o0WGZ9dTlaKkKnt7m5lSrWlXl3sy7bjs3ODQZDwQDIZbJlwugaHh72GPQs\n'
                               'aUQPbIwEAEUQFEnRyDroeYK/40m18+RwZoc+4ONqBaYmomorlWSYDzdye8s3YHvzrZX9DAYDvtColzIFSq5WQV4UCaXZxAh03iUV\n'
                               '84nVlZW9bKZQTGxtrK9kUGPoyEDI5cIkqdum/ggO67X7fJ9Hy/d5tEP8ZVXvJoplKNLhgs2yF89COfOpVOw6bDduvH3txo1bO9ks\n'
                               'ozaaw7C3b9++9dZKNXcXfnjj+nq2JhuxUMBnEEFT5EpNBKegH0YUuSxCxSCXNSR75UeLd+/eXZZlBRHJts5FS0OqV0A47LU5Pe7U\n'
                               '9urqylqWcgyF2/by+1CuMz+7LKhVFQW88QZFQXFEk1LYWX37zTffvLV0XyEcHSF8Y5M//O63v/3tF67vN+zhq9Hojw9s4DyUI1Qt\n'
                               'qqVEsVAo1DGW8fudOqaZTRVopVYNqetTIXygIT5rw7Hy7m7DPjgIU2UPrTQAitJlGEJj3T4rC7t2rwXVh/s/l/pwpYPVaB5soko1\n'
                               'X1i+u50to7Syn5eBTLIUbLhUXF30+rwC7C/yDZl1OPAYVEF8q4ri81oUwzEEeL32ZrPKervO9UUw3HO2aYX4gN/LrT0ay8G8LZ1s\n'
                               'FCqVSrxYrVVKlSbWaEqNegNhYA3Ik01QreIkw+t0OgZVCIQ0D3gsMGGDLpdBA+U4kl9eXk7hnMBqbIMDQR0oq/Vkso4bYIJkZwEu\n'
                               'inpZauRT+UoFAxWJAPVaTZ7nCZIxwYzPInAo3EOKeFxCmvVKqZjPq/UdrjMZDXpBy0DrAx6PASvE9uL78XhG4UwevV5H1LLRjY2N\n'
                               'eAXn9d3rkYD8erMDvG89erHSh++Nn1f1k0goSqWUS6fTVYzVm81mvZYrxbZv3rz5+s2NrRS050wiI9cK2XyWZRgtmd1bgrb7xmpF\n'
                               '0vkDQWNdLbuwZLmchMaLMgKcr1XHweBshIm0RajX5nHoHST5GYCKRkGgwPCw19ao76+srCxtlzj/cHslPw9lmdvd3oFpXbRMGYcj\n'
                               'sI1PzE5OVirFli+qVGq5alVizOZIZHQ45IK5oNcLs/VBv38XWERDKyPFM4tLd3fzs6eHg6FQUNS1Hl79CdxJywc7CWUpbJ7GsXaP\n'
                               'e7H2NMchyAfgb1FV8AFkOPTLNrW273lCdp6cgHK65HpdbjWlApNNweWanp6emp4+PTsrg8h9uJGHbLq9PQa7dtsE38G0ijEsDB/8\n'
                               'QfcIbadH65QVxyJT4GnxS60nT6qn7h7dPMeaLAMDA6GQy6nHRYMkNRrNsiwD3uE4duxYJAQ3pujUOwKRe2cnVGKxRzUEiXXvZbaz\n'
                               'l9XzpjPlcqFUrVYq1Wo9X6tJrNUyMXGcRCt5BBkdHZk4ceapxy98+MmnHjs5EYlYDCa93en0TExMjE9MzExOgjnx0n3Uo9fvbN5d\n'
                               'WhH5tdV4CXoaoi43SGswOK8t1FLxdDbX1l/PSegsJNatv8c7uLVG0GSgs2mL2WAtlvGONYGh91+jw5X/0yGkefDkFyHVoYg/FPT7\n'
                               'pmZgm3hvDs5EsVKXQQM6m0LywSziFBzWPaOL4PE2fhhiX70+MPBePH2icds+pbwfr0uqx5FbJtxoyC3rUKATnZ6ZnpqdnhoLDcNQ\n'
                               'NDgweCQyNJROJ2Cdnc4ggnN8empq6tDKYYXbXsaf/PRWhw9RBxxHd28r0dzejbfvLO4WUjub91vHb3bq5YMb4t5q2tWHZzv4a+o8\n'
                               'dCCXy0kEZbFYzGYdRyvFXO6d8r77bJmD6XrNwCWKga4zRbvNZiJTi23R91du9/qS+80bxzF164DOeWKgXlW9Vq1eqdXgotUb5fjb\n'
                               'r7zyypvLiRIKrTtoRUFKFHFZRgh83kLgcrkGvD6HBqmlo5sb69Giwlo9PbnwNhzQm6P14lgfTnfwh9UsXYkllAeRCatqGPl9Bbvn\n'
                               'ic4pX7zU4aTemzAMJUMugCF5cRbBC+USDKgmQeAZqlyU9TT8sIGpt6tkM7+/G91NlZoY74Ls3YJ5by+qhnVAdFSDaex2YZ7H0HIs\n'
                               'hnngclnVRGneU9rby8FsxGPjkPzORkcwDKNKm5vrqbbmfg3KM9n22M2Wx6awYABu4OmHTo94B6FvGg25PDytdQxDmzk2NXVqZkYG\n'
                               '4yJ/b6Hv3oVj53GyqTVr542VZHQZ5pCvLd65cXvnfvv4W3B074lRL7Z38OfUEyKL2+60V2pOl8sTsJMwUVJQSfUahUINIXGcAmgo\n'
                               'hCnlfI232+0GDafegHo9DhjwRESSFoycA6ZADh6X0nv7+/uJdLaqIPMIwoiGZrOZgbVxqdzU2Bx2PUMRPZ79DyGJ3qrR0pe1WPqy\n'
                               'yF6828Gt+5x6vVKF8YYgYKJl1gyMwhrZzKnzqZarOGsfnpxUD7yOnZ2bU/0H2VLv0l3RQ8MoJWX2UruLd+4sxXZ3ttaWlpb2ccPc\n'
                               '2QNn0TnP4ilQVdXSaCAEhoaHRd1wOBxyOTQac3jAwmDAAesgBCXoO4sigmEL2rtLNZ0/FArZQloSKF07c+EBSIGy+v3+9NS5O7qr\n'
                               'ofcnzRVlgJEMgYFmo/SeLLq0be67y2p08Gchnq4VCq3IUK5kSqWNgsk4NjbmoRvJPdhi8a14fGuXItXTRL834HAkUqlkUj0JETUk\n'
                               'jV39ScfI9YopPDxk07z5yuEjGEDc3oPSB2tUq/LlLl/de3Ji7cNUH8bf9aTlML8x90SC3k/ZDv5tiGfjhVyhVERRj2d0JGg1Cxoa\n'
                               'oPkZv9dlN5uMsMKAMZKmeb0gGCczjIZjWQ6TlUHAipeI5Y2VxZVVkV1bSzR4QRBYghc5naAVeKNwffHO2qpIrK1ff+n7PxLpqz+8\n'
                               'euP2tb947mvdK/G1vpNKrA83+/C9/r+prpTTxHGcxeseUVt4IOB02NhGvdpUEGRkZHxqetBINuRaqVhGUavVbYduweMCVlG06swe\n'
                               'aEojLpfb7fUFw2MRXW5j487qqqhdW1vdJf1SIrWzeBvOjFyL7qV346WeOFuDNLqlGunDf9SH3+jDzQ5unRlJ0qvXXr1ao4xGU6mC\n'
                               '42fPzJyk5Hw6xXMAEy+x3lh8Z2t7O5bO50V2cyDg8kGXZeT5bj0uwJ699tGLUx2s+vCJzTt3tmGJlMl+9zs/vBnbL+Ick0iguFzN\n'
                               '7eUrRVjNlWtZubT28gvPH50cslMgJhoVRWsz47RgsjR3YdG9slfHMBHR4AuGRimdqgBE8QX8VjRbrMBaaeHeu3DB47PHYCYw7NGR\n'
                               'Fqe+WdZCy2DlYrHo/4jBkCyV0sNjPp9IOF2/agAhkSa0HKXhSFQR7ZVcGbdbuw7tX1taXd9LqIdd6KIp2+ah2sEUz6gxEtOYoOd3\n'
                               'BVwmAUAGwOAg92EI3FldJ81+P4oPDJw7OT7o9g8PD/uMMBUP5XI1jNZD52rltYLBBqtFKXf72o2bN6+/lYlF765v70ShzrlNFpeq\n'
                               'cqOQ3Ns/PHfXA0BTraMo+IvKJ5NFmiYKl3DG6OQZ8aBPBEpmaebzJRgvAVKDASUrkXCP6Cggi6C6oFMAiqKk0RwKDbgtOh3ddfZy\n'
                               'dszG0DRtdg5MRkZDQSuNNCVYKlRrVaks1RuybPU7HA4t0cjm81KTNLpDgxY79HVBf9DncPiBCZYmvC8UnpubC/vUOy0HFXvxG3/2\n'
                               '4tLunTuKIsnzzsza6s2rV6/eXF1ZXdtY30orytLirRt//9fPv75dOrAsHMoBMgtty/83EJwoFPKZbDq+e2sTNFXhFVmpZ2Fim80U\n'
                               'GzhnstnsbrdNx3AMSZIMR+OWgNdhs1lMZvVYcKbWJGASv7sW3U8WoUfXmixOm8Nc2UsW6/V6MblXMdltTotJSyCNYnI/Ho9JEsCV\n'
                               'etc7QAyowIXdW1y8lUulajiOa30nHzoWsdlguRR0DY/BlZ156KGTg94JnwFqGuTzmoZ9YtanKHZ7s2mzISAgiqd5l9fJUxQJk7Fs\n'
                               'rri3vrFZYjkORQfMcEpAQQgzTJJQTMdhCsJ6PJ6ByPiMG1AOB0Xa7IdvDKjvZp1MJlc34D4iiIOfdCaTiyaT4fDczNDQkE538DN0\n'
                               '5EjYazAJqqtyq1fMx2ZOngYz4iVj62pyeTsXj6akwuGNiq91o0JLqVozt52dPOr1WJHoneXtRBHG9tTy8m75mXvvZs30XJpqR44f\n'
                               'P3Hq1Kmpo+c/efFM65J0cnp2fFyaHQ8Hg0YMw2jj8Nzjj8zO/iE41vc2n1kBiJxZX9vNt17XbN2E+v0+0Wa1Wa1WHSphzczBbajB\n'
                               'UC4jSDS60DkFC7znfZb6rd6Q3Xzj5StXrnS9WcVW5CtXr1y7eXNr66aIxKJtzbZOwaNRr1f9eb+bMlNWZ5O2UDb1ILdlLYsuHVp0\n'
                               'C0V70FYPku6PPDB90qp7H0FR7OAPJVCUYBsaYkSM0fv9Wpijm82c0v7TGiUAQJEAQTDoMkgr2+TM4SCZTNbt9nrygK4PMiH+/ef/\n'
                               '7W995guPABF8FZZlXwVfXmBzuWQO1dp4lMba8wjAnufAJfy3fvMzn/2dR8Cz4OvgK+AZ8Czsi9GYzqZFc4nDOY/CvsYAX8Xs/qGA\n'
                               'RS9F09kmJfAUvWCs8bLGYebRajFeQ3G33UTUpfYoExxF8bxOUDijZ4FKxGKJJkE0uz+Vs7Csr7HkApUtM1otVcx2ScebDByqBEMm\n'
                               'sxnHw4O2BR5msgjrcjnVxsqNdl/1TTnMpKcR0UzwZrt6Sx20W/Q8ZG1yqNfLC85aDTBagxOao9vM080aNEYNjxOEoNfZ2lQmIBWz\n'
                               'WaBxmtfxJoddwWheS6G4Uq0tmPU43DfFZDKZTsm0jtea3W635zBCtc8mLgEjYi20njyh2vPMzOzslHoSdTwyMXH6woULFx+ZUzfu\n'
                               '7NzZixcvPnbhwpNPLgRqDUmWq1JDfZGkWMnE1VPUbK6CMgzDylIDKPVam4sD0mRlQccQRDaRSFQW2CGbw8IznM5oH2j30cE+lzFY\n'
                               'fXALIH8ZLaTzC912oxoaRsrFTAkWMrASYASBqXVRRzPZcr2uM5lM9AIbq5TrKIkjjfJ+m/o07IOjIJ8pzwsIwZC0y2n3Ol1qtSMQ\n'
                               'C7Y00qzBRDubTmUyKEpAx4qRQCrl0gv39IsgiqIAUqMR9ILegCswDPEUsmCu10uSwhhMQJGbmACDqddPN+ttvhYoGgOzcbhRMGj7\n'
                               'DNkUrARSQwgDYx6M+M3wV8R/bxZVCa1mKqjRYSYX2PLeTrxKGHUEzXbbso1krEdnTx0LugobVcVg8zp4zYJxV1E4m16DVgsxWWeB\n'
                               'SRLfub83wFFkYS8n0Ty+QObqJEXWDndHCH6ms5iYpqw1aC1eu2dsNGBdwKPRnURFROGERayS2Il2273WHDQJeqqxQMENEYPL2ezm\n'
                               '4zZiCOcaXCBhvuwbGuo92T8i3ousl0G+5zObePn/A5VVfWQ=',
 'lora-normal-latin.woff': 'd09GRgABAAAAALBkABIAAAABKEQAAwIMAAAAAAAAAAAAAAAAAAAAAAAAAABHREVGAABDqAAAARYAAAFOcnlSpUdQT1MAAETAAAA1\n'
                           'bwAAZs7T/raaR1NVQgAAejAAAAPBAAAHFH8moThIVkFSAAB99AAAAUgAAAGvAg6srk9TLzIAAAIQAAAATwAAAGBkDvNrU1RBVAAA\n'
                           'fzwAAABZAAAAcuiR1ahjbWFwAAAE5AAAAfUAAAKWbItslWZ2YXIAAH+YAAAAOgAAAESJ+2mSZ2FzcAAAQ6AAAAAIAAAACAAAABBn\n'
                           'bHlmAAAJFAAAOEYAAF12vs0N/md2YXIAAH/UAAAwjwAASNb1drVuaGVhZAAAAZQAAAA2AAAANixrL1RoaGVhAAABzAAAACEAAAAk\n'
                           'CIMDZmhtdHgAAAJgAAAChAAABGw8qjDSbG9jYQAABtwAAAI4AAACOCzpRY1tYXhwAAAB8AAAAB0AAAAgASoA0W5hbWUAAEFcAAAC\n'
                           'LQAABOqNuLSZcG9zdAAAQ4wAAAATAAAAIP+fADIAAQAAAAMCDCZvHctfDzz1AAMD6AAAAADhjRO9AAAAAOcy1g//qP7xBOoDqAAA\n'
                           'AAYAAgAAAAAAAHicY2BkYGB+9+8dAwMr9/8V/wJZXjEARZABozQArR0G8AAAAHicY2BkYGCUZshmYGdIYWBhAPKQADMDIwAW4wD9\n'
                           'AAAAeJxjYGEKZ5zAwMrAwNTFFMHAwOANoRnjGIwYdRiQQAMDQzqQ8oLxnSODXBkOMPAqiTK/+/eOgYFlG6MaUJgRJMf4hWkPkFJg\n'
                           'YAYAJwAMxgB4nHXTS0hUURgH8P/3nfFVs9BRi9FJG+f2UGfuqESTNU425oAbhbAiKXtYKpEGZgVBL4LAoDAqoXWbIgoKokWroG0U\n'
                           'tCoKghYhQQhhqJi3/72MIlMufpzvvL9zzr1agiYdceZWYl44P3QYCX0F2zPJeBKlXlsui2YRN34kpGtJGVVSSM46C/qYY9JImAlE\n'
                           'dQ7NLlMB+z9iXrnAPXs5p5tzQoxHGSewXa9gjU6h+h83nXnzDQU6hiK9wDO4jqFefahZiSlimUGhlqHWsw91GuecKpY5ZA+CWouI\n'
                           '7keFBGEtk0cFS/U856FLgxxXjKC5BEsPY4Ong3uswJxhuRfrdBfzb+V+z7jWO2zRRwjKNZSzryKXzCLfhJGvAd5JMXyLxMFmPc18\n'
                           'L3LufWyVB2jQfvTqELbJKQSYm60xvkMV/BrmHmm2v+UaTdjBuEFvIENjdJJ6qZlO0AEapT7qkc/OT1OCmE7zzULcpxIxuYoWGWF8\n'
                           'B7VSACxpB/AbrfiDNObQxraMCaBVVqEDv5CSTwjLB1R7fbf5bRbCMimE9TnPTm6719eOQTq+WDIPnxdPok07kTYdSHvxRzRLI++w\n'
                           'EQHp5Pt0wi8D6CK/m4M8oXHYcghBfIWNp7yvANZTQi6jmmzpQQrvkeLZmvQl15pmPuXYaIYQNcOI+qLYKfcQxwzPfQsxfEcXz9Kt\n'
                           '4PuUIuK77t3bEcaWrkWLuv/cDL8hC3F9jRD7jtI5GqRCOkjQL8jIeWeKudRl9SyLXTXZsp4sk0DSfV/TDytvNTZxjf6suzScjQey\n'
                           'FvtK+CJJsqmeYlluW2RZ3RXNqe+mbn6XScxz7jzPP04pJGUCEeljbHHcG47iXf8FhlTALHicbZJXTJRREIW/+++qWFDYBVlWhMuv\n'
                           'YldYbCx2sQvGJRp7772bSOKDz4YYBSyJDQsWoi8+qGDXTexGoxLF5b4ae018cNfx9wnjJDPzcHNm5pxzAQtwSSZJVU53W9ulD0Tj\n'
                           'Jo14epPHNqqJqRxVbNVaYeulVe9yu+J0gk7Sfp2ubZ2ls3WuDuoCHdLVmbbtsZNjMZkSL1OyCXKYs4IOWTWN0F7t02laO+iAzvsH\n'
                           'XSr4QpyIZfyp0aJofjQYdf/6aapM5d8XU2LC5ogpNYWm3AQazkXqIk8dHkHJKUT4AapC7aVRqB1qpyrj/7GPSu5witd85z53ucgl\n'
                           'TvKGg5znAKc5JGw+8p4PHOOe7GpOC1rRGq9ol0xb2olq7Ukng0y60p0e9KSXqNiHvvSjv6h5mTNc4SsXlEfuHM4IRjKaCcK2iIly\n'
                           '9VSmMZ0ZzGIRS1jKMlawknWsZwMb2UINz6jlM/s5yisaqMfwnIcqkUds5TZfeKxSeMInKtijvHzjASeUj3JKCLObXZRxnCbivYtm\n'
                           '4nJT4miJhzYkkIifFHykOt51wqYDnenIW7LIFS9zCDCAbixnMPnyS4YyiCEMo4DxjGEs45jMJEIUM4qZzGM2c1jAXN4xn7WsYjVr\n'
                           '2MRiNtOFhcqvUrnJLa5ynRtc4wV1VP0G/DCKewAAAAAAABMAVwCtALgAwwDOANoA5QE9AZkB0AHcAh8CagKxAwoDFQMhAy0DbwO9\n'
                           'BBEEPgR8BIcEkgSdBNUFMAVeBdQGHwYrBmUGsQa9BskG1QcYByQHhgfWCCQIdwjdCSsJWgmhCfkKBQoRCh0KZgrUCz4LlAv8DCgM\n'
                           'iAyTDJ4MqQy0DL8Myg1BDYYNwg3ODiMOdg6tDrkOxA7PDtsPHg+nD/kQBBAvEDoQRRBQEFsQZhBxEKgRABEsEawSAxIOEkESTRJY\n'
                           'EmMSbxKqErUTFRNyE8cUEBRXFKQVFBVEFZEVnRWoFbMVvxX3FkwWmhboFvQW/xcsF4kX2xg4GGkYrBjnGQgZURmzGeIaLxqIGrQb\n'
                           'DBtlG20bixvUG9wcDRwVHB0cJRwtHDUcQxxTHGMccxySHNQdLR1UHVQdVB1UHVQdah2MHZgdpB20Hdgd/R5YHrQevR7ZH0Qfdh+F\n'
                           'H5UfoR+qH7Ifuh/GH9IgBCAQIB0gKiA3ID8gTCByIJgg4iErIT4hUiFaIWYhpSGyIdUh3iH/Ih8iNCJHIloiZyLoI2YjhCQPJHYl\n'
                           'BSV/JasluSXFJdMl6SZCJtsm6ybzJzMngyfXKCYokSjyKPopAikKKVkpYSlpKaQpsinGKdMp7Cn8Kg8qIio1KkEqaCp5Ko4qlisC\n'
                           'K50rpSutK7UrxSvNK+Ar6Cv0K/wsZCyKLKAsuCzQLOMtEi04LUUtbS2SLaot2S4CLiouPS5PLlcuXy5nLm8udy5/Locujy6YLrt4\n'
                           'nK28CZwjR30v3lUtqXWNrr50tO6jdd9Sa0YazT2zMzsze83e6/Xettfe9X0+fBsvJibG5giXjXnmGZL4A7wQeMSAIRhCgnkYTPIg\n'
                           'Jo45YycE4wOI/fBq/r/qljSa3XVs8n9ra6SuLlV/f7/63VUlClNlikLfRb+haIqhqIoz7IxXnNEyeqDzuVdfRb/pWBPokxRe/b8U\n'
                           'hW/CT1JBKkVR0Vq5XlfYCisIDHzgo7V6PSHLesZgUK/pipxIyFG4MgRCvO077meNHHZGnL9IuA1MtPN6lLEwnMzSz81ZRAs285Zw\n'
                           'qBHHpdPf5CdFhFE2jEJZ137DxW7JSS4R/ZXgaFBq+Claw0E/qOKo/iFIWFmp1wVREN4yKI9wE+d3IlpvEd8iPpT1X+fEFlrHe22r\n'
                           'q12sD+EEhSiKMiDHAtVvPdVvNV+31vpgv9Vyw1rrJ7utDLJS76PW2u/p9x6ag4bVX1IU/Q78JapBNXucQUwtLEariQTD2DDPi3KF\n'
                           '1654zsCI0KNWYcK1Nq7VGMIyhWcrTt6XDA2hi/ag3+rDsdHEjniI+RKTDburmXmEv5EZjUQMp1+X/NZXSs6oc3H2B2F/hsOiLvvp\n'
                           '5igP7PBWUg+iHU9lE0ZM/9SXGKIDsyOPx7BDju/Vz3uqXh3wC00BVEoB0HP4MZjLEjUGskdwOKt1BYDANFbKAsPBR74sAFhDVBaE\n'
                           'cqVcrwH8aMRACGCVNpbzGK4MvJKQaIxcMZdyaeuq23F8Xjl5Wfv49B85crJh6fzicj5QciM0PzzpR6gwHQ6HzGEUHo6jj/vkIXUO\n'
                           '0dbdofGSGR9dGt1VSCK0tHF0WkIYKEALGOWm4/UG50rHQVmo/OqL+H78bSoGFwQMcJYTBMCmiDZAk8e1ahsDfMJtfMB86c7aebPJ\n'
                           'DTcsTNyU9GaOHE5tvHFvKbPj9p2NI3l9HT2z/8LcyjUL+9+9udngm+Ni/eCtG+fuvGQ8EKw/D3NN5Tuvk6fBXJtVGbAhH7xjlXtf\n'
                           'xF+m3FSOopQB1inlAAACJGEFJlnlGtzV2DbAqH/f8/4TzeKBe/Z3XvsIwr5cUDdx0cbUzB+fjPvpMA4qUfQZLm5XeZPe+fY9Mzcd\n'
                           'HL4GphOh4vYrp87/o6VAPQZzyHZR0JQEs0ixtTCP3jIWFl3T+dRbwYM2pdOdp94iKJghwpsJ0IQCXPTFnfCoK+09eGfqBnqPJuVf\n'
                           'yY7HiJT3sKGfDKoColXh/gURbuSbbj6+nl3r9aA7UxNgswrUyB+Ih14zWm8N2rvXbNYfhBL9dtBydRETy2XTLNc+qt96qtvKIDP1\n'
                           'Tmqt/cF+u4W6m+rNghVmIXeGbr+xRQK1WRNQ9F19ONFOzMcl3aeYbMhTTbcQGOyI85yEhOvRR9DO7+cIzU8RpUY4CxgKoKs/B11t\n'
                           'UJQ+kkh0NVNVzSgxHX3drSu1arVG4FV40soTI2MwoNuPfGhHZuftO2MLM5JOiema+0dq580lp6/f5Gs2vc6Y86dSwIp9jkYsuNWx\n'
                           '8sCJuVMnJ4Y8zuIvxnbmC9uvmt3/3hWz6LzBDeaHeA5/SjZ/0Gqz2rr8+QfgT/MM/lR48vxwbfDSyRm6Do4Yaz3fvewz6ydES46t\n'
                           'fcTkA9zsfEj9uJ5l4L/qsYefGrzq7OwaQrXn53U/6F525xG5ASfYHXQmlD5m5B58rAYEf/jsofsgujYMNUEzfFTiPxtbHlCDczxm\n'
                           'QOj/0ye21sk4B0+cVmVc0GT8q0SWfSqiU/1W8wukVSIcUCVca7W8CA2rndUX0U7gC5gcUZWtulInvgrsHOAF+Jo8hXli64CyC6Vi\n'
                           'gBc8LMYGLxPweypeZA6HLYsOZ0jggggH7bohvZlBqDqKPiNmBZUCb07qfOld1/b06WF43pm+UpOXCjxTMUS0SwYwiGIA1CkKyGQS\n'
                           'BDHnlJmNNw4lOHvQ/oP0ZCtyyB9zXZYoyfwN5nCCu45NuEpvJD0f/wZXdCCUCtOConzEmRPfVy5Yw1LO8989OQt6Zr304Byg9p8L\n'
                           'NZlvRY1C1ksy/uLYRMRwjud2tqn2bHnXk2Ts7Orv6Ktg7GXQbiAxj2XOwNvoXvRHpEhh693nsQEsVuAC/q/wCYNBZAWO73WTafgy\n'
                           'dKPRZ7J7MjafBwwIrcMIzAgbZ78S9BsRCxeA74OPDHl8Q9gSMGfPz7/XE7JhL3bFXT8OBhjMIYwRzdA/MR/55rHQxGTYIlhiR6+8\n'
                           'siJkWY0ET9qN/pZLkrEynSsDrVbQt9F38plrwogvpjrDToi8EOknVSHucIRCDsZhOv33hNZhsGRPAq1FoBWRoJbluC6VJI5je9YL\n'
                           'wcxX2EEm03hP53KT04RoMpn/K+gzIkfEeS26dohQqTL9C3EJYwd2W0VrZ8VT1myVD/j+E2fEQS46ZgiV0bcGp+L0d0EzVFRqJBpU\n'
                           'bf8Qdb8anZAY6QWwuywlE8vbi4m0aEBWg4Ce+Q1gdN/579ieTO+8fde+O3dm0jtv29neNxqMTB5st88bDQbHDznGL75tYuzWSyYn\n'
                           'T9wy1r71xGSqtvuE0r7hyGh994mGct2F4ySeVJ8J1oQ8s/zmTx3ICN4UgHPNxLw5FvzsmqFRIzgVF7E0YZVHDupD1Fr7qX67mfrb\n'
                           'gfYH++0W6lsUoS+3+hn8K/wKfBKpDIiEiOT4m9CID9c7ySKi3oQ8/Erk9WcDkTfnch/dPX10Q9Sf9Gac/h7MeIWaHIxyREFLMiCC\n'
                           '7/pfBSLjwRCgAsIMoZcWSRObVVboOAQ7GxH+anYc3HBnIjnrv+gDW9M77tjrnw6gj/QjnsewDuc6fyNN+Wv7ZyFon7l+U3VEC3x0\n'
                           '/wyGwoD8c83HjcY9Hzk8d+rSaWxi1sKejwlp4Sn0jiFzbscNS/vfteToRmqzkJHEqfr6mFpNR0BWSHwfkbVQBTSP1UIHjeODwXXt\n'
                           'spGDd8zS2Dd/xwU6wYywIxC0//YjrI8d3t8IKIv5qO/MIBtld4zL2zfm0b2a8UQ5VILEY2WkMJViA7VYL+YfBRuQoGpnWVPy+DWM\n'
                           '0a6xl/voGCe4pb6RzUOe8fY5He1buOMCxsqoZl539IC3srHskmwu/5mmtySj5LZxectMula3kaa/xUcXkqNpHqHOZ2ikzn+CdsH8\n'
                           'J0iUS2Itkprl6UHpZAi+AF3h42eK6cuxWimYG62Gznv7itwT1PDkkWlPJu+PFiOSvXPbGTL7tF6UUpMynjh+63hPaJXLj87bTT4p\n'
                           'lPVaw6+cbSM0Dl6FvwL8mz0r4wTZ4wWDYc11dj2noTfjEJD3cAO3+QF+Nq4cOXhtAwW3LHIBdtoZSgdv8sv81FCYd0SdCFvdbiuj\n'
                           'bCvy2ek8uDfHGewlXiOzqSFvGXfYsv6LfRlP2FsNX8wr4Ca+1o1l0X4cmh1ODCeILHwVYfAII6CJFuA4yCpSMZFQFvirpsuRhCxG\n'
                           '5UpPQMl00AN5KfoqnVxstieLS5nEYjuuXLgxdyCurxpk/WWb5Em5uJhJLIzGXblNo4nzU7oKer64oz5bSA9nOKdcnikqO0peT+Yf\n'
                           'du31N5K5VpZzJkrTRW9LifKBzD8RbwVxEr4IJFVSsTFRejCwYxnAGlXCIp5CglLdDvTxKf6XCR+NLhirxg14zoD+tbkso9PP9gO5\n'
                           'kBJBv0cru7//fRg9CJQ/pflCVp0KjpgNUgka8HsMw3XT8X4kvRr2G+zpbVMb9mYQmbio61GYQYSlsQs2bj4xAR9hLn+MPyzFba83\n'
                           'LlopT1+3jDyDPu/5iWv21dK77jzvCe+c6sOJTKlowO8USST/B+FR1lzQW4N2aDDUfeso10e+Gl7ijwpdf/RB1e9o7af67WbqmwPt\n'
                           'D/bbLdTfkfxu9fXV3+GPwizkQd9pVU+AJIi9RGKFBDXWAitZXzNQjE3PoMmfCS7aJtmeR2WOc2d97pwVg1cNpAJmk83AJrgnsgUW\n'
                           'G2ze3EzJjLnKmACmMUIr5ebJ8cYFkeh4duWqrX5vzKrJRbqudybm3/alO4nUMRAPvgz2e8MgIn4NUZsmiCoBuo+PXsMHM2Qgkkq+\n'
                           'RwJB6bNOTg9AXxkRHc4ka/Pbsd5iNdOSkjaGTJFE2GwLDtEm3uIN83ajwW7mktwTETnA53cWAh+AeMvoNN4DFNRGCQVhOt+aPD6a\n'
                           'Wyw4E7Ggefcnbg6Ej112JJDbVfBPRhaOTJZEp+xUgz+d0Gq/o/PabegvvGWPp+zpLBHaTCBq7wZuq3YLQCuAs0timAeuqxSuo4aB\n'
                           'gBfa6mWidkJd627oBcfWohK5bWZZYFnjkGQDpxmzOy2uKfmAt+Dg0/w3Qo0if3lspmF3Rp22gO23sttkFZfznpLHJXtAXcPm0dKj\n'
                           'B08E/RGWgMbIE2MD59f/KDap+oewLjsaeLC4d54XC6Ia0opRR/DweGw+4RvxY5IcILWOeQfQNNK1xQrdpyhiUK2wOktk0voyBP9z\n'
                           'Bo4rdQ3KD4jV+JTHo3MEIFDNx0zcZhPHg0gJ5u16u8vMJrlvl8aikTG/ZmVUS3IFYpN1FbZUCt1kCwSdQor9mNnnN6sTQLfHx69p\n'
                           'uFqj6X4eo1XA7wAtH6Fm/utoBwo6fyjwDw2Uo/8rNOBXB6JSkCdiusrAe09XnuB/QEvMMo8Mvaws0/j022xBdrXZjBjQi50PCgHH\n'
                           'K5O7I4b8pt9/Q8wJOry848no6WdDcZsObVr538QaRiAr/iXWUSUSB4ZVkQNnRFyPqLqhBHGw4KJk0tgt80LW1otXbEQ3SS01UYXb\n'
                           'aB+NcWRTdnFheO/FZWsy6x+1GfWchxcqe4ZXNgNnMFjKD0Q2jskI54Kp0QBCTq8tIs+U81MZHrWjbQgL3X4jb7IGkZ+L1EO7D8Q3\n'
                           'bkw4QpCrofRvkT1QisbjQcnitenrxNqp+OkQVuMYyPV1N4b7rZl+q77Sb8W/77ei4bW+4X4rPTCCt99q2Lc2wmv9VqYYhvgeWvGP\n'
                           'gYfDYMm2qNWFPv9IJHcG/0QtOuX1hoEqNOG7LNQVSGtVlqJKt+r6l9PLjT3Hy9ZUPqxYGAPrZsXcynB51iVtrVU2FTpPGuJz+cKk\n'
                           'x+MbnYiM7JPkQ9HcBj/S0ygy306QSAR9d0iW5aLHMUmYzKHR2EQ65DPwBksIeYXAcCyfTBSzBzcbtl7eLEa5dFnIlauZYToWthVr\n'
                           'LHC8GI2HUCg2lUlOEokxArUS5DV+UinseUziPSvOLmXdgIaJKtxaQEM4sYjI/GdLHsYvLeXHL2gtXDMd2RJyR3dF6oHirByZroYn\n'
                           'RHy5w69Ot9HKdP6PFGxfsbz9xmlPLHd/bVionz82fUEz6CU6kYLZeBn4nlxfLYTnRw1qfacfZnX5jEJTl08lZg6MNLbl3aKHN5iM\n'
                           'yYxt+rzMcqWww+31zi85Rq/cUj20KR9phIUgCg+ZeZNbZE5cOHVhsxzj0lU3kbnUqp08F6RgSvWwJurrak6VBs40gDOJtfqlNuO1\n'
                           'dVzqxVaqssma7rDabINRQnj00PDk1QvhCVbjVhG4perNPTR4ua228BQ4KPdwoLyQwDg64Ri9YmnrTRuclrvWuHb62q7C2D3WYLyU\n'
                           'kKw+Bwq5nCMXzo4eUABpBjj3H7QHMqfaGu8UMHUVEEBGJs5KIf5JZLQgW+6mTWAOCD8R3To04lc2lxMrbmxOT+RGYyNCRdLFxgN1\n'
                           'f3bDkTqqXDITb8vWQDmRa4cXHcMXL9QOLuUwDiSSu7b6lwIzFhtOY8fQuK+RPPVn5226fTmZ3zsdXZrOYjxyaOT45V1+ov+A+fVS\n'
                           'kUF+AiR9rwoMk0p3VQUFZi4dH7tiY3q+Eeo8GF4YCU40nG7f4uZHVvmiPLLkmLh2y+wNG33KtoZh8coxISESWUd7QbBnyKxqT1uF\n'
                           'WZ1TZ1XXzfvVdtrcbQdbsnmt99P9VrRjrS/VH4MmY4CkgtVG78SvdjVmvZB2V1f4Cs+w/bCb8JsGp3TxlsNCKcZzbhbTjMcSjNhO\n'
                           'nUKIdgQd3w66dWjrVmy69BZ72Mt6UdBisDImY6zuv0imOw9yQRKepAJBJQaZaY5UJKKdl/AwHqcmwEodAERdjiqJLo6euKpq1NNi\n'
                           'Q9eAkQsASkKUXvFCS1RUMQahYNcUnagc8u85WfZnuFC8kc0r7YPV8KRkjhe9Xp+RdTgF2iPp3f7mgQYrcfE8Y9w6s3SymZnbmdtx\n'
                           'oLyj4au6fYHzxuMlj7ci15tSrfNSsh0OFiJGSzwYHWWE5Wprd4l1SVmPT4RAnbPrZFFoRxu7SvqYxz1E04GxenIsLcjjmbhsJ8VB\n'
                           'V9VfaqIPxdpydjG/pVWcT8G8gBkBjrxC8sw4gQ/4SQzgXDcPznXaq+VkYq8HOgHzoDTjcwLuzop+zcgJSlPauYS6E0am4u4dOxCK\n'
                           '+Dr/ODg9/zhg755k/a4TVz7avU1kKgYS9Cr+IcjUZlXScIpIlNqKOoQCRUN+LhOTBXC4b0XWYPx84ImXnPWs1f6zdHbSqocHDqka\n'
                           'oLXa/5q0MtDqUjVAa0VPvAHaXquqF1orTcZd/WTnJeqLat+dWt8wyVNI6+eAsiiIrOo0K6RMzzGaJ2HPoNNgSoEie1hks/oDZrzG\n'
                           '+/KOzksRweVHQSvWY0N6PIyeGrCQq+dd26C6EuACCWiRuOrsB6hl+nVFelot0pPidb9EHw2KOrRmrJM3OCXb9OcjzZJrmZNsc3pP\n'
                           'VHbulcqSNxUeSsEkhBxnTbt8i9NnopMBOp5nt5ok515DJCkFRmKxZtaK7+rNkGZJqBcAb2/e1wln335EiHHoswLh/sQPPvT0tQPj\n'
                           'wgzR+8HW7u3xYZ1ACd2oRfsLqfGgfhCl0cIcA7f+jlJX73BCf6WICCSiCbCcAG4NocCyXJ5mI7szO7fiNcOmNINtUa/vaU5QhI/V\n'
                           'ZrDFaw2aCIecXULMXqc3HAtK8kXXPjqgV0TXJN4R50auaa5r3oV8vNVn76wO0B9X16B11GiPfmWQfrB4mlHk11OeUM2FwPHMIH1r\n'
                           'BIJUCLWmf+fmNZOtNGMzIjonHYxLsLGBAfXvwUUxychZenBBnzS0RHP2anHoVcRfQjyEQ0CDnQqtiz9U8y0PVj6JfY7NXjE1ecXc\n'
                           '7BXTU1eM1do+Z2w4WZ0MRmYdE1cubLppfuqK+aWbF5KtA7Xczrl064DSvnRWi37IU4iNOK/rJx+m+u2qlThP85P71no/3W9Fh9b6\n'
                           'Uv0xaDIGeKjU6uegd03dqUDW6WQk0m9Cx9VxdFvhmTeiZaMPHw2efvqtUPTDPkZmt4blRXoRuClDXD+xPp6rrA9DeiF8lKCDTDNP\n'
                           '95kM8VQ0YUD87PFW8/hcay9kNftb6ZmK1Hk0MNMobIe4fW4hMnJYQv7d5VTVZ8bOUDlabnqlNuJ/gdhMoj7WnQ+lkhv1NUjwcsWY\n'
                           'FqdXy/lGMjmxWS5sG49p5KByYiqNl4g0+FcRzgD+DFmBFM+2bUI/E+l6+p5sDzhyUF2S7QlClDiSrlzzTAAENrAtPXKkPXfVdLTp\n'
                           'VYW5WZyJB6eUyBgoqae5qlqbnw0oqc/pC7cuXdp+y5zT8XBXlJHYvGCyfrgdFnX2+Pzbzmc5gtwEyAWwcSkSR58DOf3muJ2CYF+D\n'
                           'XHSDKgaX06NHR2evnI02PSrgEQAcAsCjQhcu/uEa3M6PPP7Ry5e33zRjd3y8j3bk6GT9yLgkdh5gWS1CRbgEPA6p63yaTegtnagg\n'
                           'iXT0zTKCC2dvNw2RjqMA0btYbB9rzVw9l57xWFijpFmGzunwKCeUM8XZRHxOBff+QHjsyqWVt80IjOn0iR6iUExChmTNVz84MX5h\n'
                           'W7Pj6M8AUeGMuEAFIgzGdomEAtE8Iw7GCiq7gpmwhZR87NWJmJQ2Cy7BS3tqeZeG7H/3jRY832l2FGKeYigQNopOFBaQVAr/bsCq\n'
                           'ViEefhjQ1NWsWC1xa6XWs0vc0YGaOCYAXysve3RpQxCnJxPeciRcDwZalYAjMVnxTUJjCEv1TL4qt6OJDfnKJofPGX0kNRFzRn1S\n'
                           'XLJavbFqgi/n/C5P4tPRiUw+EEwFbI7EcK48GVT9KOj8uyAi36Rq9lrxHYDJZJGuLtYBkA3zZ8fkWhJC6vZMQsuHepDRz4QpLw2Y\n'
                           'dRMjkfpEOjqb378LBYsVbmxCXBe21y/enNkwnORpLIyNJsO1QHQ6m1l0OBzuR9qbUkm5wDmTzdz0Jrxha8KEZq+eOyug33j1tJAc\n'
                           'nkkO+SCvtYQjvlTI7ko20uXJEKGPB87fjG+hAoTzeVLEJ6vrFZJl0H2rRT8vFlNuvOStZ4yRT34S2yM+qcT6hEwy4hhKzLdQBGVQ\n'
                           'fDxxt4w7/5YbC4UkIZxg9WrcRHJdiNIq3d0U6+TMyZEtFYpzsI1el/au1ufjiHZGncGMbIHAPDHDY9oVc6mXpEwUU9Pd4C5H8sDW\n'
                           'v+hLW+fJHdsRygUhAY72mu50jKgRjTMwFMyBNVeRqf7pkq5/+jPVP6ntqn+6RPNPB/qtqn/SWtGxtb5UfwyajAFUG1ZPo9+h35B8\n'
                           'VCRbENTtR6SY2C1Q96LFCClJ/9s9DheDMl8IOK3WJaOdQfoh/WajSzf+gBDwuW6n0WyiHrPQMKMV/2eccc4ecfzIHTNBQ6CV63yq\n'
                           '+zw6BM+rDTzPYFAf19tIKw481kYzdJT0g2iV/uHtjMWAa3+fMznyRofRxJp2p47CB0AyydhMI5/yhgWb4d3J8w1Wq4G89tPoFj4g\n'
                           'GAEAahbvdpfcPkVCps4zQl4UMsJjnAoWWTnJ1bkGOV3RqNMZjbo6v+6tIDGAtNKrd5NiQaIPeDCMVivfqj7JsraN1R2MSUdsyajZ\n'
                           'LegL38lZ4iN77Zx55uO+RNy39E6LYMn9tZvnL1qxO+xLAWM8dhtbK1lD6SEMcOTKppMuj1mXChg9qfC+P7dLLKAUvbddyXEOWrVC\n'
                           'Osh7rRo29syMggCju0CjBKm2DNKtB9M2fH0w62bdTkQbrZJlKCp8xCvqik/q0kbf1WKaNzqdzMz98Th7Y6Dc6rwUCLoCKGSlGR3m\n'
                           'WGHXKFpuTDoAJT088vvxG9tCIa4HoLaJSuehlatHiaSp2FRpvaorrR+j1tqf7raDXJ5HKEnCn+8DJWoVGBGeEknrFYFF1TsySSQ6\n'
                           'guYvxVMuQ9CK3tH5lyGO/et00W3wW1PoAk420PKY/NlQ510Ot4NOTCY/380r8CLYw8le/KtZujcoVazPMvv5Qr+AUSa+d+vW6y+r\n'
                           'bq8KvIfDtLMUys0mfyGGOezvG0KMO2uBMDFqN54Skl5WgpyNsRmG7MmtY3Faj/spKun2KiQwhs4DXEBzMhryvYB8WK2tqIi7Rmhw\n'
                           'w42ztwx87jJLfpsijxR4m+Tw98DxSpXNVfkz6y3sxmNVswV88LUDoLBryMGEx3OL56y8YKqO3oYuw9+myiQWY7X6cOUN6+vEpagG\n'
                           'uleBIZVhYG9EXRr7QKkUa06HGY/EJhi9zu6yOyPNeL2JkH1IZ9JbjAmX161zFd1inkUo2Ixj7EFvy4QCGWkoykXBDwlOvdVoEhFv\n'
                           'E9O+4bbUkMI+vY618j4H58nQHGvNuB0RH+sE5EVAfjUgt5MdYexgLE7KgpojZzQn+L3cfCazUMhvSKP0QjKVZVORdI5Po7el5gvl\n'
                           'Tfn0fLG8KRtDc+X4VBrhuYo8KRPJ2995HS+CTGc1zrDEe6jkOyt9T9VjhFpWVl3vfZIbrTgLmfg4ux1ZOJuJG7IM1aLxiF5aycQb\n'
                           'HDY67Wah83ohiT/WeXV4by3tR+/sfDCScjFmuyuRcPsz2TjavK8ccLFRoLMBFr+u7oBKvuleJBopi0caor99aHb+4LBbah0czzTC\n'
                           'NltkJJtpxhxGPlZ3TFx8y9jYbSemJuG9De9yfc8JZfSGY+36npON9P69C+puOxf8mYenurprVDQjr4WLC9G4nb6OezxCVpTSfBhL\n'
                           '5Qj64ZL/3tMfY2Pqqh3Z3Q4j/EKVLKqi1nDr65YdSJi3bk+Hob/HJx9uzMUnRvh6MTVuMRtNEOe5vbXlanJjK8oXFurTO5n/WdqY\n'
                           'CRhqW2cmYu3jpcRcPhUwixaT4EAhga/k/CxkMp6RqY3ZxuGoHmG/fLe6y+9F9HtANDu4z7K70bJ7IoAUBWrl8uDSQD+cH8z1uq2r\n'
                           'G/bn3IKLNxr05rnU3HZpcd7oslg4c63l5av53LjRxJg4Jy9k987U9zWCc+3zT8xd6ciM+0WIFOyCycyZI4HlheymMtmoU5yUUhPx\n'
                           'gsfMWYy8LcBLU6XI0lhwrM6ajy1P786CNFiBq68DDSLZYRrvm4sK2c0brqGKU+SjNA0h758gmkuwv2ciEWvnu+h4+OjR8/79hRNc\n'
                           'zI7U3ZahejxSQk93SqiJbux8nUZjvaj4N/g0ORFzBocCWFnbssLIdLhMZkrPd/NN4EVnfE+xywtdWhFLLb8p2K45SyWnBMnOcMZn\n'
                           '6PyFeynb3ql4Zy5bxwKTOwhCU1pMS9OjSaPD4kXjwcgdzD+ZXfLEptTC0UpXC5xAd5Zq99cF6O5sMGs+AOKMnkitT8hBN5G8+6Lc\n'
                           'UGT0wHRrWeYFD/TQ11L5MVkwIWdxXG5tKfGjxycKI16zr5oOtnJm2hmuO1Y+fDx2+KK9jUzTw/shuxwyC2ZXsri8e6tfSLhTk5sS\n'
                           '7YvacmEpK82MpYJlf3HfQk6NO1Z/jf4Kf4nUw8RuORu0QE+WRmthbXPp46xDDA2x1bFw59Vkzo0eitXSCcHgcWC3S5jdFC7c+b4Z\n'
                           'hGKp905vfMdd79/tTpDsvwmcoIATIeDFcM8idGvl/WUmMmEqCwQ1byALyALZwEoW77WFEi66OJHKzsiL7Xh7Y6KyW4mPxnOL+clL\n'
                           'WhNz8/sUyB03HsgWEB6vyXVpm8OZGC/kNo6683szhZksH99QlScrrHdqOTO2JZFEkyPVw3JyX3x8E7o2sBifmEYoqgSVLcROA15m\n'
                           '/cyt7W+ulNu0mpdqRHSNAU0TN94rVgRANSa2xATBzTMMUyjm2wmO8aw0W1sK/MjxDXN7q7wlOLK/EGrmTbQjXE9lRvwwgw55xCsE\n'
                           'wM8MmXmzEMrO79wRiZRTk8uJiYtG6wdvW8wePbyljKZgygr7FvOlZTKBSRLhzALiaUBsoG5UV7jvAkfJwrXjTFuo8A83xzz0B7mf\n'
                           'E0t4Z9cOHvd/SrWDOmIFj8N3M/8lK3icWMG5CU+zut4KppfH4kJpUwOs4Bf/YCsI1O0H6nIqdbeUSQQAMoS3nGlRwjXVBK6ZFLJu\n'
                           '+zNEC0mh8xsmlrB1PoveGTp58kDn/yITOiFEbcSsxHxK6kyrAk88Ck+Mg1UxULeVyPVuuC6rCG4Pk+urVn+NRdAUA3XHfnJ9GO4n\n'
                           '1ftvV+djD1yX1Os706QO/wJYqV/BNa3V4bgE+n7W4cVfC0LfHPR9Xt09+D6ITmXqXvgPolfq/egTnSe79584x/0PQDhK7tfh/svq\n'
                           '/T/p3v9C9/6nO0/CfOZQjnoO7jvJGSWwgTVNFiCgKyv8YtA17rjUgzDZEJ2TMsGX4tKWzictnBGhCJGkUVRGE6ouqBGhJg3nWInX\n'
                           'VFgNnFU7OxquBdNCOOAJ6/S6IeeQXWokg0rEUa5EZMOKP+P26FA5Pa54oi0+lHQ7dFbGKCB2iMuGxEKczSpxT07ATnE/YKijIhoF\n'
                           'DCTeS/RzjgEfGI1EBnwgYzgLndYb/j4y0nLYXDadjpYFWbbGojqbidbTctTkgzCG1qD6anJlLJ2uVpcg5hwO2gQkWPRWPcvWgs4k\n'
                           '5CS+qNlTwMht11kNAJobcmUCtaynZtGPpsozavUYldAUIOZARoHrRC6jEI2xIJccxxPGyzXmY0HXn37TixoN8L6HbkAlP4pL5gDi\n'
                           'Oq+gmCvuggm458//lMzB+OqL1OeoyylLdz9El6IbxGhM9IRjjrjPl0j4fOoJvcnVJeqr1FFyxkOU27i3BaX7FcM1PgvAZqwG1hcW\n'
                           'ojE2/FnOVh0L0LTES4FawrNhBiRqCp73BawDibqfJpJ0P0Wj96hWZon6utr+gE5rN6jtgA9/D/Al1B3wMnU/Uk9DUfdjSV3Ln4fx\n'
                           'vgrcMBJUkCGqkTnNDOC6Qsb+YMiHZbZL07+g+72Fgrdz+Hd94jDVXk1Sn4Pnq+OwrEBIU1hFHUGj8u4zx0G2zmEyELp/bSAYKQz6\n'
                           '+L/UHdsgU4omJorqbNSsbNDSadLN2HRricQg8p/6K96MmBjHSKgXpFKA1jNmziHwpT1jy7vjmC5MjmdZ0ciZrI6slYtEODEY/FIg\n'
                           'LiQSXGjLSLwVE8IOoxo8Yb/gn8hVN6dTU41ihrPytC5qMn07KLmjUbcnou62TCJCv4qaLfdVztBdwNfgiv3wL6G0dV1thexikE+/\n'
                           'AdRpd3xCRe0vBnEXdXHv2NKePmqG76MWQkHUILDjfGhzMzbahW3iIDgLqLi3pM6Nm8gTMlJfQHd1JckNUlqmforOx2bIhAj319mQ\n'
                           'v03NJJMzqfR0KjX9U3k6lZ6S5al0alrNb2IopkboU8QSVNUpU3dbK+rOMpHkgN350rb6qTvODJpBgA4cxF29vYA2fKPNaRbLnuBC\n'
                           'CFJSg6kiBCc8JrMO61wu1kFjndnkHQ/aI5LelPKENwTdFdHitNt8gskRtViiDqPgQ3lLIGj1VFzYatANuV1e2mILOf3zEUdYFMOO\n'
                           'yLzfGbQzjMnp8xoMVsyWPZZgEDyjZ8g/LUnT/iGPsSuNtARUSWStSVSiSkV9VRj1xTNRpgKvqBJlyJ0P5R52fFz5U8cnspOZf4DX\n'
                           'J+wPVz/h+Hh2Q+572eGn6n/v+FrrudYX4R9qPtf62te+1nlOrWF2XsIPQGYPCs2CB9o0gjdMdF6K0T9LnXEXIQXhI6f/5wTe0HmJ\n'
                           '/ufU634yg9R+sAhXqBbhpDaPGJ09s9ByIej6M2ALDNT9qic8Ajbjp2CPDNQDEap3X7MtSc2GJFUbovbTbEtEa4+h9wBvdGBbTr1l\n'
                           '3uyVb7LfWLzVfnNyXP4reTxxs+3m/C32tyVnkp+TK58vfuEcvCGYgLpnNOqSGnVJjIArU8iPHkaHVZ5BADyFDiP/7KRqZZEfm9bu\n'
                           'TKJvDtyh6YE7+K/VOyqv1NGwgfpLSjvVdC9+cPU7akxQ0/PD+IJLR3XDqpR3XkIhmA2RnHQhhidAi4xW4EeMJ1iKiVarGCsFPfHN\n'
                           '0+n09Gb8qpjae/DCE43GxUfO35USIxfd+aFt2x545yUkK4axbNpYrEzMQZ6WFZL123DmHEN1XnqjocgeYxhrEsaqru13IeYlWtPc\n'
                           'sKrF6vkyUsFQjROvxfTkWuFRYno5pNcnG6LYSJpDy9NSpQGKGqr4/ZUQaGij0nmpeGDWPzvtrZSr+Yq8PTu3NxvBoblhYaztTilB\n'
                           'A9aHh9Pi4oI4vJxAZIM9ZQVMcxomlmz1VeMB1ZzXtABdzZFrXetCbDjZc9BHmJSqChiIUFWSqiEwpEpVmlkKmVOKKCopvT601HlJ\n'
                           'QonlYXFhUUwPh/XYEFRS7vaYMDwXwpHs3rnsdrmSr5Yr3mkAfqAIiDatIrQXv0L2dIhsmGdokd+EkOkx/TdW6Zdb9Ot30y2CG3q5\n'
                           'tV6IDtcUVq4hN+r8B3TDr7xua9H0VXQLpKbrz0FqHlBrmXCNLgN9SpBr+PYD1Ge0M0jox2gf8IEjv1LBijYs9gKfbh1AOUfbdRAN\n'
                           'QFpnNXDekBiJs+G/ObMBvwrxQTvYiw+8c7PCmQ0ElQeeTmZBph5Y/QF+j4rrFLwjgot6RMV1TlRnITj7gd3xqT+BUZju+JgKrb6G\n'
                           'foRj0GInpwJrCLyVqMg1hbyjcucFZA89/o3jf/P10LXXM8itQ/bgC/h07Wv0Y/6P44fU8zAwwsu9EURZqckK4vXqu8j/OPiNx0PI\n'
                           '3jkauv7a0NeZ4Gn8QrDzku7r/ofwx/2PETMJ3vg1tBnHyQz2no9K3ecyCMJbe+hXkEKov5rwGng7tWfvOUva+EzoNP5VCAYm0Q36\n'
                           'JfKpOQJDdBXMGrz+wbhs+ja80C9/Av9gLOhF3adlEqTPnGlFvQffL69+FPKAW6kFag8gMmhVN6XerbrlMVk/6m5HJsuEJJ0nTpH0\n'
                           'AQ2x0SRtJYkciXDUIl3/Bx7Qf9/3zn359Pbb9+x+++5cfnrOE4mYGH1wsZAeD7R2DYstj85kZDCmnS4+GeYQvXxqW/vgdKy49cJG\n'
                           'dNtK1F18+4d9tYzXGgQdjTql87Fy6NYNY7deOqfXV/df3dp0rMHqDNHSiH/v1sl55dBiFmKs2cmWx1uK6nRcYTZ7/T0tRj+898qx\n'
                           'LdcsxTGyplIepf5348eurup1mZltcrkFHImBr/gK8GYYeLCjX2dQ4O9AihIgMqiWi2sVXhbU+EANDrS9SFqBWIsStBPybC/lIZyw\n'
                           'Z1emkts3eCMOdOHmysZUaEPLNzHp0+uHwoFPb3NATmmyWjy23ITjPNNYNXTR5Ng2D2MzTl0QC8Xsmal4o17Op5SCgy9srE0cCUaa\n'
                           'zeCG7fGxZHx6LChNT3hd4SExF0ThlG4oLbHNkFm0JuVwPJ8aKeNchBliJo+l2EaDV2Yj6ER8b7Y4NtrIrIBchMGe3AcZKZFltlua\n'
                           'qNBRlqEfweGJTGoy+jM8i3fSq/gDtL9dLY6HX5+h76NfvxwkJ7EqoRdBu7ZQh/v1jspgnVHbr6pxk7CmX7RhIol+IUsrfGirt2oA\n'
                           'bcMq68DhqLcgIR/ZnBRZB2s06HFTztfFSGM6mphJF1IsjxGbna/VN+d4zuEyQjjaSECHaHMumphIQgeBzcxvcDrjrfkNfngb3bDh\n'
                           '53IzwIaQjbfoWcYjR0pCsJhK8u7hjZX07qigRL2jjWh8OMD6kA0CP8EA6QDEeOV0UhCHF0oZ6FOPultKDNWEYSnTLiTTHmHYlxkr\n'
                           'JFOkapVd/Q49hV9Qz9QuvPmZWmVt17S6BL+2NaG3Yfrzu++9sNE8fu+OnfdeNDJ64t2bN163M1/YdcPC/PU7CrkdN2yeOTEebO9r\n'
                           'xae9unLSOF9NzOVzm6vhbVLAP7+h3Lz4vh3b7r10bOzSe7dtfffJdrlx6MaZmZuPDA8fuXlm5sZDjWMTl05n9yzkBDb2yYl6eltb\n'
                           '2VVORqLJnJPSraNmB/iPN6VHrnV3xJHFbrFfQ+4fDySHxrXTgYqoaL9swmhHAzVCR47fu3PXvRcNq4RevwMIvX7jwnU78rntN1we\n'
                           'tyBU9kxNew7uEqoFIz+UyEi2nfaY2+Zzm81xI0JFjN2NZKwRjJuH3OXm8ft2brvv0nb70vu2bXv3iXalcfDGmdmbDw8PH755dubG\n'
                           'g41TEZSNIr3NbdanyZFCvFwVaoUhHedq1O0RXTrCJUkZ+ZDTY8LJnyMuEw+nOVqXjV2CEPEFYyhD/0o9jbMNDLZKG9f9WSDyu0pK\n'
                           'm65BDCGqez4Upbdu3L0rk/50nNRWnFHtHIkIHGKiZNVM4fGjl+nNJj1CRkBWeleARTo9Rplbd5uFIYPVrDt6td+GSI279D98Am0i\n'
                           'x9JvPv1lv3M84AGduVgXQIFsFuVRZtXq8Q0ZWePTQ7yRjkBYEtx7QclG08n/41b8Vq/X/GoYJUJPWSQzjkp0UL7T6hatnb/TSVEf\n'
                           'GkLF3B13lAqo8zOLYASvh6kCei86pq5G+c5YjdIK0X2j93eFmURmQ5r8nUulKpU0vNB70xsymdl0ejYDt6pj6dTERCqtVuRz6GXq\n'
                           'CXpI81CsuDm6fR69bEdWkkfAPXQQ7iWo76vRy/ep96ux8KbOS9SHutkJXaG30ht14BSZ378GOFfg3kfVe4x614Ir9E7oMA0vdCu6\n'
                           'tnPX6cvQVZ271Z0UEA3+C/RtQE+YFO1ImKGfF58jQeySCzfgtg0zL+vNVquFt8QXYo6IKEYc8YW4UdQjRnCxHIP1ohEatDuxhTh0\n'
                           'tAyZDJ2Xznv0C7t82xTGrsfYCekjxnqbMXeTovVUbsoZbXDHwbqc5A6jbPXt+sKj5wHiKCAmtveoFlN3T1ANQD4XGWQ/QK8ugc8m\n'
                           'w6Ce0R5oI47dYEBGF8cgndWu75MAVDI2mxHIiK01xfV2qw4IZtXuQzZDYiHmJPec0MnKm8281VMquXtNCYNtSIeMkEK6I/b49s0B\n'
                           'ldQ+ExIbx13SiQbTb6R1NmNg8/be49Qv6Og13gxfIkknh0Fl6DWGqV+wR9QTI8OrL+qW1HpnUK02/Tf8uCpLf4k/sfoduH9gVcJp\n'
                           '4KiB+s6Imk2t3oB+hU+SU19iNydQahXmjc+2APuY11oHG7WD4xNoaa9b8PKMcd3hlugFBXTnNcaJkwvta1Ysx4/rNuQHTricvHDq\n'
                           'wlYlxikj+mtAfkchw/0ReoYKk50niqyoT4QYU9v+CPEqQcKITHdJVjnDDh9LNWMc207VhUYk2hDqyTbHxprJitCMRkeEKwMJ3mQW\n'
                           'EpKUEMwmPpEMTZUnQm3vbHjaxfOu6fCstx2aKE+FJlwc58ThyrCbLeYCgVyRdQ9XyB5xiBsvQP9OT5ATvCIRFhHyuX5lVe6GkSrD\n'
                           '1raWDZ63ZvjfosiipK9H9Yc3NRdKy9n8DoXLzlfryK/4dOU4HZhqpuve9LScWBiLZ3ZMfvAu7HYmv79v26ySGy0K7sampnsE/PDV\n'
                           'V9Msl366uLUcqQcSjSzPpauzhfzWmv4uoikQ3X1HrdlpZ+wh4U9USTFA87kKBMzdhTM9ozdwop5h1nzvl1du3eo4bFtG+DzbXnbr\n'
                           'zSv13RlU52JMcn6kfv60HW32dR4HG8xJL7hv2zVxVdKbOX+/Y/q6JdTis3xr7toNkr/0reJitnJoDjcQn+dRAx28XGnwzTGSpqu/\n'
                           'toQB3VKvRl1/gxBJEIGJgmp9+tsrtOUkUsXulWu1Orscrd3KWIrb6s1pP8fZnUa90ZCMxiteJ/OBewxI8Ft9Q5mFUUHw4xCulILN\n'
                           '4VZEZ9TpUx4nV0pY7GbjJnShfzI9dagu10WXBw2xjIE1cf7keLyyPVXMjipRjAOBYKi12Z/wo8SwaPOVLM68FKr7SC4rdX93Z6q7\n'
                           'jsTURPJaO33bO/3Z1q0//ElKM4zIM0J3dea1oN94yy23HH734KnPbRY769Cb4J9um97OmrrnPq+5/jZ0++3dM6vklDwqoDF4/WLt\n'
                           '0OcdDtEjmFxOp9N4/+C5z2cz0DODEllJPfgJ1uDg6g1gDU6CNfiRukfoGiqJOdBGA/VPw1o96gIcAek3UM+QHxNQT+Td+palDIgf\n'
                           'lLLbl65dtO8bmkN4+9A259LVy4WtSVRj4/r4ZLW0oz2Ear7OsxihjvSPwjWbmpfEvcnduzQpExOes6TMXbMMShmg3QfoCuq60rM5\n'
                           'ck1S/3eq61A//jmJWWdXf40/oWaHLDnzca493+iM68vSuJpb8kfsQ2EpGB6yhjpFeBsK+wPwN+SM4keTp/cFMi5X3A1/bXEJu4Jp\n'
                           '8h5Is64YOYy1+uLqt9AV+F96q1ueFNpSqrO0yU129VJ3oefxXNd7h/mw4ow60+ixzuSrZXRn+ZXOJHqM8D2NVtDz6E41AoBeag+4\n'
                           'DyPsof4KfQn7uiMgBumRDH6/Ge18He3tfD2CWtjX+UYMtWj1gpwco26DZ24iKxHUH1P3ae/on7GB+jftbCEywbO+t4aJ7z+RvL5X\n'
                           'PlImiKjt6DkcAt5SrJ7X1+LxNPpyZwpd3zmFQ1+b+pv2w5+AXhHo9azWKx6vxXm9Hj0Lnb7cOYWu3671UhFRhAs4Qf2r6qsAR+cR\n'
                           '9STyc+g5dA2pzsUj2m+V1LQ1ZcjEFVAkdFm8ksoEUoovpCTlUiLui016uOZzol+UuDGvj5fcmPaJY0JA3a98P/op2kXOGMVlfU3P\n'
                           'o0/RnevRY/ffjNv4rwiXW+hz+Peq/FAoro+iCsIPdX7X+e1WVN2Nyuhzv3kRsZ1/JZLV3UkEPHsbINaDF/015A/fUSWLnHSc0+a6\n'
                           'f+6t3o8bB04UBDAy/GcnDgL4fxDpO326uSWV3jLS3posbyvEUk6TGPdH0y4TL6Mn21tT5ZVKa3MqvbkRTTqhLRBNO82irIpm58/r\n'
                           '24uFXSMI13fkK3sasdxUyN0ohwrTYb5eDnduRNBe3a3UdhTzu0eihZmgoJRD2YmQZ7gSIjMhr/5a929Alx1mMkHVqQ3ULrICrj8L\n'
                           '98DPnwBu/f8D2nW1AdpGpDhvBAceiBHiEq//8X+dMY71NPtzJeLrQ7mJICE6/v+bbSAdx6i7cAy02kD9a4tIyzG0gmOgvaBh6vV7\n'
                           'QWd/BzproH45Qq5PUrfhbFcjn+pq5FPon0n/ae37Jvj+9+D6Vy0ipxdQ22H8Qd274Ezdg2+t9fq1eur0GCg3QZUgqFQta3UeUdvv\n'
                           'h9F3Qb+XJ4ksO8GKXo+/1T0ZUyW/aqAMzOf6+VorbbzZ/S1xzCU7w9mJaGSykJ+KyzOyFAJLGvCFbYwzgDa/0Z1YGF8U6zxfXMqk\n'
                           'ttQzGwuFreVYatTvny6lxwJsKefv7Hnje2DPWvgwmsNPUxZ1xWBgcXJw6RcBxCArSIEvdt/x4YjHE416PJHeu1qrxAchE/shWWtm\n'
                           'B759mA+FeTEYxgf7ncF64WnqSTDYZpLpJRLacpv42ctYvUVHc5JtBU8fdwU4GpsY8RTJDKH/d/Gq1r//axDz0opd4rDOrHfhafGU\n'
                           'wBgxzflZtf8cOkyb1Rq5HCXbFkS04WZ8q+ej+H147sQx/0cfUqkHMcavreWxvdxI7O+q1DZVPujO+RGS8m53NoCQP8e7RLfAerx4\n'
                           'hE0FAzkPmwwGc54gCnlDMkJhr5/siI3iI+hK4AcPGLRF1d5yal3z++hKR8sbzMVYV8oWGBqVQumYIMhW/Hgp7/OxIvlBaeTzeQWV\n'
                           'nltQHbx1d20oB0J/S0s9OZlbtVP/QRkpt7pqTwNkAyGX6VbLbbhi8GbCLl/MFvE3fLa4MxhLjU2+FNbbWLedszJmxyVbjaZYIJD2\n'
                           '2YmHy9FGtESf0iRicB4rg3MqhMICzOkD6nsgRBvjXl887vPGe+9kByJkUr+lHzxjjp+9V7Dqaez0szfhV3fbvLyOtmDndeTJ+AnE\n'
                           '0p9889n4mFQNYxSuSb5qFLhdc3PBiFf0h/ETQiEWrfqFfCxWk6IoFsxkMJJDcbI3KUeb0KfpewifkPaLQv3ZUM/CKOjTNjkr+LOx\n'
                           'kEsIsxHnRDCQjkQ4n2ynr0+VBN7PhyQ2O4IQLwmyl4zYeR0hjfPsG3E+G2Y9MXvMP+KzydaEnJ2a6bye0Nt5j50fMpidV2w3MSlI\n'
                           'qYIuGG8ab0SLmsyyFUjqQGyfwDdLF+AjQdr8kHTgPD+Z7xX8KrqDfkj1w7Im2CduvdnzYfwe/OrKiv+P3wVWq6fVBlKiguuethkQ\n'
                           'rV73tMmAdN1rTVsMSK9e9/TCgAzqdU+SDYjp9tek0YCM2nVXBg3IpF5TeJa6id6vrrk8BuMgahL7qa/StTday7n7zLUcunbWWs7/\n'
                           'BxbMvWwAAHicnVPLbtNAFD2TSUsKIWKFoCsrYgFSSdMioQoQUqioqCivggrscBLjuiRNlHEK5UP4AD6AJUsWLPgAvoMlH8CZ6+va\n'
                           'pgskZI3nzJ1z75w51wZw0bRgYepLAH5xZNigwVWGa2jht2KLjqkpruOS6SpewLJ5oHiR8b7iM7hjPipuoGm+Kl7CK/Nd8TlcqS0r\n'
                           'bpbwedOu3VXcwk37RvHlQpsBmvaTYlPopMam/azY4oL9oriOhv2meIGcH4oXcdb+xCYmmOIYMySIsY8UAdbRxRqfAC8YiTjvkDVD\n'
                           'SPSU8wQHjA6E28Oc877sO66vSo2UNR1uYZVPzMqeMUcfHWZNMGZ0IGdGrDni7jH5EaP5OdepK9M04pOQfQ0rrP5eawXYJd9xzHDE\n'
                           '95CRLeYeiqbHrDAW3e2Tim2enWOfG1PPiHiGG9zp8tnAbZ76mrv3iQolVXbhRDW+J1oc9XkVQanqvysl4pxHqUSG5I2F846xCd7y\n'
                           'vVnyq1NZPeGIJfuh5Ex5gqNHCXWE4lqPjAgfOBKu9hg9ZH54wvJdO+33330cVBR47bF8H5n6wv3nojhlr0Lh5/fL6kZkOe3YnHgo\n'
                           'vgXS1Uiyt+lMwFtNhVuuvFOpsCJ3qbq+RmV+BCVl1XMLt484EulFX/wpf12hnNvDM8EpHQhO+eFY1Ts2ZdTxTCfVcmdWeYMtKv6/\n'
                           'rJfSq+x/fCRuJXRrTHf8l5HgHvkjRvN5m7xQb7orfxh7/AfB7b/VAAAAeJxjYGYAg/9zGIwYsAAAKoMB0QAAAQAB//8AD3icLY5H\n'
                           'S0NRFITnvBeT5zVqTGLsDbFhEAtiEJSAaBDRvbhTEIMbEUHdufQn+QdEzUbEGnvvvXedd/UO5+MOMxwOBCa8ACY5U5wYDPggcHEU\n'
                           'E4EfZWQQdWQ9JWhAmGxBKxlBB9mJbrIHfeQAouQghshhSjCCUXIM49wdp8R+MMUSi1SieIPFzINC9gzdFDiYheDkTe0T+PfN2ke0\n'
                           'F/4s2HuEm5T2bs3AXxqm0A+7i+mZ2bnY/MLi0vLK6lp8fWNza3tnd2//4PDo+OT07Pzi8ur65vbu/uHx6fnl9e394/Pr+0cM05Hg\n'
                           'dFmJKsmdnJLqSfP6/OmBjMys7JzcvPyCouKS0vKKymBVdU1tqLGpras3+gvGw0WsAAB4nJ2dC1RUR7b3qx90t4iKioC8VGweAqIi\n'
                           'IiLvl7yCikoEBRGNMdEQNQZNVpJLHOO45ma8maysWa6sxDGZfC7HZHK9fsabYRwlxiRqHFHHOOo1jDGGIKAiIiI41vff/26gTcxk\n'
                           '3a/P8kd1nTq7qnbt2rXrdPdRGZRS7qpQvaZMmdkFc5XXkufWrFT2lYvXVqlYZcZZpbUyKSP+mV3eG37wXvG924rH1lSp0WQ4OfGp\n'
                           'xWtWqLinVjy1QiWilBGHwflXXgb+NVCCQSQoD1X76P2KFx7biTM25Nnw15Nlo1SFsvK9Wb2ttiFnr9qHdwfVYVz3hTqmBqL8XuUD\n'
                           'GljLj1/SSpOj3bjGwnYYcZ3IM6h3cBj6pNYh/QkOszqEw019isOMuhy1fYGrj+CwqqOo2cTWGpV7SrsyGDJVJuS/bah1PQYmGIvM\n'
                           '83GsMa8ZmNB7mPdZPa2lLscma7ctyrbDfQOO064HSi8b9NoQNeT1IU2eoZ5v9B5DjcPve3f4nvQ9OXL/yCbXI2i7X7zfHr89/kb/\n'
                           'hKDtvYd/c8CTgc9HJMsRUBtwX/4GpkdsDnw+8GLgxaDkB47tQfdGbRltHFMb7BlcONZ9bGnfsTukPTx23C4e3ZCxOaIuoj0yMbIq\n'
                           'cnPkzsj2qHNR7YmeiZ7jE8c/H31lwpMT22OOTKnmsXPqu9Pqpl/B2cTE5/lve+LexAtJvkmhSdXJu1N+lXIJmhwO7c+BFuepYvyd\n'
                           'r55H6kX1klqvatTLePcLtUm9wHGrUb/HsUH9H7UDuTtxvKJ2qfdxXkZys/oTjn9Xf8bxqvoLjl/TYrZgBI+rN9RJdUq9qb7C8Zby\n'
                           'xRhO9zGrWH1+3nI1RZ+eN0vFqYh5C1W2UqW16jGlil9Qq3XrvEq1RrcudlfPKP95xWiX5P+bcltcjbapyoVoh5TfqDvne6v3dEdZ\n'
                           'u9qpr8yLR7uk5Pu6fp6fqlWqJE/tRxdnqQP6+4putEVVNKtT+kJJnmG4rlevo/9lNbhEGfTl4gplJE2kmXQjLaSVtJED9J3Fy5UH\n'
                           'OYgcTA4hPcmh5DByODmC9CZ9SF9yJOlH+uu2yngVwHQgGaTvVAxWo5geTY4jI8goMlrfWXBaTdB3K19QE8lJZAw5mYzVNyvegtav\n'
                           'QVqcbl58Rk3VTQs+UPHkNN2NMumo67oq0F0o84i+B8mFzJmpu0pOq1nkbLKInEPOI4v1XVw1n+VLyFLKWUAuJB/T3Si5jGeXM+cJ\n'
                           'jNJp9STTKyDhulpJPkVWkU+Tq8jV+jZKrtEdSD+jG5cEqLX6Ftr5LFlNrtN3MbLrKfM5ElazYKvapf9e+SqsowX9rdUtkLBft0In\n'
                           'B/TFxYfhe2z6SkUM7F0t9kbZr8ttsGBV8jr8l00fnZuKkegsewN6vFW2EXq8ueg96PG7RXvRjq6SPbjiM+S/r1tRd62+uiiH0ldC\n'
                           '+oXyIrUUNnahLBU2JjSRZtKNtJBW0qbfXbhPueu7xbvVQNKL9Ie53ldjmA4mx5J2MoQMJcPIcDKSnKrUot+qeDJBnyv/lZpOJpJJ\n'
                           'ZDKZQqaSaWQ6rqpVGfpmUbrKJLPIbN1QdljNYDqHzCXzyHyyAG2eBVtqKruOdVDkzNQ9j34MWxLOJouUCf2do3vQznm6By0sxkwN\n'
                           'h1eS8iVkKXQ/C7YkXEiWUX45uYisIBeTleQScin5mO5cZFbLKO1x5iynnCf0TXiLJ9nOlbqzwhe2J6winyZXkWuUerQKo92Bdq7T\n'
                           'tyBtPa96jnxZd+LsRnime+pt2MIstU3/d8W76h2md6qBi+7DRvYuqoDvVMjfq1uR/ojcR8JXVbyuDkBatTrIq+rIQ7DCd+FThV/o\n'
                           'W9DMl0qVD4ZnFTkesMi7CxpgkT1l3vCnqswinnReuVpNotU4CxtdMEvmQdmv0IpzZSdgox3IQZ1zxD+2o4wVI9oC631Mt8GSV+sb\n'
                           'sy5ipt2YY4EfVgv3w8d2LWjE1U3zvLB+2PStojyxitJVcl1ZjlgC0kXQwCpZW+Y2YU0RojUzc6DznpkrIbWn6AKk9szajTbdQUlo\n'
                           'bGGz+h1amay2g0Go4eiCQmlZSaNoo3ir9Hfha1g9vHRDaQcsWpitvy82i+yiZZBaXypS6+c+L+tE2Vq09caCOmml8l7QDQ3995wu\n'
                           'aOgzEFcs3IMrziO9Rp9fOFo9r7eptdCNdeFmrClNpbFYU2QW79CvPPo8JH25wIw2tZdcwOw+jLO1+trCdzG720sPie9Y0Cx+oiwd\n'
                           'K8ufH92E65bChczE/O0pzcH8FXqRY8hgcixpJ0PIUDKMDCcjyViM0BE1hZyqeyA/nkxAP+LVdDKRTCKTyRQylUwjM/TdkvuYv8Is\n'
                           'Mlu3Q+YMpnPIXDKPzCcLdE9JBeZvDyTMxOjUqFnkbLKInEPOI4tR/r4qZXoBuZAso7RychFZQS4mK8kl5FISo1RYAJu5WzJLLaeE\n'
                           'J8gn2Z4Vumd2hFrJMk+RVeTT5Cpyte4sXIoR7iyMpv3GY6W4iaueJavJdbDVHKwUIvM5cidWUi+M9jWU36vboJ+PyH3kFxjY19Qg\n'
                           'aK61JF76PbNB+g2ivQWrUOfd+cGoU/iM7gFh1yXviV0/uhZSL8xPp11fF7uec1bsuuQNNRRz6W+P7sT60jM/AGt5xxxfWGxHSaas\n'
                           'MsiJg016yBiY34XUuyX34FmaSzdB3pFH7bDJa3OiYJMNczbJijOb6xmuPcgydeRX6OcmzG/Y0qN7xZZAxFyzmjHX74Kr9Z3ZsWj3\n'
                           'nUdDIbUZ6YVYrxpmbsN6JTSRZtKNtJBW0qa3laxHTNTz6AXERMJB5GByCOlJDiWHkcPJEaQ36UP6kiNJP9JfnwUDmA4kg3RX0QHE\n'
                           'RJIeTY4jI8goEr0s3g7d9cwejBXvbnE3VjxhIplEJuvbJcux4kk6lUwj03U3ZlgGPPpmzBhhFgk/h/IzmM4hc8k8Mp98RHfOtiFu\n'
                           'EgnzyRKyjGfLyUVkBbmYrCSXkEvJZbzqcUp7AqO+HP48MH8f/LnwGTUUq81aNaTgpHqWrCbX6U5EKi+T8KwlhViLPoC0bXpP8WtY\n'
                           'iyS9U3lD8i79x/m7YeO3Stxh48J9ZK3uxNn9WOW6YUnXoMODvKqO/AQyL2KnJsRsgIQkWMr382JhKUITaSbdSAtpJW3694YrsJTO\n'
                           'wjdgKcJB5GByCOlJDiWHkcPJEaQ36UP6kiNJP9Jfn3zUHZYi6UAyiBxFjibHkRFkFDkBq1S1mkhOImPIySRm4txlmIk3sJbG6QPF\n'
                           'l+CFL9MLCxExz9stUTI4nywhl5Fv609mVUH3wnfIXfovxZswZ68/mgxNN1PT1wsbZM5CPwdZpo78RH8791V1SDcXBatPmT7MtKy8\n'
                           'f5vzvHiLOdfFWxQ2SxvneYu3QE6c7pwhsX1nUSfaKITngKXAc8w7IZ6jeL54Duzx4DkK76MV7Yh598M7bIJXGoRd3EGWqSPhOUAM\n'
                           'd43s6R8jF5MV5CJwMOrvyXkP9d+e+wYikMAZr2Gm3Ck6Qa94UeIQ5K8hYbdz0mWflpeM+m/N+VD2aQWXGYekyz4t74TENYGpyl28\n'
                           '1dxOmccgdg4FiRI9FGyS6AF8hkREM3cp+nNxbjQlvSqeFelh0NInM2sgwzv7Q7RpaNGHaNPf5wXLmjU7G/Ju5rwKGc0zX8VsuVKU\n'
                           'ILNlXgD0Uwt5O5UHyuzSf5qrJFqbGyrte6RLZM/eAv38cXan+lJ34Cqs/HPaWNv52cexzncWvYV6roKoZ87rskYgH2vEnFDRRna1\n'
                           'xJ6zKxkHTZSeII2eFHlK/XMPo/7zeadl1cDZ7bprbh5acTD/ktQ/d7TUPzMI+3KDPjP7dcw4oYk0k26khbSSNv2fs/cgFrmZvwax\n'
                           'iNCLxF7Cuh8RiaSDybGknQwhQ8kwMpyMJMejN3YVrbxnxEK/043NGKO4KE9oWThVTYfkeDJBNxnb4HeFiboJ7UkC98DvSk4KmYoc\n'
                           'M/yupNOV9yPB8LvnjZ3wu8IsMlt/PWM3/K6kc8hcMo/MJwt0d54Rtn4+ezR2GiJnJls7i5xNFqmwbBvGJKxwF8YkbPZp2WnknMBO\n'
                           'Q8qXkKX6JqQtIBeSZZRfTi4iK8jFZCW5RJ/PqoPnlrTY1hnsNETa4/q8/0nsNETOE/rb7FBEMNLOFbozqxP7jZtZDdhvCKvIp8lV\n'
                           '5Gp9E61dg/Rx2MjN7MGIYK5nnUYEI6wm16HeK4hgROZz5Ivs0cv6e/AXSqFVG9UYzNRXsN53YI6rOV7wS2+C2/QuSP6dPlXQBFs7\n'
                           'jzLvMH8nx3eX/gAtfF/5zKnCKvENWvIRuY+sVVHgfjUC68wBFYEyB/VO5NRRwicqDrrFvgUx1qdMH2b6C/0N2nwEfa9TR2HRK9Ux\n'
                           '8kt9FTmYSzh7kjylgiAHL3oZA+kBviS2n35SbB80kWbSjbSQVtKmd6efFdufFS62D3qRsP2MYSoIUaJNZgBygsmxpJ0MIUPJMDKc\n'
                           'jCQxA3KqMQOGIh2r4sZ5yQwAMQMyLJgBko4nE/R51DVdN5g/xwxoQHuSdEPhWcwAyUkhU3XDjOWYAVISMyBPIo/zGUEyA8AsMluf\n'
                           'm50pMwDpHDKXzCPzScTqMyyYAfX5H8oMgJyZ2MNdwgwQziaLlP8sX8wAf/R9ngpGL4qp7/ksX0KW6u/SD2MGCBeSZZRfTi4iK8jF\n'
                           'ZCUpM+C0zACkH9PfoY/LKA0zIL0bM0DkPIH0SYnh0c4V+gbKrIQ2PscMEFaRT5OrSMTwKC8xPCIe3QQJa/UN8FmymlynT6FH6ynz\n'
                           'ORIzABqo4Ri9rBvht3/BnI1qVB7nAXIwDyD/bX0QacyD2aswD1qRs123ZMZjHkj+TkrYpd9Hv95Xw2eXYh5cKtyBeSDcR9Yq/5xV\n'
                           'mAfDZ1dgHoShDOZB/k7MA5HwiYpK3yPzoDAI80DSh5nGPEAtR7B275B5gKuOkV/q77Mr1XHdiXoxD9CXU5RfoAwqIudjZSRNpJl0\n'
                           'Iy2klbSp6YZjYvWZnmL1oBcJq3+kTuwd6WByLGknQ8hQMowMJyPJWOVhOAkbH2o4CxsPGdEAG/dPNcPGhQnKO+USdqLCRDKJTCZT\n'
                           'yFQyjcxQKi1d7uGDWWQ2vPNKNYPpHDKXzCPzyUdgp8+LtWasVGXMKScXkRXkYrKSXEIuJR8jH9dt8CLYO6ZflL1jSrvsHcEq8mly\n'
                           'FblaN6UckruMqbJ3DE6/DLtrSg2G3QmryXX07/+GNb1T7ow8EiNRTVYNbOQcWvgRuY/8Qnfkn1RHlMpEDKSG0pd5kgPBMPipYxnv\n'
                           'yYilLJOxAiNJeJbkbGg9LDkcWvcHE3V9big8yJ9yd8Fr1OfLXbn6NAv0dyK3AN5B0kW6O/8KZviIjLmY4QGQvETXpv8Wc7I+t0Pu\n'
                           'e0DCGn0+7TXMqPr8YvWivo0yLyO/Q/1C30LORuWXFS3zBCW36VPI+Z3+LmMb5sYVpHfq2zi7S9fmnsGscM8/JnEXWrJfDcq5gjkQ\n'
                           'XLANdvw1Sh7X7eBJ3ZafDTv2yQuChSKay7XJ3jMnT0Yl11f2zElxsmdO4n2mXOhRX8VMGSR3PXPWI7aszzqM2LI+/VWU7YDWsCJm\n'
                           'yn3/Gzgrc3Q/rriO9Pv6ePomufea14iouiU9EfHk33IuqlP6Vup65YWIuSWtFRHzN0n3IbXBTaSez3kBEfPpvN8iYq7PWYiIWYjo\n'
                           'LFdW3p7cDRKd5YSztnCpDVJ36ZO511HbyYxW1FafV4TaGnMlhv8rzh7V7TlY18hTuhP5g1DzzRkfyuceiRhP3ZA4H3W25a5lPQdY\n'
                           'zwGJz1P3QnYDSr6vv87ZAtnfZxRA9rW0NdKT3KUSGc9oVwMg796McomPM3dJ1J1rhwXcy4mmnQeLVJxdQ+7SrchB3AgZgdityJ3x\n'
                           'QnI+WUIuIxGnpzZLnA4+g11EJ3YNkn6WrCbf1l0ouY18h3wPI3BRdJK9H+3+fkYo2v1dDnYUujmnFe0+j/yDLFlHfqJv5b6Bfc1t\n'
                           'SPuU6cNMH9Vdue9Bb0L0M/GeGoEjKqcSKzV2aOjtAtjXFDUzdyNmw7LsWvT5dnoVLH1Kxn5YenLqRqxiKYiwVyuvxAL0Y2h2s3pX\n'
                           'ebgdQxtt2TES1ae8IHf2ZxTDchOyX4PlTkfOfpWRcQQ6ys8tR80p6V7Y9QzJOsZx65kxS/SMFyw3S2L7eynySZUb0qvVwLS9qMcd\n'
                           'tgzLTcxBbSrXjNo8ZjyJ2iJyzklPsi7KLiojUQ2kPOlJ2CC5o+c/rVN0nh3LsVK0ZYm7WrJ2oH0jkvPQPu8EP7QvMMGG9gUm7XDI\n'
                           'gEZjVcC0PeKRE8+JjKw2kYF8yJhxiTIqKcMiMqadFRkp1SIjywb7idU3p12A5bRM240eXcm6Lr5rWo3sdaa9LvM5oUN2HIlbMH5X\n'
                           'p+2TXuCsp8RMyR2YQWdmzBVrnvYrmUHT1ovdJe8Su8t+i+34QG3UZ7PWYtZcy06Ve2rI2aWvocz7+mjmq2LZkAALgbQD+lRWHmZK\n'
                           'e8J+Zw2vSw3Z7awhnDV4s4YciYg5/2/A/0oNw6QGRMpSQx5ryGENEVIDJEgNr0sNmU2soVRq0C1JjeIFpnWJFzAcEN+SViVeABaB\n'
                           'PmQZJeJIqZOZnxksMx+EXrO3i5VnNcnMhwTM/GyZnY1Z52TmJ8fJbEd6CGroyKiT1seXy2wfHAPZt5LOULZEM/cyxfdK+j3dnuVH\n'
                           '2clydzBb9sRf4dpafTk7GrKvIueArs+0U3a18hXZiKak9QlsvZLWp+6W1iNKgQ/L2Co+DERtmZkyGpniW3oylkpPMmRvq7IusycR\n'
                           '7Em49CRrC3viJz1JWo852pCdjTnamL0Qc1TSh5mGb8twF98GSov8sPOFPhN/Ky2K3yktwmoqLQpii1KlFRl7RJ/Jq6QV6aelFSBa\n'
                           'kSifJZzM3Cqt4Gdm9Zn3pBWZm6UVOCu1ebM2b6kN+di0Slgn3z5Ib5XvNoAm0ky6kRbSStrIAbotI1nuyMuaS3owZxA5mBxCepJD\n'
                           'yWHkcNKLV41g2pv0IX3JkaQfGUAGkvD7GR+rUUyPJsdQTjA5lrSTIWQoGUaGk+N4VQQZyZwopsdDr8ly9yc5WE3QrahlIjmJjCEn\n'
                           'k7DD6UaMydmEcvl0KGUXrOR83GlYiXCavgs5jyifuDbEVkvTIzDTRk0dLJ/WZFbJfcfpS2lJVeIhDHswVg2Zx8VDpItfsqI81pa4\n'
                           'z8Wrpz0Ji+nKWileHenDTMNzZMo+bibvEwXp5jj5JPratDy0qClO1t5DGXvlblHaJvgxa1o1/Kk1Q+7A/znNXe5QpSLGRry1Q+5t\n'
                           'p8unqafT/BBZdKTFiuz0hcpd5kTqLLG9VFnRTyVgH6bvpoh1fZ3aABn/oHU18l5bS/oJ8Qc4i6sTlqpRElEmjBb/Aq7Q91LbsScR\n'
                           'PkVWkU+Tq0jsSaZugEXfTq0Wrw/fulZ3xG5CbCisJrEmJpWLjcfvQyuuQPL7+kbsWsSG7Wn3ERsK95G1+lrKx/JZUtoRufuFaz/R\n'
                           'XbgKe4bUbGhS0oeZxj4h9pDsE0C0PRbxFvrcOrlbNDn5sIxt8j3ocGjKMVn7wGew3tXK53XIf1+3IF2r26Zh3PTtNA/U9nXKm7Ln\n'
                           'Tq4UeVO7OT73UixiMXHV8mlZ2n2ud2fFAlIr0Odu6O093h9G39I2SnSR/AFkn3V85u3Q8DQvGaXktzBnb6e8gcjcoC/E7ZZPvkET\n'
                           'aSbdSAtpJW3kAH0D9CAHkYPJIaQnOZQcRg4nR5DepA/pS44k/Uh/fSb+AGaopAPJIKwZ2Zihkh5NjiMjyChygu5KXYb5JZxExpCT\n'
                           'yVisFXZoqy1F7O58WhDmV0NCIeaXMEF3pr6F/b8wkUwik8kUMpVMI9Oh12hE9T0pydj/C7PIbMypIET4ks4hc8k8Mp98BBGkfNtM\n'
                           'JMwnS8gyni0nF5EV5GKyklxCLiWX8arHdXtqnVoBS7LDqrwheY3yRx+fUUNgpW9jdVsrdyvBd8id2KF0wCI+hj7f17fjxdq7UuWz\n'
                           'BeE+sla3In+/vo65c0B/Nf2efM6degGRoUj4BLZols8WwC8wdw6LdYJiQacTvWBBQhNpJt1IC2klbST8fUym+HhwEDmYHEJ6kkPJ\n'
                           'YeRwcgTpTfqQvuRI0o/01yfjPcTHIx1IBunrsVXi45EeTY4jI8gocoK+G7dBvpkDTiJjyMlkrO6aLJ/f30w0iwUlX4QFfcNPGISw\n'
                           'oORSsSAwkUwik8kUMpVMI2FBya2woI74GFiQMIvMhqd5ARYk6Rwyl8wj88lHQA+xIEiYT5aQZTxbTi4iK8jFZCW5hFxKLuNVj1Pa\n'
                           'atiFXWxnkuzvhiZeVut0x9QuWFA99rjbyHfIncob2til9yL2RyQKve3VN9Cjj8h9JCwosUosKDlWLGhaLSxIrq0jYUHeG8SCwC/0\n'
                           'bWhP/JtdJSNiGB39ASIGoYk0k26khbSSNtIdUc2biBWEXuQYMpgcS9rJEDKUDCPDyUgyWqnJbeJBEmrEg4CTyBhyMhmrr0ZLFPpt\n'
                           'wiqM/IlphzDyQniB6e3iBcAsMhuxa4J4AaRzyFwyj8wnH8GadFrmPNLl5CKyglxMVpJLyKUk1vuEWtlJ4Fqs9DEnMYfbJxoxAp0J\n'
                           'r2EEhPtIrP1T18vuAGUO6G+j3xStT78sWge/YD7Wk5go7p+uxReIh5wYKp+gIR2nW+OM6EfHdDvG/mjCJYz60JjDGPXPsTLBbyCN\n'
                           'NTF+oYxxwguo4RzKYxQTVnLvczdePO75BOwE4cuXyaoX3yHthqXt0o0xayHj22kSQTdPy5a9c7zsMM5MXCZtij/m2D9Ne0H2YEo+\n'
                           'X7+TsJ1X75ZIGflY1xIkzm+JD5b908TPZf8U9VvZP0VtlP3TxGD5niuimQGUFCO7wyni/zunbZEoYhL2hfreJO6Dpp5TO/QBxMWQ\n'
                           'hzQipUkSkRr0zfHt8GZCE2km3UgLaSVtpIfEu5EnJd4FTaSZdCMtpJW0kWhTbK3sWMGpaFmrfBI4jXUrj6mbIUloIs2kG2khraTN\n'
                           'eRayottFFjgVsd5m+RZZnFwB246T7zGryA1yHsT5yAI5D7LV8VXSatBEmkk30kJaSRsJSROPiyRwKnPiyRBorDlC7vkLTaSZdCMt\n'
                           'pJW06c/iLsu9zgnDpH1Tnpd7B/Evyae74CQyhpxMxir/iTGoc8jUZNiSx4S1qNkvJgY1CzMw1pf4beNLcqcSnEHmkLlkHplPlpHl\n'
                           '5CKyglxMVpJLyKXkOmjwNFJDYE/U9JQg6f/4zdL/Ka3Sf5CajGoQTYIm0ky6kRbSStpISBpfRUlVlGSmJDNi5Qm6Y0IMPJFwEhlD\n'
                           'TiYRT47bJPHkeLt8yh13QT7lBotVxLjdKhFesTm2EV5R6EWOIYPJsaSdDCFDyTAynIwko/WlKZ+jLd/EfYC2CCeRMeRkMlbXj1uJ\n'
                           'tpyIKkZb/hrdjbYIE3THxF1YD4WJZBKZTKaQqWQamaGvxaXCiwqzyGys2I3wopLOIXPJPDKfLMYu6AS8qKTLyUVkBbmYrCSXkEvJ\n'
                           'x/V1cIVuAVeST5FV5NPkKnK1bpoq305qmrJW7rKhX8+S1aQ3IpjWyS8gghEOIgeTQ0hPcig5jBxOjiC9SR/SlxxJ+pEBZCA5ihxN\n'
                           'jiMjyCgyDfPuShi8BWkizaQbaSGtpE1/OTlPvhc9Zal8LxocRA4mh5Ce5FByGDmcHEF6kz6kLzmS9CP99bXIN+V70UgHkkG6ExzF\n'
                           '9GhyHBlBRpHRauCU0fJNufHu8k05MJFMIpPJFDKVTCMx62M/kFkPZpHZ5Awyh8wl88h8EutuRKd4AKTLyUVkBbmYrCSXkEvJxxH7\n'
                           'bZQYafKTiJG8I+Seq+d4M6xBWE0WYhxOhlzGOAhNpJl0Iy2klbTpP4ecxDy9Nvki5qnQi4RHxNkxTAeTY0k7GUKGkmFkOBlJwo9G\n'
                           'rBWfMimBPiVKVl1wqnKLroNnESboMzFHMCuFiWQSmUymkKlkGpmhT0zywqwUZpEzyBwyl8wj88lHdD04Uw3EKjOLnE0WkXPIeWSp\n'
                           '/jamUC0gF5JllFBOLiIryMVkJbmEXEo+pr/jN69O4NrllPCEPoc2r9C3wJXYbV/EvBZWkU+Tq8jVuiMyRj45gpxn9E2k1+rOSffU\n'
                           's2Q1uU5/A5lrxKtP9BCvDppIM+lGWkgrCa8+7gPMrqZxOzC2R5AeSHowZxA5mBxCepJDyWHkcNKLV41g2pv0IX3JkaQfCXuxyz5H\n'
                           '0oFkkG6J8cZ8k/RocgylBZNjSTsZQoaSYWQ4OY5XRZCRzIlierz+HvFhtP4I6Qn6k7CtWBOEk8gYcjIZq3fZJ2JNeH9st9igPR0r\n'
                           'w39NuIiVQThNt0BCgr6Mdk4nE8kkMplMIVPJNDIda95C2OPpSYWwR2EWma3PgjOYziFzyTwynyzQ36PGQkqYqa8iPYucTRaRc8h5\n'
                           'ZLEqj9mh5rN8CVmqm9D3BeRCsoySy8lFZAW5mKwkl5BLyWX6nzE1sFZp7XJKeEI3TpTvmUjbVui/TrgHmz0ObT9FVpFPk6vI1fpj\n'
                           'lFmjayeVw2bbocl1bO16SniOtMGz/D0iTu5oTliOcbg8Ru5tfxNch4j+rL1UPNgYuSvWNaFL7oqNL1Rz4bU6owrhtYQm0ky6kRbS\n'
                           'Stp054Q4WHZDuPziQejFu0n+9DNjmBNMjiXtZAgZSoaR4WQkOZ77v1gVMWY5o9f3xGJAxEPRlyUeAhP0d+O3wlaEiWQSmUymkKlk\n'
                           'Gom9dXi6fOY61h22Iswis/XN8GL5/BXpHDKXzCPzyQJ9O6pc9taQMFMNGpMMPyacTRaRc9SgCDP82CBIK1ZzwqtlF47yJWSpboke\n'
                           'BlsRLiTLKLmcXERWkIvJSnIJuZRcRjmP60sTQmErIuEJ/T209CTbtkK3oo8r9fc4+xRZRT5NriJX69bQF+TXWeAz+jZGbZ1uwVXr\n'
                           'KeE5slQ826go8WygiTSTbqSFtJLwbGMrMfKt9uMYeaEXiZGH7xzDdDA5lrSTIWQoGUaGk5HkeN0ZIWu/Gr9dov8xnhL9g5PIGHIy\n'
                           'GasGhnuKdUT8SqwDnKoGRv0K1iFMQM8SYR3CRDKJTCZTyFQyjYR1jB8G62i0n4Z1CLPIbH0bVjyD6Rwyl8wj88kCjAzv3UHCTDV8\n'
                           'VBWsQzibLCLnqOF2+S7h8NANsI7HMQLzWb6ELEWEVADrEC4kyyi5nFxEVpCLyUpyCbmUXEY5j+vvsdNdTglPwCIS5bcxaNsKfQ1a\n'
                           'RVSLNjxFVpFPk6vI1fp61FpYhxBeYFQMrEPkrKeE58gF8AvfBobCLwhNpJl0Iy2klbTp7wMHwzouRhTDOoReJKwjcBasQ9LB5FjS\n'
                           'ToaQoWQYGU5GkuN1a3i2WEfkNrEOe7lYBziJjCEnk7HKz75V9oYRx+QbpOHYS6uAsA9gHcIEfWr0dliHMJFMIpPJFDKVTCNhHZGb\n'
                           'YR1/Dd4L6xBmkdn6xrhVsA5J55C5ZB6ZTxboFrCQEmbqjohlWGeEs8kico7uRo/mqaFjZJ15Eun5LF9CluozQdWwDuFCsoySy8lF\n'
                           'ZAW5mKwkl5BLyccQQTaKjUDa4/rkODNsROQ8oU+Hx8GDSAtX6AvhV2Ajp3D2KbKKfJpcRa7WX4W0wkaEz+iGMZmwkTPQz3pKeI60\n'
                           'Ihr4Y2iO/G7HPxnrzM6xh+RzmuC10orwbsj4LFw+Sa0POOEsG4Cy+/22o+xBtFLK5rDsCfnGS+gsln1XDYBFfRBSi5ENDpNfCPj6\n'
                           'nZCRDd0q99dD7Yj8WsbJHUs1Vj6HUhhpWHEIrFfNww7dgqv/6Ce/yLHYeUcEjCNxdZh877M9VH4DjbUy6HOJl/3k2x63A+t4Zbv/\n'
                           'Bvl0O6QNLf3WT3p1GTlx+npggNSC9ADMjHrUaSRNpJl0Iy2klbTp/xzZLfWOkfsP5hr5zTfy7A3M81CDxAeHbBMfDJpIM+lGWkgr\n'
                           'aSNj9c0A+TbJNftJ6dWoQsRWjWFyF1oYC3kxIccgT2gizaQbaSGtpE2lBXVhjoaFdUmPQ8/Kp8P2ZsR2beBEchIZQ04mEVMEbkH9\n'
                           'lwKaUf8YvzrUL+l4chrGpFN2coFtspMDE8kkMplMIVPJNDJduY9ei3kjnMmcWeRssoicQ84j57NkCVnKnAXkQnIZ85cz3fdNhNGb\n'
                           'MXoj0MK1+jpyniWryXVKobxdRsJ3mIwEaCLNpBtpIa2kjRyA8VimPMhB5GByCOlJDiWHkcPJEaQ36UP6kiNJPzKADCSDyFHkaHIc\n'
                           'GUFGkbBh33S5t2mX77ZKzlR9K6QaYyIcDHu9OjoY9io0kWbSjbSQVtKmz2A2+Os7PrzPNzqA86eR86dRYrKR4RKTgQbM3pDgRGUc\n'
                           '3ip7cK9ZI15Fy0bJV3B009j5qu8VkKjv2jt732HlT+5Ld4893ZeuD/LWPfZG5fLSR7z5XncFJerOUQd0S5A337cHvKob7O9iNdys\n'
                           'HvoKDvqpPH3H9bxrueAg3RO8Hm2a78gfa0Fbl+rb/WV0V/D6h9cXkMjzbfjX49qmgE36fpDjXOtYS5+cnn796K8cfWL6rv9LDl14\n'
                           'H3GUszv77zzfaUfEO2YjZOX0y3LUp+86ZOrbrrp3lukI2PRDPTiv6dO/8vS+wLxuGSvU0/NTff1JnQ/WPb6FTEZ7typ/H0/q9JrI\n'
                           '9Q/or9fRFt3kE+tIQ0d3cV1gcKtuGHldt446rG96n1CTvLuUux3rf/B+Xe/jrj/DeHwZvF8pkRci173a149m2Nid/vbqLrx3jpW+\n'
                           'JvJ7x96lzB2Uacd437B36m5n2TbUccPZB+q7vw410vs+3jva3uIsD3n9443+35LyzjI9DxmH5rGndfOoYz88r1td2tU8ZiMTK7zP\n'
                           '8P1N32Ni+33nXewL9tnJX59Rn9Bbk8yt4OPOBjc5dEW7CtDfOtssNnRF2u23Hu2xOHWxCeN9ESuhsx39Ouh/Yc61OuYxv98if28/\n'
                           'OF+Z9x302m1f+qP8v7v0965zHn8q4yltQtu8HG11yA2+qL8L2aRbXK9xzo3eudDx4xbqRtR9r3duuNj5Vdd2OufqYZENXbj4oL7y\n'
                           'N+zHMY9+nN+r646HjO0Vqe/HfkXX9+tC33H2u94ngHXfdfGF0KnYj/4W/b76Y/kPvhz+ydEm57iiH73pB+q/J/4X5+7JObmmdwz7\n'
                           'fYLudujkp178PrbqH/cH5Df39+GBax5mG5896FMwVv3je8tp9z/z0p39/vJnyzp9WJ+PvNa/Dv1vXro1pJSJodCTt3cr82gfP+47\n'
                           '/JSL3TjO6//C+nUuuFw3iY0Hv957Tv8nxuX/4u/uh/tazIv96EOvTSEtdfu4O97LX/GrMjfgO9uddt0j5TDfe0Y26U7HPEZbLSiz\n'
                           'v9c3OXyD60vmvtTn5/SZY+eLzhxrobMtvevY9f517IG2tjy4JvFfvXP9pv4d87evDHTqOuZ9Y9Q7vx82/279xDrW7ao/px66Ze34\n'
                           '4Tr2M3be2X8ePmi9boMfop/GHOqT41KmqT+v358jfTN4cF+Z7xCn9M0bpz+/E7LqJ9vQEWR0jFOvrbr22WXOdsFP9IiOesejVx+9\n'
                           'Ptx1nFzlyevH9cNHWPpkTPJu78unb3Btw8NezjXvtvyVOADX+Dts84fX6mvOOXnXZc2rd4kDERdgHevUN4PYRtFX35h+Z2/U9S7j\n'
                           'ftYZ85z3Mcu81HXO/OYftHeS2Df0dcHp++p/EGc2O9/7O+a2oy7ELg+LpY66zAnnOqA/dc7z067lH+4X+1+Ykxw/9MdX1gOZq73t\n'
                           'dv715ZqS2f8e/Qwbed0xtkFxtLV2pz/xkhhBZIxtVSn4J3+V96X++kIqHPUxftnfFy/eQz+/9W7EmuzQ8Z1+23XUgzrOuoyVyLA6\n'
                           '8+vh12CH4hcxbtFYa/rt87Zz/G456+mtrxO+BWu5q+93yIW/uC5z9scv2MOe/ncyJ1H2C7T7Vr/PeaD8D9aS3tiB6VrYZyvq8Ybv\n'
                           'bfAJh4/qgk2xz7CLaN0tdouxOYC1+Bj6KnbVhms+8y1EDIVYNLhVTfdJ1UfQjvNiV854y81p75w7IdX6OOKrFvgfyKfsNtf5CPtu\n'
                           '7ffBustlf9Tu4kfrYO93ftC3Y05fDan6W8yVf/xUnO766vVZvXMnqG/+67ujDj/8Gr9+ue6OcdFfed+nHzGKHfmYf3yN2Lzfg2v8\n'
                           'deiu07mPkf3VeZHlnM9dPx5v/T8uvqADa72bM3b/WtZ9lB+Kte7sT8VHznZ29s9v3YO9gzPGkxgY/gRzxMfxLD2un841tBNyW5x+\n'
                           'DHE/fHsQ/950romdsIlO6V/vnsARuz5Yt5R38f03YSNNwa39ZVx8V6drvjOvN84Q+2h2WWf+JvGwj7eK9nH61Afjc/iAwTKm+uaD\n'
                           'a8WDe1Hlst9GX/vXM5druPeLxnXRfT79msw/l71r10+tBc5x6t+H/nj9bn9wv92X77IP7dvzMjb+YXz+r9dvx3XYB/XqztcnuP8a\n'
                           'n9h/fWW/LeqzGMerD6+r16/1x14u+0XXsa9HDHbn4bFSb7zVf53fT8xhn/B/1WLd6FLfPxBncK10xNm6aczxvr1mn12J7w+pYMLb\n'
                           '6e+/cawfjDuCZW2Rl/1d1P1QX9wn5+9OnzxC9pbw6W0hDnv5EnFnS++6zTF/ve+a6z+Q8a1zXsr+1r1/j/tzY6XPOfcAo4Li+uKu\n'
                           '6WI3ou+Qar6Pd7ZvlKyDjrbwlQhduNPGNysP5ziUBXljPgbxfZhPgvIbc1xN9UlVdpSt9MlGewp6YwHXWO6Bl831jct9g5956Rs/\n'
                           'F1s95JrOB+1Kt//8vkaf/3E9ska5yDytW39m3ynPIDWwp+7yLA3lpQLVUDVKyW/1I9VkFaKmqiwVrWaoOSqJz6zMU/PVMlWglqsn\n'
                           '1AK1Qq1SZWqtek4t4TMrn+CzKVfwSZRVfHbpWtQh97Ct8pw/fg/SXQ1Ug5TcKR+mBuOfAbXKc81GKD/lhnr9VZAKwDEKbQlEiVFq\n'
                           'tBqixqgwZUG75D5lJA6LisLhpcbjGIgWRuP6CWixFS2Oh6RpOOQbSKlyVxyHUWWoTPQ2C8cY9CcfOQU4QtUj8iscVSh3q9VM9NPE\n'
                           'fprQz/lKnk1RAo2UKvm9y1IcRvR8ufJFT59AH1bgCFAroYUB6Gk12rsOx0i1HocJWnkO14pevKkXfz591ZtPX7Xz6ashfPqqnU9f\n'
                           'DeHTV8P49NVwPn11rFN3NuhlgHxKQd2ZUO9wp9ZM1JqBWvNGSwKRFn0Z0MdwnB2nIpz6MlFfBhd9Daa+bNTXcOrLB/pKg2bTcZih\n'
                           'ryzU36+pIdSUJzVlpqbcoal5oHxm7gttlSBfNGWFTYimluEwq8dxBFFrVqfWnsQxhLob6qK7EdTdMGjuOZwVrQ3ik2sHUXde1N0g\n'
                           '6s6PuvOn7vyoO3/qLoC6C6TuRsKmbTVi44PJheRospj0I4NIN9KL9CeLyEByJDmA9CYDyBGkO+lDDiItpJFcUqN6n6FrjeA9dvlW\n'
                           'a6h6V3UZIgxrDW8YThsuGZVxq/GAyWgKNuWYakzbTZ+bw3nkmJ83bzEfNze6xblVum1x+9Ct0e26ZbAl27LG8qrlA0udpdEqT/v1\n'
                           'UC/KkxXUb3C4U3cD1Q4cg/jE2MHUoKf6k/oLRlrmpi90dByjchpHsLqqmmFr13CE4Ip/03dNNWqjbrYehzTl7qne1m0DS9U28h1y\n'
                           'l65Xs+Q5QhZ5mlIrcvbrG2b5/eBlj4nqIMvUkXDfNeJLf6OGG95QO/QNj/Xyq3GPcrVXd7h9qD4i95EH9K0BE1Wzvm0JQPtr9E3o\n'
                           '6mW0I1PagfQO3eJhlF+pI1Ddq6+77cPVwn0kojezRZ6cZdoHGTc85AnM6TXyPOSNusl2T56+6B6H1l5334zW3kSpA7oJdJdnGVlO\n'
                           'SB0eNfKrLXdv+RXEgCB5UuOAaJGrulD2OvKP6g5TgTpGnkZr5RvduNotXX5FOvAI67prTGdd7XK97bL86mtgLa6/MeAYZtjLut12\n'
                           'SJ45NCBO/UZfcr8M7Z5Rr0K7wt+hpaugY0mjt+Za9QeMwGnI+2/TRGmVhxd6fs29Gj0X7iPRQg+zOqDcwIP6M+Ml6F4kfIKxfR1z\n'
                           'RPg/ugNyrup2lG+mZKXG0EKH1cgnrJv0XcOvUOdts/xS+6J7nvxmbUCD/ELOKL/kvTpgGMYEmrTuEU2hD2/zLuI28h1ylz5h7RAN\n'
                           'D5Bf1t00yq8Gv3e3iz0o+RW60CxPCbHuhh7OuW+V54NgBm9Uo9yrZFawJS/yE75f6E63VNR3ybRVfaJfGdCoDpFHyQEupfxYag1K\n'
                           'bUDZQ+Sn5GHyqN7gno4xE7qpl/Rl9RZs/B8Yuxr93QD5xfQB913qFS13SNwg9xb+vqy/sr4A6W0DmjlWy9Wu+wfl0zo1qkZ+T/mi\n'
                           'rre0UlYxZLUY/CDrkmGp9GqAh9qgG6xXcPXfBgRA+meGJyH9AvI36fPgIf0H65tom/Co/g/4y2N6q/ktyJ7N8Uigzb6kG211kH0J\n'
                           '2q+B1g9D0qfGj+XpEAZZR1/Urda9ONMJvszvEv2CzxB9Be2/jJo6bNHqT/o6+Gdoaiv8P8bFKr/zvTVgtFi+bT4s/0V9wxqAujpN\n'
                           'Z0SWZQtkXbNlQtYNaAk9NxZAYodtLiTeRs6fcLUHJEqOSLwJvwz7tsm8a7OdQP0T0fqBkHvZ8ibkNps2ow8yj2swRy9C+gXk/0J/\n'
                           'Y22lXmMhvRkxxSbdbDkM6U3I/7O+YZEdbDS1MQ609o+2KUpG27BRbMJ6WmwCxAijPcdI17KKZeez7A6W3YGy65B/jHSDDb9ifR42\n'
                           'LHyHPEjWkQN4vpTnS3lePN8fjLUsVcpS8uyY89ZD6ri+YYhRJ3UHfIUBV2ywBkO+/H2L1zzPchuknGpnuY8h/2V92tIttYDbyHfI\n'
                           'Xfo/bAFSC9J15Je6BRZ5nH2z8rpDlJ6JsluNUlbSdXq99QTLZjrLmtHvFqw2h8mj/A3pMVLOHJf1kzyqj7utwhmhUilctV7Wl2Dr\n'
                           'GCer3G2Jq5FrXsL+0Q9j2orZUKPb3WQ8LlokGs/meE3ptV6LEaVk5ycj741S8gkorNdNfj/+EqwJkvXXSn6jnMwr57LOj7k+njEY\n'
                           '4QmsyuWltxrSNTyP/oPhofeIfviS8j/KO+X8+5t/cd1D5Os/Gx7cn58yO+7Z1JlmMePhz+4/wmf3G9EPyXU8dd/E2MXM2MXE2MXM\n'
                           'qMWNUYs8td/9//Op/Y7n9SuVRG0Gk7k1iv8rgMSQBrcE+UWLWyaiLyMiLAP1K3G/FaMQhvggCvGgXU3BId8xT0WkKDHzVMaA0xD7\n'
                           'lahkxPxL8E6i/7mM3YrVGhwLEMGtgyc7j6NCLVbncBxWJ8DLsPZ76p7BgsOOw9PgB0Yb4g0LceQYisBlhmpDjeE18y7Dm4aPcbxn\n'
                           '+BA8hMioydBltBmjcAwzBoOJxmwcxcYK4ypjjfE143bjbmOt8RiOM8YGY5Ox3XjP5GEKMBWaQk0TTQmmTKTmmypNK03Vpk2m3yKy\n'
                           '2m2qNR02nTCdM102tZttZl9EWTHmRHOBudi8zFxtrjG/Zn7TvEuZDFNMvzfPhfeQ1C/NeVgXkTLuN6dCa5K30xyn5JObyhrH+y3m\n'
                           'UNWG1CvG/Ya5LFOKVB5TM0y/N4QaPJj6pSHAPFFSODuMZ1817jeeYGqTcb9yfBqUKlLV+6bfm86qM0z90nTc1CUp437TISmt/t5X\n'
                           'ej7bsADvvXjmo74z+TzzJd6vYQ3/btpi8lM50k7T7xH5r2fqlyra9Jaj7bAAKffrPglhlPCKaQvey122CbSsUuYm9JWaxfeefe8L\n'
                           '+T4VPUumvI2ozc5zj9Y43v9SeZnCJdV3zSQ5YzTgGkcb8vvOpPGaSThzjv3rMY4wZvLccOqpxxRkjOV7u/N9pNFRm6/jvbHH6MX3\n'
                           '4c7zo4xmvh/rfO9n6DB0sGSXoZlnxrNOu6EDvltSvjgf40gZ/6nCDR9IyuSuggzlzLugvIxRTN1X7gb5jHgqJdhwnaMXk/k+13jQ\n'
                           'aDTIrwB/DdmD2Z9fG/9pNBtKJWVyN3SLpSDvgqHNcIGpc4ZGzC5J3TdcxPpvUq9AE9tlHNUrkP9btmuU8ZazpnL2arPxgOF15sSw\n'
                           '5hSUpH0YUox/R778Lq6gt5fyTVhJoW/p6qSk0Ld4tYF5F1S0YRZT9zGKaLshpK9XEQ4JlCj2EUn7eIQt0H2l5vD9d33vp/GqcLxv\n'
                           'Y73hqLdRyWwLR70XWSreUQa1H8c+RVL34fvkTAbPvNYnLYvvR+H9Cacm/gn/I+cyHWcgY6/agpR73zWxPPPvfTYWVSPRpyd32eIx\n'
                           'Pfj7P29ow4ByBoyjO/2rjJgv/gWLL4e0iRzBPUglMvUXSMxRju8jBmH/jlKo3aGbGdRNDnWxhzVLbiJz85j7F8wLR+505i6oUf8P\n'
                           'Si2cMgB4nHVU6UtUURT/3fuez2k0s5o226boU0RERItEJFYEWSMytEHBNC0U0yRq0IJWZmllC7YaU/pBhKLF8j/oQ/TJD33L9m2g\n'
                           'PYJoz373zJunU8blnnfvOfee87vnnN+DAuDHLRWHtWBRSRiB6M6KGAKxSFUcIxGndQZ8RasXBlFXXBQOYllxGWXdkqLVlEtDJUFs\n'
                           'KQstpQwba124bAkl0NNDr4CCho0sOBjAfQ5yxZLjWiyx+DJs/gzb/29le7aBkUisCqVRI1dGI5UbsDYa3VqO9SLjGysiUeyKbd4U\n'
                           'wd7YtmgMB0U2bqtYH0dTeXz7Vpyv3F5eidYqs25nFC2RzBwqcjClJS9xuLLdlSO2FKohIrNF+sRDLvJkN0hk6lX5GIYpaq46rJLa\n'
                           '1sv0Ot2gE/quTurfVqFVa7VZt+159h07mZWX1egi8NFXI4qxC7s5w5T13B/FMRzHCVSjBnuwF/tQi/3M+wEcRALNuIbruIGruIkL\n'
                           'uIhWXEI3uvAUz/AcL/ASSdzHAzzEIzzGE3zBV3zDd/zAT/zCb/Qw9Cu8xhu8xTu8xwd8xCd8Vn5iCRCTQTaBQ6GQQyPEYWENh01E\n'
                           '1axPLbE5xNHMFyeIYDgxtGIUs9uOAqK5hNGCcQxR3sQ4YutCkBiT9PqK0aYy3ifMxGeOWfiiFGYzQiofinqHGR/Je5MwGdOIoAGn\n'
                           'KQ/hDOVhnKU8gnOUV9BB2YJO3nK8XLVQ60hNcxlpvut5CGeBvM2SPgthufkqpXyiaZMJ94Tl3mjyNFoyM8frHZ90gYVSrGDmFFf0\n'
                           'qJTbN8Zayjfkc5p+C4KBxIOS0waBw2wDrparLG+V3qUzYpiixIP2dKZaJktGtwM7KUuIwMhVGTdTXkMeLoW5Lj6HdVNyWrl3TJSx\n'
                           'sh/r7Xs9ZYulPUM3QvJSw6wb5qT1U6j1880mRh5OMjeXeaJJvntot3HK1Rn0NayaI6zys+KW3E9zDhgoZ0wvpmsyxrMYfTU5kfpz\n'
                           'TGCH9tYmj1FSrNotERXthdLDaZQB92vjnvT3BXnf+D4+FvNOfxxsFt61CPO6MrjWD68kC/VkDMiVBN94jZzIIRu62R1PyYnBZACY\n'
                           'ycy49ez6Q+z2I33+BwlhVYewqjuD7/1xXLN+qewYpvqJuZVxDTsHCSPzifwJoxtGjhBGjhdGBv/q8CvodDuczFImXz43cwVeJ+Wy\n'
                           'Bw2nTB+mOqqkDxMaMJGVmyhMnM6/nBbWttDaIQw2wyBVkiftcqMvGzKZEvBO6H9OaHfX+wa//Ck6xcYX/AFLsQuOAAAAeJx1zedy\n'
                           'gkAQAODDggUVlCICImIFEYKABdSYbpoPkBfI3zxC8gZ5u/zI77SZlJlk0usRJpn8ybezN7e7d7MAAT4K5iH44fcIEIInB3MP1rAz\n'
                           'gQFmwfTo+OT07Pzi8ur65vbu/uHx6fnl9e394xOEwpEoGk8ksXQGJ7I5kqKZfIHjhaJYKsvVWr3RVFRNN8yO3e0NXG80ns52duGm\n'
                           '7w0IgZAARXh2GMAG6XRFLvi0rLHo2zT1pXI5EijavfCqJYm+ZXXBtnNiIItjGJOkfBbfGgc8b8XVLSseEHiKnm9t6arPlhqapnGj\n'
                           'PgqY6pDiBJIWJYb9hUuKQmbICrwepGiWTxE5U4/GZa9UYqPBk0SIT2zjuOMYBq1q6/kugpBkLEZHNmr93hD1pnOCKDdYx1qbtOvB\n'
                           'F5f9g3Ha7L/c/Y7pKk27SH8B6shFOXicPYrNDUBAFIS/eWtFnJ2cRQEKUIerExLHTbShIGUpwEOyl5lvfhCiwoCG6Nphx7ImOW5p\n'
                           '3hV9r2npGRgJXpuk0+1yfm/IdGcONmUuvk/wZCrh7x8RtwfyAAAAeJxjYGRgYBBgYGJgZBBhYGHgKE/PKGGcwMAAwkx7gHJACUZG\n'
                           'CJ+RCYi/ADEzUC4CSLNA1AAA2+kGfAAAeJytvAmUJNlZHhr7mhkZue97Zi1Ze1V3Vy8z0zMazSCksZCMZJ6whMFYIBukZwzY2Fim\n'
                           'o6pHYyEw5oBt9Hz8gMezfQAfc8C2QMd+Bh5aR6NZu6ura8vKqsp93zMiIzL8R1ZWdVXPSEi275yqrhsZcf//3vsv3/ffyEFQBEFQ\n'
                           '+A/BXkD98DeCvR9+mZCnkJ9HNpHPIb+G/Gvkd5A8uoT+dfRH0d9A38BY7AXsQ9hHsb+FfR7bxv34U/gn8Z/FP42/iP8hLhMh4ueI\n'
                           'PyS+SGRIBxkgE+Q8+X+QP0z+PlmiZqiPU/+ZatFu+v30r9Kfp3+b/l36mLnCbDBfYm3sGvtp9jPsr7C/wf42+3vsf+J47jb3Ke7v\n'
                           'c/+Fa/EePsLP8Mv8df6T/H2T3eQ3PWl6zvRXTB82fcz0cdMnTf/KtGvSzH/D/P+a/4P5nnnfnDVXzT0hJqSEvyd8URhYFi1/y/Jb\n'
                           'lr4YEP+a+EPij4mfFH9W/E1xz+q2/lXrD1r/pnXT+k2bYPuw7R/Z/qPtnq1mn7H/rP3z9nsOn+MJx6cdf+F42ZFx+pxR57ud73V+\n'
                           '0PkDzh9yftz5U86fc/6C8zPO33S+5fK7bk3+e9b1YddPuX7Odcf1kut3XH/qptx/xf1h90+6/8S95y64O27Fg3lYj+hxe0KeZzzv\n'
                           '8XzI88Oen/T8tOfTnt/w/CdPzuv1Tnuvep/wvtv79713vP/G+++8/9275c15ez7Ux/k+5XvFl/G/4P+tgCXwE4FfDnw+8NuB3wt8\n'
                           'MSAHfzz4d4P/IPj7wWJoPvRjof8apsNC2BkOhD8c/mj4R8O/GP718G+G/334C+E/DX8tvBU+CZciWESIuCOhyKcimUg+Uo10IloU\n'
                           'j1qjnmgomoz+VPSXov8m+kfRr0UfRJWYOxaJ3Y59KPZjsc/Gfjf29dh2LBerxroxLU7E+bgt7o1H4tPxdz+N3EERBmERhMBRDMPw\n'
                           'iv04KKGxg9PrPwh2NcdxDGdiR/OxSCSRiPp8rVYhW8x1I2tXF+ZnFpPJVAlHCY63ukQkJd0xJxKJiFfX3cFYLB6LSp5oxG33tbsr\n'
                           'TySTU8kE4nS+tX2SyVQOX908lfF3Qca171yGBW1V2qToFUnTO4mLf0txPY4hLXZyUDwpTCTTIPkOhsIwL17omx7rWx7r44/1sfP+\n'
                           'P4H+kxaLyWx3NXR9pB8c7GUqocXl6enpw2OCOD7OFAbw99RUfuf+gwf9frmcK1Sr1UBqbmn5ypWVahVpSXeoaDQ5t3iQlsLVavHk\n'
                           '6Oj4pI3iZsFiqdUq5WqtsbiYSExPJ4Jer2QJBd0Od6vFcM54FLFa/+NkXi+BHreHw0pdgzYaIZ3hkE0urj5xY/2J59///nevrq6u\n'
                           'LMxduz6XWAj2ej3EHp1aW19fv7Yes2PKUOXDU+tPrq+jyLR0h49Gue7grbcODg7SaUnQEXTQHaAUTnQ6uD6SwuFINBZLRkxarVAo\n'
                           'FEuzs2GOZRF5UEqnDw5y1fLmWB8jOk1tvVUd6UJ0eXnZq/U6rQ5HqINBr2u0Xn8wyB/u7rXbSFey6Z3DTObgqEUJ3mAwGE8KFLpB\n'
                           'odBGI30DJU0Sol/avwfw0On6/zD0ly5Ne/XWtSlw0FAsaBvCDK8l/bFUhKrt7++X7Lfe8+71dUSQ+GiEH2ivvHVozHGDqh9VGFFk\n'
                           'NhyLi7FYIhGPx8NOpN6rHh4d9xhyIvkTIGmN5wOB71KaWbIUBaH6PyHxx0DiSrvdHDDGVl3T6vl8nqIvb7Jg2EhTXXzqabin0XY4\n'
                           'EEyy1CoVsJqVFbCZeDwEVnNpvpLlcSubyPvHIO+J71beoLR7f68mY3Kt+x2I9j0u+lt5aAkGu+hx3cf6g/P+j4wt4JKS4Yiu66R4\n'
                           '9blnJ0q2Ws0BPZ7U8ura7CziNsz8ol7BM70UniYpksxmjU5+YSEGLRq9O5b0MyDpZrdaN+y30+mUs9mTE0XZ307XlSEfWVpa8uud\n'
                           'SvZga2vr4c7ua/fvaxpjZiDAkoOeLKOILEkEbyExdBMuUdK0qnYLh4eH6ZMWxnnC4bBfZMq1+slJNktR2ZOh3UOORiNlhN49XZdP\n'
                           'G5Hm8jxv3HjPczCrE2jZ/O7RUSSyNB+CFgz6ZyKRo6O3tuCT8bSvPHPjBuJ/fNbmdLrL4GbzWZ8f941JG2HVPL63WJr0T9fgCdAi\n'
                           'eCp2MuxjKiFXHhvmksgXT+fyIRhl5tuNImLtaoey+qyU+dsPKHHfyoIwePCixZgf64vn/XGsmgmacBy3BlPXb9xcv7K2OB+HSBQM\n'
                           'R1MLTzzxwQ9+9GM/AG0deb8keXh/YvnZZ5+9sZiKQzAMhyzqfiY/1oVKH9QGZY6e7Nhn3h6TJzt2hWAYFBnqejC48vTzL7z/uadv\n'
                           'roS9kWgUxZER4Q1Ppc4XBkWC77xtFss3HxxDutmDfqbYQzDKFYhcuwILZEFpjmhV8rn82dad6vMM6BN+R31AFqrpeiSC+N5Z2KlD\n'
                           'T595wu8ZMyu0WJvH5/EFwqFwLDk9Mzs9nVyZmcHxoUaRg4EsD+u93s1kNOS2CCLDke3K7dvvevrJJ1YgE6WuLS6Kg0GjrWksx9A0\n'
                           'zbDTyDXpDl1/5U9+/w++uvW7z+of1W/q79F/gfkyPx0LTDY+ajMF3to5gdR0IHGcVbRHo7ORRMgCFrJf6HafXItCbopKpmjUoqOf\n'
                           'e+n/+fr29u7+3Ufx21W5tT5vZONEIrY0Pa0orZ6uq+pI8jb7/eD2SaVcLkGrHObzdnssZLFYEV4yUS/90r/+nd/xut0TLWJWcfar\n'
                           'b2ROXeZnPv6Rj3zkbLHI8WJRl+wwB0Oc2tnzhp1Vq422kf8gAfa7rUajUa9Xe5Wtv/jCF77wZ6+f1GQxDulyyiEheemfu1AUiURC\n'
                           'bh5j0cZh+iCdbSiY6ItMxv8ojHflOxwP6RUevrVT6SP9StsYOvothv5W3lSAhy56T/uxfu+8/33QX2hw/b1ardkBrNHvD+RBr91s\n'
                           'NhuNWr/64Et//Md//OdvZOuKNbECZuVE4Uk8LFbRbz3dC3KK53J+2bDBbretcDeNhrSKpRLHoaQmD2UQ2+0p+ghBbfZWq9HVV555\n'
                           'Fu5ptbs9lwsFC1XNsdWV5QBKdGkUoYy0BTirOTcXjU7PTBlpixvp4FEMQ5EEJiGoFLmQuATBbIPUtb13dHSUzsqiJzEVDcQ2z3PE\n'
                           '9UsuZp67vrS4lJoORW/99e99auxrK1fXl5aG60upeJSBHWsjoRvfY0CFx2ObE8CXVk8f5Fpj1LS4ME5GEUl0e9xutwUbjvrlTCbT\n'
                           'ZdjJXv09kL7+uId/763rT129cnVpLpp46oc+cBvkjwOLn4Uhm33HtWtX19cX4kjycc+fSqc1w43HCsh9WFF72PAAxO0c9PVB7sGD\n'
                           'B9sPXR7PRPZPgewbWrvZVzStW640Luw9zLGrC75QJOT3O0w0wxgGOjEDWTw1AwnJQX7EsNFQlTCAfZ+LkRan3WQyWx0ODwD9b2MZ\n'
                           '/+LtcZZLrs5eedfTT127+b73fvB91249eXV+nhQdTkEITE9fGW/C1dvvefbZ2ZSfA6NBXFeZ52AH1lcXkJuPr4N1hOJEd38nnT0p\n'
                           'tYYRb8CgHO1GXR0ePtjefrA4wQiIMpB7DWVQPd0RVR1unu/JdQpRdD4ESd5m9nqD8ZmZmbDD5va5HEM0kPRZBUyW5cEQ6VUr9Xq9\n'
                           'O2IFUWTZRAIJS7aO2swcHvZ0zulxul1Ws4nBNjzANHRYF8j1fkHv5ne3Hh4WG82epm8QGo6incmePA2yQ51utTqE3BKJBGaCwZOT\n'
                           '+w/z+Vw46XYrsiginGRqVrKg81l65aIRrq9ljjLFZlNCmpORPg4jrd587l1Gsnj2+Xm6Vyzkx7Dj4eGhIIR8JrPFgna6BGLsgNGM\n'
                           'XbiJMJIzfdBoPfizL77Rc9itw+P02aoy41DZ3NupbHAUUXtjII/D+ouPsM53Le0iFP2uBV8GEpeQKPMYEmUeQ6Jn/b8D/eXRkKY5\n'
                           'hjWZ3vfCR55/97PPPXMzOTszk5pykiiuMxYbZbEkk0vzsz69ctJwXEHWJZpg6znAgWnJfXgi69iIcjxx/frak2vYva9+80s7Y6WJ\n'
                           '9OHO1h88q/+4fkVP6N+D/j4x2ZfPj6NgT6N4iqSomze/79mnn7qyPBd0u5y+6NSUD+uPrj95fTG1OBf0uFwOO1LNAWot1lqFZpOm\n'
                           '7XarN5xIcXWr2SxYHbYlxAnq8O1TdebSx22UwygrmE5w5QOf+NvPYsXRqDm0uGlbdG5uceUKce+rL3/zHtwLd4vpo+MmwzME8Sdf\n'
                           'PsgfvPE14nQVfw00ZN1uguZUL/yWntAwklxd/dBHPvD8e7/v+rRdGHSVzmgUCCSXV+efvLF643u/913Xb81NTzeb9Wq5kEOdnmAk\n'
                           'uHhr/ebSErIK7D8acji6X/2ze6/sj7W0pDNHxVqt4V4W6Am/SR+2ENkVmo1ZrD5gq1FJjMaC3kBwuJupdju2eOwMzf68wXg6nWyx\n'
                           '3+9V+gNVJVh2cfH2k/MziUgk4vXYHIHhcIQiuIxhdnt08cq1teXlFaMtL89fX1iAiH3HNPaXo1bmeKyOM52pDnWEQuXhsDngX3/j\n'
                           'YXp83Zrer3T79WLVvHDrEqI21uf2/4IO7LCSq9I6Z+d06rvQJ/h2fZC3ecAN0M2vaWLvyy9/4xvhuMvV6+H4e993+7raSqd1HVEg\n'
                           'Vgafnt3aOzgoVLqKIrHbzz2/GPW6eZY9nd3njNkdn2RzuWJNUVW1U4KkeZQpKUTQ4ClBKz0CKqUgKOlyT5rLa7Vm8ohvfi4VdhH1\n'
                           'zNERAU+Al93BNUiDG15aEK1Wu8uE19P7u1mgYl2IuUfVjqJvBEeK5llbvzEVT8RjSLPe6JH2wOzsbMhm5Sg7djorCkEwFAUexqBp\n'
                           '5NKV1tuuVN925e1Pvf2e/vmVf2/Mv90fDodADaEd13AxEgpD4BbJIWAiGcMJCkX7aleBLBTg5WG5NRSoPhi0pg/qEa56eHhsz+Yq\n'
                           'mC+Vmo07t+6/tl0fcnaDTXo5q93hcPvsbCt9sN8cqXK/dnx80uqP0A2MxbgNs9rK5bDg1NSUO8To6oaf7HaR2fmg2Ub3uu2OwrjC\n'
                           '0xjG9ICFFgena/NDBptuQ+tWO50+abWmUsuzPheHoqjos3ndDqGbSoU4Tcnfv38/08W4aArpS9yXvrK9s7O7q2k6KqEkfRdDKWID\n'
                           'HemSRTYFo5Fw2Mt3D7cfbB1kJ3HrwyAnZcBWo3W7GqBwtVnYfRPaa6/vleo45FRRVbr1Ng0gBGlJEqmPRjiJbQSGnVZ5f2+v0Ki3\n'
                           'O+Wjw/ReHbMnppOJQAAfDu9eiMwjeOzFc1S2Xig2QFarWs2/Ae3NN+9948037580GqzRGB7H721t3X99b9DcgQ/ffCPdkDV7Ihax\n'
                           'SchIkmBb0bsmivuLP4eJ7pxOlJrYmeRSh0ofSaXCHn8oWD3e3987aNC+mdQFZLSOjxQAce2uStS/+fLXX3k9I6snuwdHJ7We0m6Y\n'
                           'LYSqKPJAUxppkH1vN99CbIFAgEPqkhTVERygLIaMrMmkR3748uuFvb2DDDIaKNpJqdjSjGVeWEi6OKKX39vZPuoT3oXT3XwWJCcG\n'
                           'HYMgdGBPFZxjo1G/hR01qm1GlwcJYx37ZARRpc96CLyXy6lesJaQ1zAXxDANAAb5i9nwM3Dr5Wx4ud94rP/o/nGlTlWdpuQ8xDUn\n'
                           'TxmQpzcgOO8sxDKfzyhRrq7dvnFDUfqD4VAlSRXgj5uxge/UC9Xc9oMHD/O5k6ODhw8flgibxOzs3Lg9G08k4hIVj/tM2MOdSXXh\n'
                           'q+OYk2+CgFpFbff7/WJnIPe7/RGuArxUVJS1Wq0CNUIGA4JiBYvFwmI6iVLOZMgFwAoCMIvFekW0tbu7WyV4kTN5ppJxC9IrAQip\n'
                           'KIQtGo16OYSQJKs2VFvVVr+PI/0hiSiyrG0IJMU6wMFdIo+BVevS9SE6UvrdTqtl8DPC4rDbrKKZpQgUCYVseDtfKJaKxbrOO0JW\n'
                           'q4WUG1nDIfuEYD1d+Z82kHXu+ARgW7ZH22cXoS0tr6+s9PudsQf1+3JzMBiyTufi4vxsIhA1PA7Q5lQ0mkNckm28PER9++FOrrX+\n'
                           '5OmaWcYXL/otxtH4BkPgkzsu178XJ7t4E/oBTVG0cdP7AL3EQODqVSAYV59cX9fgxrePTJ0NeZFRfv58zNM+/Vgf/0v6jz9PIbOT\n'
                           '/vuMs7KQZYPnHK5kMplIBPxWQgI7Aqbf0zRE8PnW1tYWE/CA5Lf6YotLS/OhgBeojIcub19aEpLC757X+Z/q9drdwQBIzUBpyfKQ\n'
                           'c7uWl69TWL+FovPzc8s3n3rhe97zfe974flby4uLLpvD6vX7Q8C+l5aXr62sIDekO++wNFbrSWbn4Z4kHOwXuwOMIBVNpdzx+Ia5\n'
                           'LVeLtUZzsnaTKsZ4/WHbwagnaqicy7V0bhHIzF++/v/V8A9tsomj0020x2LAC6/dvLW+NpeaT01HYwlYuWRyYXq616uVq9VqRbF7\n'
                           'wPQWFkAUENrgEsxpODSMr9vB/NFVYFSnZnB9ddUoI52q8ZWv3T9TYwNTcXwDw1GwMpN4Zofu8W0WZWv7YaZw8vDNUujsE+f4E5t2\n'
                           '/8GDvaPMSe5sIcZzuPNoDqqqjfdVB7e8eu3qlfWrVxYSsxDGppJT04szM7VaGVhVrY6K/qWrV65cObNViC5vV1IiFYTnmYuOMFGE\n'
                           'qG892M61qyeZyztydmIUvlDliUGshyYrfVmGjVLUXvHe17/+9dd2y10MJhx3Y0gV2K6moSSx4SIJrScj4YjPhMq1bOYwne3onDu0\n'
                           'eX5Oh9x5Wv+Hd+CRi/ZeeKx/fN5/+xNGTWZKz5f170QvfGBitb9UuQuSq+dyjIony9KaccTEUoK0jhLtXhcCm0MUBZbudTQrAx+q\n'
                           'OIYhGDVqlXLZXLU7woUACA+KzkIha4RXhDxfHNzk9YobAo718nk8dI5kQt1CoYlAkPPwaOvk8FwtHKe7mUy6Olm7u4aVqKoMVgLe\n'
                           'P9SAJY7ESGQNrODGXCTmFQTBHXAGF66MzeKJa9dosg3wtDwS3PNra5CR1taSNhQC/TtZ84hiN4jRcIigG0HlzE2ReCJkVjvHgHUO\n'
                           'j7/2f23+yquCLzbR5meN84NOp9nqdiEZtzqVdrtH2mxz8wtxiFA0TVtsgmtqHkLJ/MKVxUV9VIH8kx0w1sT8fIiHRHoePx5pAcIJ\n'
                           'faQT+IZHbT/SISzq/SzosHtg8U8qUz9qMPg33nj1VcA+wIWPqrBJ9XJdk9uNVoMDBMSyVp5vFLYBHL263x9aorG4XUE06c5pepUH\n'
                           'hqTRUHsRwST3majZ2bBHVUp7e3sPj7t8dPZU1t80Tq4uBRgajxsB5uozT86FpyAmzicCIYEx+2bBI2E7YOk1ZEkSHq3yzg48u0FQ\n'
                           'I7PTvGHvV7K7gM5e2X7w5tbJ5Wj2fxr1FVfQ6/f2ZX8gEIp5DWShYwDJjGWWAYkSNIIlErjea8mC1+u1mXjjvCUc8kFylNDhcNPO\n'
                           '+yCl+wRiWCuUSqVyrTGAtUVRVrKNRqM60Ntub2Ty+LxWliYnGeHfGrb1Iy988EPfv7L2oQ//wMc++Pxzz33gmVvr169fd6IIZXF7\n'
                           'bjxj2NDK6upTN27Icq+vKEOS1Ehf0k+qTBBC9vKydeHm+z/2sY99/wsf+OG//YlPfOJHPob8oCQlKdo4+7SCSjZsUCyXgFsdV9Vq\n'
                           'GjZ9F4kHL8OenR3J7zVAEutyj4xKxsHefqGnmYDvuniKwO6eV4IEGhkYS6KqKIljqVnJMptKJQI+k8mZSrpYHKK2RKIYyTzYllAc\n'
                           '3zTvPJQt0UQi4UmYKUSfxLufgJGuyu32OAP1+vVu97DtsC8sLIQYtVKAli8eFYtHOZqKwASi4ZjPB+mjUtEQpySZKAYfm+/p9lp1\n'
                           'R2p2xmN67etnlyBZBcOnqBpXBwPtIp7/lzDCxYhHnvdJ6G889umjuw08QMql+kBVpMDq6q2nrq14PF6fLxiOqpqioyjgJZ8/OWOw\n'
                           'Z9LJVHb39iXrwX6upy8tpID/XH9yb//Bwb5EHOx881717iNMX2w325D8sFBofi7udoomBsFa16LhgNfpsAPihAzNMIJVFO0rddbE\n'
                           'cxyPa/oUwoGY3cO9bRDDHRyUVUEURY4UJN4imkXBLr6xbUgjD9Jv/NkX/1xivvT/fenNrW/8u1/+9VPJnzTWXxTBkhq17qCpVcu6\n'
                           'LgjhlZDtYDd91OthGGuyh2ftLo/bZMpkig926Plr0wuCgNikO6ZYLGzrdHK7R29s7+9L7MHBCebffbCzP1YlXZbxaWPxJTaWmIml\n'
                           'fdPe2CTf/qQh1e/ged4VDs4ZLZWM+X0eTlUGI1jCubmlK1en7JSqyd0O6OB2B73gjKEA4pYkt8UZAlObCwSCwXAknlpYtDQPDx+A\n'
                           'UPMBrDMVHZarJ9tbsB7UQbZQyxW7l3LrL8IYF3e2c94f1yeGw5e/8fKXZNpud3T7BHH7qWu3aK1Vqwo8gkt3uHC+eHJ0fJyvtVoS\n'
                           'l0nGAhFwfLsgXKhPnDqnwTgwDUteX11ZmQ0HTNA4d1DAXUBPfvMLVfcpyr1moFxNGZ4C4FPSQgBrQebPAuXDHcllBn/Mb6f3vvHy\n'
                           'y6/u7TzYehWs+6299gaqqedoTBLHt//Flx883Ln59AVs83Og0y1wUsZsMokOnxdQ/eL8wsLVpaVut9UyDntMfnt4/luypimJa6g6\n'
                           'aKBA0x/JM4/l7e0AgXq4W1K/DYN60UC71QagvuJxen9//7DU1S0WwWw2k2qnUqnUWl1Ie0brG+x91G9UW9ls8ZgaZtPpg/2CLphN\n'
                           'ElKU/JDmBv1uty+jSqNUKsoYpukKDNBWNH0jMgT7bXMwKsvqvWaz2dL7bZvTTNOdQr7Ux83i5qNzy3KhVKvVSsVyzQgy5WrhwVe+\n'
                           '8pVX01UdnIfuIQ8kqtFo9wbKaMOuDwfdVoMgurLaKZcrw35PI09H+htGFGRGoDPws5iHbG1vb28E+tVyMZ9T5XKhcXJ4SIhOm4V3\n'
                           'R8J+v98F1B/vdhFKol/J2SAz2zgpgPrnwfzn5608zL/VaQFbJK3mUDIg8Fj3Ee9O0TQqjxMQZHazw+fzGTPTu9VisVjrY7TgjUBo\n'
                           'jfrtJsQi/RoeibjYDapfAupX6m3g1PnpxhyM5aAopQO4jei4lpegpVampow3oehoRECoP/1GCTZ5KfqopmhUoq/Icruw/fo25IzD\n'
                           'So/wen3GhCyMDnl/MASai7Ow8qIF72LJ6ZuR3sEBMjIwhl/X1Xap0YGnM4eHDU0FtAK8N1sfL65V1xSgmlqn0DbBeLGY2z3x1V8d\n'
                           'I3IF6FGfMDv8kF+DPj+ttMB80mVlWCyXC0fpre30Yea4ppgi4xawcchYHZUwwz7a3EwoDEpZWPBc6QpG8TajBGo1mxnaZQzIo71m\n'
                           'q9VsmiAO8cOm0ilkMpmePur228XM0XG9L482MV3DJJLSNZ4nT1fjKdDMYgAcSqTpbPbk4bZRr+arLEtR7KE/fQh4k1pfHjMeiYlG\n'
                           'Q0xf6XSiEm2zdzr/TbT9twl+MyLvNXUoDwaDyQwj4YioNAv7xisfmZqs0jzZ63QO9vYQ3W63sYANSYZhMBUZSlJIH6G0y+USGZzE\n'
                           'UCEQjYTcZhLpNcHLgKK0NpCBZDo6NpyBNQkmhkRPtd801hVY5+lxGqz9COJOq7h/D9rWW9ku5UvMzs7GAyLEFh3HcVQd1vcAw22l\n'
                           '6wrhnZ5JhhyQHjVJonRVHsjD0cYqqsvtk1y+M5Q1rZ9J71fIwEwyYGFY3u6yYCgKwNrN6uCxuVyuTdvC04nwqS3eMtgnKTcajUqp\n'
                           'Wj4+yLiDkYiM0DRrFu1OB2cUaS0jTjARCKGlXz88zgKakqhivatSFv5CdKMpXIdpDOrFNsSoEcGwnMXhcDj9iVTEZrNZOKqbzWZ7\n'
                           'DJCSpItSDD5h8RrzdEP2lMwoTjGoqnQbsmHKG1Mjpa8iKKapAPYwJBRyEr2To/IAsYbcVkZvHGUOS33V5Jjs43hFR5qxjpw9ahDF\n'
                           'qWk/0QYa/vDBYQWlKGQ4rrirI4LjOIbCEUYrbG/vZsoKZU+C+83F7IhRFAzpEKNDwYDI8iRtjUTjDi33cL8CPlCvdjEC2/ARnGi3\n'
                           'mRkM8fsFpd6o5Az3VnDW5vGfrigBuiCtzYkPJaEjynLhuFiseBg2bpwsWiybZ35eoCXC8POJlxtvNKyqaq+8+9Z92PCdskxDhoXI\n'
                           '5rXxxoEizAFDUIKiKI4nBuRM6nsW8HLZzG/+T/v4WNvRmbbGu0D+sV9ZGQZo09YWgM/BAPyKYdi04yC9Sa2vxk+9CrTi5Xf0KgxG\n'
                           'uXtxfPxs/Ld9Mti82NPOeoKB79zqiYr0pTuYCylNRjZQ4SbYy2cu9Bzv2JuFHmgFMapcKfBOh8PuEG0mE7jtHVi7eiufb0mU225E\n'
                           'He7ueZ18sdmqZg/3YdLZmsZxZovFQijNfD5fqrf7OkmShXtHPdFyLUa02xyD9CQ3GKlBRJUBuMUA0wdKt5AvdLTRpgiEuJnNlfqi\n'
                           'x+MJBpxOdfPCO0SqDKlPwUzgGaLJSg1qkEKOTyrFo2y2PNDqxQqoLROCWYQbOL1nvMHSHqIQUAWP3WyBPAUTWW03OwomgIoQPRoy\n'
                           '5KRBT2mDsrm8UUJR++2BUixXVJrURnKlAqxc1zdYdNDtyR0NGZ6dKF8DfbytVh5kqCpntzmdNptVFOB3pSEigkQDAql3B7JTMnMc\n'
                           'xCsdBFEq94DbPD8hQe48jdqlSd+KIAxtHJkQ8ItuVSodhiHbdwjW7hdY6fSeRXjGNQLkA3wSQWUQ3RhSMDsLDWENjMKiIxiGUXZn\n'
                           'IpEMuiwW5sL+owSx+Qg74pgFyPyLFyygPbGAsYxqrdpVSZ4zqT1Y8J6KgftjEJaxeq2zgXVqdYlhBTu4hF1g717QzcSbCK1bq1c1\n'
                           'HCwE1/r1en2AKBJmtZk2YNusEtMHU8lmq63+3UcI67ZxWEr06zIEq0xBpmzJ+RmjtpuKeAT4gDVzJoiqnmA0noQWjwYCYZfJQkHY\n'
                           'okUPRAan8W5YCPx82Ku1EVwxvDmTqSIM3CJXT7LZunESZKXMFsHE8SazyVgzsybLEmOx+yHqAfa4e14nWbQ6wPaSC/Hk9Zu3riRc\n'
                           'XL/RqcMytFRCgA9sFrA9lib0oVE56suKJGqUaDbSstOEQxBngD6GYLNJ3mZGRiRtMji2HR0oBE7bA36/lcX1DavSarY6vW6n3YEk\n'
                           '0mzjNC0xzWoW4HG22rn7yEYwBSlIk74HQXjjAAqsBIfshFPthvHWkyahWpWr1AGLjobdVh05vfufGStLYtpgUCsPCm1dBxOgcGrY\n'
                           'HA268lAnaE50uv0eW8jBwPbyJtEanHYnoy6n1cRS2EhDOJowk6LA0YhZ8iqqUeWu97uNRqs31Axu5eC8AophG1MYpHEv53CYeArR\n'
                           '5Faj0YUbddXw706zmdur7OVazc5gYo23jbogbDjL4PDDzM3heBL2IBo1fpK4nkylcCCHs0AOCwWSPD7+RfiBGFKQqEIBMS5sPop2\n'
                           'HqJEICxEO8vwLNqNrzeI0On10tByIb6++OI7r+w4jlKb7xh9x95DUZuPvAXFxUnvSehFNMVkVQcmq6aGw72ex0tRqMMHP95+2xsO\n'
                           '91u+zb9kJpclnOrfABevSXjebM5dnFerBQgg+07XXS7w6IvXjVElGOO8coBjCIZja2s/jtyTxtfmxzFsNMI5K+AxK4ePRoDTO0Zr\n'
                           't4wcYup0svdeO0aCK/NAA38ZefQUMRi0K8bxTLbSHgxwAseMhhPjp0wm//xKEDl+7d5JpzN56mMGZpwOM723NyY8PT29vGYUw+YW\n'
                           'VmfNvZ5pZhWIHlxYW56eRmLSZ0nwNDDSz2K7uzWJoiNXr8+J+gbZ2H7l5bQsYa65ubuPpABoadZbLXCvTkNxzs87ZDBIIIytehM+\n'
                           'wnzzb28+DKRI2NycSyLl9MuvbDc2KF2cu341QktYbXf3syRnRPH+L42l2I3qbr1u1NWBfvilDaBG/ATVjT+bnwduCvx0/BnPd7t3\n'
                           'L+yIJl2s5XjOqzPj75uQVpvAUBSOsUZ9jlGN/VCDs6mpSCjk90WB6qYiRvHB5DDe3Z4ZyIO+bJSy29nje/fe2j0qFBvIO12c2ARn\n'
                           'GLYthTwloXt7k2vLRuR+R7mILt2xf5vRGMOLbEhCQs7GmoIr1mqnU4Xsp6WHw8MajteQXcnS6zBUX9WYeocxYdpocPH+2sHWVrqW\n'
                           'z6vV7e3q8PBwfD+jqX2K6dQHIw0zMWdZ12WsbrPTafEeDwvJnO53KKI6VIWLn/Ptk5MmxzDjzwV1WCWos+dNhqdVqxL8bCAV6XOP\n'
                           '5oFWK8aVl06v/PcxhxsZyFjDzQ6HQI4AzGoEpVsENZ8t1ke68baVqsgDlSAwyLsEQ+MmHu332qrgdpoIXdcDI4TkRIfNYqZUBmnm\n'
                           'MseFlkravJA3bWAFt1VVg7sQgqZQtd9tN3GLQJNI8d4r96sAVVkTBQ6F4/pwWD/Y2itoFrt77sbVONmREZImUZ3wUQQ4tOAQTKSa\n'
                           'TAbFEZD9erXWVhFLcjLfPzLm0ev3jEPvfquQr0BrdfqAiRs9cy9b7nWMaoPKMCgatHEsQ3N4M585PDnZepBuFAtcc39v6xXPV19v\n'
                           'dDGr2+02kb0TYFvHLR0gnvG+qsSjugLUo6vo6kDdiMrNejlXavNBj4VFUUouFhkml801h82eRjiCiWh0IyLnqojTjfeHJKumH+6X\n'
                           'FYSz2kWG6Jch+RW7GD3RPWrYhqIMMWCOvMX2/d+fSsUTyHsgLRjUTxm9iJ7kTj3pm8YsKZaC1WSs3hhEk5npBR+rlI0ibKkLiRIa\n'
                           'qg6MdyKBMAGrFARi2C4a3xc4zsmMZyo1m0rOxgC/GK9AmB2C3W4XeaZfgxtKHczqiUGMmPILOiJKUhIladHn9zsFgaVwg8C7wNhY\n'
                           '1jjjBkxQq3aUdg/ImFcbdCsH+/tHpVq7BX8dHBT7cq/bU1FUCqCkCQCphSdRZHFKJLq5w/37r7xV6ZFOfyh5mhX+b2NWTpthBhhg\n'
                           'CQP/ANaJBD1Oz5jcBANeJ1Aqw1TMdpfLDY7rdtodZl3HAgEU41zeqdVV0+qM3+kxC5GA24VMSbfL5WqzOxgiOKByXFf6nXq1DJGx\n'
                           'BdcM8AsmadSMWq3BuMmK3O8BOx00m0axKVfuc6jZKlpMFhIZnvnwvQt6Uia70x2InOnpP9XT47SbGRDImO0cp3IG2uA5zmpmBNLl\n'
                           'AOgcjIWn/XYKwfFmZ8TKCm+1Jg3GF5+bNTk5MFaND8xDP2hFkuMptMDkdAxGxIz3CRrVsmHF3YGinjYFptBs1gby/vFuplQoA8oC\n'
                           'sIVm04eFUjGbLLZVTW21+tWMTjZyAPwJXFaUWq/b79U61aNsEcEH/f5kdn9gzI6JxQIup8vjAcoZC4UCAZvdJprNZsFkSiwsQmwO\n'
                           'hkP2J5547tatK2sry/PzwSBsRzAEs59G0YGmObWgl+cxzOuxiLQ1EAAUGAggKclb+6M//P93Tl793X9pMREEXqthWLmezeQbzZZE\n'
                           'N2sKivJWQQq3WixFA+bD63UcbVZ3tzIdpdYgqKZiQMdGQ+KNt93rdZGHeNF4VKEIdtv1arVaB48fGsvS70CUzde6KtymIkWJNOoo\n'
                           'w9FdcTQcDCC/osMeEL/eEOUuIiwEnwUwhtcU99n3sU4zlwN58sI5K1mtLSwgAeml8RXnaYZ0Oo0fhJSA8+E9xDRB2f/AOP9rt1v1\n'
                           'Rq2Yu59BRgZt0TVdaZQr9Ua9oxI8QHBv0IgiPGsYOBAEVyzs83hcDqdRW7kmj0hEVXIH2VKlo6Kk2eHye3zOfqHSAQTeqRT6Dq/H\n'
                           '73KYSVTtVErFYn44RAhdOZX/prGntN5rd1q1UrHeB1xkuAOAarlWb7TajUrx4TF0DQNDMK1dq4P5tAcIZfH4fYFQJOq3mYVp3ohL\n'
                           'ZhPtTUYDXl8wspAQTebxRcHsTkzBVZ/fLQB2lm6Tgp3tnBwepU9yta6sUYLoFO2c3B4J/dJRoVrvjXBadPtC/oCX7ZRqfcg6/Vqp\n'
                           'w3oD/pDPLdIxfNSrVyvV0kAY1Sm7220XBUqTu7XcSRqidYe1C+TdR7nsDj4bRGzSZy6gWfkMzRp8fYFhOONlH4E3XoOKOZ1ODunA\n'
                           'zpcKxS7OBG7dujXrtAuMKeKORKMAjOY0HHLcCOIFJLsRMJfS3u5uvl5rtUuZ9MGu8drZzFQyEMA1EtcuvoEfxRCjKIxg0aDfaWEx\n'
                           'VAuGvCAuFAT+ylqcgZCFVIxw0x3SFk88tbCwkEp4kbB0tW02cYgKMJQXedgGXuRaBiChTeZ2rWO8RFiPRLwWfCTXs0bZoS6PcIv3\n'
                           '7PsgxlvTDpvNGQ75CSI2l/A7YQizJ2QjN5KAdnl+bW0+5HStrjotFOuMLwGqiseurF29ahzMXrt5A7kl3dJxiqQIwu+PR6NRB6OV\n'
                           'Hr755m6x3h2qI4QgwHQUGQh4q5w+OCiBMdpcVqfLYRM5gAH65qPzQS9sn4nmwYYJmicJyuLlwJdDPhXnHOFQ6vqtm1M3bty49a75\n'
                           'p56Iu53B8NWlmBdZkSSz2qnXMXRYzeUgDGsbYRJSNHh70fiqRX4g53IVFcPq9ZHP50tMWehJjfS3xjVSBaAJ63L7jLq624T3gGEC\n'
                           'GGZ8/iSQ6qlEKjU3F/N4EstXFr0k1m80rCKH2xbf+3f+yU/ciIe9bgsLpJskTot/KIp4JdLC9Eud0cYsBIrqzs7DTLnR17EOwP+D\n'
                           'TL5NWCwtAESQJiGyGWXEeCRi36DLb3319QPgxxsmHpKC12klR51q5YyNjdlprXaSazQJotUiiDdzQCx7OkHMzNxYn4J46wtY/QHA\n'
                           'uo4u0FVFa6uq2RyYXXqX2Tw3bzbPz83OpsipVeAHVumOLRq1K/kCRStDr+/sjV93OlNVdMqCd1Wrk+p26fN3fm3GO79e73BIARFD\n'
                           'HYEL3w0be0vhEhNsXuplNy98j2ptqMrNatE4ysgVq/lcoTmsVgolXT04qfQwhPcHA4wv4AsmhEgIkwc66hax4ebZ7srNye6GJrtb\n'
                           'Ot/dGmXsLnK6u9SLF+R3L2nT33xUf3E5kdPawOQ/gI+oUSZwuhEqxhrGZ3fY4F/SYnM4bDN3HD4kh7DhmeVpG/Pag+JA72UzW6ej\n'
                           '8Qaydw9O7uKkS518k9ls1IlwQWi1NnGWrVZfOs8FL437p3c5oE9TVKvNcb3eJvzVhl3luAuMAaXpu6jcuPvorZ7PoYHAJnpycjqC\n'
                           'zaDiIxzI6FdGm5SZ77a96Nl3sMafgTfx/LP8JtXu8ua87nkHfu9FEBOPoASEdIw0FgFBJcr430YYf/DGm9deo8G/57yIwI1XlpFD\n'
                           'Cf4a1GzWc+2w1/SVl+4gO//0AocbTTjcvzKsOEDy02aehhhDA7Axzm9EC6c3AWpDajG54qlUajpidwMKstvNZqfLFwwGnVYnPwJk\n'
                           'o2IWH5tYgcCzmgpCqL3Dwqb0en1lONSkm7qqGC8qxWIuUh1UMoCPj7s4afHFEBQjaAxnORBLoyN9fj7M42ivbOBVmTJ5k/Ona7lv\n'
                           '6GcRzQC5CMIk2CD2mlmBNGo0jbZMin6jzpaKub7tFOa/gzmcT8Er3ZkfK0ewnImZKBcHhAz4HrQrK2PtkP+ts7xYH39brRzbvGBp\n'
                           'mK4PNg3je9u9Y8vSMEzTvqw9bnWXPe2inV0+B/iVcS2z12aBDAFh1nFdQyHyA0rtGfC50tNZAOouu5lANKN4CMY0woy6MK73jRBS\n'
                           '7SOcgwSeBXxzM6GYzcNxsQ+IDditbrxdEI97aETO7+7uFpURYQ3EN1mUIUc6fKqNJDEWc1P6IAcrWJA1XDx74ymEIILZiAxnIQHD\n'
                           'aJGmRc/MDCvhrDUaNXd13unk9ck/46dEw5EhouDgRpSbG/HOVJyqVBSvV6mczjdi4L5//NP/8FOf+Jl3g1P8c+TX4eefbXLAFpqY\n'
                           '2SNgDD5ZwRjc+TRyh/jUT37iJ37+3chnkX8Bi/Ui8lm4F2dwi8eMNctn37AaRxBBsIg6bw9t0uV8vjwiydHmo7MW3GFlUMlJCk6v\n'
                           '8Q2yuNdlBUZncfiMr4Ft+mUZYc02v0EYnAIzkt1ui0kgSFK0WjwXah5OJ5BORrAIDp9XxxnBDDarD+RNp5UYf0uhUqlVNcYimJ1g\n'
                           '66Hwo7q9sYB3EDvqbo+vXIWxCAxp1XsbIkqyFBPwe8P+gPEelUhuemroSO62241aFUI+RkJqxSlk2G3WNs8qFhwL0N54HRTWmqVG\n'
                           'optEZZS0sc6pxagTfi1Gx3f6QA43GGIDcEm7z0ltcr3CSXFA2i0kw11YHb/VbHxhnjDbXKFEMhly2kUwQrPVBdPwbvoTiZnFKzee\n'
                           'ef7559916+rSTGJ9fWVldW1t7dr6lfULZxueeNjjcPpjyXgkDtSRsrltgonncJ7b9ETdViMMECCFoTyJYMAfTQGGWlq5+DysSK0L\n'
                           'd4ALoEB8XD6/0zj6B8v2NDFw+eFQ7jTbTQzjaI5lTDSmdC9ZgNkZd4hWWt2EqDTKAzodXcwBQTuO8oGpTUqwipGZmfClmufMJDob\n'
                           'VV7paVSULtbTfxUJSXcv3h2U7r7Ds6c9x6We/VIveqlHTXrjahomALPHcUSnwN0t43PipoxokmN5ZnZmenbGwEhOO1gCb/MYqPV/\n'
                           'AJaWnKEA'}

# ---------------------------------------------------------------- миграция содержимого
import json, re
MARK = re.compile(r'\[/?(?:size|font)(?:=[a-z0-9]+)?\]')
OLD_COLOR_DROP = re.compile(r'\[color=(?:gold|rose|plum|gray)\]|\[/color\](?=(?:(?!\[color=).)*$)', re.S)

def clean_text(s):
    """Убирает старые метки шрифта и размера; синий и зелёный становятся акцентным; прочие цвета снимаются (с закрывающей меткой)."""
    if not isinstance(s, str) or '[' not in s:
        return s
    s = MARK.sub('', s)
    out, stack, pos = [], [], 0
    for m in re.finditer(r'\[(/?)color(?:=([a-z0-9]+))?\]', s):
        out.append(s[pos:m.start()]); pos = m.end()
        closing, val = m.group(1), m.group(2)
        if closing:
            kind = stack.pop() if stack else 'keep'
            if kind == 'keep': out.append('[/color]')
        else:
            if val in ('blue', 'green', 'accent'): stack.append('keep'); out.append('[color=accent]')
            elif val in ('dark', 'light'): stack.append('keep'); out.append(m.group(0))
            elif val in ('gold', 'rose', 'plum', 'gray'): stack.append('drop')
            else: stack.append('keep'); out.append(m.group(0))
    out.append(s[pos:])
    return ''.join(out)

def walk(o):
    if isinstance(o, str): return clean_text(o)
    if isinstance(o, list): return [walk(x) for x in o]
    if isinstance(o, dict): return {k: walk(v) for k, v in o.items()}
    return o

HOME_DEFAULTS = {
    'meta': {'keywords': '', 'og_title': '', 'og_description': '', 'og_image': ''},
    'meta_notes': {'title': '', 'description': '', 'keywords': ''},
    'nav': {'sessions': 'Sessions', 'intro': 'Intuition in sport', 'intuition': 'Intuition session', 'reflection': 'Reflection session',
            'story': 'My Story', 'write': 'Write to Me', 'menu': 'Menu', 'cta': 'Arrange an introductory conversation'},
}
SLOT_FIELDS = {'2': 'quote_photo', '3': 'eyes_photo', '4': 'story_photo_1', '5': 'story_photo_2', '6': 'story_photo_3', '7': 'story_photo_4'}

def migrate_content(root):
    """Возвращает {путь: новый_текст} для файлов, которые изменятся. Ничего не пишет."""
    from pathlib import Path
    root = Path(root); changed = {}
    def load(name):
        p = root / name
        return (p, json.loads(p.read_text(encoding='utf-8'))) if p.exists() else (p, None)
    def dump(d): return json.dumps(d, ensure_ascii=False, indent=2) + '\n'
    sp, site = load('content/site.json')
    sec_p, sections = load('content/sections.json')
    # 1) номерные места 2-7 в блоках -> файлы библиотеки (иначе блок потерял бы фото, когда места уберут)
    if sections is not None and site is not None:
        for sec in sections.get('sections', []):
            for b in sec.get('blocks', []) if isinstance(sec, dict) else []:
                for k in ('s1', 's2', 's3', 'photo'):
                    v = str(b.get(k, '') or '')
                    if v in SLOT_FIELDS:
                        b[k] = str(site.get(SLOT_FIELDS[v], '') or '')
    # 2) старые метки шрифта, размера и цвета
    new_sections = walk(sections) if sections is not None else None
    if new_sections is not None and dump(new_sections) != sec_p.read_text(encoding='utf-8'):
        changed['content/sections.json'] = dump(new_sections)
    for name in ('content/qa.json', 'content/home_en.json'):
        p, d = load(name)
        if d is not None:
            if name.endswith('home_en.json'):
                d = json.loads(json.dumps(d))
                for group, fields in HOME_DEFAULTS.items():   # новые поля SEO и меню: добавляются только если их ещё нет, ваши значения не трогаются
                    d.setdefault(group, {})
                    for key, value in fields.items(): d[group].setdefault(key, value)
            nd = walk(d)
            if dump(nd) != p.read_text(encoding='utf-8'): changed[name] = dump(nd)
    # 3) места 2-7 в настройках больше не нужны: файлы остаются в media/ (видны в библиотеке), связь с номером снимается
    if site is not None:
        nsite = dict(site)
        for field in SLOT_FIELDS.values():
            if nsite.get(field): nsite[field] = ''
        if nsite != site: changed['content/site.json'] = dump(nsite)
    return changed

# ---------------------------------------------------------------- шрифт Manrope
def fetch(url):
    try:
        request = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0 (apply_typography_nav_update)'})
        with urllib.request.urlopen(request, timeout=40) as response:
            return response.read()
    except Exception:
        pass
    try:   # на некоторых компьютерах (например, Mac с Python с сайта python.org) у Python нет сертификатов, а у curl есть
        out = subprocess.run(['curl', '-fsSL', '--max-time', '60', url], capture_output=True, timeout=90)
        if out.returncode == 0:
            return out.stdout
    except Exception:
        pass
    return None


def good_woff2(data):
    return bool(data) and data[:4] == b'wOF2' and len(data) > 3000


def get_manrope(problems):
    """{имя файла: байты}. Сначала файлы, уже лежащие в fonts/ (если вы положили их сами), потом скачивание."""
    found, missing = {}, []
    for name in MANROPE_FILES:
        path = ROOT / 'fonts' / name
        data = path.read_bytes() if path.exists() else b''
        if good_woff2(data):
            found[name] = data
        else:
            missing.append(name)
    for name in missing:
        subset = 'latin-ext' if name.endswith('-ext.woff2') else 'latin'
        data = None
        for template in MANROPE_SOURCES:
            data = fetch(template.format(subset=subset))
            if good_woff2(data):
                break
            data = None
        if data is None:
            problems.append(f'не удалось скачать Manrope ({subset}). Проверьте интернет и запустите скрипт ещё раз. Или скачайте Manrope (переменный, woff2, '
                            f'наборы latin и latin-ext, например с fontsource.org) и положите файлы {MANROPE_FILES[0]} и {MANROPE_FILES[1]} в папку fonts/')
        else:
            found[name] = data
    return found


def main():
    if not (ROOT / 'scripts/build.py').exists() or not (ROOT / 'templates/index.html').exists():
        sys.exit('Запустите скрипт из корня репозитория (там, где лежат папки scripts/ и templates/).')
    template_path = ROOT / 'templates/index.html'
    if MARKER in template_path.read_text(encoding='utf-8'):
        print('Уже применено (маркер ' + MARKER + ' найден в templates/index.html). Ничего не изменено.')
        return 0

    problems, writes, deletes = [], {}, []

    # 1. замены по точному тексту, в памяти
    for rel, items in REPLACEMENTS.items():
        path = ROOT / rel
        if not path.exists():
            problems.append(f'{rel}: файл не найден')
            continue
        text = path.read_text(encoding='utf-8')
        if rel in DOC_FILES and '<!-- ' + MARKER + ' -->' in text:
            continue   # документ уже дополнен: защита от дублей
        spots = []
        for old, new in items:
            count = text.count(old)
            if count != 1:
                problems.append(f'{rel}: фрагмент найден {count} раз (нужен ровно 1): {old[:70]!r}')
            else:
                spots.append((text.index(old), old, new))
        spots.sort()
        for (a, old_a, _), (b, _, _) in zip(spots, spots[1:]):
            if a + len(old_a) > b:
                problems.append(f'{rel}: два фрагмента пересекаются')
        if not any(p.startswith(rel + ':') for p in problems):
            for at, old, new in reversed(spots):
                text = text[:at] + new + text[at + len(old):]
            writes[rel] = text.encode('utf-8')

    # 2. содержимое
    try:
        for rel, text in migrate_content(ROOT).items():
            writes[rel] = text.encode('utf-8')
    except Exception as error:
        problems.append(f'содержимое сайта: {error}')

    # 3. шрифты
    fonts = {name: base64.b64decode(''.join(data.split())) for name, data in LORA.items()}
    fonts.update(get_manrope(problems))
    for name, data in fonts.items():
        if name.endswith('.woff') and data[:4] != b'wOFF':
            problems.append(f'{name}: внутри скрипта повреждён шрифт')
    wanted = set(fonts)
    for path in sorted((ROOT / 'fonts').iterdir()):
        if path.is_file() and path.suffix.lower() in FONT_SUFFIXES and path.name not in wanted:
            deletes.append(f'fonts/{path.name}')
    for name, data in fonts.items():
        current = ROOT / 'fonts' / name
        if not current.exists() or current.read_bytes() != data:
            writes[f'fonts/{name}'] = data

    # 4. .gitignore
    gitignore = ROOT / '.gitignore'
    ignore_text = gitignore.read_text(encoding='utf-8') if gitignore.exists() else ''
    if '.backup-typography-nav/' not in ignore_text.split():
        writes['.gitignore'] = (ignore_text.rstrip('\n') + '\n.backup-typography-nav/\n').encode('utf-8')

    if problems:
        print('НИЧЕГО не записано. Что не так:')
        for line in problems:
            print('  -', line)
        return 1

    # запись: бэкап, потом файлы
    for rel in list(writes) + deletes:
        source = ROOT / rel
        if source.exists():
            target = BACKUP / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            if not target.exists():
                shutil.copy2(source, target)
    for rel, data in writes.items():
        path = ROOT / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    for rel in deletes:
        (ROOT / rel).unlink()
    print(f'Записано файлов: {len(writes)}; удалено старых шрифтов: {len(deletes)}; бэкап: {BACKUP.name}/')
    for rel in sorted(writes):
        print('   изменён:', rel)
    for rel in deletes:
        print('   удалён: ', rel)

    # 5. сборка и тесты
    status = 0
    for command in (['scripts/build.py'], ['scripts/test_build.py']):
        result = subprocess.run([sys.executable] + command, cwd=ROOT, capture_output=True, text=True)
        tail = '\n'.join((result.stdout + result.stderr).strip().splitlines()[-12:])
        print(f'\n$ python {command[0]}  ->  {"OK" if result.returncode == 0 else "ОШИБКА (код " + str(result.returncode) + ")"}\n{tail}')
        status = status or result.returncode
    if status:
        print('\nСборка или тесты не прошли. Исходные файлы лежат в .backup-typography-nav/ (вернуть: скопировать обратно с теми же путями).')
    else:
        print('\nГотово. Дальше:\n  git add -A\n  git commit -m "Шрифты Lora и Manrope, быстрая навигация, проще панель, вкладка SEO"\n  git push')
    return status


if __name__ == '__main__':
    sys.exit(main())
