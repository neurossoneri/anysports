#!/usr/bin/env python3
"""Regression checks: copy/template/CMS consistency, static output, privacy notice, form settings, notes, safe HTML."""
import html
import importlib.util
import json
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
esc = lambda v: html.escape(v, quote=True)
LANGS = ('en',)
SECTION_IDS = ('hero', 'intro', 'sessions', 'change', 'about', 'contact', 'qa')   # page order, top to bottom


def load_builder():
    spec = importlib.util.spec_from_file_location('site_build', ROOT / 'scripts/build.py')
    builder = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(builder)
    return builder


def cms_keys(fields, prefix=''):
    keys = set()
    for field in fields:
        name = prefix + field['name']
        if field.get('type') == 'object':
            keys |= cms_keys(field['fields'], name + '.')
        else:
            keys.add(name)
    return keys


def check_consistency(builder):
    """Every key the template asks for has copy; CMS config and JSON agree; the site really has one language; the sections file is sound."""
    template = (ROOT / 'templates/index.html').read_text(encoding='utf-8')
    wanted = set(re.findall(r'data-(?:i18n|i18n-aria|i18n-alt|i18n-link)="([^"]+)"', template))
    site = json.loads((ROOT / 'content/site.json').read_text(encoding='utf-8'))
    values = builder.collect_values(site)
    config = yaml.safe_load((ROOT / '.pages.yml').read_text(encoding='utf-8'))
    entries = {entry['name']: entry for entry in config['content']}
    assert builder.LANGS == ('en',), 'the site is English only'
    assert not (ROOT / 'content/home_ru.json').exists() and not (ROOT / 'content/home_fr.json').exists(), 'RU/FR copy must stay removed'
    assert 'home_ru' not in entries and 'home_fr' not in entries, 'RU/FR forms must stay removed from .pages.yml'
    home_en = json.loads((ROOT / 'content/home_en.json').read_text(encoding='utf-8'))
    flat = builder.flatten(home_en, 'en')
    missing = wanted - set(values['en']) - {'notes.title', 'notes.lead'}
    assert not missing, f'template keys without copy: {sorted(missing)}'
    assert cms_keys(entries['home_en']['fields']) == set(flat), '.pages.yml and content/home_en.json differ'
    unused = {k for k in flat if k not in wanted and not k.startswith(('meta.', 'meta_notes.', 'notes.', 'nav.'))}   # the menu is drawn by build.py, not by the template
    assert not unused, f'copy that the template never shows: {sorted(unused)}'
    for group in ('story', 'quotes', 'sessions', 'client', 'change', 'about'):
        assert group not in home_en, f'{group} now lives in content/sections.json'
    for key in ('form_endpoint', 'inbox_endpoint', 'notify_telegram', 'portrait', 'eyes_photo', 'story_photo_1', 'story_photo_4', 'privacy_address'):
        assert key in cms_keys(entries['site']['fields']), f'site settings lack {key}'
    for key in ('name_ru', 'name_fr', 'role_ru', 'role_fr'):
        assert key not in site and key not in cms_keys(entries['site']['fields']), f'old language field is back: {key}'
    assert 'privacy' in entries and (ROOT / 'content/privacy.md').exists(), 'the privacy notice must stay editable'
    # the page structure: the CMS form knows every field of every block type; the file itself is sound (without judging what the owner wrote)
    form = entries['sections']
    assert form['path'] == 'content/sections.json'
    block_form = [f for f in form['fields'][0]['fields'] if f['name'] == 'blocks'][0]['fields']
    needed = {'type'} | {f['name'] for spec in builder.BLOCK_TYPES.values() for f in spec['fields']}
    assert needed <= {f['name'] for f in block_form}, 'the CMS form lacks block fields'
    data = json.loads((ROOT / 'content/sections.json').read_text(encoding='utf-8'))
    ids = [s['id'] for s in data['sections']]
    assert len(ids) == len(set(ids)) and ids.count('contact') == 1 and ids.count('qa') == 1, 'section ids are unique; contact and Q&A are present once'
    for section in data['sections']:
        assert section['type'] in builder.SECTION_TYPES
        for block in section.get('blocks', []):
            assert block['type'] in builder.BLOCK_TYPES, f'unknown block type {block["type"]}'
    assert builder.TONE_CYCLE == ('sand', 'teal', 'dune', 'deep') and set(builder.NOTES_TONE) == set(builder.TONE_CYCLE)


def check_static(builder, destination):
    home = (destination / 'index.html').read_text(encoding='utf-8')
    css = (destination / 'assets/site.css').read_text(encoding='utf-8')
    assert '<html lang="en">' in home and 'const CMS_OVERRIDES' in home
    assert '@@' not in home and 'data-photo=' not in home, 'unresolved template marker'
    sections = builder.load_sections()
    expected = ['hero'] + [s['id'] for s in sections]
    ids = re.findall(r'<section class="band[^"]*" id="(\w+)"', home)
    assert [i for i in ids if i != 'notes'] == expected, 'the page follows the order of content/sections.json, hero first'
    assert re.findall(r'data-sec="(\d+)"', home) == [str(n) for n in range(1, len(sections) + 1)], 'sections are numbered in page order'
    for index, section in enumerate(sections):
        assert re.search(r'band-' + builder.TONE_CYCLE[index % 4] + r'[^"]*" id="' + section['id'] + '"', home), f'tone of section {index + 1}'
    assert home.index('id="qa"') < home.index('id="free"') < home.index('class="site-footer'), 'the introductory-conversation card closes the Q&A'

    # one language, no top bar, favicon stays
    assert 'id="language"' not in home and '<header class="site-header">' not in home and 'langSelect' not in home, 'language switch / top bar must stay removed'
    assert 'rel="icon"' in home and 'assets/brand/favicon-32.png' in home and 'rel="apple-touch-icon"' in home and 'data:image/svg+xml' not in home.split('</head>')[0], 'the favicon is the logo (icons-v1)'

    # hero: photograph on the left, text on the right
    assert home.index('<figure class="photo hero-photo">') < home.index('<div class="hero-quote">'), 'hero: photograph first, quotation second'
    assert re.search(r'\.hero-grid \{[^}]*grid-template-columns:minmax\(0,1fr\) minmax\(0,1fr\)', css), 'hero: the vertical photograph fills exactly half of the first screen'
    assert 'hero-side-v1' in css and re.search(r'\.hero:not\(\[data-phone="top"\]\) \.hero-grid \{ grid-template-columns:minmax\(0,\.8fr\) minmax\(0,1fr\)', css), 'hero: on a phone the photograph and the text stand side by side again'
    assert not re.search(r'\.hero-grid \{[^}]*grid-template-columns:1fr[;\s]', css), 'hero: two halves also on phones, no stacking'

    # soft light bands and soft transitions
    for band in ('band-deep', 'band-sand', 'band-teal', 'band-dune'):
        assert band in home, f'background band missing: {band}'
    assert 'band-frost' not in home and 'band-ice' not in home
    assert '#edf3f7' not in css and '#dae7f0' not in css, 'near-white blue must not return'
    assert '--sand:#e5dac4' in css and '--dune:#dccfb4' in css, 'warm sand tokens'
    assert not any(old in css for old in ('#e6e3d8', '#d9dfd6', '#f4f2ea', '#f2f0e7', '#e8e5da')), 'the cool near-white greys must not return'
    for pair in ('.band-deep + .band-sand::before', '.band-sand + .band-teal::before', '.band-teal + .band-dune::before',
                 '.band-dune + .band-deep::before', '.band-teal + .band-sand::before', '.site-footer.after-teal::before', '.site-footer.after-sand::before',
                 '.site-footer.after-dune::before', '.site-footer.after-deep::before'):
        assert pair in css, f'transition missing: {pair}'

    # the form, privacy links, no old promises
    assert home.count('href="privacy/"') >= 2 and 'data-privacy' in home, 'privacy links (form note and footer); the wording of the note belongs to the owner'
    assert '30 minutes' not in home.lower() and '30-minute' not in home.lower() and 'free-num' not in home, 'no 30-minute limit'
    assert re.search(r'<a class="button" href="#contact" data-i18n="free\.cta">', home), 'the card leads back to the form'

    # blocks of the page: one set of shared formats, no leftovers of the fixed layout
    assert len(re.findall(r'class="b b-', home)) >= 1 and 'class="blocks' in home
    for gone in ('class="mm"', 'plate-r', 'preface-body', 'class="s-block"', 'class="scene"', 'quote-inline'):
        assert gone not in home, f'old fixed markup is back: {gone}'
    assert '.mm' not in css and '.plate' not in css and '.scene' not in css and '.sessions' not in css, 'the butterfly and the fixed section styles stay removed'
    for needed in ('.pull {', '.b-photos', '.rail {', '.sec-grid', '.b-panel', '.finale {', '.b-dropcap'):
        assert needed in css, f'block style missing: {needed}'

    assert 'id="contact-form"' in home and 'name="_gotcha"' in home
    assert 'id="close-page"' not in home and 'farewell' not in home, 'no forced choice and no farewell dialog'
    assert 'id="to-top"' in home and 'class="scroll-progress"' in home, 'the floating Back to top button and the progress line'
    assert re.search(r'<div id="top"', home)
    first = [s for s in sections if s['type'] == 'text'][0]
    assert esc(first['title']) in home or not first['title'].strip(), 'section titles are baked into the static HTML'
    assert ('id="notes"' in home) == bool(builder.parse_posts()), 'notes appear exactly when an article is published'
    for gone in ('review-grid', 'quiz', 'credential', 'mobile-cta', 'hero-floating', 'hero-tag', 'hero-hint', 'contact-booking', 'id="check"', 'id="fork"', 'id="invite"'):
        assert gone not in home, f'old template block is back: {gone}'
    assert 'prefers-reduced-motion' in home and '[hidden] { display:none!important; }' in home
    articles_css = (destination / 'assets/articles.css').read_text(encoding='utf-8')
    check_soft_controls(destination)   # rounded corners only on buttons and fields
    for phrase in ('book online', 'choose a timezone', 'choose a time', 'conversation with'):
        assert phrase not in home.lower(), f'call to action must not return: {phrase}'
    assert '@view-transition' in css and 'scroll-progress' in css
    assert (destination / 'en/articles/index.html').exists() and not (destination / 'ru').exists() and not (destination / 'fr').exists()
    assert (destination / '.nojekyll').exists()


def check_privacy(destination):
    """The Swiss FADP (art. 19) asks for: who is responsible, why, who receives the data, which countries."""
    page = (destination / 'privacy/index.html').read_text(encoding='utf-8')
    for needle in ('Privacy notice', 'Swiss Federal Act on Data Protection', 'Who is responsible', 'What data I process', 'Who receives your data',
                   'Disclosure abroad', 'Your consent', 'Your rights', 'FDPIC', 'How long I keep your data', 'Children and young people', 'Sensitive data', 'within 30 days', '<base href="../">'):
        assert needle in page, f'privacy notice lacks: {needle}'
    assert '{{' not in page, 'unresolved placeholder in the privacy notice'
    assert 'Google Fonts' not in page and 'fonts.googleapis' not in page, 'fonts are self-hosted: no font provider is named'
    assert 'stored on this website' in page, 'the notice says where the fonts come from'
    assert 'rel="icon"' in page and 'class="brand-logo"' in page and 'assets/brand/favicon-32.png' in page, 'privacy page keeps the logo and favicon'


def check_integrity(builder):
    """Honesty of copy, editable FAQ, accessible form."""
    template = (ROOT / 'templates/index.html').read_text(encoding='utf-8')
    assert 'window.close' not in template, 'a web page must not pretend it can close the tab'
    assert '<!--@@QA@@-->' in template and 'data-qa=' not in template, 'the questions are built from content/qa.json, not from slots in the template'
    assert '<!--@@SECTIONS@@-->' in template and 'id="contact"' in template and 'id="qa"' in template, 'the template keeps the marker for the sections, the form and the Q&A'
    assert 'id="sessions"' not in template and 'id="intro"' not in template, 'text sections come from content/sections.json, not from the template'
    assert 'aria-describedby="form-status"' in template and 'data-write' not in template and 'splitWrite' not in template
    assert template.count('<h1') == 1, 'exactly one h1 (the opening quotation)'
    data = json.loads((ROOT / 'content/home_en.json').read_text(encoding='utf-8'))
    sections = json.loads((ROOT / 'content/sections.json').read_text(encoding='utf-8'))

    def strings(node):
        if isinstance(node, str):
            yield node
        elif isinstance(node, dict):
            for value in node.values():
                yield from strings(value)
        elif isinstance(node, list):
            for value in node:
                yield from strings(value)
    for lang, patterns in builder.BANNED_PHRASES.items():
        text = (json.dumps(data, ensure_ascii=False) + ' ' + ' '.join(strings(sections))).lower()
        for pattern in patterns:
            assert not re.search(pattern, text), f'{lang}: promise-like wording must not return: {pattern}'
    for dotted in builder.REQUIRED_COPY:
        group, key = dotted.split('.')
        assert data[group][key].strip(), f'{dotted} must not be blank'
    assert 'fork' not in data and 'check' not in data and 'invite' not in data and 'why' not in data, 'removed blocks must stay removed'


def check_brand_icons(destination):
    """icons-v1: the logo in the top bar and the icons of the browser tab (site, notes pages, privacy page and dashboard)."""
    brand = destination / 'assets/brand'
    for name in ('logo-light.png', 'logo-green.png', 'favicon-32.png', 'icon-192.png', 'apple-touch-icon.png'):
        data = (brand / name).read_bytes()
        assert data[:8] == b'\x89PNG\r\n\x1a\n' and len(data) > 500, f'{name} is a PNG'
    ico = (destination / 'favicon.ico').read_bytes()
    assert ico[:4] == b'\x00\x00\x01\x00' and (brand / 'favicon.ico').read_bytes() == ico, 'favicon.ico lies in the root of the site'
    home = (destination / 'index.html').read_text(encoding='utf-8')
    for href in re.findall(r'<link rel="(?:icon|apple-touch-icon)"[^>]*href="([^"]+)"', home) + re.findall(r'<img class="nav-logo" src="([^"]+)"', home):
        assert (destination / href).is_file(), f'{href} exists'
    assert len(re.findall(r'<link rel="(?:icon|apple-touch-icon)"', home)) == 4
    for page in ('privacy/index.html', 'en/articles/index.html'):
        text = (destination / page).read_text(encoding='utf-8')
        assert text.count('<link rel="icon"') == 3 and 'rel="apple-touch-icon"' in text and 'assets/brand/logo-light.png' in text, f'{page}: icons and logo'
        assert text.index('<base href') < text.index('assets/brand/favicon-32.png'), f'{page}: icon links come after <base>, so they resolve from the root'
    admin = (destination / 'admin/index.html').read_text(encoding='utf-8')
    assert '../assets/brand/favicon-32.png' in admin and '../favicon.ico' in admin and 'rel="apple-touch-icon"' in admin and '../assets/brand/logo-green.png' in admin, 'dashboard: tab icon and logo'
    assert 'noindex' in admin


