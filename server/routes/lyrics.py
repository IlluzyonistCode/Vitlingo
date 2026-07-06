import threading
import json
from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from db.connection import get_db
from services.lyrics_fetcher import fetch_lyrics_all_sources
from services.ai_translator import translate_with_ai, translate_word_with_ai, AiTranslationError

lyrics_bp = Blueprint('lyrics', __name__)

_lyrics_batch_progress = {}
_lyrics_batch_lock = threading.Lock()


@lyrics_bp.get('/<int:track_id>')
@jwt_required()
def get_lyrics(track_id):
    user_id = int(get_jwt_identity())

    with get_db() as conn:
        cur = conn.cursor()
        cur.execute('SELECT id FROM tracks WHERE id = %s AND user_id = %s', (track_id, user_id))

        if not cur.fetchone():
            return jsonify(error='Not found'), 404

        cur.execute(
            'SELECT * FROM lyrics WHERE track_id = %s ORDER BY lang, source',
            (track_id,)
        )
        rows = cur.fetchall()

    result = []

    for r in rows:
        row = dict(r)

        if isinstance(row.get('content'), str):
            try:
                row['content'] = json.loads(row['content'])
            except Exception:
                pass

        result.append(row)

    return jsonify(result)

@lyrics_bp.post('/<int:track_id>/fetch')
@jwt_required()
def fetch_lyrics(track_id):
    user_id = int(get_jwt_identity())
    lang = request.json.get('lang', 'ru')
    musixmatch_key = request.json.get('musixmatch_key')

    with get_db() as conn:
        cur = conn.cursor()
        cur.execute(
            'SELECT artist, title FROM tracks WHERE id = %s AND user_id = %s',
            (track_id, user_id)
        )
        track = cur.fetchone()

    if not track:
        return jsonify(error='Not found'), 404

    results = fetch_lyrics_all_sources(track['artist'], track['title'], lang, musixmatch_key)

    saved = []

    for item in results:
        with get_db() as conn:
            cur = conn.cursor()
            cur.execute(
                'INSERT INTO lyrics (track_id, lang, source, content) '
                'VALUES (%s, %s, %s, %s) '
                'ON DUPLICATE KEY UPDATE content = VALUES(content)',
                (track_id, item['lang'], item['source'], item['content'])
            )
            cur.execute(
                'SELECT * FROM lyrics WHERE track_id=%s AND lang=%s AND source=%s',
                (track_id, item['lang'], item['source'])
            )
            row = cur.fetchone()

            if row:
                row = dict(row)

                if isinstance(row.get('content'), str):
                    try:
                        row['content'] = json.loads(row['content'])
                    except Exception:
                        pass

                saved.append(row)

    return jsonify(saved)

@lyrics_bp.post('/<int:track_id>/translate-ai')
@jwt_required()
def translate_ai(track_id):
    user_id = int(get_jwt_identity())
    data = request.json
    openrouter_key = data.get('key')
    model = data.get('model', 'deepseek/deepseek-v4-flash')
    lang = data.get('lang', 'ru')

    if not openrouter_key:
        return jsonify(error='OpenRouter key required'), 400

    with get_db() as conn:
        cur = conn.cursor()
        cur.execute(
            'SELECT artist, title FROM tracks WHERE id = %s AND user_id = %s',
            (track_id, user_id)
        )
        track = cur.fetchone()

        cur.execute(
            'SELECT content FROM lyrics WHERE track_id = %s AND lang = %s LIMIT 1',
            (track_id, 'tr')
        )
        original = cur.fetchone()

    if not track or not original:
        return jsonify(error='Original Turkish lyrics not found'), 404

    raw_content = original['content']

    if isinstance(raw_content, str):
        try:
            raw_content = json.loads(raw_content)
        except Exception:
            pass

    try:
        translated_json = translate_with_ai(raw_content, lang, openrouter_key, model)
    except AiTranslationError as e:
        return jsonify(error=str(e)), 502

    with get_db() as conn:
        cur = conn.cursor()
        cur.execute(
            'INSERT INTO lyrics (track_id, lang, source, content) '
            'VALUES (%s, %s, %s, %s) '
            'ON DUPLICATE KEY UPDATE content = VALUES(content)',
            (track_id, lang, 'ai', translated_json)
        )
        cur.execute(
            'SELECT * FROM lyrics WHERE track_id=%s AND lang=%s AND source=%s',
            (track_id, lang, 'ai')
        )
        row = dict(cur.fetchone())

    if isinstance(row.get('content'), str):
        try:
            row['content'] = json.loads(row['content'])
        except Exception:
            pass

    return jsonify(row)

