from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from db.connection import get_db
from datetime import date, timedelta

stats_bp = Blueprint('stats', __name__)

ACHIEVEMENTS = [
    {'id': 'first_track', 'label': 'First Listen', 'desc': 'Mark your first track as listened', 'check': lambda s: s['listened'] >= 1},
    {'id': 'tracks_10', 'label': 'Getting Started', 'desc': 'Listen to 10 tracks', 'check': lambda s: s['listened'] >= 10},
    {'id': 'tracks_50', 'label': 'Dedicated Listener', 'desc': 'Listen to 50 tracks', 'check': lambda s: s['listened'] >= 50},
    {'id': 'tracks_200', 'label': 'Music Devotee', 'desc': 'Listen to 200 tracks', 'check': lambda s: s['listened'] >= 200},
    {'id': 'vocab_50', 'label': 'Word Collector', 'desc': 'Learn 50 words', 'check': lambda s: s['vocab_total'] >= 50},
    {'id': 'vocab_250', 'label': 'Vocabulary Builder', 'desc': 'Learn 250 words', 'check': lambda s: s['vocab_total'] >= 250},
    {'id': 'vocab_1000', 'label': 'Wordsmith', 'desc': 'Learn 1000 words', 'check': lambda s: s['vocab_total'] >= 1000},
    {'id': 'streak_3', 'label': 'On a Roll', 'desc': 'Reach a 3-day streak', 'check': lambda s: s['longest_streak'] >= 3},
    {'id': 'streak_7', 'label': 'Week Warrior', 'desc': 'Reach a 7-day streak', 'check': lambda s: s['longest_streak'] >= 7},
    {'id': 'streak_30', 'label': 'Monthly Master', 'desc': 'Reach a 30-day streak', 'check': lambda s: s['longest_streak'] >= 30},
    {'id': 'streak_100', 'label': 'Centurion', 'desc': 'Reach a 100-day streak', 'check': lambda s: s['longest_streak'] >= 100},
    {'id': 'sessions_10', 'label': 'Practice Makes Perfect', 'desc': 'Complete 10 training sessions', 'check': lambda s: s['sessions'] >= 10},
    {'id': 'sessions_50', 'label': 'Training Regular', 'desc': 'Complete 50 training sessions', 'check': lambda s: s['sessions'] >= 50},
    {'id': 'accuracy_90', 'label': 'Sharp Mind', 'desc': 'Reach 90% training accuracy', 'check': lambda s: s['accuracy'] >= 90 and s['sessions'] >= 5},
    {'id': 'favorites_20', 'label': 'Curator', 'desc': 'Favorite 20 tracks', 'check': lambda s: s['favorites'] >= 20}
]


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

        streak_info = _calc_streak(activity)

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

    stats_for_achievements = {
        'listened': listened,
        'vocab_total': vocab_total,
        'longest_streak': streak_info['longest'],
        'sessions': sessions,
        'accuracy': accuracy,
        'favorites': favorites
    }

    achievements = [
        {
            'id': a['id'],
            'label': a['label'],
            'desc': a['desc'],
            'unlocked': a['check'](stats_for_achievements)
        }
        for a in ACHIEVEMENTS
    ]

    return jsonify(
        total_tracks=total_tracks,
        listened=listened,
        favorites=favorites,
        sessions=sessions,
        accuracy=accuracy,
        vocab_total=vocab_total,
        streak=streak_info['current'],
        longest_streak=streak_info['longest'],
        streak_frozen=streak_info['used_freeze'],
        activity=activity,
        top_artists=top_artists,
        rating_dist=rating_dist,
        week=week,
        month=month,
        achievements=achievements,
        achievements_unlocked=sum(1 for a in achievements if a['unlocked']),
        achievements_total=len(achievements)
    )

def _calc_streak(activity):
    days = {r['day'] for r in activity}

    current = 0
    used_freeze = False
    cur = date.today()

    while True:
        if str(cur) in days:
            current += 1
            cur -= timedelta(days=1)

        elif not used_freeze and current > 0:
            used_freeze = True
            cur -= timedelta(days=1)

        else:
            break

    longest = 0
    running = 0
    prev_day = None

    for day_str in sorted(days):
        d = date.fromisoformat(day_str)

        if prev_day is not None and (d - prev_day).days == 1:
            running += 1
        
        else:
            running = 1

        longest = max(longest, running)
        prev_day = d

    longest = max(longest, current)

    return {'current': current, 'longest': longest, 'used_freeze': used_freeze}
