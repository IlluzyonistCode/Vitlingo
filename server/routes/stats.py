from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from db.connection import get_db
from datetime import date, timedelta

stats_bp = Blueprint('stats', __name__)


@stats_bp.get('/')
@jwt_required()
def get_stats():
    user_id = int(get_jwt_identity())

    with get_db() as conn:
        cur = conn.cursor()

        cur.execute('SELECT COUNT(*) as total FROM tracks WHERE user_id = %s', (user_id,))
        total_tracks = cur.fetchone()['total']

        cur.execute(
            'SELECT COUNT(*) as cnt FROM tracks WHERE user_id = %s AND is_listened = 1',
            (user_id,)
        )
        listened = cur.fetchone()['cnt']

        cur.execute(
            'SELECT COUNT(*) as cnt FROM tracks WHERE user_id = %s AND is_favorite = 1',
            (user_id,)
        )
        favorites = cur.fetchone()['cnt']

        cur.execute(
            'SELECT COUNT(*) as cnt FROM train_sessions WHERE user_id = %s AND finished_at IS NOT NULL',
            (user_id,)
        )
        sessions = cur.fetchone()['cnt']

        cur.execute(
            'SELECT COALESCE(SUM(score),0) as s, COALESCE(SUM(total),0) as t '
            'FROM train_sessions WHERE user_id = %s AND finished_at IS NOT NULL',
            (user_id,)
        )
        acc = cur.fetchone()

        accuracy = round(acc['s'] / acc['t'] * 100, 1) if acc['t'] > 0 else 0

        cur.execute('SELECT COUNT(*) as cnt FROM vocab WHERE user_id = %s', (user_id,))
        vocab_total = cur.fetchone()['cnt']

        cur.execute(
            'SELECT day, xp FROM activity WHERE user_id = %s ORDER BY day DESC LIMIT 365',
            (user_id,)
        )

        activity = [{'day': str(r['day']), 'xp': r['xp']} for r in cur.fetchall()]

        streak = _calc_streak(activity)

        cur.execute(
            'SELECT artist, COUNT(*) as cnt FROM tracks '
            'WHERE user_id = %s AND is_listened = 1 '
            'GROUP BY artist ORDER BY cnt DESC LIMIT 10',
            (user_id,)
        )
        top_artists = cur.fetchall()

        cur.execute(
            'SELECT rating, COUNT(*) as cnt FROM tracks '
            'WHERE user_id = %s AND rating > 0 '
            'GROUP BY rating ORDER BY rating',
            (user_id,)
        )
        rating_dist = cur.fetchall()

        cur.execute(
            'SELECT COUNT(*) as cnt FROM tracks '
            'WHERE user_id = %s AND is_listened = 1 '
            'AND listened_at >= NOW() - INTERVAL 7 DAY',
            (user_id,)
        )
        week = cur.fetchone()['cnt']

        cur.execute(
            'SELECT COUNT(*) as cnt FROM tracks '
            'WHERE user_id = %s AND is_listened = 1 '
            'AND listened_at >= NOW() - INTERVAL 30 DAY',
            (user_id,)
        )
        month = cur.fetchone()['cnt']

    return jsonify(
        total_tracks=total_tracks,
        listened=listened,
        favorites=favorites,
        sessions=sessions,
        accuracy=accuracy,
        vocab_total=vocab_total,
        streak=streak,
        activity=activity,
        top_artists=top_artists,
        rating_dist=rating_dist,
        week=week,
        month=month
    )

def _calc_streak(activity):
    days = {r['day'] for r in activity}
    streak = 0
    cur = date.today()

    while str(cur) in days:
        streak += 1
        cur -= timedelta(days=1)

    return streak
