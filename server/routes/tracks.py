import threading
import time
from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from db.connection import get_db
from services.yt import extract_yt_id
from services.yt_search import search_youtube
from services.vocab_extractor import extract_and_store_vocab
from services import progress_store
from extensions import socketio

tracks_bp = Blueprint('tracks', __name__)

_NS = 'youtube'


def _emit_batch_progress(user_id):
    snapshot = progress_store.get_progress(_NS, user_id)

    if snapshot:
        socketio.emit('youtube_batch_progress', snapshot, room=f'user_{user_id}')

@tracks_bp.get('/')
@jwt_required()
def list_tracks():
    user_id = int(get_jwt_identity())
    playlist_id = request.args.get('playlist_id')
    search = request.args.get('q', '')
    rating = request.args.get('rating')
    only_fav = request.args.get('favorite') == '1'
    only_unlistened = request.args.get('unlistened') == '1'
    has_video = request.args.get('has_video')
    has_lyrics = request.args.get('has_lyrics')
    direction = request.args.get('direction')
    sort = request.args.get('sort', 'artist')
    order = 'DESC' if request.args.get('order') == 'desc' else 'ASC'

    allowed_sorts = {'artist', 'title', 'rating', 'listened_at', 'created_at'}

    if sort not in allowed_sorts:
        sort = 'artist'

    filters = ['t.user_id = %s']
    params = [user_id]

    if playlist_id:
        filters.append('t.playlist_id = %s')
        params.append(int(playlist_id))

    if search:
        filters.append('(t.artist LIKE %s OR t.title LIKE %s)')
        params += [f'%{search}%', f'%{search}%']

    if rating:
        filters.append('t.rating = %s')
        params.append(int(rating))

    if only_fav:
        filters.append('t.is_favorite = 1')

    if only_unlistened:
        filters.append('t.is_listened = 0')

    if has_video == '1':
        filters.append("t.yt_id IS NOT NULL AND t.yt_id != ''")

    elif has_video == '0':
        filters.append("(t.yt_id IS NULL OR t.yt_id = '')")

    if has_lyrics == '1':
        filters.append("EXISTS (SELECT 1 FROM lyrics l WHERE l.track_id = t.id AND l.lang = 'tr')")

    elif has_lyrics == '0':
        filters.append("NOT EXISTS (SELECT 1 FROM lyrics l WHERE l.track_id = t.id AND l.lang = 'tr')")

    if direction == 'tr':
        filters.append("t.origin_lang = 'tr'")

    elif direction == 'native':
        filters.append("t.origin_lang != 'tr'")

    where = ' AND '.join(filters)

    with get_db() as conn:
        cur = conn.cursor()
        cur.execute(
            f'SELECT t.*, p.name as playlist_name, '
            f"EXISTS (SELECT 1 FROM lyrics l WHERE l.track_id = t.id AND l.lang = 'tr') as has_lyrics "
            f'FROM tracks t '
            f'LEFT JOIN playlists p ON p.id = t.playlist_id '
            f'WHERE {where} ORDER BY t.{sort} {order}',
            params
        )
        rows = cur.fetchall()

    return jsonify(rows)

@tracks_bp.post('/')
@jwt_required()
def add_track():
    user_id = int(get_jwt_identity())
    data = request.json
    artist = (data.get('artist') or '').strip()
    title = (data.get('title') or '').strip()
    yt_url = (data.get('yt_url') or '').strip()
    playlist_id = data.get('playlist_id')
    origin_lang = (data.get('origin_lang') or 'tr').strip().lower()

    if not artist or not title:
        return jsonify(error='Artist and title required'), 400

    yt_id = extract_yt_id(yt_url) if yt_url else None

    with get_db() as conn:
        cur = conn.cursor()
        cur.execute(
            'INSERT INTO tracks (user_id, playlist_id, artist, title, yt_id, origin_lang) '
            'VALUES (%s, %s, %s, %s, %s, %s)',
            (user_id, playlist_id, artist, title, yt_id, origin_lang)
        )
        track_id = cur.lastrowid

        cur.execute('SELECT * FROM tracks WHERE id = %s', (track_id,))
        track = cur.fetchone()

    return jsonify(track), 201