def check_fonts(destination):
    """Fonts live on the site: no request to Google (or any font provider), and every listed file exists."""
    pages = {name: (destination / name).read_text(encoding='utf-8') for name in ('index.html', 'assets/site.css', 'assets/articles.css', 'privacy/index.html')}
    for name, text in pages.items():
        assert 'fonts.googleapis' not in text and 'fonts.gstatic' not in text, f'{name}: fonts must not load from Google'
    home = pages['index.html']
    fonts_css = (destination / 'assets/fonts/fonts.css').read_text(encoding='utf-8')
    assert '<link rel="stylesheet" href="assets/fonts/fonts.css">' in home and 'assets/fonts/fonts.css' in pages['privacy/index.html']
    files = re.findall(r'url\(([^)]+\.woff2?)\)', fonts_css)
    assert files, 'fonts.css lists no font files'
    for name in files:
        data = (destination / 'assets/fonts' / name).read_bytes()
        magic = b'wOF2' if name.endswith('.woff2') else b'wOFF'
        assert data[:4] == magic and len(data) > 1000, f'{name} is not a {magic.decode()} font'   # FONT-MAGIC-CHECK
    families = set(re.findall(r'font-family:"([^"]+)"', fonts_css))
    assert families == {'Lora', 'Manrope'}, f'exactly two fonts: Lora and Manrope (found {sorted(families)})'
    assert sorted(p.name for p in (destination / 'assets/fonts').iterdir() if p.suffix in ('.woff', '.woff2', '.ttf', '.otf')) == sorted(set(files)), 'no font file lies around unused'
    for old in ('Inter', 'Source Serif', 'Caveat', 'Playfair', 'Montserrat', 'Open Sans', 'Roboto', 'Raleway', 'Nunito', 'Merriweather'):
        assert not any(re.search(r'["\']' + old + r'["\',]', text) for text in list(pages.values()) + [fonts_css]), f'{old} must not exist on the site any more'
    # typography-v1: the table of the owner (desktop from 1200 px, phone below 768 px) lives in one place
    for token, phone, desktop in (('--fs-h1', '40px', '58px'), ('--fs-h2', '32px', '42px'), ('--fs-h3', '20px', '23px'), ('--fs-h4', '17px', '18px'), ('--fs-body', '16px', '17px'),
                                  ('--fs-small', '14px', '15px'), ('--fs-quote', '22px', '26px'), ('--fs-nav', '14px', None), ('--fs-button', '14px', None), ('--fs-label', '14px', None),
                                  ('--fs-caption', '12px', '13px'), ('--fs-footer', '12px', '13px')):
        assert re.search(re.escape(token) + r':\s*' + phone, fonts_css), f'{token}: phone size {phone}'
        if desktop:
            assert re.search(re.escape(token) + r':[^;]*\b' + desktop, fonts_css), f'{token}: desktop size {desktop}'
    for token, phone, desktop in (('--lh-h2', '1.3', '1.25'), ('--lh-body', '1.65', '1.7'), ('--gap-p', '16px', '20px'), ('--gap-h1', '20px', '24px')):
        assert token + ': ' + phone in fonts_css and token + ': ' + desktop in fonts_css, f'{token}: {phone} / {desktop}'
    assert '--lh-h1: 1.2' in fonts_css and '--lh-h3: 1.35' in fonts_css and '--measure: 720px' in fonts_css and '--font-heading: "Lora"' in fonts_css and '--font-body: "Manrope"' in fonts_css
    css = pages['assets/site.css']
    assert '.title { font:500 var(--fs-h2)/var(--lh-h2) var(--font-heading)' in css and '.hero-q1 { font:500 var(--fs-h1)/var(--lh-h1) var(--font-heading)' in css
    assert 'var(--type-quote)' in css and 'italic 400 var(--fs-quote)' in css, 'highlighted quotes: Lora italic'
    assert fonts_css.count('font-display:swap') == fonts_css.count('@font-face'), 'every font shows text at once (font-display: swap)'
    preloads = re.findall(r'<link rel="preload" href="(assets/fonts/[^"]+)"', home)
    assert preloads and all((destination / path).exists() for path in preloads), 'preloaded fonts must exist'
    assert 'preconnect' not in home, 'no connection to a third party is opened'


def check_questions(destination):
    """One question block (Q&A), warm sand."""
    home = (destination / 'index.html').read_text(encoding='utf-8')
    data = json.loads((ROOT / 'content/home_en.json').read_text(encoding='utf-8'))
    assert 'faq' not in data and 'id="faq"' not in home and 'data-faq' not in home and 'Questions and answers' not in home, 'the old question block must stay removed'
    assert home.index('id="qa"') < home.index('id="free"'), 'the free card closes the Q&A'
    css = (destination / 'assets/site.css').read_text(encoding='utf-8')
    assert '.faq' not in css, 'no leftover styles of the old block'


def check_scripts(destination):
    """Syntax check of the inline scripts (only when Node.js is available)."""
    node = shutil.which('node')
    if not node:
        return
    for page in ('index.html', 'admin/index.html'):
        text = (destination / page).read_text(encoding='utf-8')
        scripts = [s for s in re.findall(r'<script>(.*?)</script>', text, re.S) if len(s) > 400]
        assert scripts, f'{page}: no inline script found'
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / 'check.js'
            target.write_text(scripts[-1], encoding='utf-8')
            result = subprocess.run([node, '--check', str(target)], capture_output=True, text=True)
            assert result.returncode == 0, f'{page}: JavaScript syntax error: {result.stderr[:400]}'


def check_brand_and_dashboard(builder, destination):
    """Sport Intuitive in the title and footer; numbered photo slots; the owner's dashboard ships with the site."""
    home = (destination / 'index.html').read_text(encoding='utf-8')
    site = json.loads((ROOT / 'content/site.json').read_text(encoding='utf-8'))
    brand = builder.brand_name(site)   # the owner can change the name in Settings: the test follows the file instead of repeating a value
    assert brand in re.search(r'<title>(.*?)</title>', home).group(1), 'brand missing from <title>'
    assert brand in re.search(r'<footer.*?</footer>', home, re.S).group(0), 'brand missing from the footer'
    assert '<img data-slot="1"' in home, 'the first-screen photograph keeps its number'
    assert 'slot-badge' in home and 'photos' in home, 'the ?photos mode is missing'
    assert 'num-badge' in home and 'show-blocks' in home and 'blocks' in home, 'the ?blocks mode (section and block numbers) is missing'
    schema = json.loads((destination / 'admin/schema.json').read_text(encoding='utf-8'))
    assert [p['num'] for p in schema['photos']] == list(range(1, 8)) and schema['brand'] == brand
    assert schema['langs'] == ['en'], 'the dashboard edits one language'
    assert {s['name'] for s in schema['groups']} >= {'hero', 'contact', 'qa', 'free'} and not {s['name'] for s in schema['groups']} & {'story', 'sessions', 'about'}
    page = schema['page']
    assert {b['type'] for b in page['blockTypes']} == set(builder.BLOCK_TYPES) and page['slots'] == ['2', '3', '4', '5', '6', '7']
    assert 'banned' in schema and schema['required'] == list(builder.REQUIRED_COPY)
    assert 'notify_telegram' not in [c['name'] for c in schema['contacts']], 'the Telegram flag is set by the dashboard itself, not typed into Settings'
    admin = (destination / 'admin/index.html').read_text(encoding='utf-8')
    assert 'noindex' in admin and 'localStorage' in admin
    assert 'fonts.googleapis' not in admin and 'rtLoadFonts' not in admin, 'typography-v1: the dashboard loads no font from anywhere'
    assert 'takeMany' not in admin and 'numberFromName' not in admin and 'photo-row' not in admin and 'прежние номерные места' not in admin, 'the seven numbered places are gone from the dashboard'
    assert 'heroPhotoBox' in admin and 'libraryPanel' in admin, 'the main photograph and the library stay'
    for needed in ('moveSection', 'moveBlock', 'addBlock', 'deleteBlock', 'slotUsage', "content/sections.json"):
        assert needed in admin, f'dashboard lacks {needed}'
    assert 'quickBar' not in admin and 'photoMap' not in admin and 'backdrop-filter' not in admin, 'dashboard: a plain list, no photo map, no blur'
    for needed in ('addSectionAt', 'deleteSection', 'undoDeleteSection', 'sectionGap', 'blockGap', 'addBlockAt', 'makeDraggable', 'pageStrip'):
        assert needed in admin, f'dashboard lacks {needed}'
    assert 'data-tab' in admin and "['requests', 'Заявки'" in admin, 'dashboard: the Requests tab'
    assert "['seo', 'SEO']" in admin and 'function panelSeo' in admin and 'content/home_en.json' in admin, 'dashboard: the SEO tab'
    for needed in ('addToLibrary', 'loadLibrary', 'libraryPanel', 'openPicker', 'openCrop', 'photoSlots', 'removeFromLibrary', 'pendingKept'):
        assert needed in admin, f'dashboard lacks {needed}'
    for field in builder.PHOTO_FIELDS:
        assert any(p['field'] == field for p in schema['photos'])
    robots = (destination / 'robots.txt').read_text(encoding='utf-8')
    assert 'Disallow' in robots


def check_soft_controls(destination):
    """Rounded corners belong to buttons, fields, the quotation panels and the photographs of the blocks (seo-photos-v1); the first-screen photograph, the wide strip, other panels and sections stay square."""
    css = (destination / 'assets/site.css').read_text(encoding='utf-8')
    articles_css = (destination / 'assets/articles.css').read_text(encoding='utf-8')
    allowed = ('.button', '.icon-button', '.contact-links', 'summary::after', '.field', '.slot-badge', '.num-badge', '.skip', '.lb-close', '.quote-panel', '.b-photos .photo', '#lightbox img', '.nav-toggle', '.to-top')
    for sheet in (css, articles_css):
        for selector, body in re.findall(r'([^{}]+)\{([^{}]*border-radius[^{}]*)\}', sheet):
            values = re.findall(r'border-radius\s*:\s*([^;}]+)', body)
            if all(v.strip() in ('0', '0px') for v in values):
                continue                      # resets are fine
            assert any(token in selector for token in allowed), f'rounded corners are only for buttons and fields, found on: {selector.strip()[:60]}'
    for must in ('.button { display:inline-flex', '.qa summary::after {', '.contact-links a {'):
        rule = css[css.index(must):].split('}', 1)[0]
        assert 'border-radius' in rule, f'{must} should be soft'
    for square in ('.photo {', '.free {', '.blog-card {', '.b-panel {'):
        rule = css[css.index(square):].split('}', 1)[0]
        assert 'border-radius' not in rule, f'{square} stays square'
    quote = css[css.index('.quote-panel {'):].split('}', 1)[0]
    assert 'border-radius:var(--r-panel)' in quote and 'var(--quote-grad)' in quote, 'quotation panels: soft corners and the colours of the Send button'
    home = (destination / 'index.html').read_text(encoding='utf-8')
    assert 'to-top' in home and '.to-top {' in css, 'the floating Back to top button exists'
    assert 'id="top"' in home and 'href="#top"' in home, 'the footer link still goes up'


def check_photo_numbers(destination):
    """Photo places carry numbers: empty places before launch, every photo with ?photos."""
    home = (destination / 'index.html').read_text(encoding='utf-8')
    assert 'const showAllSlots' in home and 'SETTINGS.preview' in home and "'Фото ' + image.dataset.slot" in home
    assert 'data-fallback' not in home, "an empty place is never filled with another photograph"
    assert "image.closest('.quote-panel')" in home, 'the badge of the quotation background must stay visible'
    assert '"preview":' in home, 'the page knows whether it is still a preview'


def check_smooth(destination):
    """Smooth scrolling: only cheap properties move while the page is read, and nothing heavy runs per letter or per scroll event."""
    home = (destination / 'index.html').read_text(encoding='utf-8')
    css = (destination / 'assets/site.css').read_text(encoding='utf-8')
    assert '.js .ch' not in css and '.is-written' not in css, 'no letter-by-letter writing'
    assert not re.search(r'\.finale[^{}]*\{[^}]*filter', css), 'closing statements appear without blur'
    assert 'photo-grade' not in css and 'mix-blend-mode' not in css and 'backdrop-filter' not in css, 'no full-size filters, blend modes or backdrop blur'
    assert 'optimizeLegibility' not in css, 'text-rendering stays at the browser default'
    assert '.mm' not in css and "$$('.mm')" not in home and 'is-idle' not in home, 'the butterfly and its resting logic are gone'
    assert "$$('main > section').forEach(section => rest" not in home
    assert 'window.__ready = true' in home and 'window.__ready' in home.split('<style>')[0], 'safety net: the page shows itself even if its script fails'
    assert 'scrollMax' in home, 'the progress fallback measures the page on resize, not on every scroll'
    assert 'data-fallback' not in home, 'no place borrows the photograph of another place'
    assert 'preload" href="assets/fonts/manrope-normal-latin.woff2"' in home and 'preload" href="assets/fonts/lora-normal-latin.woff"' in home and 'caveat' not in home.lower(), 'the two fonts are preloaded, no handwriting font'


