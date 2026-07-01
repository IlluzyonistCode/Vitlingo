import requests
import threading
import json
import re
from concurrent.futures import ThreadPoolExecutor, as_completed
from db.connection import get_db
from services.ai_translator import translate_words_batch_with_ai, translate_phrases_batch_with_ai, AiTranslationError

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

            cur.execute(
                'SELECT content FROM lyrics WHERE track_id = %s AND lang = %s LIMIT 1',
                (track_id, 'tr')
            )

            tr_row = cur.fetchone()

            cur.execute(
                'SELECT content, lang FROM lyrics WHERE track_id = %s AND lang != %s LIMIT 1',
                (track_id, 'tr')
            )

            native_row = cur.fetchone()

        if not tr_row:
            print(f'[vocab_extractor] track {track_id}: no Turkish lyrics in DB, nothing to extract')

            return

        tr_lines = _parse_content(tr_row['content'])

        if not tr_lines:
            print(f'[vocab_extractor] track {track_id}: lyrics row exists but content is empty/unparseable')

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

    with get_db() as conn:
        cur = conn.cursor()

        for word_tr, fallback_native, context in candidates:
            word_native = translations.get(word_tr) or _short_native_guess(fallback_native) or word_tr

            cur.execute(
                'INSERT IGNORE INTO vocab (user_id, track_id, entry_type, word_tr, word_native, context_line) '
                'VALUES (%s, %s, %s, %s, %s, %s)',
                (user_id, track_id, 'word', word_tr, word_native[:500], context[:500] if context else None)
            )

            if cur.rowcount:
                saved += 1

    print(f'[vocab_extractor] track {track_id}: done, saved {saved} new words')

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
        except AiTranslationError as e:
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
            except Exception:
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
        except AiTranslationError as e:
            print(f'[vocab_extractor] AI phrase batch failed, skipping this chunk — {e}')

    return translations

def _match_phrases_to_native_lines(tr_lines, native_lines):
    translations = {}

    for i, line in enumerate(tr_lines):
        tr_text = line.get('text', '') if isinstance(line, dict) else str(line)
        tr_text = tr_text.strip()

        if not tr_text or i >= len(native_lines):
            continue

        n = native_lines[i]

        if isinstance(n, dict):
            native_text = n.get('translation') or n.get('text', '')

        else:
            native_text = str(n)

        if native_text:
            translations[tr_text] = native_text

    return translations

def _parse_content(raw):
    if isinstance(raw, list):
        return raw

    if isinstance(raw, str):
        try:
            return json.loads(raw)
        except Exception:
            return [{'text': l} for l in raw.split('\n') if l.strip()]

    return []

def _short_native_guess(native_line):
    if not native_line:
        return

    stripped = native_line.strip()
    word_count = len(stripped.split())

    if word_count <= 3 and len(stripped) < 40:
        return stripped

def _collect_word_candidates(tr_lines, native_lines):
    candidates = []
    seen = set()

    for i, line in enumerate(tr_lines):
        tr_text = line.get('text', '') if isinstance(line, dict) else str(line)
        tr_text = tr_text.strip()

        if not tr_text:
            continue

        native_text = ''

        if i < len(native_lines):
            n = native_lines[i]

            if isinstance(n, dict):
                native_text = n.get('translation') or n.get('text', '')

            else:
                native_text = str(n)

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
        tr_text = line.get('text', '') if isinstance(line, dict) else str(line)
        tr_text = tr_text.strip()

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
    except Exception:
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
