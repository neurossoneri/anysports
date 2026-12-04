# Site concept: intuition

A living document. When the idea changes, change this file first, then the site.

> **Внимание:** визуальный язык и порядок блоков ниже описывают прежнюю, «мягкую» версию. Актуальный дизайн — в разделе 12 в конце файла.

## 1. What this site is

A one-page invitation, not a sales page. The owner left ten years at FIFA, changed careers on intuition, and works with athletes who feel that something inside has begun to change. The page is a short walk through that story. At the end the visitor either feels a pull and writes, or feels nothing and leaves. Both outcomes are good.

**The feeling we want:** something quietly draws the visitor in. Calm, air, honesty, a person looking back at them from the photograph.

## 2. Principles

1. **Not about selling.** No funnels, no urgency, no persuasion. We never try to convince anyone. We do not want pointless conversations; we want the people whom this resonates with.
2. **No method, no template, no algorithm.** The site itself breaks templates. There are no process steps, no numbered stages, no certificates, no testimonials, no credentials wall. The service is fluid; the page must not pretend otherwise.
3. **Everything is built around intuition.** Copy, structure and interaction all refer back to it. Choosing intuitively is presented as normal.
4. **Torn rhythm.** Blocks differ in height, width, alignment and tempo. A loud moment is followed by a pause. No two neighbouring blocks share a layout.
5. **More visual, less text.** Short lines, large pauses, generous white space. Emotion comes from form and motion rather than from paragraphs.
6. **Soft and transparent.** No sharp corners or hard edges anywhere. Glass, washes of colour, organic outlines, no divider lines.
7. **The visitor may leave.** "Close the page" is a first-class button and is phrased kindly.

## 3. Voice

First person, calm, warm, short sentences. Questions are asked gently and never answered for the reader. No jargon, no promises of results, no claims that cannot be kept. The owner is female; Russian and French copy use feminine forms.

## 4. Page map (top to bottom)

| # | Block | Purpose | Form |
|---|---|---|---|
| 1 | **Hero photograph** | The first and strongest moment: a person, not a headline | Large pebble-shaped photo that slowly breathes (outline morphs), small name chip, quiet "scroll slowly" hint |
| 2 | **Quote A** | Her own words: *you can only control yourself; the rest is out of your control* | Wide soft card, dawn palette, handwritten reveal |
| 3 | **About this site** | Why the site is built this way; intuition in sport and why it matters there | Narrow column, offset to the right, concentric "ripples" behind |
| 4 | **For you, if…** | Mirror for the potential client; creates the pull | Four floating glass bubbles at uneven offsets, a handwritten closing line |
| 5 | **Why athletes** | Her definition | Asymmetric: soft blob left, text right |
| 6 | **Quote B** | Intuition in sport | Mint-morning card, right-aligned, narrower |
| 7 | **My story** | Ten years at FIFA → changed career on intuition → still looking for answers → wants to help | Four frames with different photo shapes (leaf, circle, egg, cloud) and offsets |
| 8 | **Listen** | The intuition check: you saw the photos, you read the story, what do you feel? | Centered, huge air, ripples |
| 9 | **The fork** | Resonated → go deeper; not yet → close the page. "If you are here, something brought you. Look me in the eyes." | Round close-up photo, two glass paths of unequal size |
| 10 | **Change** | People who have done one thing for years begin to change inside; we resist; resistance rarely helps | Morphing blob + text |
| 11 | **Caterpillar → butterfly** | Change is not always pleasant; it transforms | Looping SVG: caterpillar, chrysalis, butterfly |
| 12 | **Quote C** | You do not have to work it out alone (leads into Support) | Lavender-apricot card, left-aligned |
| 13 | **Support** | People will not understand; find support outside | Orb held by two arcs |
| 14 | **Invitation** | "I can help you walk this path. If you wish, get in touch." | One soft button |
| 15 | **Thirty minutes** | First meeting free, no obligation; each listens to their intuition, then we see | Round glass "coin" with 30 / minutes / free |
| 16 | **Contacts and form** | Direct links and a short form delivered to her inbox | Large soft glass card |
| 17 | **Questions and answers** | Kept and editable | Soft accordion, six slots, blank question hides a slot |
| 18 | **Notes** | Only appears if an article is published | Soft cards |
| 19 | **Closing phrase** | *Intuition is a different kind of intelligence. There are things you can only learn about yourself by listening inward.* | Deep dusk card, handwritten reveal |