NOTIFY_SCRIPT_CHECK = r"""
// Runs the Google script with stand-in Google services: no network, no account.
const fs = require('fs'), vm = require('vm'), assert = require('assert');
const code = fs.readFileSync(process.argv[2], 'utf8').replace("'ЗАМЕНИТЕ-НА-ДЛИННЫЙ-ПАРОЛЬ'", "'test-key-123456'");
const store = {}, mails = [], calls = [], formats = [], rows = [['id', 'created', 'name', 'contact', 'message', 'status', 'note', 'source']];
const logRows = [], logFormats = [];
let telegram = 200, breakSheet = null, lockOk = true;
// A sheet that keeps its rows in an array. breakSheet makes reading the requests sheet fail with that message.
const makeSheet = (data, fmts, main) => ({
  getDataRange: () => { if (main && breakSheet) throw new Error(breakSheet); return { getValues: () => data }; },
  getLastRow: () => data.length, getMaxRows: () => 1000, setFrozenRows() {},
  appendRow: r => data.push(r), deleteRow: i => data.splice(i - 1, 1), deleteRows: (i, n) => data.splice(i - 1, n),
  getRange: (r, c, nr, nc) => ({
    getValues: () => data.slice(r - 1, r - 1 + (nr || 1)).map(x => x.slice(c - 1, c - 1 + (nc || 1))),
    setValues: v => { v.forEach((row, k) => { data[r - 1 + k] = row.slice(); }); return { setFontWeight() {} }; },
    setValue: v => { data[r - 1][c - 1] = v; },
    setNumberFormat(f) { fmts.push([r, c, nr, nc, f]); return this; } }) });
const sheet = makeSheet(rows, formats, true), logSheet = makeSheet(logRows, logFormats, false);
const ctx = {
  PropertiesService: { getScriptProperties: () => ({ getProperty: k => (k in store ? store[k] : null), setProperty: (k, v) => { store[k] = String(v); }, deleteProperty: k => { delete store[k]; } }) },
  LockService: { getScriptLock: () => ({ waitLock() {}, tryLock: () => lockOk, releaseLock() {} }) },
  CacheService: { getScriptCache: () => ({ get: () => null, put() {} }) },
  Session: { getEffectiveUser: () => ({ getEmail: () => 'owner@example.com' }) },
  MailApp: { sendEmail: o => { mails.push(o); }, getRemainingDailyQuota: () => 99 },
  UrlFetchApp: { fetch: (url, o) => { calls.push({ url, o }); return { getResponseCode: () => telegram,
    getContentText: () => JSON.stringify({ ok: true, result: [{ message: { chat: { id: 555, type: 'private', first_name: 'Anna' } } }, { message: { chat: { id: -9, type: 'group', title: 'x' } } }] }) }; } },
  Utilities: { getUuid: () => 'abcdef12-0000' },
  ContentService: { createTextOutput: t => ({ text: t, setMimeType() { return this; } }), MimeType: { JSON: 1 } },
  SpreadsheetApp: { getActiveSpreadsheet: () => ({ getSheetByName: n => (n === 'Заявки' ? sheet : (n === 'Журнал' && logRows.length ? logSheet : null)), insertSheet: () => logSheet, getUrl: () => 'https://sheet.example/', getName: () => 'Test' }) },
};
vm.createContext(ctx); vm.runInContext(code, ctx);
const post = o => JSON.parse(ctx.doPost({ postData: { contents: JSON.stringify(o) } }).text);
const K = 'test-key-123456', TOKEN = '123456789:' + 'A'.repeat(35);

assert.strictEqual(post({ action: 'settings', key: 'wrong-key-1234' }).error, 'key', 'settings need the password');
let s = post({ action: 'settings', key: K });
assert.ok(s.ok && s.version === 4 && s.email === '' && s.defaultEmail === 'owner@example.com' && !s.telegram.token);

// the visitor's message: email goes to the Google account while nothing is set up, and no Telegram call is made
assert.ok(post({ action: 'submit', name: 'Visitor', contact: 'v@example.com', message: 'Hi' }).ok);
assert.strictEqual(mails.length, 1); assert.strictEqual(mails[0].to, 'owner@example.com'); assert.strictEqual(calls.length, 0);
assert.ok(formats.length === 1 && formats[0][0] === 2 && formats[0][1] === 1 && formats[0][3] === 8 && formats[0][4] === '@', 'a new row is formatted as plain text before it is written: no formulas');

// validation: nothing is stored when one value is wrong
assert.strictEqual(post({ action: 'save_settings', key: K, email: 'not-an-email' }).error, 'bademail');
assert.strictEqual(post({ action: 'save_settings', key: K, email: 'a@x.co', tgToken: 'abc' }).error, 'badtoken');
assert.strictEqual(post({ action: 'save_settings', key: K, tgChat: '12x' }).error, 'badchat');
assert.strictEqual(post({ action: 'save_settings', key: K, email: 'a@x.co, b@x.co, c@x.co, d@x.co' }).error, 'bademail', 'at most three addresses');
assert.strictEqual(post({ action: 'settings', key: K }).email, '', 'a refused save writes nothing');

// finding the chat uses only private chats; the token is never sent back
let f = post({ action: 'tg_find', key: K, tgToken: TOKEN });
assert.ok(f.ok && f.chats.length === 1 && f.chats[0].id === '555');
assert.ok(calls[calls.length - 1].url.endsWith('/getUpdates') && calls[calls.length - 1].url.includes(TOKEN));
assert.strictEqual(post({ action: 'tg_find', key: K, tgToken: 'nope' }).error, 'badtoken');

// saving: the answer never contains the token
s = post({ action: 'save_settings', key: K, email: 'me@example.org, you@example.org', tgToken: TOKEN, tgChat: '555' });
assert.ok(s.ok && s.email === 'me@example.org, you@example.org' && s.telegram.token && s.telegram.chat === '555' && s.telegram.hint === '…' + TOKEN.slice(-4));
assert.ok(!JSON.stringify(s).includes(TOKEN) && !JSON.stringify(post({ action: 'settings', key: K })).includes(TOKEN), 'the token is never returned');

// a new request now goes to both channels; plain text only
mails.length = 0; calls.length = 0;
assert.ok(post({ action: 'submit', name: 'Anna\nBcc: evil@example.com', contact: '@anna_k', message: '<b>Hello</b>' }).ok);
assert.strictEqual(mails.length, 1); assert.strictEqual(mails[0].to, 'me@example.org,you@example.org'); assert.ok(!/[\r\n]/.test(mails[0].subject), 'no line breaks in the subject');
assert.strictEqual(calls.length, 1); const sent = JSON.parse(calls[0].o.payload);
assert.ok(calls[0].url.endsWith('/sendMessage') && sent.chat_id === '555' && sent.text.includes('<b>Hello</b>') && !('parse_mode' in sent), 'Telegram text is sent as plain text');

// a failing Telegram never loses the request; the panel is told why
telegram = 403; const before = rows.length;
assert.ok(post({ action: 'submit', name: 'B', contact: 'b@example.com', message: '' }).ok && rows.length === before + 1);
assert.strictEqual(post({ action: 'settings', key: K }).problems.telegram, 'tgblocked');
telegram = 200;
let t = post({ action: 'test_notify', key: K });
assert.ok(t.ok && t.email === 'ok' && t.telegram === 'ok' && t.emailTo === 'me@example.org,you@example.org');
assert.strictEqual(post({ action: 'settings', key: K }).problems.telegram, '', 'a working test clears the problem');

// turning Telegram off removes the token and the chat
s = post({ action: 'save_settings', key: K, tgToken: '', tgChat: '' });
assert.ok(s.ok && !s.telegram.token && s.telegram.chat === '' && s.email === 'me@example.org, you@example.org');
// v3 (inbox-diagnostics-v1): diagnostics, pause, soft lock, readable errors, a log without personal data
let dg = post({ action: 'diagnose', key: K });
assert.ok(dg.ok && dg.version === 4 && dg.enabled === true && dg.steps.length >= 7, 'diagnose answers: ' + JSON.stringify(dg).slice(0, 300));
assert.ok(dg.steps.every(x => x.ok), 'every step passes with healthy services: ' + JSON.stringify(dg.steps.filter(x => !x.ok)));
assert.ok(dg.steps.some(x => x.name === 'mail' && /99/.test(x.detail)), 'the mail quota is shown');
assert.strictEqual(post({ action: 'diagnose', key: 'wrong-key-1234' }).error, 'key', 'diagnose needs the password');

// pause: nothing is stored while paused; resuming works
let n0 = rows.length;
assert.strictEqual(post({ action: 'set_enabled', key: K, enabled: false }).enabled, false);
assert.strictEqual(post({ action: 'settings', key: K }).enabled, false);
assert.strictEqual(post({ action: 'submit', name: 'Paused', contact: 'p@example.com', message: '' }).error, 'off');
assert.strictEqual(rows.length, n0, 'a paused inbox stores nothing');
assert.strictEqual(post({ action: 'set_enabled', key: K, enabled: true }).enabled, true);
assert.ok(post({ action: 'submit', name: 'Resumed', contact: 'r@example.com', message: '' }).ok && rows.length === n0 + 1);

// a busy lock never loses a visitor's request, but does not let an edit through
lockOk = false; n0 = rows.length;
assert.ok(post({ action: 'submit', name: 'Busy', contact: 'busy@example.com', message: '' }).ok && rows.length === n0 + 1, 'the visitor request is still stored');
assert.strictEqual(post({ action: 'delete', key: K, id: 'abcdef12' }).error, 'locked');
assert.strictEqual(rows.length, n0 + 1, 'a refused edit changes nothing');
lockOk = true;

// an error inside the script comes back as a readable reason, and a token never leaks into it
breakSheet = 'boom https://api.telegram.org/bot' + TOKEN + '/x';
const broken = post({ action: 'list', key: K });
assert.strictEqual(broken.error, 'server');
assert.ok(/boom/.test(broken.detail) && !broken.detail.includes(TOKEN) && broken.step === 'list', 'detail: ' + broken.detail);
breakSheet = null;
assert.ok(post({ action: 'list', key: K }).ok, 'works again once the cause is gone');

// the log says what happened, without names, contacts, the password or the token
const lg = post({ action: 'log', key: K }), lgText = JSON.stringify(lg.items);
assert.ok(lg.ok && lg.items.length > 5 && /boom/.test(lgText) && /submit/.test(lgText) && /блокировка/.test(lgText), 'the log tells what happened');
for (const secret of ['Anna', 'Visitor', 'Busy', 'v@example.com', 'b@example.com', 'busy@example.com', 'p@example.com', TOKEN, K]) assert.ok(!lgText.includes(secret), 'the log never holds ' + secret);
assert.ok(post({ action: 'clear_log', key: K }).ok && post({ action: 'log', key: K }).items.length === 0, 'the log can be cleared');
assert.strictEqual(post({ action: 'log', key: 'wrong-key-1234' }).error, 'key', 'the log needs the password');
console.log('notify script ok');
"""


def check_notify_script(script):
    """The Google script: settings, Telegram and email, with stand-in Google services (needs Node.js)."""
    node = shutil.which('node')
    if not node:
        return
    with tempfile.TemporaryDirectory() as folder:
        (Path(folder) / 'inbox.js').write_text(script, encoding='utf-8')
        (Path(folder) / 'check.js').write_text(NOTIFY_SCRIPT_CHECK, encoding='utf-8')
        result = subprocess.run([node, str(Path(folder) / 'check.js'), str(Path(folder) / 'inbox.js')], capture_output=True, text=True)
        assert result.returncode == 0 and 'notify script ok' in result.stdout, f'notify script check failed: {(result.stderr or result.stdout)[:700]}'


# inbox-diagnostics-v1
INBOX_TOOLS_CHECK = r'''
// The dashboard's connection tools, without a browser: a stand-in localStorage and fetch.
const store = {};
globalThis.localStorage = { getItem: k => (k in store ? store[k] : null), setItem: (k, v) => { store[k] = String(v); }, removeItem: k => { delete store[k]; } };
const d = require(process.argv[2]), assert = require('assert');
const ID = 'AKfycb' + 'x'.repeat(30), URL_ = 'https://script.google.com/macros/s/' + ID + '/exec', TOKEN = '123456789:' + 'A'.repeat(35), PW = 'pw-1234567890123';
let answer = { ok: true }, calls = [], hang = false, html = false;
globalThis.fetch = (url, o) => {
  calls.push(JSON.parse(o.body));
  if (hang) return new Promise((resolve, reject) => o.signal.addEventListener('abort', () => reject(new Error('aborted'))));
  return Promise.resolve({ status: 200, json: async () => { if (html) throw new Error('not json'); return answer; } });
};
d.S.site.inbox_endpoint = URL_; store['si-admin-inbox-key'] = PW;
(async () => {
  await d.inboxCall('list');
  assert.strictEqual(d.logRead().length, 1);
  assert.ok(d.logRead()[0].ok && d.logRead()[0].action === 'list');
  assert.strictEqual(calls[0].key, PW, 'the password is sent to the script');
  assert.ok(!store['si-admin-inbox-log'].includes(PW), 'the password is never written to the log');

  answer = { ok: false, error: 'server', detail: 'boom ' + TOKEN };                       // a readable reason, no token
  let err = await d.inboxCall('list').then(() => null, e => e);
  assert.ok(err && err.code === 'server' && /boom/.test(err.message) && /Проверить подключение/.test(err.message) && !err.message.includes(TOKEN));
  assert.ok(/ошибка server/.test(d.logText()) && !d.logText().includes(TOKEN) && !d.logText().includes(PW));

  html = true; err = await d.inboxCall('list').then(() => null, e => e); html = false;       // Google sent a sign-in page
  assert.strictEqual(err.code, 'format');

  hang = true; d.INBOX_LIMITS.timeout = 40;                                                  // Google never answers
  err = await d.inboxCall('list').then(() => null, e => e); hang = false;
  assert.strictEqual(err.code, 'timeout');

  answer = { ok: true, version: 3, enabled: false, steps: [{ name: 'lock', ok: true, ms: 3, detail: '' }, { name: 'sheet', ok: false, ms: 12, detail: 'нет листа' }] };
  const j = await d.inboxDiagnose(), lines = d.diagText(j);
  assert.strictEqual(d.S.req.enabled, false);
  assert.ok(lines[0].startsWith('✓') && lines[1].startsWith('✗') && /нет листа/.test(lines[1]));
  answer = { ok: true, enabled: true };
  assert.strictEqual(await d.inboxToggle(true), true);
  assert.deepStrictEqual([calls[calls.length - 1].action, calls[calls.length - 1].enabled], ['set_enabled', true]);

  for (let i = 0; i < 80; i++) d.logAdd('x', true, 'ok', 1, '');                             // the panel log stays short
  assert.strictEqual(d.logRead().length, 60);
  assert.ok(/Журнал скрипта/.test(d.logText([{ t: '2026-11-19T10:00:00.000Z', level: 'error', step: 'list', msg: 'boom' }])));

  store['si-admin-inbox-gen'] = PW;                                                          // unlink: the site forgets the script, the password stays
  d.inboxDisconnect();
  assert.strictEqual(d.S.site.inbox_endpoint, '');
  assert.ok(!('si-admin-inbox-key' in store) && store['si-admin-inbox-gen'] === PW);
  assert.ok(d.S.req.loaded === false && d.S.req.enabled === null);
  d.S.site.inbox_endpoint = URL_; store['si-admin-inbox-key'] = PW;                          // start over: the generated password and the log go too
  d.inboxReset();
  assert.ok(!('si-admin-inbox-gen' in store) && !('si-admin-inbox-log' in store) && d.S.site.inbox_endpoint === '');
  console.log('inbox tools ok');
})().catch(e => { console.error(e); process.exit(1); });
'''
def check_inbox(builder, destination):
    """The requests inbox: script file, dashboard tab, form wiring."""
    script = (destination / 'admin/inbox-script.txt').read_text(encoding='utf-8')
    for needle in ('function doPost', 'ADMIN_KEY', "'submit'", 'LockService', 'setNumberFormat', 'SCRIPT_VERSION', 'PropertiesService', 'api.telegram.org',
                   "'save_settings'", "'tg_find'", "'test_notify'", "'diagnose'", "'set_enabled'", "'clear_log'", 'tryLock', 'LOG_SHEET', 'errText_'):
        assert needle in script, f'inbox script lacks {needle}'
    admin = (destination / 'admin/index.html').read_text(encoding='utf-8')
    for needle in ('panelRequests', 'inboxCall', 'inbox-script.txt', 'csvOf', 'panelPhotos', 'panelNotify', 'notifySave', 'notifyLoad', 'notifyFlagChanged', 'genPassword', 'scriptWithPassword', 'inboxUrlFrom', 'requestsTools', 'inboxDiagnose', 'inboxDisconnect', 'inboxReset', 'logText', 'inbox-diagnostics-v1'):
        assert needle in admin, f'dashboard lacks {needle}'
    home = (destination / 'index.html').read_text(encoding='utf-8')
    assert "action:'submit'" in home and 'Promise.allSettled' in home, 'the form must also write to the inbox'
    assert 'api.telegram.org' not in home and 'tg_token' not in home, 'the Telegram bot token never reaches the public site'
    check_notify_script(script)
    node = shutil.which('node')
    if node:
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / 'inbox.js'
            target.write_text(script, encoding='utf-8')
            result = subprocess.run([node, '--check', str(target)], capture_output=True, text=True)
            assert result.returncode == 0, f'inbox script syntax error: {result.stderr[:400]}'
    assert builder.inbox_endpoint({'inbox_endpoint': 'https://script.google.com/macros/s/AKfy_1-x/exec'}).endswith('/exec')
    assert builder.inbox_endpoint_quiet({'inbox_endpoint': 'https://evil.example/macros/s/x/exec'}) == ''
    assert builder.inbox_endpoint_quiet({'inbox_endpoint': 'http://script.google.com/macros/s/x/exec'}) == ''
    if node:
        panel_script = [s for s in re.findall(r'<script>(.*?)</script>', admin, re.S) if len(s) > 400][-1]
        with tempfile.TemporaryDirectory() as folder:
            module = Path(folder) / 'panel.js'
            module.write_text(panel_script, encoding='utf-8')
            check = Path(folder) / 'urls.js'
            check.write_text(r"""
const d = require(process.argv[2]), assert = require('assert');
const ID = 'AKfycb' + 'x'.repeat(30), good = 'https://script.google.com/macros/s/' + ID + '/exec', pick = d.inboxUrlFrom;
assert.strictEqual(pick(good).url, good);
assert.strictEqual(pick('  ' + good + ' \n').url, good, 'spaces around the address');
assert.strictEqual(pick('"' + good + '"').url, good, 'quotes around the address');
assert.strictEqual(pick('https://script.google.com/macros/u/1/s/' + ID + '/exec').url, good, 'several Google accounts in the browser');
assert.strictEqual(pick(good + '?x=1').url, good);
assert.strictEqual(pick('https://script.google.com/a/macros/example.com/s/' + ID + '/exec').url, 'https://script.google.com/a/macros/example.com/s/' + ID + '/exec', 'Google Workspace address');
const byId = pick(ID); assert.strictEqual(byId.url, good); assert.ok(byId.fixed, 'the deployment id is turned into the address');
assert.ok(/таблиц/.test(pick('https://docs.google.com/spreadsheets/d/1FX_abc/edit?usp=sharing').error), 'a spreadsheet address is named as such');
assert.ok(/тестов/.test(pick('https://script.google.com/macros/s/' + ID + '/dev').error), 'a /dev address is named as a test address');
assert.ok(/редактор/.test(pick('https://script.google.com/home/projects/1abcDEF/edit').error), 'an editor address is named as such');
assert.ok(pick('').error && pick('привет').error && pick('https://evil.example/macros/s/' + ID + '/exec').error, 'anything else is refused');
""", encoding='utf-8')
            result = subprocess.run([node, str(check), str(module)], capture_output=True, text=True)
            assert result.returncode == 0, f'inboxUrlFrom: {result.stderr[:600]}'
            tools = Path(folder) / 'tools.js'   # inbox-diagnostics-v1
            tools.write_text(INBOX_TOOLS_CHECK, encoding='utf-8')
            result = subprocess.run([node, str(tools), str(module)], capture_output=True, text=True)
            assert result.returncode == 0 and 'inbox tools ok' in result.stdout, f'inbox tools: {(result.stderr or result.stdout)[:800]}'