@tracks_bp.post('/import')
@jwt_required()
def import_tracks():
    user_id = int(get_jwt_identity())
    data = request.json
    lines = data.get('lines', [])
    playlist_id = data.get('playlist_id')

    inserted = 0
    updated = 0
    skipped = 0

    for line in lines:
        parsed = _parse_import_line(line)

        if not parsed:
            skipped += 1

            continue

        artist, title, rating, is_listened, is_favorite = parsed

        with get_db() as conn:
            cur = conn.cursor()
            cur.execute(
                'INSERT INTO tracks (user_id, playlist_id, artist, title, rating, is_listened, is_favorite) '
                'VALUES (%s, %s, %s, %s, %s, %s, %s) '
                'ON DUPLICATE KEY UPDATE '
                '  rating = VALUES(rating), '
                '  is_listened = VALUES(is_listened), '
                '  is_favorite = VALUES(is_favorite), '
                '  playlist_id = COALESCE(VALUES(playlist_id), playlist_id)',
                (user_id, playlist_id, artist, title, rating, int(is_listened), int(is_favorite))
            )

            if cur.rowcount == 1:
                inserted += 1

            elif cur.rowcount == 2:
                updated += 1

    return jsonify(imported=inserted, updated=updated, skipped=skipped)

def _parse_import_line(line):
    line = line.strip()

    if not line:
        return

    parts = line.split(' - ', 1)

    if len(parts) != 2:
        return

    artist, rest = parts
    artist = artist.strip()

    is_listened = '✅' in rest
    is_favorite = '🩷' in rest
    rating = rest.count('⭐')

    if rating > 5:
        rating = 5

    title = rest.split('✅')[0].split('⭐')[0].split('🩷')[0].strip()

    if not title:
        return

    return artist, title, rating, is_listened, is_favorite

@tracks_bp.get('/<int:track_id>')
@jwt_required()
def get_track(track_id):
    user_id = int(get_jwt_identity())

    with get_db() as conn:
        cur = conn.cursor()
        cur.execute('SELECT * FROM tracks WHERE id = %s AND user_id = %s', (track_id, user_id))
        track = cur.fetchone()

    if not track:
        return jsonify(error='Not found'), 404

    return jsonify(track)

@tracks_bp.patch('/<int:track_id>')
@jwt_required()
def update_track(track_id):
    user_id = int(get_jwt_identity())

    data = request.json

    allowed = {'rating', 'is_favorite', 'is_listened', 'playlist_id', 'yt_id', 'artist', 'title', 'origin_lang'}
    updates = {k: v for k, v in data.items() if k in allowed}

    if not updates:
        return jsonify(error='Nothing to update'), 400

    was_not_listened = False

    if 'is_listened' in updates and updates['is_listened']:
        updates['listened_at'] = None
        was_not_listened = True

    identity_fields = {'artist', 'title', 'origin_lang'}
    touched_identity_fields = identity_fields & updates.keys()
    should_clear_lyrics = False

    if touched_identity_fields:
        with get_db() as conn:
            cur = conn.cursor()
            cur.execute(
                'SELECT artist, title, origin_lang FROM tracks WHERE id = %s AND user_id = %s',
                (track_id, user_id)
            )
            before = cur.fetchone()

        if before:
            should_clear_lyrics = any(updates[f] != before[f] for f in touched_identity_fields)

    set_parts = []
    values = []

    for k, v in updates.items():
        if k == 'listened_at' and was_not_listened:
            set_parts.append('listened_at = NOW()')

        else:
            set_parts.append(f'{k} = %s')
            values.append(v)

    set_clause = ', '.join(set_parts)
    values += [track_id, user_id]

    with get_db() as conn:
        cur = conn.cursor()
        cur.execute(
            f'UPDATE tracks SET {set_clause} WHERE id = %s AND user_id = %s',
            values
        )

        if cur.rowcount == 0:
            return jsonify(error='Not found'), 404

        if should_clear_lyrics:
            cur.execute('DELETE FROM lyrics WHERE track_id = %s', (track_id,))

        cur.execute('SELECT * FROM tracks WHERE id = %s', (track_id,))
        track = cur.fetchone()

    vocab_will_extract = False

    if data.get('is_listened') and track['is_listened']:
        with get_db() as conn:
            cur = conn.cursor()
            cur.execute(
                'SELECT id FROM lyrics WHERE track_id = %s AND lang = %s LIMIT 1',
                (track_id, 'tr')
            )
            has_lyrics = cur.fetchone() is not None

        if has_lyrics:
            vocab_will_extract = True

            openrouter_key = data.get('openrouter_key')
            model = data.get('model', 'deepseek/deepseek-v4-flash')
            target_lang = data.get('target_lang', 'ru')

            extract_and_store_vocab(track_id, user_id, openrouter_key, model, target_lang)

    response = dict(track)
    response['vocab_will_extract'] = vocab_will_extract
    response['lyrics_cleared'] = should_clear_lyrics

    return jsonify(response)

