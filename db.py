import json
import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone

DATABASE_URL = (os.environ.get('DATABASE_URL') or '').strip()
if DATABASE_URL.startswith('postgres://'):
    DATABASE_URL = DATABASE_URL.replace('postgres://', 'postgresql://', 1)

USE_POSTGRES = bool(DATABASE_URL)

INSTANCE_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'instance')
DB_PATH = os.environ.get('WEBMOD9_DB_PATH', os.path.join(INSTANCE_DIR, 'webmod9.db'))


def _utc_now():
    return datetime.now(timezone.utc).isoformat()


def _adapt_sql(sql):
    if USE_POSTGRES:
        return sql.replace('?', '%s')
    return sql


def _get_table_columns(conn, table):
    if USE_POSTGRES:
        rows = conn.execute(
            '''SELECT column_name, is_nullable
               FROM information_schema.columns
               WHERE table_schema = 'public' AND table_name = ?''',
            (table,),
        ).fetchall()
        return {
            row['column_name']: {
                'name': row['column_name'],
                'notnull': row['is_nullable'] == 'NO',
            }
            for row in rows
        }
    cols = {}
    for row in conn.execute(f'PRAGMA table_info({table})').fetchall():
        cols[row[1]] = {'name': row[1], 'notnull': row[3] == 1, 'raw': row}
    return cols


class _PostgresCursor:
    def __init__(self, cursor):
        self._cursor = cursor
        self.rowcount = cursor.rowcount
        self.lastrowid = None

    def fetchone(self):
        row = self._cursor.fetchone()
        if row is None:
            return None
        return dict(row)

    def fetchall(self):
        return [dict(row) for row in self._cursor.fetchall()]


class _PostgresConnection:
    def __init__(self, conn):
        self._conn = conn

    def execute(self, sql, params=()):
        cursor = self._conn.cursor()
        cursor.execute(_adapt_sql(sql), params)
        return _PostgresCursor(cursor)

    def executescript(self, sql):
        cursor = self._conn.cursor()
        for statement in _adapt_sql(sql).split(';'):
            statement = statement.strip()
            if statement:
                cursor.execute(statement)


def _backfill_usernames(conn):
    rows = conn.execute(
        'SELECT id, email, username FROM users WHERE username IS NULL OR username = ?',
        ('',),
    ).fetchall()
    for row in rows:
        uid, email, _ = row['id'], row['email'], row['username']
        base = None
        if email and '@' in email:
            base = email.split('@', 1)[0].lower()
            base = ''.join(c for c in base if c.isalnum() or c == '_')[:20]
            if len(base) < 3:
                base = None
        candidate = base or f'user{uid}'
        n = 0
        while True:
            name = candidate if n == 0 else f'{candidate[:17]}_{n}'
            exists = conn.execute(
                'SELECT 1 FROM users WHERE username = ? AND id != ?', (name, uid)
            ).fetchone()
            if not exists:
                conn.execute('UPDATE users SET username = ? WHERE id = ?', (name, uid))
                break
            n += 1


def _migrate_users_schema(conn):
    cols = _get_table_columns(conn, 'users')
    if not cols:
        return

    if 'username' not in cols:
        if USE_POSTGRES:
            conn.execute('ALTER TABLE users ADD COLUMN username TEXT')
        else:
            conn.execute('ALTER TABLE users ADD COLUMN username TEXT COLLATE NOCASE')
        cols['username'] = None

    _backfill_usernames(conn)

    email_col = cols.get('email')
    email_notnull = email_col and email_col.get('notnull')
    if email_notnull:
        if USE_POSTGRES:
            conn.execute('ALTER TABLE users ALTER COLUMN email DROP NOT NULL')
        else:
            conn.executescript('''
                CREATE TABLE users_new (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    username TEXT UNIQUE NOT NULL COLLATE NOCASE,
                    email TEXT UNIQUE COLLATE NOCASE,
                    password_hash TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                INSERT INTO users_new (id, username, email, password_hash, created_at)
                SELECT id, username, email, password_hash, created_at FROM users;
                DROP TABLE users;
                ALTER TABLE users_new RENAME TO users;
            ''')
    else:
        conn.execute(
            'CREATE UNIQUE INDEX IF NOT EXISTS idx_users_username ON users(username)'
        )


def _create_schema(conn):
    if USE_POSTGRES:
        conn.executescript('''
            CREATE TABLE IF NOT EXISTS users (
                id SERIAL PRIMARY KEY,
                username TEXT UNIQUE NOT NULL,
                email TEXT UNIQUE,
                password_hash TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS designs (
                id SERIAL PRIMARY KEY,
                user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                title TEXT NOT NULL,
                params_json TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_designs_user_id ON designs(user_id);
        ''')
    else:
        conn.executescript('''
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL COLLATE NOCASE,
                email TEXT UNIQUE COLLATE NOCASE,
                password_hash TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS designs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                title TEXT NOT NULL,
                params_json TEXT NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            );
            CREATE INDEX IF NOT EXISTS idx_designs_user_id ON designs(user_id);
        ''')


