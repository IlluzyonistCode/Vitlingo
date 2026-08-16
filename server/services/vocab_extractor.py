import requests
import threading
import json
import re
from concurrent.futures import ThreadPoolExecutor, as_completed
from db.connection import get_db
from services.ai_translator import translate_words_batch_with_ai, translate_phrases_batch_with_ai

STOP_WORDS = {
    've', 'bir', 'bu', 'da', 'de', 'ki', 'mi', 'mu', 'mü', 'mı', 'ile',
    'için', 'ama', 'fakat', 'ya', 'ne', 'ben', 'sen', 'o', 'biz', 'siz',
    'onlar', 'var', 'yok', 'gibi', 'daha', 'çok', 'en', 'hiç', 'her',
    'bazı', 'şu', 'şey', 'olan', 'oldu', 'olarak', 'kadar', 'bana',
    'sana', 'ona', 'beni', 'seni', 'onu', 'bende', 'sende', 'onda',
    'ise', 'idi', 'imiş', 'değil', 'bile', 'sadece', 'artık', 'hep',
    'nasıl', 'neden', 'nerede', 'kim', 'hangi', 'çünkü', 'sanki',
    'zaman', 'sonra', 'önce', 'göre', 'karşı', 'doğru'
}

WIKTIONARY_WORKERS = 8
AI_BATCH_SIZE = 40

_CYRILLIC_RE = re.compile(r'[а-яёА-ЯЁ]')


def _line_text(line):
    if isinstance(line, dict):
        return line.get('translation') or line.get('text', '')

    return str(line)

def _is_untranslated_line(text):
    return bool(text) and bool(_CYRILLIC_RE.search(text))

def _filter_untranslated_lines(tr_lines):
    cleaned = []
    dropped = 0

    for line in tr_lines:
        text = _line_text(line)

        if _is_untranslated_line(text):
            dropped += 1

            continue

        cleaned.append(line)

    return cleaned, dropped


_ORIG_SOURCE_PREF = ['lrclib', 'musixmatch', 'genius', 'lyricstranslate', 'custom']
_TRANS_TO_NATIVE_PREF = ['lyricstranslate', 'musixmatch', 'genius', 'ai', 'custom']
_TRANS_TO_TR_PREF = ['ai', 'lyricstranslate', 'musixmatch', 'genius', 'custom']


def _pick_lyrics_row(rows, lang, origin_lang):
    candidates = [r for r in rows if r['lang'] == lang]

    if not candidates:
        return

    if lang == origin_lang:
        pref = _ORIG_SOURCE_PREF

    elif lang == 'tr':
        pref = _TRANS_TO_TR_PREF

    else:
        pref = _TRANS_TO_NATIVE_PREF

    for src in pref:
        for r in candidates:
            if r['source'] == src:
                return r

    return candidates[0]

def extract_and_store_vocab(track_id, user_id, openrouter_key=None, model=None, target_lang='ru'):
    t = threading.Thread(
        target=_run_extraction,
        args=(track_id, user_id, openrouter_key, model, target_lang),
        daemon=True
    )
    t.start()

def _run_extraction(track_id, user_id, openrouter_key, model, target_lang):
    try:
        with get_db() as conn:
            cur = conn.cursor()

            cur.execute('SELECT origin_lang FROM tracks WHERE id = %s', (track_id,))
            track = cur.fetchone()
            origin_lang = (track['origin_lang'] if track else None) or 'tr'

            cur.execute(
                'SELECT lang, source, content FROM lyrics WHERE track_id = %s',
                (track_id,)
            )
            all_lyrics = cur.fetchall()

        tr_row = _pick_lyrics_row(all_lyrics, 'tr', origin_lang)
        native_lang = next((r['lang'] for r in all_lyrics if r['lang'] != 'tr'), None)
        native_row = _pick_lyrics_row(all_lyrics, native_lang, origin_lang) if native_lang else None

        if not tr_row:
            print(f'[vocab_extractor] track {track_id}: no Turkish lyrics in DB, nothing to extract')

            return

        tr_lines = _parse_content(tr_row['content'])

        if not tr_lines:
            print(f'[vocab_extractor] track {track_id}: lyrics row exists but content is empty/unparseable')

            return

        tr_lines, dropped = _filter_untranslated_lines(tr_lines)

        if dropped:
            print(f'[vocab_extractor] track {track_id}: dropped {dropped} untranslated (non-Turkish) line(s) from tr lyrics before extraction')

        if not tr_lines:
            print(f'[vocab_extractor] track {track_id}: all tr lines were untranslated, nothing to extract')

            return

        native_lines = _parse_content(native_row['content']) if native_row else []

        _extract_words(track_id, user_id, tr_lines, native_lines, openrouter_key, model, target_lang)
        _extract_phrases(track_id, user_id, tr_lines, native_lines, openrouter_key, model, target_lang)
    except Exception as e:
        print(f'[vocab_extractor] track {track_id}: extraction failed — {e}')

