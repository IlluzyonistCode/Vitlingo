import requests
import json
import re
from bs4 import BeautifulSoup

HEADERS = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'}

LANG_CODES = {
    'ru': 'Russian',
    'en': 'English',
    'de': 'German',
    'fr': 'French',
    'es': 'Spanish'
}

META_LINE_PATTERNS = [
    re.compile(r'^\d+\s+Contributors?$', re.IGNORECASE),
    re.compile(r'^.+\sLyrics$'),
    re.compile(r'^Translations?$', re.IGNORECASE),
    re.compile(r'^\d+\s+Translations?$', re.IGNORECASE),
    re.compile(r'^Embed$', re.IGNORECASE),
    re.compile(r'^You might also like$', re.IGNORECASE),
    re.compile(r'^See .+ Live$', re.IGNORECASE),
    re.compile(r'^Get tickets as low as \$\d+$', re.IGNORECASE),
    re.compile(r'^\d+$')
]

LRC_LINE_RE = re.compile(r'^\[(\d{2}):(\d{2})[.:](\d{2,3})\](.*)$')


def _is_meta_line(text, is_first_lines=False):
    stripped = text.strip()

    if not stripped:
        return True

    for pattern in META_LINE_PATTERNS:
        if pattern.match(stripped):
            return True

    return False

def _strip_leading_meta(lines):
    idx = 0

    while idx < len(lines):
        text = lines[idx]['text'] if isinstance(lines[idx], dict) else str(lines[idx])

        if _is_meta_line(text, is_first_lines=True):
            idx += 1

        else:
            break

    return lines[idx:]

def fetch_lyrics_all_sources(artist, title, lang, musixmatch_key=None):
    results = []

    lrclib_lines = _fetch_lrclib(artist, title)

    if lrclib_lines:
        results.append({'lang': 'tr', 'source': 'lrclib', 'content': json.dumps(lrclib_lines)})

    else:
        tr_lines = _fetch_musixmatch_original(artist, title, musixmatch_key)

        if tr_lines:
            results.append({'lang': 'tr', 'source': 'musixmatch', 'content': json.dumps(tr_lines)})

        if not tr_lines:
            genius_lines = _fetch_genius_no_key(artist, title)

            if genius_lines:
                results.append({'lang': 'tr', 'source': 'genius', 'content': json.dumps(genius_lines)})

    lt_results = _fetch_lyricstranslate(artist, title, lang)

    results.extend(lt_results)

    return results

def _fetch_lrclib(artist, title):
    try:
        r = requests.get(
            'https://lrclib.net/api/search',
            params={'artist_name': artist, 'track_name': title},
            headers=HEADERS,
            timeout=8
        )

        if r.status_code != 200:
            return

        candidates = r.json()

        if not candidates:
            return

        best = _pick_best_lrclib_match(candidates, artist, title)

        if not best:
            return

        synced = best.get('syncedLyrics')

        if synced:
            lines = _parse_lrc(synced)

            if lines:
                return lines

        plain = best.get('plainLyrics')

        if plain:
            lines = [{'text': l.strip(), 'time': None} for l in plain.split('\n') if l.strip()]
            lines = _strip_leading_meta(lines)

            return lines if lines else None

        return
    except:
        return

def _pick_best_lrclib_match(candidates, artist, title):
    norm_artist = _normalize(artist)
    norm_title = _normalize(title)

    exact = [
        c for c in candidates
        if _normalize(c.get('artistName', '')) == norm_artist
        and _normalize(c.get('trackName', '')) == norm_title
    ]

    pool = exact if exact else candidates
    synced_first = [c for c in pool if c.get('syncedLyrics')]

    if synced_first:
        return synced_first[0]

    return pool[0] if pool else None

def _normalize(s):
    return re.sub(r'[^a-z0-9]+', '', (s or '').lower())

def _parse_lrc(lrc_text):
    lines = []

    for raw_line in lrc_text.split('\n'):
        match = LRC_LINE_RE.match(raw_line.strip())

        if not match:
            continue

        minutes, seconds, frac, text = match.groups()
        text = text.strip()

        if not text:
            continue

        frac_ms = frac if len(frac) == 3 else frac + '0'
        time_sec = int(minutes) * 60 + int(seconds) + int(frac_ms) / 1000

        lines.append({'text': text, 'time': round(time_sec, 2)})

    return _strip_leading_meta(lines)

