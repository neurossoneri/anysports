#!/usr/bin/env python3
"""Главный экран на телефоне: граница правее, меньше отступ справа, подпись крупнее (hero-side-v2).

Запуск из корня репозитория:   python apply_hero_balance_update.py

Что меняется (только телефон, до 767 px; компьютер не трогаем):
  - фото шире: граница между фото и текстом сдвинута вправо (было ~44% ширины, стало ~48%);
  - правый отступ у текста 16 → 8 px, левый 14 → 12 px;
  - заголовок 26 → 25 px (чтобы поместился в более узкую половину), подпись «There are things…» 15 → 16,5 px.
Правило v1 (фото слева, текст справа) остаётся; этот патч его только настраивает и требует, чтобы оно уже было применено.

Все правки сначала проверяются в памяти; если одна не нашла место, ничего не пишется (код 2).
Повторный запуск ничего не меняет (маркер hero-side-v2). Оригиналы: .backup-hero-balance/
"""
from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path.cwd()
MARKER = 'hero-side-v2'
BACKUP = ROOT / '.backup-hero-balance'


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


OLD_CSS = """      /* hero-side-v1: on a phone the first screen is two halves again: the photograph on the left, the text on the right (as on a computer).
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
NEW_CSS = """      /* hero-side-v1 / hero-side-v2: on a phone the first screen is two halves: the photograph on the left, the text on the right (as on a computer).
         v2: the dividing edge is further to the right (the photograph takes about 48 % of the width), the right margin of the text is small (8 px),
         the headline is 25 px and the caption 16.5 px: they still fit three lines each at 360, 390 and 430 px. */
      @media (max-width:767px) {
        .hero:not([data-phone="top"]) .hero-grid { grid-template-columns:minmax(0,.92fr) minmax(0,1fr); grid-auto-rows:auto minmax(0,1fr); min-height:min(84svh,680px); }
        .hero:not([data-phone="top"]) .hero-photo { min-height:100%; }
        .hero:not([data-phone="top"]) .hero-quote { padding:24px 8px 40px 12px; }
        .hero:not([data-phone="top"]) .hero-quote::before { width:36px; margin-bottom:18px; }
        .hero:not([data-phone="top"]) .hero-q1 { font-size:25px; line-height:1.22; }
        .hero:not([data-phone="top"]) .hero-q2 { font-size:16.5px; line-height:1.55; margin-top:16px; }
      }
"""
TEST_PREFIX = "    assert 'hero-side-v1' in css and re.search("
TEST_NEW = ("    assert 'hero-side-v2' in css and re.search(r'\\.hero:not\\(\\[data-phone=\"top\"\\]\\) \\.hero-grid \\{ grid-template-columns:minmax\\(0,\\.92fr\\) minmax\\(0,1fr\\)', css), "
            "'hero: on a phone the photograph and the text stand side by side'")


def main():
    for p in ('templates/index.html', 'scripts/test_build.py', 'README.md', 'docs/CONCEPT.md', '.gitignore'):
        if not (ROOT / p).is_file():
            raise Abort(f'Не найден {p}. Запускайте скрипт из корня репозитория.')
    template = read('templates/index.html')
    if MARKER in template:
        print('Уже применено (маркер hero-side-v2 найден). Ничего не изменено.')
        return 0
    if 'hero-side-v1' not in template:
        raise Abort('Не найден предыдущий патч (hero-side-v1): сначала примените apply_hero_side_mobile_update.py. Ничего не записано.')
    new = {
        'templates/index.html': sub_once(template, OLD_CSS, NEW_CSS, 'template: мобильный hero'),
        'scripts/test_build.py': sub_line(read('scripts/test_build.py'), TEST_PREFIX, TEST_NEW, 'test: hero'),
        # устаревшие числа прежней правки исправляем, а не только дописываем новое
        'README.md': sub_once(sub_once(read('README.md'), '(около 44% ширины)', '(около 48% ширины)', 'README: ширина'),
                              'Заголовок на телефоне 26 px, подпись 15 px', 'Заголовок на телефоне 25 px, подпись 16,5 px', 'README: размеры'),
        'docs/CONCEPT.md': sub_once(read('docs/CONCEPT.md'), 'заголовок на телефоне 26 px вместо 40 px', 'заголовок на телефоне 25 px вместо 40 px', 'CONCEPT: размер'),
    }
    gi = read('.gitignore')
    if '.backup-hero-balance/' not in gi:
        new['.gitignore'] = gi.rstrip('\n') + '\n.backup-hero-balance/\n'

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