def check_page_polish(destination):
    """Guards for the small fixes: <base> before the font links, a header that fits narrow phones, a current year, no dead CSS."""
    import datetime
    privacy = (destination / 'privacy/index.html').read_text(encoding='utf-8')
    assert privacy.index('<base ') < privacy.index('assets/fonts/'), 'the <base> tag must precede the font links, or the fonts 404 on inner pages'
    articles_css = (destination / 'assets/articles.css').read_text(encoding='utf-8')
    for rule in ('text-overflow:ellipsis', 'white-space:nowrap', '@media (max-width:420px)'):
        assert rule in articles_css, f'the article header keeps to one line on narrow phones ({rule})'
    home = (destination / 'index.html').read_text(encoding='utf-8')
    assert f'<span id="year">{datetime.date.today().year}</span>' in home, 'the footer year is filled in at build time'
    assert '.blog-empty' not in home and (destination / 'assets/site.css').read_text(encoding='utf-8').count('.brand-name {') == 1, 'no dead or repeated CSS'


def write_post(work, lang, body, name='published'):
    metadata = {'title': f'Example {lang}', 'slug': 'sample', 'lang': lang, 'published': True, 'date': '2026-10-13',
                'category': 'Sport', 'summary': f'Summary {lang}', 'cover': 'media/test-cover.webp'}
    (work / 'content/posts' / f'{name}-{lang}.md').write_text('---\n' + yaml.safe_dump(metadata, allow_unicode=True) + '---\n' + body, encoding='utf-8')


def build_fixture(builder, mutate, posts):
    """Build a throw-away copy of the project and return its output directory (kept alive by the caller)."""
    temporary = tempfile.TemporaryDirectory(prefix='site-build-test-')
    work = Path(temporary.name)
    shutil.copytree(ROOT / 'templates', work / 'templates')
    shutil.copytree(ROOT / 'content', work / 'content')
    shutil.copytree(ROOT / 'admin', work / 'admin')
    shutil.copytree(ROOT / 'fonts', work / 'fonts')
    shutil.copytree(ROOT / 'brand', work / 'brand')
    shutil.copy(ROOT / '.pages.yml', work / '.pages.yml')
    (work / 'media').mkdir()
    (work / 'media/test-cover.webp').write_bytes(b'fake image bytes')
    (work / 'content/posts').mkdir(exist_ok=True)
    site = json.loads((work / 'content/site.json').read_text(encoding='utf-8'))
    site['public_url'] = ''   # the owner's own domain must never change what the checks expect
    mutate(work, site)
    (work / 'content/site.json').write_text(json.dumps(site, ensure_ascii=False), encoding='utf-8')
    for path in (work / 'content/posts').glob('*.md'):
        path.unlink()
    if posts:
        for lang in LANGS:
            write_post(work, lang, '\n# Testing heading\n\nRich **text** with [link](https://example.org).\n\n<script>alert(1)</script>\n')
    previous = os.environ.get('GITHUB_REPOSITORY')
    os.environ['GITHUB_REPOSITORY'] = 'demo/athlete-support'
    builder.ROOT, builder.OUT = work, work / '_site'
    try:
        builder.main()
    finally:
        if previous is None:
            del os.environ['GITHUB_REPOSITORY']
        else:
            os.environ['GITHUB_REPOSITORY'] = previous
    return temporary, work


def sample_sections(builder):
    """A fixed page for the checks: they never depend on what the owner has typed into the real content/sections.json."""
    def text(body, heading='', look='plain', note=''):
        return {'type': 'text', 'heading': heading, 'body': body, 'note': note, 'look': look}

    def photos(s1, s2='', place='inline', caption='', alt=''):
        return {'type': 'photos', 's1': s1, 's2': s2, 's3': '', 'place': place, 'caption': caption, 'alt': alt}
    themes = builder.default_block('themes')
    themes.update({'title': 'Sample themes', 't1': 'Theme one', 'd1': 'Detail one', 'finalTitle': 'Sample closing', 'finalText': 'Closing text.'})
    return {'sections': [
        {'id': 'intro', 'type': 'text', 'title': 'Sample intro', 'layout': 'rail-right', 'blocks': [
            text('First paragraph.'), {'type': 'quote', 'text': 'A short quote.'},
            {'type': 'aside', 'text': 'Set\naside', 'look': 'panel', 'photo': '2'}]},
        {'id': 'sessions', 'type': 'text', 'title': 'Sample sessions', 'layout': 'rail-left', 'blocks': [
            photos('3', place='side', alt='Side photo'), text('Lead text.', look='lead'), text('Body text.', 'Sub heading'),
            text('Panel body.', 'Panel heading', 'panel', 'Small note'), themes]},
        {'id': 'change', 'type': 'text', 'title': 'Sample change', 'layout': 'rail-left', 'blocks': [
            {'type': 'aside', 'text': 'Quiet\nphrase', 'look': 'quiet', 'photo': ''}, text('Scene text.', 'Scene heading')]},
        {'id': 'about', 'type': 'text', 'title': 'Sample story', 'layout': 'centered', 'blocks': [
            text('Story lead.', look='lead'), text('Part one A.\n\nPart one B.', look='dropcap'),
            {'type': 'quote', 'text': 'A long highlighted phrase that is clearly longer than seventy characters; it has the same size as a short one.'},
            photos('4', '5', caption='From the FIFA archive', alt='Archive photographs'), text('Part two.'), photos('6', '7', alt='Recent photographs'),
            text('Closing line.', look='finale')]},
        {'id': 'contact', 'type': 'contact'}, {'id': 'qa', 'type': 'qa'}]}


def section_html(home, sid):
    return re.search(r'<section class="band[^"]*" id="' + sid + r'".*?</section>', home, re.S).group(0)


def check_sections(builder):
    """Sections and blocks: order and numbers, the story layout, side columns, photos on the live site, reordering and defensive loading."""
    def with_sections(data, **site_extra):
        def mutate(work, site):
            site.update(site_extra)
            (work / 'content/sections.json').write_text(json.dumps(data, ensure_ascii=False), encoding='utf-8')
        return mutate

    # preview: every numbered photo place is drawn, the story has its two photo pairs
    temporary, work = build_fixture(builder, with_sections(sample_sections(builder), portrait='media/test-cover.webp', quote_photo='', eyes_photo='', story_photo_1='', story_photo_2='', story_photo_3='', story_photo_4='', publish_ready=False), posts=False)
    with temporary:
        home = (work / '_site/index.html').read_text(encoding='utf-8')
        ids = re.findall(r'<section class="band[^"]*" id="(\w+)"', home)
        assert ids == ['hero', 'intro', 'sessions', 'change', 'about', 'contact', 'qa'], ids
        assert re.findall(r'data-sec="(\d+)"', home) == ['1', '2', '3', '4', '5', '6'], 'sections are numbered in page order'
        for index, tone in enumerate(('sand', 'teal', 'dune', 'deep', 'sand', 'teal'), 0):
            assert re.search(r'<section class="band band-' + tone + r'[^"]*" id="\w+"[^>]*data-sec="' + str(index + 1) + '"', home), f'section {index + 1} should be {tone}'
        assert sorted({int(n) for n in re.findall(r'data-slot="(\d+)"', home)}) == list(range(1, 8)), 'before launch every numbered place is drawn'
        about = section_html(home, 'about')
        assert re.findall(r'<(?:div|blockquote) class="b (b-[a-z]+)', about) == ['b-lead', 'b-text', 'b-quote', 'b-photos', 'b-text', 'b-photos', 'b-finale'], 'story: lead, part one, phrase, archive photos, part two, recent photos, closing line'
        assert about.count('<figure class="photo frame">') == 4 and 'From the FIFA archive' in about and 'class="b-cap"' in about
        assert 'b-dropcap' in about and about.count('<p>Part one') == 2, 'a text block splits paragraphs at blank lines'
        assert 'pull-long' not in about, 'typography-v1: a quotation has one size, long or short'
        assert 'sec-centered' in about and 'sec-grid' not in about and 'data-blk="4.4"' in about, 'blocks carry their number'
        intro, sessions, change = section_html(home, 'intro'), section_html(home, 'sessions'), section_html(home, 'change')
        assert 'sec-rail-right' in intro and intro.index('class="blocks"') < intro.index('class="rail"'), 'rail on the right'
        assert 'sec-rail-left' in sessions and sessions.index('class="rail"') < sessions.index('class="blocks"'), 'rail on the left'
        assert 'quote-panel' in intro and 'class="photo quote-bg"' in intro and 'b-quote pull"' in intro, 'statement set aside and quote in the text are two different things'
        assert 'aside-quiet' in change and 'aside-hand' not in home and 'finale-hand' not in home and 'data-write' not in home and 'quote-stroke' not in home and 'data-finale' not in home, 'statements are still: no typing, no drawn line, no reveal'
        assert 'theme-grid' in sessions and sessions.index('class="b b-themes themes"') > sessions.index('class="blocks"'), 'themes take the full width after the columns'
        assert 'b-panel' in sessions and 'Small note' in sessions and 'b-lead' in sessions
        assert 'class="mm"' not in home and 'mm1' not in home, 'the butterfly stays removed'

    # live site: empty photo places disappear, a missing side photo leaves one column
    temporary, work = build_fixture(builder, with_sections(sample_sections(builder), portrait='media/test-cover.webp', story_photo_2='media/test-cover.webp', quote_photo='', eyes_photo='', story_photo_1='', story_photo_3='', story_photo_4='', publish_ready=True), posts=False)
    with temporary:
        home = (work / '_site/index.html').read_text(encoding='utf-8')
        sessions, about = section_html(home, 'sessions'), section_html(home, 'about')
        assert '<img data-slot="3"' not in home and '<img data-slot="6"' not in home and '<img data-slot="2"' not in home, 'live: places without a photograph are left out'
        assert 'sec-column' in sessions and 'class="rail"' not in sessions, 'no side photo: one column'
        assert about.count('class="b b-photos') == 1 and 'b-photos n1' in about and '<img data-slot="5"' in about and '<img data-slot="4"' not in about
        assert 'class="photo quote-bg"' not in home and 'class="b b-aside quote-panel"' in home, 'the statement stays, only its empty photograph goes'
        assert home.count('src="media/test-cover.webp"') == 2, 'hero and photo 5 only'
        assert '<footer class="site-footer after-teal"' in home, 'the footer follows the tone of the last section'

    # reordering, hostile and broken content
    broken = {'sections': [
        {'id': 'qa', 'type': 'qa'},
        {'id': 'about', 'type': 'text', 'title': '</script><b>x</b>', 'layout': 'nonsense', 'blocks': [
            {'type': 'text', 'heading': '', 'body': 'Fine <i>text</i>', 'note': '', 'look': 'nonsense'}, {'type': 'unknown', 'text': 'skipped'}, 'not a block',
            {'type': 'photos', 's1': '99', 's2': '', 's3': '', 'place': 'inline', 'caption': '', 'alt': ''}]},
        {'id': 'contact', 'type': 'contact'},
        {'id': 'intro', 'type': 'text', 'title': 'Last', 'layout': 'column', 'blocks': []}]}
    temporary, work = build_fixture(builder, with_sections(broken), posts=False)
    with temporary:
        home = (work / '_site/index.html').read_text(encoding='utf-8')
        assert re.findall(r'<section class="band[^"]*" id="(\w+)"', home) == ['hero', 'qa', 'about', 'contact', 'intro'], 'the page follows the order of the list'
        for index, tone in enumerate(('sand', 'teal', 'dune', 'deep')):
            assert f'band-{tone}' in re.findall(r'<section class="band[^"]*" id="\w+"[^>]*data-sec="' + str(index + 1) + '"', home)[0], 'tones follow the position, not the content'
        assert '<footer class="site-footer after-deep"' in home
        assert '</script><b>x</b>' not in home and '&lt;/script&gt;' in home and '<i>text</i>' not in home and 'skipped' not in home
        assert 'sec-column' in section_html(home, 'about'), 'an unknown layout falls back'
        assert 'data-slot="99"' not in home

    def without_fixed(work, site):
        (work / 'content/sections.json').write_text(json.dumps({'sections': [{'id': 'intro', 'type': 'text', 'title': 'Only', 'layout': 'column', 'blocks': []}]}), encoding='utf-8')
    temporary, work = build_fixture(builder, without_fixed, posts=False)
    with temporary:
        home = (work / '_site/index.html').read_text(encoding='utf-8')
        assert re.findall(r'<section class="band[^"]*" id="(\w+)"', home) == ['hero', 'intro', 'contact', 'qa'], 'the form and the questions come back if the list lost them'


def check_text_system(builder):
    """Three kinds of text defined once; statements are still; no rules in the running text; an empty section is not drawn."""
    data = {'sections': [
        {'id': 'one', 'type': 'text', 'title': 'One', 'layout': 'column', 'blocks': [
            {'type': 'text', 'heading': 'A heading', 'body': 'Body.', 'note': '', 'look': 'plain'},
            {'type': 'quote', 'text': 'Quote.', 'size': 'auto'},
            {'type': 'aside', 'text': 'Quiet statement', 'look': 'quiet', 'photo': ''}]},
        {'id': 'empty-one', 'type': 'text', 'title': '', 'layout': 'column', 'blocks': [{'type': 'text', 'heading': '', 'body': '', 'note': '', 'look': 'plain'}]},
        {'id': 'two', 'type': 'text', 'title': 'Two', 'layout': 'column', 'blocks': [{'type': 'aside', 'text': 'Written by hand', 'look': 'hand', 'photo': ''}]},
        {'id': 'contact', 'type': 'contact'}, {'id': 'qa', 'type': 'qa'}]}

    def mutate(work, site):
        (work / 'content/sections.json').write_text(json.dumps(data, ensure_ascii=False), encoding='utf-8')
    temporary, work = build_fixture(builder, mutate, posts=False)
    with temporary:
        home = (work / '_site/index.html').read_text(encoding='utf-8')
        css = (work / '_site/assets/site.css').read_text(encoding='utf-8')
        assert re.findall(r'<section class="band[^"]*" id="([\w-]+)"', home) == ['hero', 'one', 'two', 'contact', 'qa'], 'a section with nothing in it is not drawn'
        assert re.findall(r'data-sec="(\d+)"', home) == ['1', '3', '4', '5'], 'numbers still count the hidden empty section, so they match the dashboard'
        assert 'class="b b-aside aside-quiet"' in home and '<p class="statement">Quiet statement</p>' in home
        assert 'data-write' not in home and 'quote-stroke' not in home and 'data-finale' not in home, 'nothing is typed, drawn or revealed'
        assert 'data-fade' not in re.search(r'<blockquote class="b b-quote[^>]*>', home).group(0), 'a quotation is visible at once'
        rule = lambda selector: re.search(re.escape(selector) + r' \{([^}]*)\}', css).group(1)
        for selector in ('.finale p', '.hero-q2', '.sec-centered .b-lead'):
            assert 'italic' not in rule(selector), f'{selector}: no italics (only the highlighted quotations are Lora italic)'
        assert 'border' not in rule('.pull') and 'border' not in rule('.b-text.has-h') and 'border' not in rule('.themes'), 'no rules around quotations, subheadings or the list of themes'
        assert 'border-left' not in rule('.theme'), 'the themes are not cards'
        root = re.search(r':root \{([^}]*)\}', css).group(1)
        for token in ('--type-body', '--type-quote', '--type-lead', '--type-small'):
            assert token in root, f'text style {token} is defined centrally'
        assert 'var(--type-quote)' in rule('.pull') and 'var(--type-quote)' in rule('.statement') and 'var(--type-quote)' in rule('.quote-text'), 'quotations and statements: one style'
    assert builder.default_block('aside')['look'] == 'quiet', 'a new statement is the quiet one'