## 5. Visual language

- **Palette:** dawn sky `#e2ecfc`, lavender mist `#ebe4f8`, sea mint `#dcf1ea`, ink blue `#1b3452`, deep dusk `#1d3a70`. A warm apricot appears only in the change quote. Dark theme keeps the same moods at night.
- **Type:** two fonts only (typography-nav-v1): **Lora** for headings H1 and H2 and for highlighted quotations (italic), **Manrope** for body text, subheadings H3 and H4, menu, buttons, form labels, captions and footer. Sizes live in one place, `fonts/fonts.css`.
- **Shapes:** organic outlines (`--r-hero-*`, `--r-leaf`, `--r-egg`, `--r-cloud`); cards use large, unequal corner radii; photos are never plain rectangles. A test fails if `border-radius: 0` appears.
- **Motion language:** slow, soft, breathing. One orchestrated arrival (hero), one signature gesture (handwriting), a few loops (blob morph, ripples, butterfly). Ordinary text only fades. A pointer-following light adds the feeling of being drawn in. Everything respects `prefers-reduced-motion`.
- **Handwriting reveal:** each letter fades in from a soft blur with a small wipe, left to right, paced so a quote takes about three seconds; a hand-drawn stroke is drawn last. Screen readers get the full quote as plain text.

## 6. Interaction details

