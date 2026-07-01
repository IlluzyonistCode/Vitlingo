import json
import random
from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from db.connection import get_db
from services.srs import sm2_update
from services.ai_checker import check_answer_with_ai

train_bp = Blueprint('train', __name__)

MODES = {'cloze', 'translate_to_tr', 'translate_to_native', 'flashcard', 'dictation', 'construct'}


@train_bp.post('/session/start')
@jwt_required()
def start_session():
    user_id = int(get_jwt_identity())
    data = request.json
    mode = data.get('mode', 'flashcard')
    playlist_id = data.get('playlist_id')
    track_id = data.get('track_id')
    count = min(int(data.get('count', 20)), 100)

    if mode not in MODES:
        return jsonify(error='Invalid mode'), 400

    vocab_filters = ['v.user_id = %s']
    params = [user_id]

    if track_id:
        vocab_filters.append('v.track_id = %s')
        params.append(int(track_id))
    elif playlist_id:
        vocab_filters.append(
            'v.track_id IN (SELECT id FROM tracks WHERE playlist_id = %s AND user_id = %s)'
        )
        params += [int(playlist_id), user_id]

    if mode == 'flashcard':
        vocab_filters.append('v.next_review <= CURDATE()')

    where = ' AND '.join(vocab_filters)
    lines_map = {}

    with get_db() as conn:
        cur = conn.cursor()
        cur.execute(
            f'SELECT v.*, t.artist, t.title FROM vocab v '
            f'JOIN tracks t ON t.id = v.track_id '
            f'WHERE {where} ORDER BY v.next_review ASC, v.ease_factor ASC LIMIT %s',
            params + [count]
        )
        words = cur.fetchall()

        if not words:
            return jsonify(error='No vocabulary available for this selection'), 404

        if mode in {'cloze', 'construct'}:
            track_ids = list({w['track_id'] for w in words})

            for tid in track_ids:
                cur.execute(
                    'SELECT content FROM lyrics WHERE track_id = %s AND lang = %s LIMIT 1',
                    (tid, 'tr')
                )
                row = cur.fetchone()

                if row:
                    raw = row['content']

                    if isinstance(raw, str):
                        try:
                            raw = json.loads(raw)
                        except Exception:
                            raw = []

                    lines_map[tid] = raw

        cur.execute(
            'INSERT INTO train_sessions (user_id, mode, total) VALUES (%s, %s, %s)',
            (user_id, mode, len(words))
        )
        session_id = cur.lastrowid

    tasks = _build_tasks(mode, words, lines_map)

    return jsonify(session_id=session_id, tasks=tasks, total=len(tasks))


def _build_tasks(mode, words, lines_map):
    tasks = []

    for w in words:
        base = {
            'vocab_id': w['id'],
            'mode': mode,
            'word_tr': w['word_tr'],
            'word_native': w['word_native'],
        }

        if mode == 'flashcard':
            tasks.append({**base, 'prompt': w['word_tr'], 'reveal': w['word_native']})

        elif mode == 'translate_to_native':
            tasks.append({**base, 'prompt': w['word_tr']})

        elif mode == 'translate_to_tr':
            tasks.append({**base, 'prompt': w['word_native']})

        elif mode == 'dictation':
            tasks.append({**base, 'prompt': w['word_native']})

        elif mode == 'cloze':
            context = _find_context_line(w['word_tr'], lines_map.get(w['track_id'], []))

            if context:
                blanked = context.replace(w['word_tr'], '___', 1)

                tasks.append({**base, 'prompt': blanked, 'full_line': context})
            else:
                # fallback: no context line found, use native as prompt
                tasks.append({**base, 'mode': 'translate_to_tr', 'prompt': w['word_native']})

        elif mode == 'construct':
            line = _find_context_line(w['word_tr'], lines_map.get(w['track_id'], []))

            if line:
                shuffled = line.split()

                random.shuffle(shuffled)

                tasks.append({**base, 'prompt': 'Arrange words into the correct sentence:', 'words': shuffled, 'answer': line})
            else:
                tasks.append({**base, 'mode': 'translate_to_tr', 'prompt': w['word_native']})

    return tasks


def _find_context_line(word, lines):
    if not lines:
        return

    for line in lines:
        text = line.get('text', '') if isinstance(line, dict) else str(line)

        if word.lower() in text.lower():
            return text

@train_bp.post('/session/<int:session_id>/answer')
@jwt_required()
def submit_answer(session_id):
    user_id = int(get_jwt_identity())
    data = request.json
    vocab_id = data.get('vocab_id')
    given = (data.get('given') or '').strip()
    mode = data.get('mode')
    openrouter_key = data.get('key')
    model = data.get('model', 'deepseek/deepseek-v4-flash')

    with get_db() as conn:
        cur = conn.cursor()
        cur.execute(
            'SELECT * FROM vocab WHERE id = %s AND user_id = %s',
            (vocab_id, user_id)
        )
        word = cur.fetchone()

        if not word:
            return jsonify(error='Word not found'), 404

        needs_ai = mode in {'translate_to_tr', 'translate_to_native', 'cloze', 'construct', 'dictation'}

        if needs_ai and openrouter_key:
            result = check_answer_with_ai(
                given, word['word_tr'], word['word_native'], mode, openrouter_key, model
            )
            correct = result['correct']
            feedback = result.get('feedback')
            quality = 5 if correct else 2
        else:
            if mode in {'flashcard', 'translate_to_native'}:
                expected = word['word_native']
            else:
                expected = word['word_tr']

            correct = given.lower() == expected.lower()
            feedback = None
            quality = 5 if correct else 1

        new_ef, new_interval, new_reps, next_review = sm2_update(
            word['ease_factor'], word['interval'], word['repetitions'], quality
        )

        cur.execute(
            'UPDATE vocab SET ease_factor=%s, `interval`=%s, repetitions=%s, next_review=%s WHERE id=%s',
            (new_ef, new_interval, new_reps, next_review, vocab_id)
        )

        cur.execute(
            'INSERT INTO train_answers (session_id, vocab_id, given_ans, correct) VALUES (%s,%s,%s,%s)',
            (session_id, vocab_id, given, int(correct))
        )

        if correct:
            cur.execute(
                'UPDATE train_sessions SET score = score + 1 '
                'WHERE id = %s AND user_id = %s',
                (session_id, user_id)
            )

        _record_activity(cur, user_id, 10 if correct else 3)

    expected_out = word['word_tr'] if mode == 'translate_to_tr' else word['word_native']

    return jsonify(correct=correct, feedback=feedback, expected=expected_out)


@train_bp.post('/session/<int:session_id>/finish')
@jwt_required()
def finish_session(session_id):
    user_id = int(get_jwt_identity())

    with get_db() as conn:
        cur = conn.cursor()
        cur.execute(
            'UPDATE train_sessions SET finished_at = NOW() WHERE id = %s AND user_id = %s',
            (session_id, user_id)
        )

        if cur.rowcount == 0:
            return jsonify(error='Session not found'), 404

        cur.execute('SELECT * FROM train_sessions WHERE id = %s', (session_id,))
        row = cur.fetchone()

    return jsonify(row)


def _record_activity(cur, user_id, xp):
    cur.execute(
        'INSERT INTO activity (user_id, day, xp) VALUES (%s, CURDATE(), %s) '
        'ON DUPLICATE KEY UPDATE xp = xp + VALUES(xp)',
        (user_id, xp)
    )