def check_photo_tools(builder):
    """Compositions, crops, library files, the optional larger view; the dashboard has the library, picker and crop tools."""
    def photos(**kw):
        block = {'type': 'photos', 's1': '', 's2': '', 's3': '', 'place': 'inline', 'caption': '', 'alt': 'Alt', 'f1': '', 'f2': '', 'f3': '', 'comp': 'auto', 'zoom': ''}
        block.update(kw)
        return block
    cover = 'media/test-cover.webp'
    data = {'sections': [
        {'id': 'one', 'type': 'text', 'title': 'One', 'layout': 'column', 'blocks': [
            photos(s1=cover, s2=cover, comp='lead-small', f1='30.5,40,1.5', f2='200,5,9', zoom='yes'),
            photos(s1=cover, s2=cover, comp='single'),
            photos(s1='media/does-not-exist.webp'),
            photos(s1=cover, s2=cover, s3=cover, comp='trio'),
            photos(s1=cover, comp='wide', f1='50,30,1')]},
        {'id': 'contact', 'type': 'contact'}, {'id': 'qa', 'type': 'qa'}]}

    def mutate(work, site):
        site.update({'portrait': cover, 'publish_ready': True})
        (work / 'content/sections.json').write_text(json.dumps(data, ensure_ascii=False), encoding='utf-8')
    temporary, work = build_fixture(builder, mutate, posts=False)
    with temporary:
        home = (work / '_site/index.html').read_text(encoding='utf-8')
        css = (work / '_site/assets/site.css').read_text(encoding='utf-8')
        blocks = re.findall(r'<div class="b b-photos[^>]*>(?:<figure.*?</figure>)+(?:<p class="b-cap">.*?</p>)?</div>', home, re.S)
        assert len(blocks) == 4, 'the block whose file is missing is left out, the others stay'
        lead, single, trio, wide = blocks
        assert 'data-comp="lead-small"' in lead and 'data-lightbox' in lead and 'data-lightbox' not in single
        assert 'style="--ar:4/5;--ar-m:4/5"' in lead and 'style="--ar:1/1;--ar-m:1/1"' in lead, 'every frame has its own shape'
        assert 'object-position:30.5% 40%;transform:scale(1.5);transform-origin:30.5% 40%' in lead, 'the crop is set on the photograph'
        assert lead.count('transform') == 2 and 'scale(9)' not in lead, 'an impossible crop is ignored'
        assert 'data-slot' not in lead, 'a library file is not a numbered place'
        assert single.count('<figure') == 1 and 'data-comp="single"' in single, 'a single frame shows one photograph even if more are chosen'
        assert trio.count('<figure') == 3 and 'data-comp="trio"' in trio
        assert 'style="--ar:16/9;--ar-m:4/3"' in wide and 'transform' not in wide, 'zoom 1 needs no transform'
        for needle in ('.b-photos[data-comp="lead-small"]', '.zoom-btn', '#lightbox', 'photo-tools-v1'):
            assert needle in css, f'site style lacks {needle}'
        assert 'lightbox' in home and 'showModal' in home
    schema = builder.page_schema()
    assert set(schema['frames']) == {name for name, _ in builder.COMPS} and schema['comps'][0][0] == 'auto'
    assert all(len(frames) >= 1 and all(len(f) == 3 for f in frames) for frames in schema['frames'].values())
    assert builder.clean_crop('10,20,1.5') == '10,20,1.5' and builder.clean_crop('101,0,1') == '' and builder.clean_crop('5,5,0.5') == '' and builder.clean_crop('x') == ''


def check_story_and_closing(builder):
    """The closing statement is a quiet narrow column; compositions get room around them."""
    data = {'sections': [
        {'id': 'one', 'type': 'text', 'title': 'One', 'layout': 'centered', 'blocks': [
            {'type': 'text', 'heading': '', 'body': 'Body.', 'note': '', 'look': 'plain'},
            {'type': 'aside', 'text': 'The last thought', 'look': 'closing', 'photo': ''}]},
        {'id': 'contact', 'type': 'contact'}, {'id': 'qa', 'type': 'qa'}]}

    def mutate(work, site):
        (work / 'content/sections.json').write_text(json.dumps(data, ensure_ascii=False), encoding='utf-8')
    temporary, work = build_fixture(builder, mutate, posts=False)
    with temporary:
        home = (work / '_site/index.html').read_text(encoding='utf-8')
        css = (work / '_site/assets/site.css').read_text(encoding='utf-8')
        assert '<div class="b b-aside aside-closing"' in home and '<p class="statement">The last thought</p>' in home
        assert 'data-write' not in home and 'data-fade' not in re.search(r'<div class="b b-aside aside-closing"[^>]*>', home).group(0), 'the ending is visible at once'
        rule = re.search(r'\.aside-closing \.statement \{([^}]*)\}', css).group(1)
        assert 'italic' not in rule and 'background' not in rule and 'border' not in rule, 'the ending is typography and space only'
        assert 'about-story-v1' in css
    assert dict(builder.ASIDE_LOOKS).get('closing'), 'the dashboard offers the closing statement'


def check_owner_feedback(builder):
    """Feedback of November 2026: quotes and signatures, plates, seventh theme, wide photo, first-screen photo, privacy dialog, editable Q&A."""
    css = (ROOT / 'templates/index.html').read_text(encoding='utf-8')
    pull = re.search(r'\.pull \{([^}]*)\}', css).group(1)
    assert 'padding-left' not in pull and 'max-width:20em' not in pull, 'quotes: no indent on the left, full column width'
    assert '.sec:not(.sec-centered) .b-text:not(.b-dropcap) p { font:var(--type-read)' in css and '--type-read:' in css, 'one reading text for every section except the centered story, with or without subheadings'
    final = re.search(r'\.theme-final \{([^}]*)\}', css).group(1)
    assert 'text-align:left' in final and 'center' not in final, 'seventh theme: icon and text are left-aligned like the others'
    assert re.search(r'\.theme\.theme-final \{[^}]*margin-inline:auto', css), 'seventh theme: the block itself stays in the middle'
    for needle in ('.theme-final', '.b-band', '.pp-dialog', '.q-by', '[data-tint="sand"]', '.hero-nav', '.hero[data-phone="top"]'):
        assert needle in css, f'css for {needle}'
    assert builder.split_signature('Text\n— Name, Book') == ('Text', ['— Name, Book']) and builder.split_signature('— only a dash')[1] == [], 'signature: the lines that start with a dash after the text'
    cover = 'media/test-cover.webp'
    sections = {'sections': [{'id': 'one', 'type': 'text', 'title': 'One', 'layout': 'column', 'blocks': [
        {'type': 'text', 'heading': 'Heading', 'body': 'With heading.', 'note': '', 'look': 'plain'},
        {'type': 'text', 'heading': '', 'body': 'Without heading.', 'note': '', 'look': 'plain'},
        {'type': 'quote', 'text': 'Quote text\n— Someone, Somewhere'},
        {'type': 'aside', 'text': 'Panel text\n— Rick Rubin, The Creative Act', 'look': 'panel', 'photo': '', 'tint': 'sand'},
        {'type': 'aside', 'text': 'Quiet one', 'look': 'quiet', 'photo': '', 'tint': 'auto'},
        {'type': 'aside', 'text': 'Photo panel', 'look': 'panel', 'photo': cover, 'tint': 'sand', 'pos': 'top', 'ink': 'dark'},
        {'type': 'themes', 'heading': '', 'intro': '', 'finalTitle': 'Seventh', 'finalText': 'Close by.', 'finalPos': 'before', 't1': 'Theme one', 'd1': 'Detail one'},
        {'type': 'band', 'photo': cover, 'crop': '40,20,1.5', 'height': 'tall', 'blur': 'soft', 'alt': ''},
        {'type': 'band', 'photo': '', 'crop': '', 'height': 'medium', 'blur': 'none', 'alt': ''},
    ]}, {'id': 'contact', 'type': 'contact'}, {'id': 'qa', 'type': 'qa'}]}

    def mutate(work, site):
        (work / 'content/sections.json').write_text(json.dumps(sections, ensure_ascii=False), encoding='utf-8')
        site.update({'portrait': cover, 'publish_ready': True, 'portrait_crop': '30,40,1.4', 'portrait_crop_m': '20,10,1',
                     'hero_phone': 'top'})
        data = json.loads((work / 'content/home_en.json').read_text(encoding='utf-8'))
        data['contact']['formNote'] = 'Please read the [Privacy Policy] first.'
        (work / 'content/home_en.json').write_text(json.dumps(data, ensure_ascii=False), encoding='utf-8')
        (work / 'content/qa.json').unlink(missing_ok=True)
    temporary, work = build_fixture(builder, mutate, posts=False)
    with temporary:
        home = (work / '_site/index.html').read_text(encoding='utf-8')
    assert '<span class="q-by">— Someone, Somewhere</span>' in home and '<blockquote class="b b-quote pull"' in home, 'quote: signature on a smaller line of its own'
    panel = re.search(r'<div class="b b-aside quote-panel"[^>]*data-tint="sand"[^>]*>', home)
    assert panel and 'data-at' not in panel.group(0) and 'data-ink' not in panel.group(0) and '<span class="q-by">— Rick Rubin, The Creative Act</span>' in home, 'panel: tint and signature; no text position without a photo'
    assert 'data-face' not in home, 'typography-v1: no choice of font for a phrase'
    photo_panel = re.search(r'<div class="b b-aside quote-panel"[^>]*>(?=<figure)', home)
    assert photo_panel and 'data-tint' not in photo_panel.group(0), 'a panel with a photo does not take a tint'
    assert 'data-at="top"' in photo_panel.group(0) and 'data-ink="dark"' in photo_panel.group(0), 'a panel with a photo: where the text stands and its colour'
    assert home.index('class="theme theme-final"') < home.index('class="theme-grid"'), 'seventh theme can stand before the six'
    assert home.count('class="b b-band band-h-tall band-blur-soft"') == 1 and home.count('b-band band-h-medium') == 0, 'wide photo: shown with a photo, hidden without'
    assert 'transform:scale(1.5)' in home[home.index('b-band band-h-tall'):], 'wide photo: crop'
    assert re.search(r'<img[^>]*data-slot="1"[^>]*style="--hx:30%;--hy:40%;--hz:1.4;--mx:20%;--my:10%;--mz:1"', home), 'first-screen photo: crop for computer and phone'
    assert '<section class="band band-deep hero" id="hero" data-phone="top">' in home and 'data-font=' not in home and 'data-size=' not in home, 'first screen: only the phone layout is a choice'
    assert '<a href="privacy/" data-privacy>Privacy Policy</a>' in home and 'id="privacy-dialog"' in home and '<!--@@' not in home, 'form note link and privacy dialog'
    assert 'class="qa-group"' not in home, 'without content/qa.json no questions are shown and nothing breaks'
    admin = (ROOT / 'admin/index.html').read_text(encoding='utf-8')
    for needle in ('qaEditor', 'qaMoveItem', 'openHeroCrop', 'heroPhotoBox', 'content/qa.json', 'panelPrivacy', 'parsePrivacy', 'serializePrivacy', "['privacy', 'Политика']", 'content/privacy.md'):
        assert needle in admin, f'dashboard: {needle}'
    print('ok owner feedback')


# owner-controls-v1
OWNER_NODE_SCRIPT = r"""// owner-controls-v1: setup, переключатели «на почту» и «в таблицу», ничего не теряется
mails.length = 0; calls.length = 0;
assert.strictEqual(ctx.setup(), true, 'setup returns true after the test email');
assert.strictEqual(mails.length, 1, 'setup sends exactly one test email'); assert.strictEqual(mails[0].to, 'me@example.org,you@example.org');
let st = post({ action: 'settings', key: K });
assert.ok(st.version === 4 && st.sendEmail === true && st.saveSheet === true, 'both switches are on until the owner changes them');
assert.strictEqual(post({ action: 'save_settings', key: K, sendEmail: false, saveSheet: false }).error, 'nochannel', 'at least one way for a request must stay on');
assert.strictEqual(post({ action: 'settings', key: K }).sendEmail, true, 'a refused save writes nothing');
// email off, table on: the request is stored and no letter is sent
assert.ok(post({ action: 'save_settings', key: K, sendEmail: false }).ok);
mails.length = 0; let r0 = rows.length;
assert.ok(post({ action: 'submit', name: 'NoMail', contact: 'n@example.com', message: 'x' }).ok);
assert.ok(mails.length === 0 && rows.length === r0 + 1, 'email off: stored in the table, no letter');
// email on, table off: a letter goes out and the table stays as it was
assert.ok(post({ action: 'save_settings', key: K, sendEmail: true, saveSheet: false }).ok);
r0 = rows.length;
assert.ok(post({ action: 'submit', name: 'NoTable', contact: 'm@example.com', message: 'y' }).ok);
assert.ok(mails.length === 1 && rows.length === r0 && !mails[0].body.includes('Все заявки:') && /не записывалась/.test(mails[0].body), 'table off: a letter, nothing stored');
// nothing is lost even if the properties say "everything off" (a hand-edited script)
store.send_email = '0'; store.save_sheet = '0'; mails.length = 0; r0 = rows.length;
assert.ok(post({ action: 'submit', name: 'Safety', contact: 's@example.com', message: 'z' }).ok && rows.length === r0 + 1, 'with every way off, the table still takes the request');
delete store.send_email; delete store.save_sheet;
assert.ok(post({ action: 'save_settings', key: K, sendEmail: true, saveSheet: true }).ok);
// the values at the top of the code are the defaults while the panel has not changed anything
const baked = code.replace('var SEND_EMAIL = true;', 'var SEND_EMAIL = false;').replace('var NOTIFY_EMAIL = \'\';', 'var NOTIFY_EMAIL = \'baked@example.org\';');
assert.ok(baked !== code && baked.includes('SEND_EMAIL = false') && baked.includes('baked@example.org'));
console.log('owner controls script ok');
"""
OWNER_PANEL_SCRIPT = r"""
const store = {};
globalThis.localStorage = { getItem: k => (k in store ? store[k] : null), setItem: (k, v) => { store[k] = String(v); }, removeItem: k => { delete store[k]; } };
const d = require(process.argv[2]), assert = require('assert');
const raw = "var ADMIN_KEY = 'ЗАМЕНИТЕ-НА-ДЛИННЫЙ-ПАРОЛЬ';\nvar NOTIFY_EMAIL = '';\nvar SEND_EMAIL = true;\nvar SAVE_TO_SHEET = true;\n";
assert.strictEqual(d.scriptWithOptions(raw, {}), raw, 'no choices: the code stays as it is');
let o = d.scriptWithOptions(raw, { email: 'me@example.org', send: false, save: true });
assert.ok(o.includes("var NOTIFY_EMAIL = 'me@example.org';") && o.includes('var SEND_EMAIL = false;') && o.includes('var SAVE_TO_SHEET = true;'), 'the choices are written into the code');
assert.strictEqual(d.scriptWithOptions(raw, { email: "x';evil()//@a.co" }), raw, 'an address with quotes never reaches the code');
assert.strictEqual(d.scriptWithOptions(raw, { save: false }).includes('var SAVE_TO_SHEET = false;'), true);
// the choices are remembered in this browser and come back into every copy of the code
assert.deepStrictEqual(d.inboxOpts(), { email: '', send: true, save: true });
d.setInboxOpts({ email: 'me@example.org', send: false, save: true });
assert.deepStrictEqual(d.inboxOpts(), { email: 'me@example.org', send: false, save: true });
const full = d.scriptWithPassword(raw, 'abcdefghijklmnop1234');
assert.ok(full.includes("var ADMIN_KEY = 'abcdefghijklmnop1234';") && full.includes("NOTIFY_EMAIL = 'me@example.org'") && full.includes('SEND_EMAIL = false'), 'password and choices together');
// the switches of the site
d.S.site = { contact_form_enabled: true, free_cta_enabled: true, free_cta_email: '', email: '' }; d.S.orig.site = JSON.parse(JSON.stringify(d.S.site));
assert.strictEqual(d.controlsChanged(), false);
d.S.site.free_cta_enabled = false; assert.strictEqual(d.controlsChanged(), true);
d.S.orig.site = {}; d.S.site = { contact_form_enabled: true, free_cta_enabled: true, free_cta_email: '' };
assert.strictEqual(d.controlsChanged(), false, 'a missing key means "on": no phantom change');
d.S.site = { contact_form_enabled: false, free_cta_enabled: true, free_cta_email: '', email: '' };
assert.strictEqual(d.freeButtonOutcome().kind, 'bad', 'no email and no form: the button cannot work, and the panel says so');
d.S.site.free_cta_email = 'hi@example.org'; assert.ok(d.freeButtonOutcome().kind === 'ok' && /hi@example.org/.test(d.freeButtonOutcome().text));
d.S.site.free_cta_email = 'hi@'; assert.strictEqual(d.freeButtonOutcome().kind, 'bad', 'a mistyped address is named');
// what the privacy notice follows
d.S.notify.data = { version: 3, telegram: { token: false, chat: '' } };
assert.deepStrictEqual(d.privacyFlags(), { notify_telegram: false }, 'an old script does not report the new switches');
d.S.notify.data = { version: 4, sendEmail: false, saveSheet: true, telegram: { token: true, chat: '5' } };
assert.deepStrictEqual(d.privacyFlags(), { notify_telegram: true, inbox_sheet: true, inbox_email: false });
// a draft with every way switched off is refused; one way is enough
assert.ok(/хотя бы одно/.test(d.notifyProblem({ email: '', token: '', chat: '', send: false, save: false }, { telegram: { token: false } })));
assert.strictEqual(d.notifyProblem({ email: '', token: '', chat: '', send: true, save: false }, { telegram: { token: false } }), '');
console.log('owner controls panel ok');
"""


