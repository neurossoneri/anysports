#!/usr/bin/env python3
"""Главный экран на телефоне: фото слева, текст справа, как на компьютере (hero-side-v1).

Запуск из корня репозитория:   python apply_hero_side_mobile_update.py

Что делает: убирает правило «на экранах уже 768 px всегда колонка» (из-за него фото вставало сверху)
и возвращает две половины. Чтобы заголовок помещался в половину экрана, на телефоне он 26 px, подпись 15 px
(на компьютере размеры прежние). Режим «фото сверху» (hero_phone = top) остаётся рабочим, если его выбрать.

Все правки сначала проверяются в памяти; если одна не нашла место, ничего не пишется.
Повторный запуск ничего не меняет (маркер hero-side-v1). Оригиналы: .backup-hero-side-mobile/
"""
from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path.cwd()
MARKER = 'hero-side-v1'
BACKUP = ROOT / '.backup-hero-side-mobile'


class Abort(Exception):
    pass


def read(p):
    return (ROOT / p).read_text(encoding='utf-8')


def sub_once(text, old, new, label):
    n = text.count(old)
    if n != 1:
        raise Abort(f'{label}: нужный фрагмент найден {n} раз (ожидался 1). Ничего не записано.')
    return text.replace(old, new, 1)


def sub_line(text, prefix, new, label):
    lines = text.split('\n')
    hits = [i for i, l in enumerate(lines) if l.startswith(prefix)]
    if len(hits) != 1:
        raise Abort(f'{label}: строк с таким началом {len(hits)} (ожидалась 1). Ничего не записано.')
    lines[hits[0]] = new
    return '\n'.join(lines)


OLD_CSS = """      /* typography-v1: the headline is 40 px on a phone (the table of the owner). It does not fit into half a screen without breaking words,
         so below 768 px the first screen is always a column: the menu, the photograph, then the text across the whole width. */
      @media (max-width:767px) {
        .hero-grid { grid-template-columns:minmax(0,1fr); min-height:0; }
        .hero-photo { min-height:0; width:100%; aspect-ratio:4/5; max-height:58svh; }
        .hero-quote { padding:clamp(24px,6vw,40px) clamp(18px,5vw,32px) clamp(40px,8vw,64px); }
      }
"""
NEW_CSS = """      /* hero-side-v1: on a phone the first screen is two halves again: the photograph on the left, the text on the right (as on a computer).
         The headline (26 px) and the caption (15 px) are smaller here so that they fit half a screen. The photograph takes about 44 % of the width. */
      @media (max-width:767px) {
        .hero:not([data-phone="top"]) .hero-grid { grid-template-columns:minmax(0,.8fr) minmax(0,1fr); grid-auto-rows:auto minmax(0,1fr); min-height:min(84svh,680px); }
        .hero:not([data-phone="top"]) .hero-photo { min-height:100%; }
        .hero:not([data-phone="top"]) .hero-quote { padding:24px 16px 40px 14px; }
        .hero:not([data-phone="top"]) .hero-quote::before { width:36px; margin-bottom:18px; }
        .hero:not([data-phone="top"]) .hero-q1 { font-size:26px; line-height:1.22; }
        .hero:not([data-phone="top"]) .hero-q2 { font-size:15px; line-height:1.6; margin-top:16px; }
      }
"""

TEST_PREFIX = "    assert re.search(r'\\.hero-grid \\{[^}]*grid-template-columns:minmax\\(0,1fr\\) minmax\\(0,1fr\\)', css)"
TEST_ADD = ("\n    assert 'hero-side-v1' in css and re.search(r'\\.hero:not\\(\\[data-phone=\"top\"\\]\\) \\.hero-grid \\{ grid-template-columns:minmax\\(0,\\.8fr\\) minmax\\(0,1fr\\)', css), "
            "'hero: on a phone the photograph and the text stand side by side again'")

README_ADD = """## Главный экран на телефоне: фото слева, текст справа (hero-side-v1)

На телефоне первый экран снова из двух половин, как на компьютере: фрагмент главного фото слева (около 44% ширины), цитата справа. Заголовок на телефоне 26 px, подпись 15 px: так они помещаются в половину экрана (на компьютере размеры прежние). Режим «Сверху на всю ширину» (настройка `hero_phone`) остаётся доступным. Кадрирование для телефона задаётся в панели (**Фотографии → главное фото**).
"""


def append_doc(text, block):
    return text if MARKER in text else text.rstrip('\n') + '\n\n' + block.strip('\n') + f'\n\n<!-- {MARKER} -->\n'


def main():
    for p in ('templates/index.html', 'scripts/test_build.py', 'README.md', 'docs/CONCEPT.md', '.gitignore'):
        if not (ROOT / p).is_file():
            raise Abort(f'Не найден {p}. Запускайте скрипт из корня репозитория.')
    template = read('templates/index.html')
    if MARKER in template:
        print('Уже применено (маркер hero-side-v1 найден). Ничего не изменено.')
        return 0
    template = sub_once(template, OLD_CSS, NEW_CSS, 'template: мобильный hero')
    # строка теста длинная: дописываем проверку отдельной строкой после неё
    lines = read('scripts/test_build.py').split('\n')
    hits = [i for i, l in enumerate(lines) if l.startswith(TEST_PREFIX)]
    if len(hits) != 1:
        raise Abort(f'test: строк с таким началом {len(hits)} (ожидалась 1). Ничего не записано.')
    lines[hits[0]] = lines[hits[0]] + TEST_ADD
    tests = '\n'.join(lines)
    new = {
        'templates/index.html': template,
        'scripts/test_build.py': tests,
        'README.md': append_doc(read('README.md'), README_ADD),
        'docs/CONCEPT.md': append_doc(read('docs/CONCEPT.md'),
            "## Фото и текст рядом на телефоне (hero-side-v1)\n\nПо просьбе владелицы на телефоне снова две половины: фото слева, текст справа. Цена решения: заголовок на телефоне 26 px вместо 40 px, иначе он не помещается в половину экрана."),
    }
    gi = read('.gitignore')
    if '.backup-hero-side-mobile/' not in gi:
        new['.gitignore'] = gi.rstrip('\n') + '\n.backup-hero-side-mobile/\n'

    BACKUP.mkdir(exist_ok=True)
    for path, text in new.items():
        target = ROOT / path
        if target.read_text(encoding='utf-8') == text:
            continue
        backup = BACKUP / path
        backup.parent.mkdir(parents=True, exist_ok=True)
        if not backup.exists():
            shutil.copy2(target, backup)
        target.write_text(text, encoding='utf-8')
        print(f'изменён: {path}')

    print('\nЗапускаю сборку и тесты…')
    for cmd in ('scripts/build.py', 'scripts/test_build.py'):
        if subprocess.run([sys.executable, cmd], cwd=ROOT).returncode != 0:
            print(f'\nПРАВКИ ЗАПИСАНЫ, НО {cmd} НЕ ПРОШЁЛ. Оригиналы в {BACKUP.name}/', file=sys.stderr)
            return 1
    print('\nГотово: сборка и тесты прошли.')
    return 0


if __name__ == '__main__':
    try:
        sys.exit(main())
    except Abort as exc:
        print(f'ОСТАНОВЛЕНО: {exc}', file=sys.stderr)
        sys.exit(2)
