"""Authenticated conversation API, background runs, and durable approval interrupts."""
import datetime as dt
import json
import threading
import time
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
from typing import TypedDict

from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import StateGraph, START, END
from langgraph.types import interrupt, Command
from . import store, planner, model


def checkpoints(path):
    return str(path.with_name(path.stem + '-agent.sqlite3'))


def open_thread(path, user, data):
    kid = int(data['kid'])
    timezone = data.get('timezone', 'America/Chicago')
    try:
        ZoneInfo(timezone)
    except (ZoneInfoNotFoundError, ValueError):
        raise ValueError('Choose a valid device timezone.') from None
    with store.connect(path) as c:
        store.own(c, user, kid)
        if data.get('thread'):
            row = store.thread(c, user, data['thread'])
            if row['kid'] != kid:
                raise ValueError('This conversation belongs to a different child.')
        else:
            row = None if data.get('new') else c.execute('SELECT * FROM agent_threads WHERE owner=? AND kid=? ORDER BY rowid DESC LIMIT 1', (user, kid)).fetchone()
            if row:
                row = dict(row)
            else:
                ident = store.new_id()
                snapshot = {'messages': [], 'activity': [], 'options': [], 'search': {},
                            'history': [], 'status': 'idle', 'error': ''}
                c.execute('INSERT INTO agent_threads(id,owner,kid,mode,timezone,snapshot) VALUES(?,?,?,?,?,?)',
                          (ident, user, kid, 'codex', timezone, json.dumps(snapshot)))
                row = store.thread(c, user, ident)
        return store.public(c, row)


def load(path, user, ident):
    with store.connect(path) as c:
        return store.public(c, store.thread(c, user, ident))


def run_message(path, user, ident, message, decision_fn=None):
    # Caller holds a per-conversation lease. No application transaction is held across model calls.
    with store.connect(path) as c:
        row = store.thread(c, user, ident)
        snapshot = json.loads(row['snapshot'])
    state = {**snapshot, 'turns': 0, 'decision': {}, 'reply': '', 'error': '',
             'history': [], 'previous_search': snapshot.get('search') or snapshot.get('previous_search', {}),
             'options': [], 'search': {}}
    try:
        with SqliteSaver.from_conn_string(checkpoints(path)) as saver:
            graph = planner.build(path, user, row['kid'], row['timezone'], decision_fn, saver)
            config = {'configurable': {'thread_id': ident}, 'recursion_limit': 18}
            # Save tool activity after every node so progress and failures survive refreshes.
            for update in graph.stream(state, config, stream_mode='updates'):
                for values in update.values():
                    state.update(values)
                with store.connect(path) as c:
                    store.save(c, ident, {**state, 'status': 'working'})
        snapshot = {**state, 'status': 'ready' if state['options'] else 'needs_input'}
        snapshot['messages'] = (state['messages'] + [{'role': 'assistant', 'content': state['reply']}])[-40:]
    except Exception as exc:
        error = str(exc) if isinstance(exc, model.AgentError) else 'Planning stopped unexpectedly. Your conversation is saved; retry or use the manual planner.'
        snapshot = {**state, 'status': 'error', 'error': error, 'options': []}
        snapshot['activity'] = (state['activity'] + [{'tool': 'model', 'label': error, 'status': 'error'}])[-30:]
        snapshot['messages'] = (state['messages'] + [{'role': 'assistant', 'content': error}])[-40:]
    finally:
        with store.connect(path) as c:
            store.save(c, ident, snapshot)
            c.execute('UPDATE agent_threads SET busy_until=0 WHERE id=?', (ident,))
    return load(path, user, ident)


def message(path, user, data, background=True, decision_fn=None):
    text = str(data.get('message', '')).strip()
    if not text or len(text) > 2000:
        raise ValueError('Enter a planning request of up to 2,000 characters.')
    ident = data['thread']
    with store.connect(path) as c:
        c.execute('BEGIN IMMEDIATE')
        row = store.thread(c, user, ident)
        if row['busy_until'] > time.time():
            raise ValueError('This conversation is still planning. Please wait.')
        snapshot = json.loads(row['snapshot'])
        # New user instructions invalidate older unapproved drafts and suggestions.
        c.execute("UPDATE agent_drafts SET status='cancelled' WHERE thread=? AND status='review'", (ident,))
        snapshot.update(status='working', error='', options=[])
        if decision_fn is None:
            snapshot.pop('demo', None)
            c.execute("UPDATE agent_threads SET mode='codex' WHERE id=?", (ident,))
        snapshot['messages'] = (snapshot['messages'] + [{'role': 'user', 'content': text}])[-40:]
        store.save(c, ident, snapshot)
        c.execute('UPDATE agent_threads SET busy_until=? WHERE id=?', (time.time() + 900, ident))
    if background:
        threading.Thread(target=run_message, args=(path, user, ident, text, decision_fn), daemon=True).start()
        return {'id': ident, 'status': 'working'}
    return run_message(path, user, ident, text, decision_fn)