- **Fork:** "It resonated" scrolls on to the change section. "Not yet" asks the browser to close the tab; if the browser refuses (the usual case), a calm farewell appears with a way back. The rest of the page is inert while the farewell is open, and the browser Back button closes it instead of leaving the site.
- **Form:** name, how to reach you, optional message. Sent to a form service (see README) that forwards to the owner's inbox. Hidden honeypot against bots. A notification about each request also goes to the owner's email and, optionally, to a private Telegram chat (set in the dashboard, handled by the owner's own Google script; see docs/DASHBOARD.md). Without a service the form falls back to the visitor's mail app. A note asks visitors not to share sensitive information.
- **Languages:** RU / EN / FR with the language switcher; Russian is baked into the static HTML.

## 7. Content model

- All copy lives in `content/home_<lang>.json`, grouped in the order of the page, and is editable in Pages CMS. Templates contain markup only.
- Photos, contacts, name and the form address live in `content/site.json`.
- Small system strings (aria labels, form messages) live in `UI` in `scripts/build.py`.
- A test keeps template keys, the three language files and `.pages.yml` in sync.

## 8. Decisions made on the owner's behalf (please review)

- Quotes **B** and **C** are drafts distilled from the owner's own phrasing. Replace them with her exact words.
- Quote **A** is translated into Russian and French. If it should stay in English everywhere, paste the English into all three files.
- The wording of the FAQ answers (price, formats, minors, confidentiality) is a calm placeholder that promises nothing specific. Confirm or replace.
- Reviews, the quiz-style finder, the credentials block and the four-step process of the previous version were removed on purpose (see principles 1 and 2).
- Articles are kept as quiet "Notes", shown only once something is published.
- The caterpillar image is used once (the animated moment). Quote C no longer repeats it, and the text no longer promises that every hard change leads somewhere good.
- The closing quote no longer claims that intuition "knows more than artificial intelligence"; it says intuition is a different kind of intelligence.
- The resistance paragraph explains why we hold on to the familiar instead of judging resistance.

## 9. Open items

- [ ] Upload the hero photograph, the four story photographs and a close-up.
- [ ] Connect a form service and paste its address into site settings.
- [ ] Fill in the French name (currently a placeholder) and confirm the role titles.
- [ ] Replace draft quotes and review the FAQ.
- [ ] Turn on "allow search indexing" when everything above is done.

## 10. Parked ideas

- Her own landscape photographs as quote backgrounds (CSS-only backgrounds are used for now).
- A short audio greeting under the hero photograph.
- More FAQ slots, if six turn out to be too few.

## 11. Обновление по презентации v1.1

Порядок страницы теперь: главный экран (фото + центральная цитата) → цитата А → интуиция в спорте → что мы можем исследовать → почему я работаю со спортсменами → цитата Б → моя история (4 кадра) → момент интуиции → выбор из двух вариантов → интуитивные сессии → трансформация (тёмная сцена из четырёх фрагментов) → цитата В → бабочка → «когда не понимают» → «свидетель» → приглашение → первые 30 минут → контакты и форма → вопросы и ответы → финальная цитата.

Принципы, которые уточнились:

- **Выход без обмана.** Страница не обещает закрыть вкладку. «Сейчас нет» — это спокойное окно с двумя вариантами; выбор не сохраняется.
- **Без обещаний результата.** Из презентации убраны формулировки про «снижение риска травм и болезней» и «предотвращение выгорания»; вместо них описано внимание к телу и внутреннему голосу. Для автоматической защиты в `scripts/test_build.py` есть проверка запрещённых формулировок на трёх языках.
- **Методика не прячется.** Прямо сказано: заранее заданной программы нет, подход не основан на научных исследованиях, это не психологическое консультирование и не замена медицинской помощи.
- **Палитра.** Синяя гамма презентации сохранена (она совпадает с цветом моря и неба на фотографиях). Добавлена одна графитово-синяя сцена для «Трансформации».
- **Ответов нет — значит, и нет вопросов.** FAQ содержит только то, что есть в презентации. Вопросы о стоимости, формате и конфиденциальности скрыты, пока автор не даст ответы.

## 12. Холодный редизайн (заменяет разделы 2.4, 2.6, 4 и 5 выше)

Дизайн переработан: первый экран тёмный и холодный, секции чередуют тёмные и светлые фоны, углы прямые, текст разбавлен фотографиями и символами.

**Принципы визуального языка**

1. Первый экран: глубокие холодные тона, крупное фото автора с одной стороны, цитата с другой. Ни имён, ни ярлыков, ни кнопок.
2. Секции отделены фоном: тёмный, светлый, тёмный, светлый и так далее. Соседние секции никогда не совпадают по тону.
3. Бренд-акценты: оттенки синего и зелёного. Цвет живёт в акцентах, а не в заливках.
4. Прямые углы у фото, остальных плашек и секций. Кнопки, «+» в вопросах, поля формы и панели с цитатами мягкие (кнопки: пилюли и круги, лёгкая тень, приподнимаются при наведении; панели цитат: радиус 26 px и тот же сине-зелёный градиент, что у кнопки Send, примерно на 15 % темнее ради читаемости белого текста). Тест разрешает скругления только у них.
5. На десктопе секции двухколоночные: текст с одной стороны, фото, цитата или графика с другой.
6. Никакого сплошного текста: фото, цитаты «от руки», линейные символы (семь тем, бабочка).
7. Нет принудительных призывов и выборов: нет «записаться», «выбрать время», «Момент интуиции» с двумя кнопками.

**Порядок страницы**

| # | Секция | Фон | Содержимое |
|---|---|---|---|
| 1 | Главный экран | тёмный | Фото автора + цитата |
| 2 | Введение | светлый | Почему страница для спортсменов; фото с цитатой А |
| 3 | Интуитивные сессии | тёмно-бирюзовый | Описание формата, фото, цитата Б, семь тем с символами |
| 4 | Трансформация | светлый (ледяной) | Бабочка и цитата В рядом с текстом |
| 5 | Обо мне | тёмный | Короткий текст и мозаика из четырёх фото |
| 6 | Форма | светлый | Контакты и форма, сразу после «Обо мне» |
| 7 | Q&A | тёмно-бирюзовый | Вопросы и категории из `content/qa.json` (число не ограничено); в конце плашка «вводная беседа бесплатно» |

**Палитра:** `--abyss #06121e` (шапка, подвал), `--deep #08192a`, `--teal #0c2a3d`, `--sand #e5dac4`, `--dune #dccfb4` (тёплый песок; раньше были почти белые `#edf3f7` и `#dae7f0`, затем холодные серые `#e6e3d8` и `#d9dfd6`); акценты синий `#2f6fb3` / `#8dbdf0` и зелёный `#1f8a74` / `#6fd2b8`.

**Фото:** обрабатываются в холодной гамме. Подкраска в CSS убрана (она была выключена и только замедляла прокрутку): загружайте кадры уже обработанными.

Убрано при редизайне: бейдж с именем и ролью на первом экране, подпись «листайте не спеша», блоки «Момент интуиции» и «Выбор», окно прощания, «Приглашение» с кнопкой, ссылка на запись, подзаголовок «Или напрямую», финальная цитата (повторяла цитату первого экрана), строка «можно читать дальше». Тексты сохранены в `docs/REMOVED-COPY.md`.

**Обновление (октябрь 2026).** Сайт одноязычный (English). Светлые фоны «песок-туман» вместо бело-голубых: после тёмной секции они не слепят и дружат и с синим, и с бирюзовым. Между секциями плавные градиентные переходы, а не резкая граница. Главный экран: текст слева, вертикальное фото на правой половине (и на телефоне). Ключевые фразы выделены одним форматом (`.pull`), две итоговые фразы стоят по центру (`.finale`). «Моя история» читается как предисловие: один столбец, без подзаголовков.

## 13. Разделы и блоки (скрипт apply_sections_update.py)

Страница собирается из списка разделов (`content/sections.json`), а не из жёстко вписанной разметки. Раздел: заголовок, расположение, список блоков. Блок: текст, цитата в тексте, фраза сбоку, фото, список тем. Один и тот же набор оформлений на всей странице, поэтому цитата с цветной линией выглядит одинаково везде, а фразу «как фото» можно поставить в любой раздел.

Решения от имени владелицы (проверьте):
- Фон разделов зависит от места (песок, бирюза, дюна, глубокий синий), чтобы при перестановке соседи не сливались. Контактная форма и Q&A при переносе на тёмный или светлый фон подстраиваются.
- Бабочка убрана: одинокая графика не сочеталась с остальной страницей, где других иллюстраций нет. Рисунок линий остался в значках тем и в рукописной линии под фразами.
- «Моя история»: две части текста, пара фото из архива FIFA между ними, пара свежих фото в конце. Подпись «From the FIFA archive» и описания фото (для скринридеров) сочинены как заготовки, исправьте их.
- Пара фото стоит шире текста, второе фото чуть ниже первого: так кадры читаются как два снимка, а не как иллюстрация к абзацу.

## 14. Единая система текста (скрипт apply_text_structure_update.py)

Заменяет в разделе 5 «Handwriting reveal» и в разделе 12 пункт про цитаты «от руки».

- Три вида: **Текст**, **Цитата**, **Фраза**. Определены один раз в `:root` шаблона (`--type-body`, `--type-quote`, `--type-statement`, `--type-hand`).
- **Без курсива** у цитат и фраз. Цитата выделяется размером, акцентным цветом и отступом, без линии слева.
- **Без печати по буквам, дорисовки линии и переливов.** Тексты и фразы видны сразу. Мягкое появление при прокрутке осталось только у обычного текста, фото и списка тем.
- **Caveat выборочно.** Фраза по умолчанию «тихая» (обычный шрифт). Рукописью она бывает, когда это выбрано в блоке.
- **Линии убраны** над подзаголовками и над списком тем. Структуру задают воздух и размер заголовка. Между шестью темами едва заметная линия, вертикальных линий нет.

## 15. Фото: библиотека, кадрирование, композиции (скрипт apply_photo_tools_update.py)

- Фото не привязаны к семи номерам: есть **библиотека** файлов, блок выбирает файл. Номера остались для первого экрана и совместимости.
- **Кадрирование ненавязчивое:** положение и масштаб записаны рядом с местом использования, оригинал не меняется. Одно фото в двух местах можно кадрировать по-разному.
- **Композиции** задают форму кадров и ритм (неравные размеры, воздух, асимметрия), а не сетку одинаковых плиток. На телефоне порядок и иерархия сохраняются, раскладка перестраивается.
- **Лайтбокс** включается в блоке и по умолчанию выключен.

## 16. «My story» и конец страницы (скрипт apply_about_story_update.py)

- Рассказ идёт в две стадии, и композиция фото отражает их: **прошлое** (FIFA) тихая пауза с парой кадров разного размера; **настоящее** (текущее направление) более личная асимметрия, один крупный недавний кадр и малый.
- Цитата стоит между стадиями и служит мостом, а не заголовком раздела.
- **Конец страницы** узкая тихая колонка: обычный шрифт, воздух, ни линий, ни фона, ни анимации. Страница делает паузу, а не произносит лозунг.

## Решения по обратной связи (3 ноября 2026) <!-- owner-feedback-v2 -->

- **Цитаты** часть текста, а не отдельный остров: без отступа слева, колонка во всю ширину, воздух сверху и снизу вдвое меньше.
- **Плашка фразы** на тёмном и бирюзовом фоне светлее фона (иначе сливалась), на светлом осталась тёмной; шрифт прямой книжный, рукописный Caveat остался только у вида «рукописью».
- **Седьмая тема** («Trusting yourself first») не финал, а ещё одна тема: тот же размер, по центру, вплотную к списку.
- **Широкое фото** как передышка между разделами: полная ширина экрана, верх и низ растворяются маской, размытие по желанию.
- **Политика конфиденциальности** во всплывающем окне, чтобы посетитель не уходил со страницы; тот же текст остаётся отдельной страницей.
- **Подпись цитаты** распознаётся по тире в начале строки: ничего дополнительно заполнять не нужно.

## Единый вид основного текста (ноябрь 2026) <!-- owner-feedback-v3 -->

Основной текст разделов задан одним токеном `--type-read` (шаблон `templates/index.html`): Inter, спокойный цвет, одинаковый размер и интерлиньяж. Он действует во всех разделах, кроме «историй» с центрированной колонкой («My story»). Цитаты (`--type-quote`), крупные фразы (`--type-statement`) и подзаголовки остаются книжными. Фраза в боковой колонке может стоять прямо на фото, чтобы колонки были одной высоты.

## Решения: заявки, когда что-то сломалось (ноябрь 2026) <!-- inbox-diagnostics-v1 -->

- «Приостановить приём» (в скрипте Google, мгновенно) и «Отключить от сайта» (убирает адрес из настроек, действует после публикации) разделены намеренно: первое для паузы, второе для демонтажа. Обе кнопки не трогают заявки в таблице.
- Журнал не содержит персональных данных посетителей: репозиторий и панель могут показывать журнал третьим лицам при поиске ошибки, а заявки остаются только в таблице владелицы.
- Заявка с сайта важнее блокировки: при занятой блокировке запись всё равно делается, потому что добавление строки безопасно само по себе.


## Управляемые владелицей блоки контакта <!-- owner-controls-v1 -->

Окно «Write to me» и кнопка внизу карточки «вводная беседа бесплатно» включаются и выключаются в панели, без программиста. Принцип: выключенный блок не остаётся на странице скрытым, а не выводится совсем; все ссылки, которые вели к нему, переводятся на почту владелицы или убираются, чтобы на сайте не было мёртвых ссылок. Кнопка внизу открывает письмо в почтовой программе посетителя: данные никуда не передаются, пока посетитель сам не отправит письмо.


## Форматирование текстов (richtext-v1) <!-- richtext-v1 -->

Решения, принятые от имени владелицы:

- **Метки внутри текста, а не HTML.** Текст остаётся одной строкой в JSON, его можно править и в Pages CMS. Набор меток закрытый (жирный, курсив, размер, цвет, шрифт, выравнивание, отступ), значения берутся только из списка: произвольный CSS, ссылки и HTML в тексте невозможны. Всё остальное сайт показывает как обычные слова.
- **Размеры относительные** (доли от окружающего текста), чтобы подзаголовок или цитата не теряли своей иерархии и на телефоне.
- **Цвета заданы дважды**: для светлых и для тёмных полос. Так выбранный цвет читается на любом фоне сайта.
- **Шрифты не идут от Google к посетителю.** Выбранный шрифт скачивается при сборке и хранится на сайте, как остальные. Список шрифтов короткий и разный по характеру (книжные и без засечек). Это сохраняет принцип «никаких запросов к сторонним сервисам» и политику конфиденциальности без изменений.
- **Оформление панели** построено на тёплых нейтральных оттенках с одним терракотовым акцентом и тонкими линиями, как в интерфейсе Claude. Меняются только цвета и скругления, структура вкладок прежняя.


## Фото: мягкие углы и лёгкая тень (ноябрь 2026) <!-- seo-photos-v1 -->

- Фото в блоках повторяют язык панелей цитат и кнопки «Send»: те же скругления (`--r-panel`) и мягкая тень (`--photo-float`), как будто фото чуть парит над страницей. На тёмных полосах тень глубже, иначе её не видно. Прежнее правило «фото остаются квадратными» отменено владелицей.
- Первый экран и широкая полоса остаются без рамки: их нижний и верхний край растворяются в фон (маска), и скругление с тенью там выглядели бы чужими. Если захотите скруглить и их, это отдельное решение.
- На телефоне у перекрывающихся фото (спокойная пара, крупное и малое) сохранён светлый ободок вокруг малого фото, тень добавлена поверх него.

## Ширина текста: одна колонка, одна мера (ноябрь 2026) <!-- block-layout-v1 -->

- В разделе с одной колонкой по центру у обычного текста и у цитаты одна ширина: ширина колонки раздела (`.sec-centered .blocks.col`, 46rem, около половины экрана на компьютере). Раньше абзацы держал предел `56ch`, и рядом с цитатой они выглядели вдвое уже. Цитата остаётся крупнее текста (`--type-quote` против `--type-body`): это намеренно, различаются размер и цвет, а не ширина.
- Ширина, положение и выравнивание блоков «Текст» и «Цитата» это настройки самого блока (`width`, `position`, `align` в `BLOCK_TYPES`), а не отдельные виды блоков. Правила стоят в конце CSS шаблона и держатся на атрибутах `data-w`, `data-pos`, `data-al`. Без выбора атрибутов нет, и блок выглядит как задано разделом.
- Ширины заданы в `rem` (28, 37, 46), а не в знаках: так они не зависят от шрифта и не меняются, когда владелица выбирает другой шрифт в редакторе текста.
- Остальные блоки (фраза, фото, список тем, широкое фото) этих настроек не получили: у них своё расположение.

## Готовые стили абзацев (ноябрь 2026) <!-- text-styles-v1 -->

- Раньше вид текста зависел от раздела: в разделах с колонкой по центру («My story», введение) обычный текст набирался шрифтом с засечками и был ярче, а во всех остальных разделах это Inter, `--type-read`. Из-за этого несколько абзацев выбивались из общего вида.
- Теперь у блоков «Текст» и «Цитата» есть поле `style` (`BLOCK_STYLES`, атрибут `data-st`) с четырьмя готовыми стилями. **Стиль 1 = основной текст сайта** (`--type-read`, `--c-muted`). Стили 2, 3 и 4 это прежние виды «книжный текст» (`--type-body`), «акцентная цитата» (`--type-quote-long`) и новая «тихая заметка».
- «По умолчанию» ничего не пишет в HTML: все прочие блоки выглядят как раньше. Стиль включается только там, где его выбрали.
- Правила стоят в конце CSS шаблона на `.sec .blocks > .b[data-st]`, они сильнее правил разделов. Цвета берутся из переменных раздела, поэтому один стиль выглядит правильно и на светлом, и на тёмном фоне.
- Новый пресет добавляется в три места: `BLOCK_STYLES` в `build.py`, правило CSS и поле в `.pages.yml` (тест проверяет, что они согласованы).


## Панель в духе Google Docs (27 ноября 2026) <!-- docs-look-v1 -->

Решение по просьбе владелицы: панель проще, легче, похожа на Google Docs. Официального документа с правилами интерфейса Docs за лето 2026 найти не удалось. За основу взяты Material 3 Expressive в Docs и Drive (крупные скругления, поиск-таблетка, панель инструментов-таблетка) и майский редизайн иконок Workspace 2026 (сине-фиолетовый градиент). Значения цветов (`#0b57d0`, `#d3e3fd`, `#f9fbfd` и др.) взяты по памяти из веб-интерфейса Drive, а не из официальной спецификации.

- Один акцент: синий. Жёлтый только «не сохранено», зелёный только «новая заявка / готово», красный только ошибка.
- Скругления: карточки 16 px, окна и полоса сохранения 28 px, кнопки и вкладки полностью круглые, поля 8 px.
- Переменная `--sans` (Inter) осталась для предпросмотра текста в редакторе, чтобы он совпадал с сайтом. Интерфейс панели использует отдельную `--ui`.
- Ничего не парит над страницей, кроме полосы сохранения. Размытия (`backdrop-filter`) в панели запрещены тестом.
- Тест `check_admin_look` держит эти решения. Он не зависит от текстов и фото, которые владелица меняет сама.
- Сайт для посетителей этим обновлением не менялся.

## Типографика, навигация, проще панель (typography-nav-v1)

- **Два шрифта, одно место для размеров.** Lora для заголовков и выделенных цитат (курсив), Manrope для всего остального. Размеры, интерлиньяж и отступы в конце `fonts/fonts.css`; сайт, статьи и редактор текста в панели читают их оттуда. Новый шрифт или размер добавляется только там. Причина решения: раньше размеры и шрифты были разбросаны по десяткам правил и по меткам внутри текстов, поэтому панель и сайт расходились.
- **Курсив только у выделенных цитат** (блоки «Цитата», «Фраза», плашка). Крупная вводная фраза и итоговая строка Lora без курсива. Жирный Manrope внутри абзацев не используется как приём оформления.
- **Выравнивание.** Текст по левому краю; «по ширине» это выбор для отдельного абзаца.
- **Меню в первом экране.** Название, «Sessions» (три раздела), «My Story», «Write to Me». Не липкое: оно стоит там, где просила владелица, на тёмном фоне, не на фото. После двух сессий кнопка ведёт к форме. Мысль: у посетителя несколько простых путей к форме без прокрутки.
- **Меньше настроек.** Каждая настройка, которую владелица не использует, это лишняя прокрутка в панели. Ширина, положение, выравнивание и стиль абзаца определяются расположением раздела и общей типографикой. Редкие настройки свёрнуты.
- **Плашка с фото**: позиция и цвет текста выбираются, потому что у каждого кадра своя композиция.
- **SEO в панели**: заголовок, описание, поисковые фразы, превью ссылки. Честное ограничение: одна страница, у разделов нет своих заголовков для поиска; «ключевые слова» почти не влияют на Google.
- Миграция убрала из текстов метки шрифта и размера; старые метки, которые могут появиться снова, молча пропускаются.

## Контакты, «Back to top», кнопка после сессий <!-- contact-cta-v1 -->

- **Меню.** Отдельный пункт «Write to Me» заменён пунктом «Contact» с двумя подпунктами (форма и Q&A). Мысль: вопросы посетителя и письмо к владелице рядом, оба доступны из верхней навигации.
- **Плавающая «Back to top».** Прежнее решение «без кнопки вверх» пересмотрено по просьбе владелицы: страница длинная. Кнопка тихая, круглая, появляется только после первого экрана.
- **Кнопка приглашения** (после «Intuition sessions» и «Reflection sessions») самая заметная на странице: крупная, в палитре, контрастной с фоном секции. Слово «Free» в тексте обязательно: это главный довод для первого шага.
- **Фото.** Фото видно сразу, без ожидания скрипта; заглушка только у пустого места до запуска.

## Фото и текст рядом на телефоне (hero-side-v1)

По просьбе владелицы на телефоне снова две половины: фото слева, текст справа. Цена решения: заголовок на телефоне 25 px вместо 40 px, иначе он не помещается в половину экрана.

<!-- hero-side-v1 -->