def check_owner_controls(builder):
    """The window "Write to me", the closing button, the links to them, the privacy notice and the dashboard's helpers (owner-controls-v1)."""
    def built(posts=False, **extra):
        def mutate(work, site):
            site.update(extra)
            (work / 'content/sections.json').write_text(json.dumps(sample_sections(builder), ensure_ascii=False), encoding='utf-8')
        return build_fixture(builder, mutate, posts=posts)

    def read(work, name):
        return (work / '_site' / name).read_text(encoding='utf-8')

    # default: nothing changes for a site whose owner has not touched the switches
    temporary, work = built(email='', free_cta_email='')
    with temporary:
        home = read(work, 'index.html')
        assert 'href="#contact" data-i18n="free.cta"' in home and 'id="contact"' in home and 'id="contact-form"' in home, 'by default the button leads to the form'
        assert 'class="free free-solo"' not in home
        assert 'if (form) form.addEventListener' in home

    # the button opens the owner's email program
    temporary, work = built(free_cta_email='hi@example.com', email='')
    with temporary:
        home, privacy = read(work, 'index.html'), read(work, 'privacy/index.html')
        assert 'href="mailto:hi@example.com?subject=An%20introductory%20conversation" data-i18n="free.cta">' in home, 'the button is a mailto link'
        assert 'href="#contact" data-i18n="free.cta"' not in home and 'id="contact"' in home
        assert 'hi@example.com' in privacy, 'the address of the button is the contact of the privacy notice when there is no other'

    # button off: the heading and the text stay, the button goes
    temporary, work = built(free_cta_enabled=False, free_cta_email='hi@example.com')
    with temporary:
        home = read(work, 'index.html')
        title = json.loads((work / 'content/home_en.json').read_text(encoding='utf-8'))['free']['title']   # the owner edits this text: the check reads it, it does not repeat it
        assert 'data-i18n="free.cta"' not in home and 'class="free free-solo"' in home and builder.esc(title) in home, 'the heading and the text stay, the button goes'

    # form off, an address set: no form window, every link to it leads to the email
    temporary, work = built(posts=True, contact_form_enabled=False, free_cta_email='hi@example.com', email='',
                            inbox_endpoint='https://script.google.com/macros/s/AKfycbTEST_123/exec', notify_telegram=True)
    with temporary:
        home, privacy = read(work, 'index.html'), read(work, 'privacy/index.html')
        article = read(work, 'en/articles/sample/index.html')
        assert 'id="contact"' not in home and 'id="contact-form"' not in home and 'name="_gotcha"' not in home and '<!--@@' not in home, 'the form window is gone from the page'
        assert 'href="mailto:hi@example.com" data-i18n="qa.ask"' in home and 'mailto:hi@example.com?subject=' in home
        assert 'href="mailto:hi@example.com">Contact</a>' in article and './#contact' not in article, 'the article menu leads to the email'
        assert 'no contact form' in privacy and 'Google Sheets' not in privacy and 'Telegram bot' not in privacy, 'the notice does not describe a form that is not there'
        assert 'contact' not in re.findall(r'<section class="band[^"]*" id="([\w-]+)"', home) and 'qa' in re.findall(r'<section class="band[^"]*" id="([\w-]+)"', home), 'the other sections stay'

    # form off and nowhere to write: the links that led to the form are left out, nothing is broken
    temporary, work = built(contact_form_enabled=False, free_cta_enabled=True, free_cta_email='', email='')
    with temporary:
        home, privacy = read(work, 'index.html'), read(work, 'privacy/index.html')
        assert 'data-i18n="free.cta"' not in home and 'data-i18n="qa.ask"' not in home and 'id="free"' in home and 'href="#contact"' not in home
        assert 'channels named on this website' in privacy

    # the script's switches are reflected in the notice
    temporary, work = built(inbox_endpoint='https://script.google.com/macros/s/AKfycbTEST_123/exec', inbox_sheet=False, inbox_email=False, notify_telegram=False)
    with temporary:
        privacy = read(work, 'privacy/index.html')
        assert 'Google Apps Script' in privacy and 'Google Sheets' not in privacy and 'notifies me by email' not in privacy
    temporary, work = built(inbox_endpoint='https://script.google.com/macros/s/AKfycbTEST_123/exec')
    with temporary:
        privacy = read(work, 'privacy/index.html')
        assert 'Google Sheets' in privacy and 'notifies me by email' in privacy, 'with the switches at their default the notice is as before'

    # the script file and the dashboard
    script = (ROOT / '_site/admin/inbox-script.txt').read_text(encoding='utf-8')
    for needle in ('function setup()', 'var SEND_EMAIL = true;', 'var SAVE_TO_SHEET = true;', 'recentBurst_', "'nochannel'"):
        assert needle in script, f'inbox script lacks {needle}'
    admin = (ROOT / '_site/admin/index.html').read_text(encoding='utf-8')
    for needle in ('panelSiteControls', 'scriptWithOptions', 'privacyFlags', 'Open a new spreadsheet', 'Run setup', 'Web app URL', 'Execute as', 'Who has access', 'Authorize access'):
        assert needle in admin, f'dashboard lacks {needle}'
    node = shutil.which('node')
    if node:
        with tempfile.TemporaryDirectory() as folder:
            Path(folder, 'inbox.js').write_text(script, encoding='utf-8')
            check = Path(folder, 'check.js')
            check.write_text(NOTIFY_SCRIPT_CHECK.replace("console.log('notify script ok');", OWNER_NODE_SCRIPT), encoding='utf-8')
            result = subprocess.run([node, str(check), str(Path(folder, 'inbox.js'))], capture_output=True, text=True)
            assert result.returncode == 0 and 'owner controls script ok' in result.stdout, f'owner controls (script): {(result.stderr or result.stdout)[:800]}'
            baked = script.replace('var SEND_EMAIL = true;', 'var SEND_EMAIL = false;').replace("var NOTIFY_EMAIL = '';", "var NOTIFY_EMAIL = 'x@example.org';")
            Path(folder, 'baked.js').write_text(baked, encoding='utf-8')
            assert subprocess.run([node, '--check', str(Path(folder, 'baked.js'))], capture_output=True, text=True).returncode == 0, 'the code with the owner choices written in is valid'
            panel_script = [s for s in re.findall(r'<script>(.*?)</script>', admin, re.S) if len(s) > 400][-1]
            Path(folder, 'panel.js').write_text(panel_script, encoding='utf-8')
            Path(folder, 'panel-check.js').write_text(OWNER_PANEL_SCRIPT, encoding='utf-8')
            result = subprocess.run([node, str(Path(folder, 'panel-check.js')), str(Path(folder, 'panel.js'))], capture_output=True, text=True)
            assert result.returncode == 0 and 'owner controls panel ok' in result.stdout, f'owner controls (panel): {(result.stderr or result.stdout)[:800]}'


RICH_EDITOR_SCRIPT = r"""
const store = {};
globalThis.localStorage = { getItem: k => (k in store ? store[k] : null), setItem: (k, v) => { store[k] = String(v); }, removeItem: k => { delete store[k]; } };
const d = require(process.argv[2]), assert = require('assert');
d.S.schema = { page: { rich: JSON.parse(require('fs').readFileSync(process.argv[3], 'utf8')) } };
const rt = (t, mode) => d.modelToMarkup(d.markupToModel(t, mode));
for (const t of ['Just words', 'Two\n\nparagraphs', 'a\nb']) assert.strictEqual(rt(t, t.includes('\n\n') ? 'full' : 'inline'), t, 'a plain text is saved exactly as it was');
const text = 'Hi [b]bold [i]both[/i][/b] [color=accent]blue[/color]\n\n[align=justify][indent=2][color=dark]dark[/color] tail';
assert.strictEqual(rt(text, 'full'), text, 'a text with marks survives opening and saving');
assert.ok(rt('x [color=zzz]y[/color]', 'inline').includes('\\[color=zzz]'), 'an unknown mark is kept as text');
// typography-v1: old marks of size and font vanish when a text is opened and saved; old colours become the accent colour or vanish
assert.strictEqual(rt('[font=lora][size=lg]old[/size][/font] [color=blue]b[/color] [color=gold]g[/color]', 'inline'), 'old [color=accent]b[/color] g', 'old size, font and colours are cleaned');
assert.ok(rt('[size=huge]x', 'inline').includes('\\[size=huge]'), 'an unknown size is still plain text');
const m = d.markupToModel('abcdef', 'inline');
d.rtApply(m, 1, 4, { kind: 'style', key: 'b' }); assert.strictEqual(d.modelToMarkup(m), 'a[b]bcd[/b]ef');
d.rtApply(m, 1, 4, { kind: 'style', key: 'b' }); assert.strictEqual(d.modelToMarkup(m), 'abcdef', 'the same button takes bold off again');
d.rtApply(m, 2, 2, { kind: 'style', key: 'k', value: 'light' }); assert.strictEqual(d.modelToMarkup(m), '[color=light]abcdef[/color]', 'no selection: the whole text');
const p = d.markupToModel('one\n\ntwo\n\nthree', 'full');
d.rtApply(p, 4, 9, { kind: 'align', value: 'justify' }); d.rtApply(p, 0, 0, { kind: 'indent', delta: 1 });
assert.strictEqual(d.modelToMarkup(p), '[indent=1]one\n\n[align=justify]two\n\n[align=justify]three', 'justify is a paragraph mark');
assert.strictEqual(d.rtStateOf(p, 5, 6).a, 'justify');
assert.ok(d.modelToHtml(p).includes('rc-a-justify'));
d.rtApply(p, 0, 20, { kind: 'clear' }); assert.strictEqual(d.modelToMarkup(p), 'one\n\ntwo\n\nthree');
assert.ok(d.modelToHtml(d.markupToModel('[b]<img src=x onerror=1>[/b]', 'inline')).includes('&lt;img'), 'the editor never turns a text into html');
assert.strictEqual(d.richPlain('[b]Hi[/b] [color=blue]you[/color] [font=lora]x[/font]'), 'Hi you x');
assert.strictEqual(d.blockPreview({ type: 'text', body: '[b]Short[/b] words' }), 'Short words', 'previews show words, not marks');
console.log('rich model ok');
"""


def check_rich_text(builder):
    """richtext-v1 and typography-v1: marks inside texts (bold, italic, three colours, alignment with justify, indent). Safe HTML, no change for plain texts;
    no size and no font marks any more, and old ones never show up as letters."""
    r = builder.rich_inline
    assert r('Plain & simple <b>') == 'Plain &amp; simple &lt;b&gt;', 'a text without marks is only escaped, as before'
    assert r('a [b]bold[/b] b') == 'a <span class="rc rc-b">bold</span> b'
    assert r('[color=accent][i]x[/i][/color]') == '<span class="rc rc-c-accent"><span class="rc rc-i">x</span></span>'
    assert r('[b]open [i]both[/b] only i[/i]') == '<span class="rc rc-b">open <span class="rc rc-i">both</span></span><span class="rc rc-i"> only i</span>', 'crossed marks are repaired'
    assert r('[b]never closed') == '<span class="rc rc-b">never closed</span>' and r('stray [/b] close') == 'stray  close'
    assert '<span' not in r('[color=zzz]x [size=huge]y [font=comic]z [b=1]w'), 'unknown names stay plain text: no free styles'
    assert r('[font=lora][size=lg]old[/size][/font] text') == 'old text', 'old font and size marks are skipped silently (no letters, no style)'
    assert r('[font=opensans]a [color=blue]b[/color] [color=gold]c[/color][/font]') == 'a <span class="rc rc-c-accent">b</span> c', 'old colours: blue becomes the accent colour, the rest is dropped'
    assert '<script' not in r('[b]<script>alert(1)</script>[/b]') and '&lt;script&gt;' in r('[b]<script>[/b]'), 'html in a text is always escaped'
    assert r('\\[b] literal') == '[b] literal', 'an escaped bracket stays a bracket'
    assert builder.rich_plain('[b]Hi[/b] [color=blue]you[/color]') == 'Hi you'
    out = builder.para_html('[align=center][indent=2]Centered\n\n[align=justify]Even\n\nPlain', 'x')
    assert out == '<p class="x rc-a-center rc-in-2">Centered</p><p class="x rc-a-justify">Even</p><p class="x">Plain</p>', out
    assert builder.para_html('One\n\nTwo') == '<p>One</p><p>Two</p>'
    assert builder.quote_inner('Words\n[i]— Someone[/i]').endswith('<span class="q-by"><span class="rc rc-i">— Someone</span></span>'), 'a signature with marks is still a signature'
    assert 'rc-a-left' not in builder.rich_css(':is(.b)') and 'border-radius' not in builder.rich_css(':is(.b)')
    assert 'rc-a-justify' in builder.rich_css(':is(.b)') and 'rc-s-' not in builder.rich_css(':is(.b)') and 'rc-f-' not in builder.rich_css(':is(.b)')
    assert [c[0] for c in builder.RICH_COLORS] == ['dark', 'light', 'accent'], 'a small palette: dark, light, accent'
    assert not hasattr(builder, 'http_get') and not hasattr(builder, 'build_rich_fonts'), 'nothing is downloaded at build time any more'

    sections = lambda body: {'sections': [{'id': 'marks', 'type': 'text', 'title': 'T', 'layout': 'column', 'blocks': [
        {'type': 'text', 'heading': '[color=accent]Head[/color]', 'body': body, 'note': '', 'look': 'plain'}]}, {'id': 'contact', 'type': 'contact'}, {'id': 'qa', 'type': 'qa'}]}

    def mutate(work, site):
        (work / 'content/sections.json').write_text(json.dumps(sections('Just words, [b]bold[/b], [font=lora][size=xl]old marks[/size][/font].\n\n[align=justify]Even.'), ensure_ascii=False), encoding='utf-8')
    temporary, work = build_fixture(builder, mutate, posts=False)
    with temporary:
        home = (work / '_site/index.html').read_text(encoding='utf-8')
        css = (work / '_site/assets/site.css').read_text(encoding='utf-8')
        assert 'class="rc rc-b"' in home and 'rc-s-' not in home and 'rc-f-' not in home and '[font=' not in home and '[size=' not in home
        assert '<h3><span class="rc rc-c-accent">Head</span></h3>' in home and 'class="rc-a-justify"' in home
        assert '.rc-c-accent' in css and '--rc-accent:#245f9c' in css and '.band-deep, .band-teal {' in css and '--rc-accent:#8dbdf0' in css, 'colours have a light and a dark set'
        assert 'p.rc-a-justify' in css and 'text-align:justify' in css
        assert not (work / '_site/assets/fonts/rich').exists() and 'rich-fonts.css' not in home, 'no extra fonts exist'
        assert '@@RICH-CSS@@' not in home
        schema = json.loads((work / '_site/admin/schema.json').read_text(encoding='utf-8'))
        rich = schema['page']['rich']
        assert [c[0] for c in rich['colors']] == ['dark', 'light', 'accent'] and 'justify' in rich['aligns'] and 'fonts' not in rich and 'sizes' not in rich and '.rt-surface' in rich['css']
        body_field = [f for t in schema['page']['blockTypes'] if t['type'] == 'text' for f in t['fields'] if f['name'] == 'body'][0]
        assert body_field['rich'] == 'full'
        spec_file = work / 'rich-spec.json'
        spec_file.write_text(json.dumps(rich), encoding='utf-8')
        admin = (work / '_site/admin/index.html').read_text(encoding='utf-8')
        assert 'contenteditable' in admin and 'function richEditor' in admin and 'innerHTML = ' in admin
        assert 'rtLoadFonts' not in admin and 'fonts.googleapis' not in admin, 'the dashboard loads no fonts from anywhere'
        node = shutil.which('node')
        if node:
            panel_script = [s for s in re.findall(r'<script>(.*?)</script>', admin, re.S) if len(s) > 400][-1]
            module = work / 'panel.js'
            module.write_text(panel_script, encoding='utf-8')
            check = work / 'rich.js'
            check.write_text(RICH_EDITOR_SCRIPT, encoding='utf-8')
            result = subprocess.run([node, str(check), str(module), str(spec_file)], capture_output=True, text=True)
            assert result.returncode == 0 and 'rich model ok' in result.stdout, f'rich text model: {(result.stderr or result.stdout)[:900]}'