@lyrics_bp.put('/<int:track_id>/edit')
@jwt_required()
def edit_lyrics(track_id):
    user_id = int(get_jwt_identity())
    data = request.json
    lang = data.get('lang')
    source = data.get('source', 'custom')
    content = data.get('content')

    if not lang or not content:
        return jsonify(error='lang and content required'), 400

    content_str = json.dumps(content) if not isinstance(content, str) else content

    with get_db() as conn:
        cur = conn.cursor()
        cur.execute('SELECT id FROM tracks WHERE id = %s AND user_id = %s', (track_id, user_id))

        if not cur.fetchone():
            return jsonify(error='Not found'), 404

        cur.execute(
            'INSERT INTO lyrics (track_id, lang, source, content) '
            'VALUES (%s, %s, %s, %s) '
            'ON DUPLICATE KEY UPDATE content = VALUES(content)',
            (track_id, lang, source, content_str)
        )
        cur.execute(
            'SELECT * FROM lyrics WHERE track_id=%s AND lang=%s AND source=%s',
            (track_id, lang, source)
        )
        row = dict(cur.fetchone())

    if isinstance(row.get('content'), str):
        try:
            row['content'] = json.loads(row['content'])
        except Exception:
            pass

    return jsonify(row)

@lyrics_bp.get('/fetch-batch-progress')
@jwt_required()
def fetch_lyrics_batch_progress():
    user_id = int(get_jwt_identity())

    with _lyrics_batch_lock:
        progress = _lyrics_batch_progress.get(user_id)

    if not progress:
        return jsonify(status='idle')

    return jsonify(progress)

@lyrics_bp.post('/fetch-batch')
@jwt_required()
def fetch_lyrics_batch():
    user_id = int(get_jwt_identity())
    data = request.json or {}
    limit = min(int(data.get('limit', 50)), 100)
    target_lang = data.get('target_lang', 'ru')
    openrouter_key = data.get('openrouter_key')
    musixmatch_key = data.get('musixmatch_key')
    model = data.get('model', 'deepseek/deepseek-v4-flash')

    with _lyrics_batch_lock:
        existing = _lyrics_batch_progress.get(user_id)

        if existing and existing['status'] == 'running':
            return jsonify(error='A lyrics fetch is already running'), 409

    with get_db() as conn:
        cur = conn.cursor()
        cur.execute(
            'SELECT t.id, t.artist, t.title, '
            '  (SELECT COUNT(*) FROM lyrics WHERE track_id = t.id AND lang = %s) as has_original, '
            '  (SELECT COUNT(*) FROM lyrics WHERE track_id = t.id AND lang = %s) as has_translation '
            'FROM tracks t '
            'WHERE t.user_id = %s '
            'HAVING has_original = 0 OR has_translation = 0 '
            'LIMIT %s',
            ('tr', target_lang, user_id, limit)
        )
        tracks = cur.fetchall()

    with _lyrics_batch_lock:
        _lyrics_batch_progress[user_id] = {
            'status': 'running',
            'total': len(tracks),
            'processed': 0,
            'found': 0,
            'failed': 0,
            'current_query': None,
            'last_found': None
        }

    t = threading.Thread(
        target=_run_lyrics_batch,
        args=(user_id, tracks, target_lang, openrouter_key, musixmatch_key, model),
        daemon=True
    )
    t.start()

    return jsonify(started=True, total=len(tracks))