def choose_payload(c, user, row, option_id, place, note):
    snapshot = json.loads(row['snapshot'])
    if row['busy_until'] > time.time():
        raise ValueError('Wait until planning has finished.')
    option = next((o for o in snapshot['options'] if o['id'] == option_id), None)
    if not option:
        raise ValueError('Choose one of the current suggested times.')
    place, note = str(place).strip(), str(note).strip()
    if not place or len(place) > 200 or len(note) > 1000:
        raise ValueError('Add a meeting place (up to 200 characters) and a note up to 1,000 characters.')
    store.linked(c, user, row['kid'], option['other'])
    return {**option, 'place': place, 'note': note}


class ReviewState(TypedDict):
    draft: str
    result: dict


def commit(path, user, draft_id, approved):
    with store.connect(path) as c:
        c.execute('BEGIN IMMEDIATE')
        draft = c.execute('SELECT * FROM agent_drafts WHERE id=? AND owner=?', (draft_id, user)).fetchone()
        if not draft:
            raise ValueError('Draft not found for this account.')
        if draft['status'] != 'review':
            return {'status': draft['status'], 'request': draft['request']}
        if not approved:
            c.execute("UPDATE agent_drafts SET status='cancelled' WHERE id=?", (draft_id,))
            return {'status': 'cancelled'}
        payload = json.loads(draft['payload'])
        store.linked(c, user, payload['kid'], payload['other'])
        start, end = payload['start'], payload['end']
        available = planner.timestamp(start) > dt.datetime.now(planner.UTC) and all(store.free(c, k, start, end) for k in (payload['kid'], payload['other']))
        if not available:
            c.execute("UPDATE agent_drafts SET status='stale' WHERE id=?", (draft_id,))
            return {'status': 'stale', 'message': 'A calendar changed or this time passed. Nothing was sent. Find fresh times to continue.'}
        # Pending invitations do not reserve calendars, but duplicate sends are suppressed.
        existing = c.execute("SELECT id FROM requests WHERE sender=? AND receiver=? AND start=? AND end=? AND place=? AND note=? AND status IN ('pending','accepted')", (payload['kid'], payload['other'], start, end, payload['place'], payload['note'])).fetchone()
        request_id = existing['id'] if existing else c.execute('INSERT INTO requests(sender,receiver,start,end,place,note) VALUES(?,?,?,?,?,?)', (payload['kid'], payload['other'], start, end, payload['place'], payload['note'])).lastrowid
        c.execute("UPDATE agent_drafts SET status='sent',request=? WHERE id=?", (request_id, draft_id))
        return {'status': 'sent', 'request': request_id}


def review_graph(path, user, saver):
    def review(state):
        with store.connect(path) as c:
            draft = c.execute('SELECT payload FROM agent_drafts WHERE id=? AND owner=?', (state['draft'], user)).fetchone()
            if not draft:
                raise ValueError('Draft not found.')
            payload = json.loads(draft['payload'])
        approved = interrupt({'action': 'send_invitation', 'draft': state['draft'], 'payload': payload})
        return {'result': commit(path, user, state['draft'], approved is True)}
    graph = StateGraph(ReviewState)
    graph.add_node('review', review)
    graph.add_edge(START, 'review')
    graph.add_edge('review', END)
    return graph.compile(checkpointer=saver)