def check_seo_photos(builder):
    """seo-photos-v1: address of the site, robots meta, preview image, twitter card, JSON-LD, photo sizes, preload, security policy, llms.txt, rounded photos.
    Uses its own fixtures only: nothing here depends on the texts or photos the owner edits."""
    import base64
    import hashlib
    if not importlib.util.find_spec('PIL'):
        return

    def live(work, site):
        from PIL import Image
        Image.new('RGB', (2400, 3000), (40, 90, 140)).save(work / 'media/big.jpg', quality=85)
        Image.new('RGB', (900, 600), (140, 90, 40)).save(work / 'media/wide.jpg', quality=85)
        site.update({'public_url': 'https://example.com', 'publish_ready': True, 'name_en': 'Test Person', 'portrait': 'media/big.jpg', 'story_photo_2': 'media/wide.jpg',
                     'quote_photo': '', 'eyes_photo': '', 'story_photo_1': '', 'story_photo_3': '', 'story_photo_4': '', 'email': 'hello@example.com'})
        (work / 'content/sections.json').write_text(json.dumps(sample_sections(builder), ensure_ascii=False), encoding='utf-8')
    temporary, work = build_fixture(builder, live, posts=True)
    with temporary:
        from PIL import Image
        site_dir = work / '_site'
        home = (site_dir / 'index.html').read_text(encoding='utf-8')
        assert '<meta name="robots" content="index,follow,max-image-preview:large,max-snippet:-1">' in home and 'noindex' not in home
        assert '<link rel="canonical" href="https://example.com/">' in home and 'github.io' not in home, 'every address of the page is the owner\'s own'
        assert '<meta property="og:image" content="https://example.com/assets/og-cover.jpg">' in home
        assert 'og:image:width" content="1200"' in home and 'og:image:height" content="630"' in home and 'og:image:type" content="image/jpeg"' in home
        assert '<meta name="twitter:card" content="summary_large_image">' in home and 'twitter:image" content="https://example.com/assets/og-cover.jpg"' in home
        for pair in ('title', 'description'):
            assert re.search(r'og:' + pair + r'" content="([^"]*)"', home).group(1) == re.search(r'twitter:' + pair + r'" content="([^"]*)"', home).group(1), f'twitter:{pair} equals og:{pair}'
        with Image.open(site_dir / 'assets/og-cover.jpg') as cover:
            assert cover.format == 'JPEG' and cover.size == (1200, 630), 'the preview image is a JPEG of 1200x630'
        ld = json.loads(re.search(r'<script type="application/ld\+json">(.*?)</script>', home, re.S).group(1))
        assert ld['@id'] == 'https://example.com/#person' and ld['url'] == 'https://example.com/' and ld['image'].startswith('https://example.com/media/')
        assert 'name="referrer" content="strict-origin-when-cross-origin"' in home
        # width and height of every photograph, taken from the file (EXIF turn included)
        assert re.search(r'<img data-slot="1" src="media/big\.jpg" width="2400" height="3000" srcset=', home), 'the hero photograph carries its real size'
        assert re.search(r'src="media/wide\.jpg" width="900" height="600"', home), 'block photographs carry their real size'
        for tag in re.findall(r'<img [^>]*\bsrc="media/[^"]+"[^>]*>', home):
            if 'test-cover' in tag:
                continue   # the fixture's note cover is a file that cannot be read
            assert ' width="' in tag and ' height="' in tag, f'photograph without width/height: {tag[:80]}'
        preload = re.search(r'<link rel="preload" as="image"[^>]*>', home).group(0)
        assert 'href="media/big.jpg"' in preload and 'imagesrcset="media/opt/media-big-jpg-640.webp 640w' in preload and 'fetchpriority="high"' in preload
        assert home.index(preload) < home.index('<style>'), 'the preload comes before the style rules'
        # the security policy names every inline script by its hash; the dashboard is not touched
        for page in ('index.html', 'privacy/index.html', 'en/articles/index.html', 'en/articles/sample/index.html'):
            text = (site_dir / page).read_text(encoding='utf-8')
            policy = re.search(r'<meta http-equiv="Content-Security-Policy" content="([^"]+)">', text)
            assert policy and text.index('charset') < policy.start() < text.index('<script'), f'{page}: policy comes first among the scripts'
            assert "'unsafe-inline'" not in policy.group(1) and "'unsafe-eval'" not in policy.group(1) and "script-src 'self'" in policy.group(1)
            scripts = [(a, b) for a, b in re.findall(r'<script(\s[^>]*)?>(.*?)</script>', text, re.S) if not (a or '').strip().startswith(('src', 'type="application/ld+json"'))]
            assert scripts, f'{page}: inline scripts expected'
            for _, body in scripts:
                digest = base64.b64encode(hashlib.sha256(body.encode('utf-8')).digest()).decode('ascii')
                assert f"'sha256-{digest}'" in policy.group(1), f'{page}: an inline script is not covered by the policy'
        assert 'Content-Security-Policy' not in (site_dir / 'admin/index.html').read_text(encoding='utf-8'), 'the dashboard keeps its own rules'
        llms = (site_dir / 'llms.txt').read_text(encoding='utf-8')
        assert llms.startswith('# Sport Intuitive') and 'https://example.com/#contact' in llms and 'https://example.com/privacy/' in llms and 'github.io' not in llms
        robots = (site_dir / 'robots.txt').read_text(encoding='utf-8')
        assert 'Allow: /' in robots and 'Disallow: /admin/' in robots and 'Sitemap: https://example.com/sitemap.xml' in robots
        assert 'https://example.com/' in (site_dir / 'sitemap.xml').read_text(encoding='utf-8')

    # a landscape portrait is cut to shape, a missing or unreadable one gives no preview image (and no promise of one)
    def landscape(work, site):
        from PIL import Image
        Image.new('RGB', (3000, 1500), (40, 90, 140)).save(work / 'media/land.jpg', quality=85)
        site.update({'public_url': 'https://example.com', 'publish_ready': False, 'portrait': 'media/land.jpg', 'quote_photo': '', 'eyes_photo': '', 'story_photo_1': '',
                     'story_photo_2': '', 'story_photo_3': '', 'story_photo_4': ''})
        (work / 'content/sections.json').write_text(json.dumps(sample_sections(builder), ensure_ascii=False), encoding='utf-8')
    temporary, work = build_fixture(builder, landscape, posts=False)
    with temporary:
        from PIL import Image
        home = (work / '_site/index.html').read_text(encoding='utf-8')
        with Image.open(work / '_site/assets/og-cover.jpg') as cover:
            assert cover.size == (1200, 630)
        assert 'noindex,nofollow' in home and not (work / '_site/llms.txt').exists() and not (work / '_site/sitemap.xml').exists(), 'before launch: closed, no llms.txt, no sitemap'
        assert 'og:image" content="https://example.com/assets/og-cover.jpg"' in home, 'the addresses are right even before launch'

    def broken(work, site):
        site.update({'public_url': 'https://example.com', 'publish_ready': True, 'portrait': 'media/test-cover.webp', 'quote_photo': '', 'eyes_photo': '', 'story_photo_1': '',
                     'story_photo_2': '', 'story_photo_3': '', 'story_photo_4': ''})
        (work / 'content/sections.json').write_text(json.dumps(sample_sections(builder), ensure_ascii=False), encoding='utf-8')
    temporary, work = build_fixture(builder, broken, posts=False)
    with temporary:
        home = (work / '_site/index.html').read_text(encoding='utf-8')
        assert not (work / '_site/assets/og-cover.jpg').exists() and 'og:image:width' not in home and 'summary_large_image' not in home
        assert 'og:image" content="https://example.com/media/test-cover.webp"' in home and 'name="twitter:card" content="summary"' in home, 'without a preview image the photograph itself is named'
        assert ' width=' not in re.search(r'<img data-slot="1"[^>]*>', home).group(0), 'a file that cannot be read gets no invented size'

    # photographs: soft corners and a light shadow (like the quotation panels), the first screen and the wide strip stay without a frame
    css = (ROOT / '_site/assets/site.css').read_text(encoding='utf-8')
    assert re.search(r'\.b-photos \.photo \{ border-radius:var\(--r-panel\); box-shadow:var\(--photo-float\); \}', css), 'block photographs: the corners of the quotation panels and a light shadow'
    assert '#lightbox img { border-radius:var(--r-panel); }' in css
    for plain in ('.hero-photo {', '.b-band .photo {'):
        assert 'border-radius' not in css[css.index(plain):].split('}', 1)[0], f'{plain} dissolves into the page: no frame'
    for ring in ('calm-pair', 'lead-small'):
        rule = re.search(r'\.b-photos\[data-comp="' + ring + r'"\] \.photo:nth-child\(2\) \{ grid-column:6 / -1;[^}]*\}', css).group(0)
        assert 'var(--c-bg,transparent),var(--photo-float)' in rule, f'{ring} on phones: the ring around the overlapping photograph and the shadow'


def check_block_layout(builder):
    """simple-blocks-v1: no per-block width, position, alignment or paragraph style (the section layout and the central typography decide);
    the card of a block is short (rarely used choices are folded); a plate with a photograph has the position and colour of its text."""
    schema = builder.page_schema()
    for kind in ('text', 'quote', 'aside', 'photos', 'band', 'themes'):
        names = {f['name'] for t in schema['blockTypes'] if t['type'] == kind for f in t['fields']}
        assert not names & {'width', 'position', 'align', 'style', 'face', 'size'}, f'{kind}: the removed settings must not come back ({sorted(names)})'
    text = {f['name']: f for t in schema['blockTypes'] if t['type'] == 'text' for f in t['fields']}
    assert [n for n, f in text.items() if not f.get('advanced')] == ['heading', 'body'], 'a text block shows its heading and its text; the rest is folded'
    assert text['note'].get('advanced') and text['look'].get('advanced')
    aside = {f['name']: f for t in schema['blockTypes'] if t['type'] == 'aside' for f in t['fields']}
    assert set(aside) == {'text', 'look', 'photo', 'tint', 'pos', 'ink'}, sorted(aside)
    assert aside['pos']['showIf'] == {'look': ['panel'], 'photo': ['*']} and aside['ink']['showIf'] == {'look': ['panel'], 'photo': ['*']}, 'position and colour belong to a plate with a photograph'
    assert [o[0] for o in aside['pos']['options']] == ['bottom', 'middle', 'top'] and [o[0] for o in aside['ink']['options']] == ['light', 'dark']
    assert not any(o[0] == 'hand' for f in aside.values() if f.get('options') for o in f['options']), 'no handwriting'
    css = (ROOT / 'templates/index.html').read_text(encoding='utf-8')
    for gone in ('data-w=', 'data-pos=', 'data-al=', 'data-st=', 'block-layout-v1', 'text-styles-v1', 'data-face', '--hand'):
        assert gone not in css, f'{gone} must be gone from the template'
    assert '.quote-panel { width:fit-content; max-width:min(100%,34rem)' in css, 'the plate is as wide as its text, not as the column'
    assert '.quote-panel[data-at="top"]' in css and '.quote-panel[data-at="middle"]' in css and '.quote-panel[data-ink="dark"]' in css
    # an old text with the removed keys and old looks still builds; the keys are dropped, "hand" becomes the nearest look
    block = builder.clean_block({'type': 'text', 'body': 'Hi', 'look': 'hand', 'style': '2', 'width': 'wide', 'align': 'right', 'position': 'right'}, [])
    assert block['look'] == 'finale' and 'style' not in block and 'width' not in block and 'align' not in block
    block = builder.clean_block({'type': 'aside', 'text': 'Hi', 'look': 'hand', 'face': 'caps'}, [])
    assert block['look'] == 'quiet' and 'face' not in block
    block = builder.clean_block({'type': 'aside', 'text': 'Hi', 'look': 'panel', 'pos': 'sideways', 'ink': 'pink'}, [])
    assert block['pos'] == 'bottom' and block['ink'] == 'light', 'wrong choices fall back to the defaults'
    admin = (ROOT / 'admin/index.html').read_text(encoding='utf-8')
    for needle in ('class: \'adv\'', 'goesToRail', 'showIfOk', "vals.includes('*')"):
        assert needle in admin, f'dashboard: {needle}'