def _run_lyrics_batch(user_id, tracks, target_lang, openrouter_key, musixmatch_key, model):
    for track in tracks:
        query = track['artist'] + ' - ' + track['title']

        with _lyrics_batch_lock:
            _lyrics_batch_progress[user_id]['current_query'] = query

        got_something = False

        if not track['has_original']:
            results = fetch_lyrics_all_sources(track['artist'], track['title'], target_lang, musixmatch_key)

            for item in results:
                with get_db() as conn:
                    cur = conn.cursor()
                    cur.execute(
                        'INSERT INTO lyrics (track_id, lang, source, content) '
                        'VALUES (%s, %s, %s, %s) '
                        'ON DUPLICATE KEY UPDATE content = VALUES(content)',
                        (track['id'], item['lang'], item['source'], item['content'])
                    )

                if item['lang'] == 'tr':
                    got_something = True

                if item['lang'] == target_lang:
                    got_something = True

        if openrouter_key:
            with get_db() as conn:
                cur = conn.cursor()
                cur.execute(
                    'SELECT content FROM lyrics WHERE track_id = %s AND lang = %s LIMIT 1',
                    (track['id'], 'tr')
                )
                original = cur.fetchone()

                cur.execute(
                    'SELECT id FROM lyrics WHERE track_id = %s AND lang = %s LIMIT 1',
                    (track['id'], target_lang)
                )
                has_translation_now = cur.fetchone() is not None

            if original and not has_translation_now:
                raw_content = original['content']

                if isinstance(raw_content, str):
                    try:
                        raw_content = json.loads(raw_content)
                    except Exception:
                        pass

                try:
                    translated_json = translate_with_ai(raw_content, target_lang, openrouter_key, model)

                    with get_db() as conn:
                        cur = conn.cursor()
                        cur.execute(
                            'INSERT INTO lyrics (track_id, lang, source, content) '
                            'VALUES (%s, %s, %s, %s) '
                            'ON DUPLICATE KEY UPDATE content = VALUES(content)',
                            (track['id'], target_lang, 'ai', translated_json)
                        )

                    got_something = True
                except AiTranslationError as e:
                    print(f'[fetch_lyrics_batch] AI translation failed for "{query}": {e}')

        with _lyrics_batch_lock:
            _lyrics_batch_progress[user_id]['processed'] += 1

            if got_something:
                _lyrics_batch_progress[user_id]['found'] += 1
                _lyrics_batch_progress[user_id]['last_found'] = query

            else:
                _lyrics_batch_progress[user_id]['failed'] += 1

    with _lyrics_batch_lock:
        _lyrics_batch_progress[user_id]['status'] = 'done'
        _lyrics_batch_progress[user_id]['current_query'] = None

@lyrics_bp.post('/translate-word')
@jwt_required()
def translate_word_tooltip():
    user_id = int(get_jwt_identity())
    data = request.json or {}
    word = (data.get('word') or '').strip()
    context_line = (data.get('context_line') or '').strip()
    direction = data.get('direction', 'tr_to_native')
    target_lang = data.get('target_lang', 'ru')
    openrouter_key = data.get('openrouter_key')
    model = data.get('model', 'deepseek/deepseek-v4-flash')

    if not word:
        return jsonify(error='word is required'), 400

    if not openrouter_key:
        return jsonify(error='OpenRouter key required for word lookup'), 400

    try:
        if direction == 'native_to_tr':
            gloss = translate_word_with_ai(word, context_line, 'tr', openrouter_key, model, source_lang=target_lang)
        
        else:
            gloss = translate_word_with_ai(word, context_line, target_lang, openrouter_key, model, source_lang='tr')
    except AiTranslationError as e:
        return jsonify(error=str(e)), 502

    return jsonify(word=word, gloss=gloss)