def draft(path, user, data):
    with store.connect(path) as c:
        c.execute('BEGIN IMMEDIATE')
        row = store.thread(c, user, data['thread'])
        payload = choose_payload(c, user, row, data['option'], data.get('place', ''), data.get('note', ''))
        c.execute("UPDATE agent_drafts SET status='cancelled' WHERE thread=? AND status='review'", (row['id'],))
        ident = store.new_id()
        c.execute('INSERT INTO agent_drafts(id,thread,owner,payload) VALUES(?,?,?,?)', (ident, row['id'], user, json.dumps(payload)))
    with SqliteSaver.from_conn_string(checkpoints(path)) as saver:
        graph = review_graph(path, user, saver)
        graph.invoke({'draft': ident, 'result': {}}, {'configurable': {'thread_id': 'review:' + ident}})
    return load(path, user, row['id'])


def approve(path, user, data):
    if not isinstance(data.get('approve'), bool):
        raise ValueError('Approval must be an explicit yes or no.')
    with store.connect(path) as c:
        row = c.execute('SELECT * FROM agent_drafts WHERE id=? AND owner=?', (data['draft'], user)).fetchone()
        if not row:
            raise ValueError('Draft not found for this account.')
        if row['status'] != 'review':
            return {'result': {'status': row['status'], 'request': row['request']}, 'thread': load(path, user, row['thread'])}
        thread_id = row['thread']
    with SqliteSaver.from_conn_string(checkpoints(path)) as saver:
        graph = review_graph(path, user, saver)
        config = {'configurable': {'thread_id': 'review:' + data['draft']}}
        checkpoint = graph.get_state(config)
        if not checkpoint.values:
            # Recover a draft if the process stopped between DB insert and checkpoint creation.
            graph.invoke({'draft': data['draft'], 'result': {}}, config)
        result = graph.invoke(Command(resume=data['approve']), config)['result']
    with store.connect(path) as c:
        row = store.thread(c, user, thread_id)
        snapshot = json.loads(row['snapshot'])
        label = {'sent': 'Invitation sent after your approval. Waiting for the other parent.',
                 'cancelled': 'Draft cancelled. No invitation sent.',
                 'stale': 'Calendar conflict detected at approval. Nothing was sent.'}[result['status']]
        snapshot['activity'] = (snapshot['activity'] + [{'tool': 'human_review', 'label': label, 'status': 'error' if result['status'] == 'stale' else 'ok'}])[-30:]
        snapshot['messages'].append({'role': 'assistant', 'content': label})
        if result['status'] in ('sent', 'stale'):
            snapshot['options'] = []
        store.save(c, thread_id, snapshot)
    return {'result': result, 'thread': load(path, user, thread_id)}


def refresh_times(path, user, data):
    with store.connect(path) as c:
        row = store.thread(c, user, data['thread'])
        if row['busy_until'] > time.time():
            raise ValueError('Wait until planning has finished.')
        snapshot = json.loads(row['snapshot'])
    if not snapshot.get('search'):
        raise ValueError('Ask the planner to find times first.')
    result = planner.search(path, user, row['kid'], **snapshot['search'])
    snapshot.update(options=result['options'], status='ready', error='')
    snapshot['activity'].append({'tool': 'search_times', 'label': f"Rechecked calendars; found {len(result['options'])} fresh options.", 'status': 'ok'})
    with store.connect(path) as c:
        c.execute("UPDATE agent_drafts SET status='cancelled' WHERE thread=? AND status='review'", (row['id'],))
        store.save(c, row['id'], snapshot)
    return load(path, user, row['id'])