def check_nav_and_seo(builder):
    """nav-v1: quick navigation at the top of the first screen (not on the photograph) and the buttons after the sessions; seo-v1: keywords and the preview of a link."""
    def build(mutate_home=None, sections=None, **site_extra):
        def mutate(work, site):
            site.update({'brand': 'Sport Intuitive | Intuition and Self-Discovery for Athletes', 'publish_ready': True, **site_extra})
            (work / 'content/sections.json').write_text(json.dumps(sections or sample_sections(builder), ensure_ascii=False), encoding='utf-8')
            if mutate_home:
                data = json.loads((work / 'content/home_en.json').read_text(encoding='utf-8'))
                mutate_home(data)
                (work / 'content/home_en.json').write_text(json.dumps(data, ensure_ascii=False), encoding='utf-8')
        return build_fixture(builder, mutate, posts=False)

    temporary, work = build()
    with temporary:
        home = (work / '_site/index.html').read_text(encoding='utf-8')
        nav = re.search(r'<header class="hero-nav">.*?</header>', home, re.S).group(0)
        assert home.index('<header class="hero-nav">') > home.index('class="hero-side"') and home.index('<header class="hero-nav">') < home.index('<div class="hero-quote">'), 'the menu stands above the quotation, in the text half'
        assert home.index('<figure class="photo hero-photo">') < home.index('<header class="hero-nav">') and '</figure>' in home[home.index('<figure class="photo hero-photo">'):home.index('<header class="hero-nav">')], 'the menu is not inside the photograph'
        assert re.search(r'<a class="nav-brand" href="#top"><img class="nav-logo" src="assets/brand/logo-light.png" alt="" width="25" height="40" decoding="async"><span>Sport Intuitive</span></a>', nav), 'the logo and the name before a vertical bar'
        assert re.findall(r'href="#(\w+)"', nav) == ['top', 'intro', 'sessions', 'change', 'about', 'contact', 'qa'], 'Sessions with its three sections, My Story, then Contact with Write to Me and Q&A'
        for text in ('>Sessions</button>', '>Intuition in sport</a>', '>Intuition session</a>', '>Reflection session</a>', '>My Story</a>', '>Write to Me</a>', '>Contact</button>', '>Menu</button>'):
            assert text in nav, f'menu text {text}'
        assert 'aria-haspopup="true"' in nav and 'aria-expanded="false"' in nav and 'aria-label="Main"' in nav
        for sid in ('intro', 'sessions', 'change', 'about', 'contact'):
            assert f'id="{sid}"' in home, f'the target {sid} exists'
        ctas = re.findall(r'<div class="sec-cta" data-cta="(\w+)"><a class="button button-primary button-cta" href="#contact">Arrange a Free Introductory Conversation</a></div>', home)
        assert ctas == ['sessions', 'change'], 'one button after each of the two sessions'
        # contact-cta-v1: Contact with two items, the prominent button with the word Free, the floating button, photographs without placeholders
        assert '>Contact</button>' in nav and nav.count('class="has-sub"') == 2 and '>Q&amp;A</a>' in nav, 'Contact opens a list: Write to Me and Q&A'
        assert nav.index('>Sessions</button>') < nav.index('>My Story</a>') < nav.index('>Contact</button>'), 'order of the menu: Sessions, My Story, Contact'
        assert home.count('class="button button-primary button-cta"') == 2, 'the two buttons after the sessions are the prominent ones'
        assert 'Free' in builder.NAV_DEFAULTS['nav.cta'], 'the word Free stays in the button text'
        assert 'id="to-top"' in home and 'href="#top"' in home and "$('#to-top')" in home, 'the floating Back to top button and its script'
        css_text = (work / '_site/assets/site.css').read_text(encoding='utf-8')
        assert '.button-cta {' in css_text and '.to-top {' in css_text and '.to-top.show {' in css_text
        assert re.search(r'\.photo > img \{ position:absolute; inset:0; \}', css_text) and 'has-photo' not in css_text and 'has-photo' not in home, 'photographs are visible without a script'
        assert not re.search(r'<img [^>]*\bsrc="[^"]+"[^>]*>\s*<div class="ph"', home), 'a photograph with a file carries no placeholder text'
        assert not re.search(r'<img data-slot="1"[^>]*>\s*<div class="ph"', home), 'the first-screen photograph carries no placeholder text'
        sessions = section_html(home, 'sessions')
        assert sessions.index('class="b b-themes themes"') < sessions.index('class="sec-cta"'), 'the button follows the description of the session'
        assert 'sec-cta' not in section_html(home, 'about') and 'sec-cta' not in section_html(home, 'intro')
        assert 'nav-toggle' in home and "navBox.addEventListener('click'" in home, 'the menu button and its script'

    # labels are the owner's; an absent section leaves its item out; no form: no link to it, the buttons use the email or disappear
    sections = {'sections': [s for s in sample_sections(builder)['sections'] if s['id'] != 'about']}
    temporary, work = build(lambda d: d['nav'].update({'write': 'Contact me', 'cta': 'Book a call'}), sections, contact_form_enabled=False, email='me@example.org')
    with temporary:
        home = (work / '_site/index.html').read_text(encoding='utf-8')
        nav = re.search(r'<header class="hero-nav">.*?</header>', home, re.S).group(0)
        assert '#about' not in nav and '#contact' not in nav and 'Contact me' not in nav, 'no section, no menu item'
        assert re.findall(r'<a class="button button-primary button-cta" href="(mailto:[^"]+)">Book a call</a>', home) and home.count('data-cta=') == 2, 'without the form the buttons write an email'
    temporary, work = build(contact_form_enabled=False, email='')
    with temporary:
        home = (work / '_site/index.html').read_text(encoding='utf-8')
        assert 'data-cta=' not in home, 'a button that leads nowhere is not drawn'

    # seo-v1
    def seo(d):
        d['meta'].update({'title': 'Intuition coaching', 'description': 'A calm place.', 'keywords': 'intuition, sport ; reflection\nsessions', 'og_title': 'Share title', 'og_description': 'Share text'})
        d['meta_notes'].update({'title': 'Notes on intuition', 'description': 'Short reflections.', 'keywords': 'notes, writing'})
    temporary, work = build(seo)
    with temporary:
        home = (work / '_site/index.html').read_text(encoding='utf-8')
        assert '<meta name="keywords" content="intuition, sport, reflection, sessions">' in home
        assert '<meta property="og:title" content="Share title">' in home and '<meta property="og:description" content="Share text">' in home
        assert '<meta name="twitter:title" content="Share title">' in home and '<meta name="description" content="A calm place.">' in home
        assert re.search(r'"meta\.ogTitle":\s*"Share title"', home), 'the script keeps the same preview text'
        archive = (work / '_site/en/articles/index.html').read_text(encoding='utf-8')
        assert '<title>Notes on intuition' in archive and '<meta name="description" content="Short reflections.">' in archive and '<meta name="keywords" content="notes, writing">' in archive
    temporary, work = build(lambda d: d['meta'].update({'title': 'Plain', 'description': 'Plain text.'}))
    with temporary:
        home = (work / '_site/index.html').read_text(encoding='utf-8')
        assert 'name="keywords"' not in home, 'no keywords, no tag'
        assert re.search(r'<meta property="og:title" content="Plain — Sport Intuitive', home) and '<meta property="og:description" content="Plain text.">' in home, 'empty preview fields follow the page title and description'
        archive = (work / '_site/en/articles/index.html').read_text(encoding='utf-8')
        assert 'name="keywords"' not in archive


def check_text_styles(builder):
    """The central typography is the only place of sizes: no preset, no size in a block."""
    assert not hasattr(builder, 'BLOCK_LAYOUT_FIELDS') and not hasattr(builder, 'QUOTE_SIZES') and not hasattr(builder, 'HERO_FONTS') and not hasattr(builder, 'ASIDE_FACES')
    sizes = (ROOT / 'fonts/fonts.css').read_text(encoding='utf-8')
    assert sizes.count('typography-v1') == 1 and sizes.rstrip().endswith('}')


def check_admin_look():
    """docs-look-v1: панель в духе Google Docs / Drive 2026. Проверяем решения по дизайну, а не содержимое сайта."""
    admin = (ROOT / 'admin/index.html').read_text(encoding='utf-8')
    assert 'docs-look-v1' in admin and '--blue:#0b57d0' in admin and '--bg:#f9fbfd' in admin, 'palette: blue accent on a cool light background'
    assert 'backdrop-filter' not in admin, 'dashboard: no blur effects'
    assert '.tabs{display:flex' in admin and 'border-radius:999px' in admin, 'tabs: a pill bar, like the toolbar in Docs'
    for tab in ('photos', 'texts', 'seo', 'privacy', 'requests', 'settings'):
        assert f'.tabs [data-tab={tab}]{{--ic:url(' in admin, f'tab icon: {tab}'
    assert '.brand::before' in admin and 'rel="icon"' in admin and 'name="theme-color"' in admin, 'brand mark and favicon'
    assert '.save{position:fixed' in admin and 'border-radius:28px' in admin, 'the save bar is a floating rounded bar'
    assert 'button.btn{' in admin or 'button.btn,' in admin, 'filled pill buttons'
    assert 'fonts.googleapis' not in admin, 'the dashboard loads no web font from a third party'


def main():
    builder = load_builder()
    check_consistency(builder)
    check_integrity(builder)
    check_static(builder, ROOT / '_site')
    check_privacy(ROOT / '_site')
    check_brand_and_dashboard(builder, ROOT / '_site')
    check_fonts(ROOT / '_site')
    check_brand_icons(ROOT / '_site')
    check_questions(ROOT / '_site')
    check_scripts(ROOT / '_site')
    check_photo_numbers(ROOT / '_site')
    check_smooth(ROOT / '_site')
    check_inbox(builder, ROOT / '_site')
    check_page_polish(ROOT / '_site')
    check_sections(builder)
    check_text_system(builder)
    check_photo_tools(builder)
    check_story_and_closing(builder)
    check_owner_feedback(builder)
    check_owner_controls(builder)
    check_rich_text(builder)
    check_seo_photos(builder)
    check_block_layout(builder)
    check_nav_and_seo(builder)
    check_text_styles(builder)
    check_admin_look()

    # Full-featured build: photos, contacts, form, published notes, a blank FAQ slot and hostile copy.
    def full(work, site):
        site.update({'name_en': 'Test Person', 'email': 'hello@example.com', 'privacy_address': 'Example Street 1, 8000 Zürich, Switzerland',
                     'portrait': 'media/test-cover.webp', 'story_photo_2': 'media/test-cover.webp', 'eyes_photo': '', 'quote_photo': '',
                     'story_photo_1': '', 'story_photo_3': '', 'story_photo_4': '', 'form_endpoint': 'https://formspree.io/f/abc123', 'inbox_endpoint': 'https://script.google.com/macros/s/AKfycbTEST_123/exec', 'notify_telegram': True, 'publish_ready': True})
        data = json.loads((work / 'content/home_en.json').read_text(encoding='utf-8'))
        qa_fixture = {'groups': [{'title': 'Practical', 'items': [{'q': 'First?', 'a': 'One.'}, {'q': '', 'a': 'Hidden answer'}, {'q': 'Second?', 'a': 'Two.\n\nMore.'}]},
                                 {'title': '', 'items': [{'q': 'Third?', 'a': 'Three.'}]}, {'title': 'Empty group', 'items': []}]}
        (work / 'content/qa.json').write_text(json.dumps(qa_fixture), encoding='utf-8')
        (work / 'content/home_en.json').write_text(json.dumps(data, ensure_ascii=False), encoding='utf-8')
        (work / 'content/sections.json').write_text(json.dumps(sample_sections(builder), ensure_ascii=False), encoding='utf-8')
    temporary, work = build_fixture(builder, full, posts=True)
    with temporary:
        home = (work / '_site/index.html').read_text(encoding='utf-8')
        article = (work / '_site/en/articles/sample/index.html').read_text(encoding='utf-8')
        privacy = (work / '_site/privacy/index.html').read_text(encoding='utf-8')
        assert 'Test Person' in home and 'hello@example.com' in home and 'Sport Intuitive' in home
        assert 'Disallow: /admin/' in (work / '_site/robots.txt').read_text(encoding='utf-8')
        assert home.count('src="media/test-cover.webp"') == 3, 'hero, photo 5 and one note cover: no place borrows another photograph'
        assert '<figure class="photo hero-photo">' in home and '<img data-slot="5"' in home and '<img data-slot="3"' not in home, 'live site: a place without a photograph is left out'
        assert '"formEndpoint":"https://formspree.io/f/abc123"' in home
        assert '"inboxEndpoint":"https://script.google.com/macros/s/AKfycbTEST_123/exec"' in home and '"preview":false' in home
        assert 'Google Sheets' in privacy and 'formspree.io' in privacy, 'privacy notice names the form service and the spreadsheet'
        assert 'through a Telegram bot' in privacy, 'with Telegram notifications on, the privacy notice names Telegram as a recipient'
        assert 'id="notes"' in home and 'CMS_VISIBLE_POSTS = {"en":1}' in home
        assert '<article class="blog-card" data-post-lang="en">' in home
        assert '<footer class="site-footer after-sand"' in home, 'with notes the footer fades from the notes band (sand after a teal section)'
        assert home.count('<details name="qa">') == 3 and 'Hidden answer' not in home and 'Empty group' not in home and home.count('class="qa-group"') == 2, 'questions come from qa.json: empty questions and groups are not shown'
        assert 'https://demo.github.io/athlete-support/' in home and 'index,follow' in home
        assert 'application/ld+json' in home and 'og:image' in home
        assert 'Testing heading' in article and '<script>alert(1)</script>' not in article
        assert '<base href="../../../">' in article and 'rel="icon"' in article and 'scroll-progress' in article and 'class="brand-logo"' in article
        assert 'https://demo.github.io/athlete-support/en/articles/sample/' in article
        assert 'assets/fonts/fonts.css' in article and 'fonts.googleapis' not in article and (work / '_site/assets/fonts/fonts.css').exists(), 'article pages use the self-hosted fonts'
        assert 'href="en/articles/sample/#content"' in article, 'with <base>, the skip link must point back at the article itself'
        assert article.index('<base ') < article.index('assets/fonts/'), 'the <base> tag must precede the font links in articles too'
        assert 'Test Person' in privacy and 'hello@example.com' in privacy and 'Example Street 1' in privacy and 'formspree.io' in privacy
        assert 'https://demo.github.io/athlete-support/privacy/' in privacy, 'privacy page has its canonical address'
        sitemap = (work / '_site/sitemap.xml').read_text(encoding='utf-8')
        assert 'privacy/' in sitemap and (work / '_site/media/test-cover.webp').exists()
        assert 'Disallow: /\n' not in (work / '_site/robots.txt').read_text(encoding='utf-8'), 'an indexable site must not block everything'

    # Defensive build: an insecure form endpoint is dropped, nothing is published, no notes appear.
    def careless(work, site):
        site.update({'email': '', 'form_endpoint': 'http://insecure.example/submit', 'inbox_endpoint': 'https://evil.example/macros/s/x/exec', 'notify_telegram': True, 'publish_ready': False,
                     'portrait': '', 'quote_photo': '', 'eyes_photo': '', 'story_photo_1': '', 'story_photo_2': '', 'story_photo_3': '', 'story_photo_4': ''})
        (work / 'content/sections.json').write_text(json.dumps(sample_sections(builder), ensure_ascii=False), encoding='utf-8')
    temporary, work = build_fixture(builder, careless, posts=False)
    with temporary:
        home = (work / '_site/index.html').read_text(encoding='utf-8')
        privacy = (work / '_site/privacy/index.html').read_text(encoding='utf-8')
        assert '"formEndpoint":""' in home and 'insecure.example' not in home and 'insecure.example' not in privacy
        assert '"inboxEndpoint":""' in home and 'evil.example' not in home and 'Google Sheets' not in privacy and '"preview":true' in home
        assert 'id="notes"' not in home and 'noindex,nofollow' in home and '<footer class="site-footer after-teal"' in home
        assert 'through the contact form on this website' in privacy and 'opens your own email program' in privacy
        assert 'through a Telegram bot' not in privacy, 'no working inbox: nothing is forwarded to Telegram, so the notice does not claim it'
        assert '<img data-slot="3"' in home and ' hidden>' not in re.search(r'<figure class="photo hero-photo"[^>]*>', home).group(0), 'before launch every place stays visible'
        assert 'Disallow: /' in (work / '_site/robots.txt').read_text(encoding='utf-8')
    # Smaller copies of the photographs (needs Pillow, which the workflow installs).
    if importlib.util.find_spec('PIL'):
        def photographed(work, site):
            from PIL import Image
            Image.new('RGB', (2400, 3000), (40, 90, 140)).save(work / 'media/big.jpg', quality=85)
            Image.new('RGB', (500, 600), (90, 40, 140)).save(work / 'media/small.jpg', quality=85)
            site.update({'portrait': 'media/big.jpg', 'story_photo_1': 'media/small.jpg', 'quote_photo': '', 'eyes_photo': '', 'story_photo_2': '', 'story_photo_3': '', 'story_photo_4': '', 'publish_ready': False})
            (work / 'content/sections.json').write_text(json.dumps(sample_sections(builder), ensure_ascii=False), encoding='utf-8')
        temporary, work = build_fixture(builder, photographed, posts=False)
        with temporary:
            home = (work / '_site/index.html').read_text(encoding='utf-8')
            expected = ', '.join(f'media/opt/media-big-jpg-{w}.webp {w}w' for w in (640, 1080, 1600)) + ', media/big.jpg 2400w'
            assert f'srcset="{expected}" sizes="50vw"' in home, 'the hero photograph offers smaller copies'
            for width in (640, 1080, 1600):
                assert (work / f'_site/media/opt/media-big-jpg-{width}.webp').stat().st_size > 0
            assert (work / '_site/media/big.jpg').exists(), 'the original stays'
            assert 'media-small' not in home and 'src="media/small.jpg"' in home, 'a small photograph needs no copies (photo 4 sits in the story)'
    print('OK: sections and blocks (order, numbers, tones, story layout, side column, live photo places, broken content), smooth scrolling rules, own photo for every number, smaller photo copies, plain dashboard, English-only copy and CMS in sync, warm sand bands and transitions, self-hosted fonts, one Q&A block, photo-left hero, soft floating buttons, numbered photo places, requests inbox, privacy notice, photos, form, notes, safety and publish mode')


if __name__ == '__main__':
    main()
