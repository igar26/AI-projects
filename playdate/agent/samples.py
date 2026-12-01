"""Clearly labeled, removable sample calendar entries for local presentations."""
import datetime as dt
from zoneinfo import ZoneInfo
from . import store


def manage(path, user, data):
    kid = int(data['kid'])
    action = data.get('action', 'add')
    if action not in ('add', 'remove'):
        raise ValueError('Choose add or remove for sample activities.')
    zone = ZoneInfo(data.get('timezone', 'America/Chicago'))
    today = dt.datetime.now(zone).date()
    templates = [
        (1, 16, 0, 1, 'Swimming lesson', 'activity', 'swimming'),
        (2, 16, 30, 1, 'Soccer practice', 'activity', 'soccer'),
        (3, 15, 0, 2, 'Playdate · Arts & crafts afternoon', 'playdate', 'crafts'),
        (5, 10, 30, 1, 'Library story time', 'activity', 'library'),
        (6, 14, 0, 2, 'Playdate · Maple Park playground', 'playdate', 'park'),
    ]
    with store.connect(path) as c:
        c.execute('BEGIN IMMEDIATE')
        store.own(c, user, kid)
        if action == 'remove':
            ids = [r['event'] for r in c.execute('SELECT event FROM sample_calendar_events WHERE kid=?', (kid,))]
            for event in ids:
                c.execute('DELETE FROM events WHERE id=? AND kid=?', (event, kid))
            return {'removed': len(ids)}
        created, skipped = 0, 0
        for offset, hour, minute, hours, title, kind, key in templates:
            day = today + dt.timedelta(days=offset)
            seed_key = day.isoformat() + '-' + key
            if c.execute('SELECT 1 FROM sample_calendar_events WHERE kid=? AND seed_key=?', (kid, seed_key)).fetchone():
                continue
            start = dt.datetime.combine(day, dt.time(hour, minute), zone).astimezone(dt.timezone.utc)
            finish = start + dt.timedelta(hours=hours)
            s, e = start.isoformat(), finish.isoformat()
            if not store.free(c, kid, s, e):
                skipped += 1
                continue
            event = c.execute('INSERT INTO events(kid,title,start,end) VALUES(?,?,?,?)', (kid, title, s, e)).lastrowid
            c.execute('INSERT INTO sample_calendar_events(event,kid,seed_key,kind) VALUES(?,?,?,?)', (event, kid, seed_key, kind))
            created += 1
        return {'created': created, 'skipped': skipped}