@tracks_bp.delete('/<int:track_id>')
@jwt_required()
def delete_track(track_id):
    user_id = int(get_jwt_identity())

    with get_db() as conn:
        cur = conn.cursor()
        cur.execute('DELETE FROM tracks WHERE id = %s AND user_id = %s', (track_id, user_id))

    return jsonify(ok=True)

@tracks_bp.get('/playlists')
@jwt_required()
def list_playlists():
    user_id = int(get_jwt_identity())

    with get_db() as conn:
        cur = conn.cursor()
        cur.execute(
            'SELECT p.*, COUNT(t.id) as track_count FROM playlists p '
            'LEFT JOIN tracks t ON t.playlist_id = p.id '
            'WHERE p.user_id = %s GROUP BY p.id ORDER BY p.name',
            (user_id,)
        )
        rows = cur.fetchall()

    return jsonify(rows)

@tracks_bp.post('/playlists')
@jwt_required()
def create_playlist():
    user_id = int(get_jwt_identity())
    name = (request.json.get('name') or '').strip()

    if not name:
        return jsonify(error='Name required'), 400

    with get_db() as conn:
        cur = conn.cursor()
        cur.execute(
            'INSERT INTO playlists (user_id, name) VALUES (%s, %s)',
            (user_id, name)
        )
        pl_id = cur.lastrowid

        cur.execute('SELECT * FROM playlists WHERE id = %s', (pl_id,))
        pl = cur.fetchone()

    return jsonify(pl), 201

@tracks_bp.delete('/playlists/<int:pl_id>')
@jwt_required()
def delete_playlist(pl_id):
    user_id = int(get_jwt_identity())

    with get_db() as conn:
        cur = conn.cursor()
        cur.execute('DELETE FROM playlists WHERE id = %s AND user_id = %s', (pl_id, user_id))

    return jsonify(ok=True)

tracks_bp.post('/<int:track_id>/find-on-youtube')
@jwt_required()
def find_on_youtube(track_id):
    user_id = int(get_jwt_identity())
    youtube_api_key = request.json.get('youtube_api_key') if request.json else None
 
    with get_db() as conn:
        cur = conn.cursor()
        cur.execute(
            'SELECT * FROM tracks WHERE id = %s AND user_id = %s',
            (track_id, user_id)
        )
        track = cur.fetchone()
 
    if not track:
        return jsonify(error='Not found'), 404
 
    query = track['artist'] + ' ' + track['title']
    yt_id = search_youtube(query, youtube_api_key)
 
    if not yt_id:
        if not youtube_api_key:
            return jsonify(error='YouTube API key not set — add it in Settings'), 400
 
        return jsonify(error='No YouTube match found for this track'), 400
 
    with get_db() as conn:
        cur = conn.cursor()
        cur.execute(
            'UPDATE tracks SET yt_id = %s WHERE id = %s AND user_id = %s',
            (yt_id, track_id, user_id)
        )
 
        cur.execute('SELECT * FROM tracks WHERE id = %s', (track_id,))
        updated = cur.fetchone()
 
    return jsonify(updated)

@tracks_bp.get('/find-on-youtube-progress')
@jwt_required()
def find_on_youtube_progress():
    return get_youtube_batch_progress()

