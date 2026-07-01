import json
from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from db.connection import get_db
from services.srs import sm2_update
from services.ai_translator import translate_word_with_ai, AiTranslationError

vocab_bp = Blueprint('vocab', __name__)


@vocab_bp.get('/')
@jwt_required()
def list_vocab():
    user_id = int(get_jwt_identity())
    track_id = request.args.get('track_id')
    due_only = request.args.get('due') == '1'
    entry_type = request.args.get('type')
    filters = ['v.user_id = %s']
    params = [user_id]

    if track_id:
        filters.append('v.track_id = %s')
        params.append(int(track_id))

    if due_only:
        filters.append('v.next_review <= CURDATE()')

    if entry_type in ('word', 'phrase'):
        filters.append('v.entry_type = %s')
        params.append(entry_type)

    where = ' AND '.join(filters)

    with get_db() as conn:
        cur = conn.cursor()
        cur.execute(
            f'SELECT v.*, t.artist, t.title FROM vocab v '
            f'JOIN tracks t ON t.id = v.track_id '
            f'WHERE {where} ORDER BY v.next_review ASC',
            params
        )
        rows = cur.fetchall()

    return jsonify(rows)

@vocab_bp.get('/due-count')
@jwt_required()
def due_count():
    user_id = int(get_jwt_identity())

    with get_db() as conn:
        cur = conn.cursor()
        cur.execute(
            'SELECT COUNT(*) as cnt FROM vocab WHERE user_id = %s AND next_review <= CURDATE()',
            (user_id,)
        )
        row = cur.fetchone()

    return jsonify(count=row['cnt'])

@vocab_bp.post('/review')
@jwt_required()
def review_word():
    user_id = int(get_jwt_identity())
    data = request.json
    vocab_id = data.get('vocab_id')
    quality = int(data.get('quality', 0))

    with get_db() as conn:
        cur = conn.cursor()
        cur.execute(
            'SELECT * FROM vocab WHERE id = %s AND user_id = %s',
            (vocab_id, user_id)
        )
        word = cur.fetchone()

        if not word:
            return jsonify(error='Not found'), 404

        new_ef, new_interval, new_reps, next_review = sm2_update(
            word['ease_factor'], word['interval'], word['repetitions'], quality
        )

        cur.execute(
            'UPDATE vocab SET ease_factor=%s, `interval`=%s, repetitions=%s, next_review=%s '
            'WHERE id=%s',
            (new_ef, new_interval, new_reps, next_review, vocab_id)
        )

    return jsonify(next_review=str(next_review), interval=new_interval)

@vocab_bp.get('/stats')
@jwt_required()
def vocab_stats():
    user_id = int(get_jwt_identity())

    with get_db() as conn:
        cur = conn.cursor()
        cur.execute('SELECT COUNT(*) as total FROM vocab WHERE user_id = %s', (user_id,))
        total = cur.fetchone()['total']

        cur.execute(
            "SELECT COUNT(*) as cnt FROM vocab WHERE user_id = %s AND entry_type = 'word'",
            (user_id,)
        )
        total_words = cur.fetchone()['cnt']

        cur.execute(
            "SELECT COUNT(*) as cnt FROM vocab WHERE user_id = %s AND entry_type = 'phrase'",
            (user_id,)
        )
        total_phrases = cur.fetchone()['cnt']

        cur.execute(
            'SELECT COUNT(*) as cnt FROM vocab WHERE user_id = %s AND repetitions >= 3',
            (user_id,)
        )
        learned = cur.fetchone()['cnt']

        cur.execute(
            'SELECT COUNT(*) as cnt FROM vocab WHERE user_id = %s AND next_review <= CURDATE()',
            (user_id,)
        )
        due = cur.fetchone()['cnt']

        cur.execute(
            'SELECT t.artist, t.title, COUNT(v.id) as word_count '
            'FROM vocab v JOIN tracks t ON t.id = v.track_id '
            'WHERE v.user_id = %s GROUP BY t.id, t.artist, t.title ORDER BY word_count DESC LIMIT 5',
            (user_id,)
        )
        top_tracks = cur.fetchall()

    return jsonify(
        total=total,
        total_words=total_words,
        total_phrases=total_phrases,
        learned=learned,
        due=due,
        top_tracks=top_tracks
    )

@vocab_bp.post('/<int:vocab_id>/translate-ai')
@jwt_required()
def translate_word_ai(vocab_id):
    user_id = int(get_jwt_identity())
    data = request.json or {}
    api_key = data.get('key')
    model = data.get('model', 'deepseek/deepseek-v4-flash')
    lang = data.get('lang', 'ru')

    if not api_key:
        return jsonify(error='OpenRouter key required'), 400

    with get_db() as conn:
        cur = conn.cursor()
        cur.execute(
            'SELECT * FROM vocab WHERE id = %s AND user_id = %s',
            (vocab_id, user_id)
        )
        word = cur.fetchone()

    if not word:
        return jsonify(error='Not found'), 404

    try:
        gloss = translate_word_with_ai(
            word['word_tr'], word['context_line'] or word['word_tr'], lang, api_key, model
        )
    except AiTranslationError as e:
        return jsonify(error=str(e)), 502

    with get_db() as conn:
        cur = conn.cursor()
        cur.execute(
            'UPDATE vocab SET word_native = %s WHERE id = %s AND user_id = %s',
            (gloss[:500], vocab_id, user_id)
        )

    return jsonify(id=vocab_id, word_native=gloss)
