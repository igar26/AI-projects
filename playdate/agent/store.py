"""Application records; graph checkpoints live in a separate SQLite file."""
from contextlib import contextmanager
import json
import sqlite3
import secrets


def init(c):
    c.executescript('''
    CREATE TABLE IF NOT EXISTS sample_calendar_events(
      event INTEGER PRIMARY KEY REFERENCES events(id) ON DELETE CASCADE,
      kid INTEGER NOT NULL REFERENCES kids(id), seed_key TEXT NOT NULL,
      kind TEXT NOT NULL, UNIQUE(kid,seed_key));
    CREATE TABLE IF NOT EXISTS demo_families(owner INTEGER PRIMARY KEY REFERENCES users(id), parent INTEGER REFERENCES users(id));
    CREATE TABLE IF NOT EXISTS agent_threads(
      id TEXT PRIMARY KEY, owner INTEGER NOT NULL REFERENCES users(id),
      kid INTEGER NOT NULL REFERENCES kids(id), mode TEXT NOT NULL,
      timezone TEXT NOT NULL, snapshot TEXT NOT NULL, busy_until REAL DEFAULT 0,
      updated TEXT DEFAULT CURRENT_TIMESTAMP);
    CREATE TABLE IF NOT EXISTS agent_drafts(
      id TEXT PRIMARY KEY, thread TEXT NOT NULL REFERENCES agent_threads(id),
      owner INTEGER NOT NULL REFERENCES users(id), payload TEXT NOT NULL,
      status TEXT NOT NULL DEFAULT 'review', request INTEGER REFERENCES requests(id));
    ''')


@contextmanager
def connect(path):
    c = sqlite3.connect(path, timeout=15)
    c.row_factory = sqlite3.Row
    c.execute('PRAGMA foreign_keys=ON')
    try:
        with c:
            yield c
    finally:
        c.close()


def own(c, user, kid):
    row = c.execute('SELECT * FROM kids WHERE id=? AND owner=?', (kid, user)).fetchone()
    if not row:
        raise ValueError('Choose one of your child profiles.')
    return dict(row)


def linked(c, user, kid, other):
    own(c, user, kid)
    a, b = sorted([kid, other])
    if not c.execute('SELECT 1 FROM links WHERE a=? AND b=?', (a, b)).fetchone():
        raise ValueError('These children are not connected. Add their PLAY code in Connections first.')


def free(c, kid, start, end):
    return not c.execute('SELECT 1 FROM events WHERE kid=? AND start<? AND end>?', (kid, end, start)).fetchone()


def thread(c, user, thread_id):
    row = c.execute('SELECT * FROM agent_threads WHERE id=? AND owner=?', (thread_id, user)).fetchone()
    if not row:
        raise ValueError('Conversation not found for this account.')
    return dict(row)


def public(c, row):
    data = json.loads(row['snapshot'])
    drafts = [dict(r) for r in c.execute('SELECT id,status,payload,request FROM agent_drafts WHERE thread=? ORDER BY rowid DESC LIMIT 5', (row['id'],))]
    for draft in drafts:
        draft['payload'] = json.loads(draft['payload'])
    return {**data, 'id': row['id'], 'kid': row['kid'], 'mode': row['mode'], 'drafts': drafts}


def save(c, thread_id, data):
    c.execute('UPDATE agent_threads SET snapshot=?,updated=CURRENT_TIMESTAMP WHERE id=?', (json.dumps(data), thread_id))


def new_id():
    return secrets.token_hex(12)