@tracks_bp.post('/find-on-youtube-batch')
@jwt_required()
def find_on_youtube_batch():
    user_id = int(get_jwt_identity())
    limit = 100
    youtube_api_key = request.json.get('youtube_api_key') if request.json else None

    existing = progress_store.get_progress(_NS, user_id)

    if existing and existing.get('status') == 'running':
        return jsonify(error='A search is already running'), 409

    with get_db() as conn:
        cur = conn.cursor()
        cur.execute(
            'SELECT id, artist, title FROM tracks '
            'WHERE user_id = %s AND (yt_id IS NULL OR yt_id = %s) '
            'LIMIT %s',
            (user_id, '', limit)
        )
        tracks = cur.fetchall()

    progress_store.set_progress(_NS, user_id, {
        'status': 'running',
        'total': len(tracks),
        'processed': 0,
        'found': 0,
        'failed': 0,
        'current_query': None,
        'last_found': None,
        'stopped_early': False
    })

    _emit_batch_progress(user_id)

    t = threading.Thread(target=_run_batch_search, args=(user_id, tracks, youtube_api_key), daemon=True)
    t.start()

    return jsonify(started=True, total=len(tracks))

def _run_batch_search(user_id, tracks, youtube_api_key):
    consecutive_failures = 0

    try:
        for track in tracks:
            query = track['artist'] + ' ' + track['title']

            progress_store.update_progress(_NS, user_id, current_query=query)

            _emit_batch_progress(user_id)

            try:
                yt_id = search_youtube(query, youtube_api_key)
            except Exception as e:
                print(f'[find_on_youtube_batch] search_youtube failed for "{query}": {e}')
                
                yt_id = None

            current = progress_store.get_progress(_NS, user_id) or {}

            if yt_id:
                try:
                    with get_db() as conn:
                        cur = conn.cursor()
                        cur.execute(
                            'UPDATE tracks SET yt_id = %s WHERE id = %s AND user_id = %s',
                            (yt_id, track['id'], user_id)
                        )
                except Exception as e:
                    print(f'[find_on_youtube_batch] failed to save yt_id for "{query}": {e}')
                    
                    yt_id = None

            if yt_id:
                consecutive_failures = 0

                progress_store.update_progress(
                    _NS, user_id,
                    found=current.get('found', 0) + 1,
                    last_found=query
                )

            else:
                consecutive_failures += 1

                progress_store.update_progress(_NS, user_id, failed=current.get('failed', 0) + 1)

            current = progress_store.get_progress(_NS, user_id) or {}
            progress_store.update_progress(_NS, user_id, processed=current.get('processed', 0) + 1)

            if consecutive_failures >= 15:
                print(f'[find_on_youtube_batch] stopping early after {consecutive_failures} consecutive failures — likely rate limited')

                progress_store.update_progress(_NS, user_id, stopped_early=True)

                _emit_batch_progress(user_id)

                break

            _emit_batch_progress(user_id)

            time.sleep(1.2)
    except Exception as e:
        print(f'[find_on_youtube_batch] batch crashed: {e}')

        progress_store.update_progress(_NS, user_id, stopped_early=True)
    finally:
        progress_store.update_progress(_NS, user_id, status='done', current_query=None)

        _emit_batch_progress(user_id)

def get_youtube_batch_progress():
    user_id = int(get_jwt_identity())

    progress = progress_store.get_progress(_NS, user_id)

    if not progress:
        return jsonify(status='idle')

    return jsonify(progress)

@tracks_bp.post('/<int:track_id>/reextract-vocab')
@jwt_required()
def reextract_vocab(track_id):
    user_id = int(get_jwt_identity())
    data = request.json or {}

    with get_db() as conn:
        cur = conn.cursor()
        cur.execute(
            'SELECT id FROM tracks WHERE id = %s AND user_id = %s',
            (track_id, user_id)
        )

        if not cur.fetchone():
            return jsonify(error='Not found'), 404

        cur.execute(
            'SELECT id FROM lyrics WHERE track_id = %s AND lang = %s LIMIT 1',
            (track_id, 'tr')
        )

        if not cur.fetchone():
            return jsonify(error='No Turkish lyrics found — fetch lyrics first'), 400

        cur.execute(
            'DELETE FROM vocab WHERE track_id = %s AND user_id = %s',
            (track_id, user_id)
        )
        deleted = cur.rowcount

    openrouter_key = data.get('openrouter_key')
    model = data.get('model', 'deepseek/deepseek-v4-flash')
    target_lang = data.get('target_lang', 'ru')

    extract_and_store_vocab(track_id, user_id, openrouter_key, model, target_lang)

    return jsonify(deleted=deleted, started=True)
