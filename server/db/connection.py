import pymysql
import pymysql.cursors
import os
from contextlib import contextmanager
from dotenv import load_dotenv

load_dotenv()

DB_HOST = os.environ.get('DB_HOST', 'localhost')
DB_PORT = int(os.environ.get('DB_PORT', '3306'))
DB_USER = os.environ.get('DB_USER', 'vitlingo')
DB_PASS = os.environ.get('DB_PASS', 'vitlingo')
DB_NAME = os.environ.get('DB_NAME', 'vitlingo')


def _connect():
    return pymysql.connect(
        host=DB_HOST,
        port=DB_PORT,
        user=DB_USER,
        password=DB_PASS,
        database=DB_NAME,
        charset='utf8mb4',
        cursorclass=pymysql.cursors.DictCursor,
        autocommit=False
    )

@contextmanager
def get_db():
    conn = _connect()

    try:
        yield conn

        conn.commit()
    except:
        conn.rollback()

        raise
    finally:
        conn.close()

def init_db():
    with get_db() as conn:
        cur = conn.cursor()

        cur.execute('''
            CREATE TABLE IF NOT EXISTS users (
                id         INT AUTO_INCREMENT PRIMARY KEY,
                email      VARCHAR(255) UNIQUE NOT NULL,
                password   VARCHAR(255) NOT NULL,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
        ''')

        cur.execute('''
            CREATE TABLE IF NOT EXISTS playlists (
                id         INT AUTO_INCREMENT PRIMARY KEY,
                user_id    INT NOT NULL,
                name       VARCHAR(255) NOT NULL,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
        ''')

        cur.execute('''
            CREATE TABLE IF NOT EXISTS tracks (
                id           INT AUTO_INCREMENT PRIMARY KEY,
                user_id      INT NOT NULL,
                playlist_id  INT,
                artist       VARCHAR(255) NOT NULL,
                title        VARCHAR(255) NOT NULL,
                yt_id        VARCHAR(32),
                rating       TINYINT DEFAULT 0,
                is_favorite  TINYINT(1) DEFAULT 0,
                is_listened  TINYINT(1) DEFAULT 0,
                listened_at  DATETIME,
                origin_lang  VARCHAR(10) NOT NULL DEFAULT 'tr',
                created_at   DATETIME DEFAULT CURRENT_TIMESTAMP,
                UNIQUE KEY uq_track (user_id, artist, title),
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
                FOREIGN KEY (playlist_id) REFERENCES playlists(id) ON DELETE SET NULL
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
        ''')

        cur.execute('''
            CREATE TABLE IF NOT EXISTS lyrics (
                id         INT AUTO_INCREMENT PRIMARY KEY,
                track_id   INT NOT NULL,
                lang       VARCHAR(10) NOT NULL,
                source     VARCHAR(50) NOT NULL,
                content    LONGTEXT NOT NULL,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                UNIQUE KEY uq_lyrics (track_id, lang, source),
                FOREIGN KEY (track_id) REFERENCES tracks(id) ON DELETE CASCADE
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
        ''')

        cur.execute('''
            CREATE TABLE IF NOT EXISTS vocab (
                id           INT AUTO_INCREMENT PRIMARY KEY,
                user_id      INT NOT NULL,
                track_id     INT NOT NULL,
                entry_type   ENUM('word', 'phrase') NOT NULL DEFAULT 'word',
                word_tr      VARCHAR(500) NOT NULL,
                word_native  TEXT NOT NULL,
                context_line TEXT,
                ease_factor  FLOAT DEFAULT 2.5,
                `interval`   INT DEFAULT 1,
                repetitions  INT DEFAULT 0,
                next_review  DATE DEFAULT (CURRENT_DATE),
                created_at   DATETIME DEFAULT CURRENT_TIMESTAMP,
                UNIQUE KEY uq_vocab (user_id, entry_type, word_tr),
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
                FOREIGN KEY (track_id) REFERENCES tracks(id) ON DELETE CASCADE
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
        ''')

        cur.execute('''
            CREATE TABLE IF NOT EXISTS train_sessions (
                id          INT AUTO_INCREMENT PRIMARY KEY,
                user_id     INT NOT NULL,
                mode        VARCHAR(50) NOT NULL,
                score       INT DEFAULT 0,
                total       INT DEFAULT 0,
                started_at  DATETIME DEFAULT CURRENT_TIMESTAMP,
                finished_at DATETIME,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
        ''')

        cur.execute('''
            CREATE TABLE IF NOT EXISTS train_answers (
                id          INT AUTO_INCREMENT PRIMARY KEY,
                session_id  INT NOT NULL,
                vocab_id    INT NOT NULL,
                given_ans   TEXT,
                correct     TINYINT(1),
                answered_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (session_id) REFERENCES train_sessions(id) ON DELETE CASCADE,
                FOREIGN KEY (vocab_id) REFERENCES vocab(id) ON DELETE CASCADE
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
        ''')

        cur.execute('''
            CREATE TABLE IF NOT EXISTS activity (
                id      INT AUTO_INCREMENT PRIMARY KEY,
                user_id INT NOT NULL,
                day     DATE NOT NULL,
                xp      INT DEFAULT 0,
                UNIQUE KEY uq_activity (user_id, day),
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
        ''')

        _create_index_if_missing(cur, 'idx_tracks_user', 'tracks', 'user_id')
        _create_index_if_missing(cur, 'idx_vocab_user', 'vocab', 'user_id')
        _create_index_if_missing(cur, 'idx_vocab_review', 'vocab', 'user_id, next_review')
        _create_index_if_missing(cur, 'idx_activity_user', 'activity', 'user_id, day')

        _add_tracks_unique_constraint(cur)

        _migrate_vocab_table(cur)