def _extract_words(track_id, user_id, tr_lines, native_lines, openrouter_key, model, target_lang):
    candidates = _collect_word_candidates(tr_lines, native_lines)

    if not candidates:
        print(f'[vocab_extractor] track {track_id}: extracted 0 candidate words (all stop-words or empty lines)')

        return

    print(f'[vocab_extractor] track {track_id}: translating {len(candidates)} words')

    if openrouter_key:
        translations = _translate_words_via_ai(candidates, openrouter_key, model, target_lang)

    else:
        translations = _translate_words_via_wiktionary(candidates)

    saved = 0
    skipped_no_translation = 0

    with get_db() as conn:
        cur = conn.cursor()

        for word_tr, fallback_native, context in candidates:
            word_native = translations.get(word_tr)

            if not word_native:
                skipped_no_translation += 1

                continue

            cur.execute(
                'INSERT IGNORE INTO vocab (user_id, track_id, entry_type, word_tr, word_native, context_line) '
                'VALUES (%s, %s, %s, %s, %s, %s)',
                (user_id, track_id, 'word', word_tr, word_native[:500], context[:500] if context else None)
            )

            if cur.rowcount:
                saved += 1

    print(f'[vocab_extractor] track {track_id}: done, saved {saved} new words, skipped {skipped_no_translation} with no real translation')

def _extract_phrases(track_id, user_id, tr_lines, native_lines, openrouter_key, model, target_lang):
    phrases = _collect_phrase_candidates(tr_lines)

    if not phrases:
        return

    if openrouter_key:
        translations = _translate_phrases_via_ai(phrases, openrouter_key, model, target_lang)

    else:
        translations = _match_phrases_to_native_lines(tr_lines, native_lines)

    saved = 0

    with get_db() as conn:
        cur = conn.cursor()

        for phrase in phrases:
            native = translations.get(phrase)

            if not native:
                continue

            cur.execute(
                'INSERT IGNORE INTO vocab (user_id, track_id, entry_type, word_tr, word_native, context_line) '
                'VALUES (%s, %s, %s, %s, %s, %s)',
                (user_id, track_id, 'phrase', phrase[:500], native[:500], None)
            )

            if cur.rowcount:
                saved += 1

    print(f'[vocab_extractor] track {track_id}: done, saved {saved} new phrases')

def _translate_words_via_ai(candidates, openrouter_key, model, target_lang):
    translations = {}
    word_contexts = [(word_tr, context) for word_tr, _fallback, context in candidates]

    for i in range(0, len(word_contexts), AI_BATCH_SIZE):
        chunk = word_contexts[i:i + AI_BATCH_SIZE]

        try:
            chunk_result = translate_words_batch_with_ai(chunk, target_lang, openrouter_key, model)

            translations.update(chunk_result)
        except Exception as e:
            print(f'[vocab_extractor] AI word batch failed, falling back to Wiktionary for this chunk — {e}')

            chunk_candidates = [c for c in candidates if c[0] in dict(chunk)]

            translations.update(_translate_words_via_wiktionary(chunk_candidates))

    return translations