def demo(path, user, data):
    """Explicitly create demo records; scripted decisions are labeled and never passed off as AI."""
    import hashlib
    import secrets
    kid = int(data['kid'])
    scenario = data.get('scenario', 'happy')
    if scenario not in ('happy', 'missing', 'conflict', 'model_failure'):
        raise ValueError('Choose a supported demo scenario.')
    zone = ZoneInfo(data.get('timezone', 'America/Chicago'))
    with store.connect(path) as c:
        store.own(c, user, kid)
        family = c.execute('SELECT parent FROM demo_families WHERE owner=?', (user,)).fetchone()
        password = f'LittlePlans-Demo-{user}!'
        if family:
            parent = family['parent']
        else:
            name = f'demo-family-{user}-{secrets.token_hex(2)}'
            salt = secrets.token_hex(16)
            digest = hashlib.scrypt(password.encode(), salt=salt.encode(), n=16384, r=8, p=1).hex()
            parent = c.execute('INSERT INTO users(name,salt,password) VALUES(?,?,?)', (name, salt, digest)).lastrowid
            c.execute('INSERT INTO kids(owner,name,age,code) VALUES(?,?,?,?)', (parent, 'Jamie (demo)', 8, 'PLAY-' + secrets.token_hex(5).upper()))
            c.execute('INSERT INTO demo_families VALUES(?,?)', (user, parent))
        friend = dict(c.execute('SELECT * FROM kids WHERE owner=? ORDER BY id LIMIT 1', (parent,)).fetchone())
        username = c.execute('SELECT name FROM users WHERE id=?', (parent,)).fetchone()['name']
        a, b = sorted([kid, friend['id']])
        c.execute('INSERT OR IGNORE INTO links VALUES(?,?)', (a, b))
    conversation = open_thread(path, user, {'kid': kid, 'timezone': str(zone), 'new': True})
    ident = conversation['id']
    tomorrow = dt.datetime.now(zone).date() + dt.timedelta(days=2 if scenario == 'conflict' else 1)
    start = dt.datetime.combine(tomorrow, dt.time(13), zone)
    end = start + dt.timedelta(hours=7)
    turns = iter([
        model.Decision(tool_calls=[model.ToolCall(name='list_connections', arguments_json='{}')], reply=None),
        model.Decision(tool_calls=[model.ToolCall(name='search_times', arguments_json=json.dumps({'other': friend['id'], 'window_start': start.isoformat(), 'window_end': end.isoformat(), 'hours': 2}))], reply=None),
        model.Decision(tool_calls=[], reply='I checked both calendars. Choose an available time below, add a meeting place, then review before sending.'),
    ])
    def scripted(_):
        if scenario == 'model_failure':
            raise model.AgentError('Demo: simulated model outage. Your request is saved; retry with Codex or use the manual planner.')
        if scenario == 'missing':
            return model.Decision(tool_calls=[], reply='How many hours would you like to play? Tell me the duration and I can check both calendars.')
        return next(turns)
    with store.connect(path) as c:
        c.execute("UPDATE agent_threads SET mode='demo' WHERE id=?", (ident,))
    message(path, user, {'thread': ident, 'message': f'Demo: plan with Jamie on {tomorrow.isoformat()} in the afternoon' + ('' if scenario == 'missing' else ' for two hours')}, background=False, decision_fn=scripted)
    with store.connect(path) as c:
        row = store.thread(c, user, ident)
        snapshot = json.loads(row['snapshot'])
        snapshot['demo'] = {'scenario': scenario, 'username': username, 'password': password,
                            'code': friend['code'], 'friend': friend['id']}
        store.save(c, ident, snapshot)
    return load(path, user, ident)


def simulate_conflict(path, user, data):
    with store.connect(path) as c:
        c.execute('BEGIN IMMEDIATE')
        row = store.thread(c, user, data['thread'])
        snapshot = json.loads(row['snapshot'])
        demo_data = snapshot.get('demo')
        if not demo_data or row['mode'] != 'demo':
            raise ValueError('Calendar changes can only be simulated in a demo conversation.')
        draft = c.execute("SELECT payload FROM agent_drafts WHERE thread=? AND status='review' ORDER BY rowid DESC LIMIT 1", (row['id'],)).fetchone()
        if not draft:
            raise ValueError('Prepare a demo invitation for review first.')
        payload = json.loads(draft['payload'])
        if payload['other'] != demo_data['friend']:
            raise ValueError('Only the demo friend’s calendar can be changed.')
        c.execute('INSERT INTO events(kid,title,start,end) VALUES(?,?,?,?)', (payload['other'], 'Demo busy time', payload['start'], payload['end']))
        snapshot['activity'].append({'tool': 'demo', 'label': 'Simulated a change on the demo friend’s calendar. Approve to see conflict recovery.', 'status': 'ok'})
        store.save(c, row['id'], snapshot)
    return load(path, user, row['id'])


def history(path, user, data):
    kid = int(data['kid'])
    with store.connect(path) as c:
        store.own(c, user, kid)
        rows = c.execute('SELECT id,snapshot,mode FROM agent_threads WHERE owner=? AND kid=? ORDER BY rowid DESC LIMIT 15', (user, kid)).fetchall()
        return [{'id': r['id'], 'title': ('Demo: ' if r['mode'] == 'demo' else '') + next((m['content'][:70] for m in json.loads(r['snapshot'])['messages'] if m['role']=='user'), 'New conversation')} for r in rows]