def _add_tracks_unique_constraint(cur):
    cur.execute(
        'SELECT COUNT(*) as cnt FROM information_schema.table_constraints '
        "WHERE table_schema = DATABASE() AND table_name = 'tracks' "
        "AND constraint_name = 'uq_track'"
    )

    if cur.fetchone()['cnt'] > 0:
        return

    cur.execute(
        'SELECT user_id, artist, title, COUNT(*) as cnt FROM tracks '
        'GROUP BY user_id, artist, title HAVING cnt > 1'
    )
    dupes = cur.fetchall()

    for d in dupes:
        cur.execute(
            'SELECT id FROM tracks WHERE user_id = %s AND artist = %s AND title = %s '
            'ORDER BY rating DESC, is_favorite DESC, is_listened DESC, id DESC',
            (d['user_id'], d['artist'], d['title'])
        )
        rows = cur.fetchall()
        keep_id = rows[0]['id']

        for r in rows[1:]:
            cur.execute('DELETE FROM tracks WHERE id = %s', (r['id'],))

        print(f"[migration] merged {len(rows) - 1} duplicate(s) of '{d['artist']} - {d['title']}', kept id={keep_id}")

    cur.execute(
        'ALTER TABLE tracks ADD CONSTRAINT uq_track UNIQUE (user_id, artist, title)'
    )

def _migrate_vocab_table(cur):
    cur.execute(
        'SELECT COUNT(*) as cnt FROM information_schema.columns '
        "WHERE table_schema = DATABASE() AND table_name = 'vocab' AND column_name = 'entry_type'"
    )

    has_entry_type = cur.fetchone()['cnt'] > 0

    if not has_entry_type:
        cur.execute(
            'SELECT COUNT(*) as cnt FROM information_schema.table_constraints '
            "WHERE table_schema = DATABASE() AND table_name = 'vocab' AND constraint_name = 'uq_vocab'"
        )

        if cur.fetchone()['cnt'] > 0:
            cur.execute('ALTER TABLE vocab DROP INDEX uq_vocab')

        cur.execute(
            "ALTER TABLE vocab ADD COLUMN entry_type ENUM('word', 'phrase') NOT NULL DEFAULT 'word' AFTER track_id"
        )
        cur.execute('ALTER TABLE vocab MODIFY COLUMN word_tr VARCHAR(500) NOT NULL')
        cur.execute('ALTER TABLE vocab ADD CONSTRAINT uq_vocab UNIQUE (user_id, entry_type, word_tr)')

        print('[migration] vocab table: added entry_type column and widened word_tr')

def _create_index_if_missing(cur, index_name, table_name, columns):
    cur.execute(
        'SELECT COUNT(*) as cnt FROM information_schema.statistics '
        'WHERE table_schema = DATABASE() AND table_name = %s AND index_name = %s',
        (table_name, index_name)
    )

    exists = cur.fetchone()['cnt'] > 0

    if not exists:
        cur.execute(f'CREATE INDEX {index_name} ON {table_name}({columns})')