def _translate_words_via_wiktionary(candidates):
    translations = {}

    with ThreadPoolExecutor(max_workers=WIKTIONARY_WORKERS) as pool:
        future_to_word = {
            pool.submit(_lookup_wiktionary, word_tr): word_tr
            for word_tr, _fallback, _context in candidates
        }

        for future in as_completed(future_to_word):
            word_tr = future_to_word[future]

            try:
                result = future.result()
            except:
                result = None

            if result:
                translations[word_tr] = result

    return translations

def _translate_phrases_via_ai(phrases, openrouter_key, model, target_lang):
    translations = {}

    for i in range(0, len(phrases), AI_BATCH_SIZE):
        chunk = phrases[i:i + AI_BATCH_SIZE]

        try:
            chunk_result = translate_phrases_batch_with_ai(chunk, target_lang, openrouter_key, model)

            translations.update(chunk_result)
        except Exception as e:
            print(f'[vocab_extractor] AI phrase batch failed, skipping this chunk — {e}')

    return translations

def _match_phrases_to_native_lines(tr_lines, native_lines):
    translations = {}

    for i, line in enumerate(tr_lines):
        tr_text = _line_text(line).strip()

        if not tr_text or i >= len(native_lines):
            continue

        native_text = _line_text(native_lines[i])

        if native_text:
            translations[tr_text] = native_text

    return translations

def _parse_content(raw):
    if isinstance(raw, list):
        return raw

    if isinstance(raw, str):
        try:
            return json.loads(raw)
        except:
            return [{'text': l} for l in raw.split('\n') if l.strip()]

    return []

def _collect_word_candidates(tr_lines, native_lines):
    candidates = []
    seen = set()

    for i, line in enumerate(tr_lines):
        tr_text = _line_text(line).strip()

        if not tr_text:
            continue

        native_text = _line_text(native_lines[i]) if i < len(native_lines) else ''

        tokens = re.findall(r'[a-zA-ZçğıİöüşÇĞÖÜŞ]{3,}', tr_text)

        for token in tokens:
            lower = token.lower()

            if lower in STOP_WORDS or lower in seen:
                continue

            seen.add(lower)

            candidates.append((lower, native_text, tr_text))

    return candidates

def _collect_phrase_candidates(tr_lines):
    phrases = []
    seen = set()

    for line in tr_lines:
        tr_text = _line_text(line).strip()

        if not tr_text or tr_text in seen:
            continue

        word_count = len(tr_text.split())

        if word_count < 2:
            continue

        seen.add(tr_text)

        phrases.append(tr_text)

    return phrases

def _lookup_wiktionary(word):
    try:
        r = requests.get(
            'https://en.wiktionary.org/w/api.php',
            params={
                'action': 'query',
                'titles': word,
                'prop': 'revisions',
                'rvprop': 'content',
                'rvslots': 'main',
                'format': 'json',
                'formatversion': '2'
            },
            headers={'User-Agent': 'vitlingo/1.0 (language learning app)'},
            timeout=5
        )

        if r.status_code != 200:
            return

        pages = r.json().get('query', {}).get('pages', [])

        if not pages or pages[0].get('missing'):
            return

        wikitext = (
            pages[0]
            .get('revisions', [{}])[0]
            .get('slots', {})
            .get('main', {})
            .get('content', '')
        )

        return _parse_wikitext_definition(wikitext)
    except:
        pass

def _parse_wikitext_definition(wikitext):
    tr_match = re.search(r'==Turkish==(.+?)(?:^==[^=]|\Z)', wikitext, re.DOTALL | re.MULTILINE)

    if not tr_match:
        return

    section = tr_match.group(1)

    for line in section.split('\n'):
        line = line.strip()

        if line.startswith('# ') and not line.startswith('## '):
            text = re.sub(r'\[\[(?:[^|\]]+\|)?([^\]]+)\]\]', r'\1', line[2:])
            text = re.sub(r'\{\{[^}]+\}\}', '', text)
            text = re.sub(r"'{2,}", '', text)
            text = re.sub(r'^[\s:;,.]+', '', text)
            text = text.strip(' .,;')

            if text and len(text) < 200:
                return text