def init_db():
    if not USE_POSTGRES:
        os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    with get_db() as conn:
        _create_schema(conn)
        _migrate_users_schema(conn)


@contextmanager
def get_db():
    if USE_POSTGRES:
        import psycopg2
        from psycopg2.extras import RealDictCursor

        conn = psycopg2.connect(DATABASE_URL, cursor_factory=RealDictCursor)
        conn.autocommit = False
        wrapper = _PostgresConnection(conn)
        try:
            yield wrapper
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()
    else:
        conn = sqlite3.connect(DB_PATH)
        conn.row_factory = sqlite3.Row
        conn.execute('PRAGMA foreign_keys = ON')
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()


def _insert_id(conn, sql, params):
    if USE_POSTGRES:
        row = conn.execute(f'{sql.rstrip().rstrip(";")} RETURNING id', params).fetchone()
        return row['id'] if row else None
    cur = conn.execute(sql, params)
    return cur.lastrowid


def _user_row_to_dict(row, include_hash=False):
    if not row:
        return None
    d = dict(row)
    if not include_hash:
        d.pop('password_hash', None)
    return d


def create_user(username, password_hash):
    username = (username or '').strip().lower()
    with get_db() as conn:
        return _insert_id(
            conn,
            'INSERT INTO users (username, password_hash, created_at) VALUES (?, ?, ?)',
            (username, password_hash, _utc_now()),
        )


def get_user_by_username(username):
    username = (username or '').strip().lower()
    if not username:
        return None
    with get_db() as conn:
        row = conn.execute(
            'SELECT id, username, email, password_hash, created_at FROM users WHERE username = ?',
            (username,),
        ).fetchone()
        return _user_row_to_dict(row, include_hash=True)


def get_user_by_email(email):
    email = (email or '').strip().lower()
    if not email or '@' not in email:
        return None
    with get_db() as conn:
        row = conn.execute(
            'SELECT id, username, email, password_hash, created_at FROM users WHERE email = ?',
            (email,),
        ).fetchone()
        return _user_row_to_dict(row, include_hash=True)


def get_user_by_id(user_id, include_hash=False):
    with get_db() as conn:
        row = conn.execute(
            'SELECT id, username, email, password_hash, created_at FROM users WHERE id = ?',
            (user_id,),
        ).fetchone()
        return _user_row_to_dict(row, include_hash=include_hash)


def update_username(user_id, username):
    with get_db() as conn:
        cur = conn.execute(
            'UPDATE users SET username = ? WHERE id = ?',
            (username, user_id),
        )
        return cur.rowcount > 0


def update_password(user_id, password_hash):
    with get_db() as conn:
        cur = conn.execute(
            'UPDATE users SET password_hash = ? WHERE id = ?',
            (password_hash, user_id),
        )
        return cur.rowcount > 0


def count_designs(user_id):
    with get_db() as conn:
        row = conn.execute(
            'SELECT COUNT(*) AS n FROM designs WHERE user_id = ?',
            (user_id,),
        ).fetchone()
        return row['n'] if row else 0


def list_designs(user_id):
    with get_db() as conn:
        rows = conn.execute(
            'SELECT id, title, params_json, created_at FROM designs WHERE user_id = ? ORDER BY created_at DESC',
            (user_id,),
        ).fetchall()
        out = []
        for row in rows:
            params = json.loads(row['params_json'])
            out.append({
                'id': row['id'],
                'title': row['title'],
                'created_at': row['created_at'],
                **params,
            })
        return out


def create_design(user_id, title, params):
    with get_db() as conn:
        return _insert_id(
            conn,
            'INSERT INTO designs (user_id, title, params_json, created_at) VALUES (?, ?, ?, ?)',
            (user_id, title, json.dumps(params, ensure_ascii=False), _utc_now()),
        )


def update_design(user_id, design_id, title, params):
    with get_db() as conn:
        cur = conn.execute(
            'UPDATE designs SET title = ?, params_json = ?, created_at = ? WHERE id = ? AND user_id = ?',
            (title, json.dumps(params, ensure_ascii=False), _utc_now(), design_id, user_id),
        )
        return cur.rowcount > 0


def delete_design(user_id, design_id):
    with get_db() as conn:
        cur = conn.execute(
            'DELETE FROM designs WHERE id = ? AND user_id = ?',
            (design_id, user_id),
        )
        return cur.rowcount > 0