def _fetch_musixmatch_original(artist, title, api_key):
    if not api_key:
        return

    try:
        r = requests.get(
            'https://api.musixmatch.com/ws/1.1/matcher.lyrics.get',
            params={'q_artist': artist, 'q_track': title, 'apikey': api_key},
            timeout=8
        )
        body = r.json().get('message', {}).get('body', {})
        raw = body.get('lyrics', {}).get('lyrics_body', '')

        if not raw:
            return

        lines = [l for l in raw.split('\n') if l.strip() and '...' not in l]
        lines = [{'text': l, 'time': None} for l in lines]

        return _strip_leading_meta(lines)
    except:
        return

def _fetch_genius_no_key(artist, title):
    try:
        search_query = f'{artist} {title}'

        r = requests.get(
            'https://genius.com/api/search/multi',
            params={'q': search_query},
            headers=HEADERS,
            timeout=8
        )

        if r.status_code != 200:
            return

        sections = r.json().get('response', {}).get('sections', [])

        song_url = None

        for section in sections:
            if section.get('type') == 'song':
                hits = section.get('hits', [])

                if hits:
                    song_url = hits[0].get('result', {}).get('url')

                    break

        if not song_url:
            return

        page = requests.get(song_url, headers=HEADERS, timeout=10)
        soup = BeautifulSoup(page.text, 'html.parser')
        containers = soup.find_all('div', attrs={'data-lyrics-container': 'true'})

        lines = []

        for container in containers:
            for br in container.find_all('br'):
                br.replace_with('\n')

            for l in container.get_text('\n').split('\n'):
                l = l.strip()

                if l and not l.startswith('[') and not _is_meta_line(l):
                    lines.append({'text': l, 'time': None})

        lines = _strip_leading_meta(lines)

        return lines if lines else None
    except:
        pass

def _fetch_lyricstranslate(artist, title, target_lang):
    results = []
    slug_artist = re.sub(r'[^a-z0-9]+', '-', artist.lower()).strip('-')
    slug_title = re.sub(r'[^a-z0-9]+', '-', title.lower()).strip('-')
    base_url = f'https://lyricstranslate.com/en/{slug_artist}-{slug_title}-lyrics.html'

    try:
        r = requests.get(base_url, headers=HEADERS, timeout=10)

        if r.status_code != 200:
            return results

        soup = BeautifulSoup(r.text, 'html.parser')

        orig_div = soup.find('div', class_='ltf')

        if orig_div:
            orig_lines = _strip_leading_meta(_parse_ltf_div(orig_div))

            if orig_lines:
                results.append({
                    'lang': 'tr',
                    'source': 'lyricstranslate',
                    'content': json.dumps(orig_lines)
                })

        lang_name = LANG_CODES.get(target_lang, 'English')
        trans_url = None

        for a in soup.find_all('a', href=True):
            href = a.get('href', '')
            text = a.get_text()

            if 'translation' in href and lang_name.lower() in text.lower():
                trans_url = 'https://lyricstranslate.com' + href

                break

        if not trans_url:
            for a in soup.find_all('a', href=True):
                href = a.get('href', '')

                if 'translation' in href and slug_title[:6] in href:
                    trans_url = 'https://lyricstranslate.com' + href

                    break

        if trans_url:
            tr_page = requests.get(trans_url, headers=HEADERS, timeout=10)

            if tr_page.status_code == 200:
                tr_soup = BeautifulSoup(tr_page.text, 'html.parser')
                tr_div = tr_soup.find('div', class_='ltf')

                if tr_div:
                    tr_lines = _strip_leading_meta(_parse_ltf_div(tr_div))

                    if tr_lines:
                        actual_lang = _detect_page_lang(tr_soup) or target_lang

                        results.append({
                            'lang': actual_lang,
                            'source': 'lyricstranslate',
                            'content': json.dumps(tr_lines)
                        })
    except:
        pass

    return results

def _parse_ltf_div(div):
    lines = []

    for elem in div.children:
        if hasattr(elem, 'get_text'):
            text = elem.get_text().strip()

        else:
            text = str(elem).strip()

        if text:
            lines.append({'text': text, 'time': None})

    return lines

def _detect_page_lang(soup):
    try:
        title_tag = soup.find('title')

        if title_tag:
            text = title_tag.get_text()

            for code, name in LANG_CODES.items():
                if name in text:
                    return code
    except:
        pass
