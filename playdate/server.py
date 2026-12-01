from contextlib import contextmanager
import datetime as dt
import hashlib
import http.cookies
import json
import secrets
import sqlite3
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from pathlib import Path
from agent import store, service, samples

ROOT = Path(__file__).parent
DB = ROOT / 'playdate.sqlite3'
@contextmanager
def db():
    c = sqlite3.connect(DB)
    c.row_factory = sqlite3.Row
    c.execute('PRAGMA foreign_keys=ON')
    try:
        with c:
            yield c
    finally:
        c.close()

def init():
    with db() as c:
        c.executescript('''
        CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, name TEXT UNIQUE, salt TEXT, password TEXT);
        CREATE TABLE IF NOT EXISTS sessions(token TEXT PRIMARY KEY, user INTEGER REFERENCES users(id));
        CREATE TABLE IF NOT EXISTS kids(id INTEGER PRIMARY KEY, owner INTEGER REFERENCES users(id), name TEXT, age INTEGER, code TEXT UNIQUE);
        CREATE TABLE IF NOT EXISTS links(a INTEGER REFERENCES kids(id), b INTEGER REFERENCES kids(id), UNIQUE(a,b));
        CREATE TABLE IF NOT EXISTS events(id INTEGER PRIMARY KEY, kid INTEGER REFERENCES kids(id), title TEXT, start TEXT, end TEXT, request INTEGER);
        CREATE TABLE IF NOT EXISTS requests(id INTEGER PRIMARY KEY, sender INTEGER REFERENCES kids(id), receiver INTEGER REFERENCES kids(id), start TEXT, end TEXT, place TEXT, note TEXT, status TEXT DEFAULT 'pending');
        ''')
        store.init(c)
        # Recover abandoned UI jobs after a server restart; saved messages remain available.
        c.execute("UPDATE agent_threads SET busy_until=0,snapshot=json_set(snapshot,'$.status','error','$.error','Server restarted. Retry your request.') WHERE busy_until>0")

def timestamp(s):
    d = dt.datetime.fromisoformat(s.replace('Z', '+00:00'))
    if d.tzinfo is None: raise ValueError('Times must include a timezone')
    return d.astimezone(dt.timezone.utc).isoformat()

def interval(p):
    start, end = timestamp(p['start']), timestamp(p['end'])
    if end <= start: raise ValueError('End must be after start')
    return start, end

def free(c, kid, start, end):
    return not c.execute('SELECT 1 FROM events WHERE kid=? AND start<? AND end>?', (kid,end,start)).fetchone()

def own(c, user, kid):
    row = c.execute('SELECT * FROM kids WHERE id=? AND owner=?', (kid,user)).fetchone()
    if not row: raise ValueError('Choose one of your child profiles')
    return row

class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args): pass
    def send(self, data, status=200, cookie=None):
        payload = json.dumps(data).encode()
        self.send_response(status)
        self.send_header('Content-Type','application/json')
        self.send_header('Cache-Control','no-store')
        if cookie: self.send_header('Set-Cookie',cookie)
        self.end_headers(); self.wfile.write(payload)
    def user(self,c):
        cookies = http.cookies.SimpleCookie(self.headers.get('Cookie',''))
        token = cookies.get('session')
        row = c.execute('SELECT user FROM sessions WHERE token=?',(token.value if token else '',)).fetchone()
        return row['user'] if row else None
    def do_GET(self):
        if self.path == '/api/state':
            with db() as c:
                user = self.user(c)
                if not user: return self.send({'authenticated':False})
                kids = [dict(r) for r in c.execute('SELECT * FROM kids WHERE owner=?',(user,))]
                connections = [dict(r) for r in c.execute('SELECT DISTINCT k.id,k.name,k.code,l.a,l.b FROM kids k JOIN links l ON (l.a=k.id OR l.b=k.id) WHERE k.owner!=? AND (l.a IN (SELECT id FROM kids WHERE owner=?) OR l.b IN (SELECT id FROM kids WHERE owner=?))',(user,user,user))]
                events = [dict(r) for r in c.execute('SELECT e.*,CASE WHEN s.event IS NULL THEN 0 ELSE 1 END AS sample,s.kind AS sample_kind FROM events e JOIN kids k ON k.id=e.kid LEFT JOIN sample_calendar_events s ON s.event=e.id WHERE k.owner=?',(user,))]
                requests = [dict(r) for r in c.execute('SELECT r.*,a.name sender_name,b.name receiver_name,a.owner sender_owner,b.owner receiver_owner FROM requests r JOIN kids a ON a.id=r.sender JOIN kids b ON b.id=r.receiver WHERE a.owner=? OR b.owner=? ORDER BY r.id DESC',(user,user))]
                return self.send(dict(authenticated=True,user=user,username=c.execute('SELECT name FROM users WHERE id=?',(user,)).fetchone()[0],kids=kids,connections=connections,events=events,requests=requests))
        paths = {'/':'index.html','/app.js':'app.js','/style.css':'style.css'}
        path = paths.get(self.path.split('?')[0])
        if not path: return self.send({'error':'Not found'},404)
        content = (ROOT/'static'/path).read_bytes()
        self.send_response(200); self.send_header('Content-Type',{'html':'text/html','js':'text/javascript','css':'text/css'}[path.split('.')[-1]])
        self.send_header('Cache-Control','no-store')
        self.end_headers(); self.wfile.write(content)
    def do_POST(self):
        try:
            size = int(self.headers.get('Content-Length',0))
            if size > 1_000_000: raise ValueError('Upload is too large')
            p = json.loads(self.rfile.read(size))
            if not isinstance(p,dict): raise ValueError('Expected a JSON object')
            if self.path=='/api/sample-calendar':
                with db() as c:
                    user=self.user(c)
                if not user: return self.send({'error':'Please sign in'},401)
                return self.send(samples.manage(DB,user,p))
            if self.path.startswith('/api/agent/'):
                with db() as c:
                    user=self.user(c)
                if not user: return self.send({'error':'Please sign in'},401)
                actions={'open':service.open_thread,'message':service.message,'draft':service.draft,
                         'approve':service.approve,'refresh':service.refresh_times,'demo':service.demo,
                         'simulate-conflict':service.simulate_conflict,'history':service.history}
                action=self.path.rsplit('/',1)[-1]
                if action=='thread': return self.send(service.load(DB,user,p['thread']))
                if action not in actions: return self.send({'error':'Not found'},404)
                return self.send(actions[action](DB,user,p))
            with db() as c:
                route = self.path
                if route in ['/api/signup','/api/login']:
                    name,password = p.get('name','').strip(),p.get('password','')
                    if not name or len(name)>60 or len(password)<8: raise ValueError('Use a user ID and a password of at least 8 characters')
                    if route.endswith('signup'):
                        salt=secrets.token_hex(16)
                        digest=hashlib.scrypt(password.encode(),salt=salt.encode(),n=16384,r=8,p=1).hex()
                        try: user=c.execute('INSERT INTO users(name,salt,password) VALUES(?,?,?)',(name,salt,digest)).lastrowid
                        except sqlite3.IntegrityError: raise ValueError('That user ID is already taken')
                    else:
                        row=c.execute('SELECT * FROM users WHERE name=?',(name,)).fetchone()
                        if not row or not secrets.compare_digest(hashlib.scrypt(password.encode(),salt=row['salt'].encode(),n=16384,r=8,p=1).hex(),row['password']): raise ValueError('Incorrect user ID or password')
                        user=row['id']
                    token=secrets.token_urlsafe(32); c.execute('INSERT INTO sessions VALUES(?,?)',(token,user)); c.commit()
                    return self.send({'ok':True},cookie=f'session={token}; HttpOnly; SameSite=Strict; Path=/')
                user=self.user(c)
                if not user: return self.send({'error':'Please sign in'},401)
                if route=='/api/logout':
                    cookie=http.cookies.SimpleCookie(self.headers.get('Cookie','')); c.execute('DELETE FROM sessions WHERE token=?',(cookie['session'].value,)); c.commit()
                    return self.send({'ok':True},cookie='session=; Max-Age=0; Path=/; HttpOnly; SameSite=Strict')
                if route=='/api/kids':
                    name=p['name'].strip(); age=int(p['age'])
                    if not name or len(name)>60 or not 0<=age<=17: raise ValueError('Enter a name and age from 0 to 17')
                    c.execute('INSERT INTO kids(owner,name,age,code) VALUES(?,?,?,?)',(user,name,age,'PLAY-'+secrets.token_hex(5).upper()))
                elif route=='/api/connect':
                    kid=own(c,user,int(p['kid']))
                    other=c.execute('SELECT * FROM kids WHERE code=?',(p['code'].strip().upper(),)).fetchone()
                    if not other or other['owner']==user: raise ValueError('Enter another family’s valid calendar code')
                    a,b=sorted([kid['id'],other['id']]); c.execute('INSERT OR IGNORE INTO links VALUES(?,?)',(a,b))
                elif route in ['/api/availability','/api/request']:
                    if route=='/api/request': c.execute('BEGIN IMMEDIATE')
                    kid=int(p['kid']); other=int(p['other']); own(c,user,kid)
                    a,b=sorted([kid,other])
                    if not c.execute('SELECT 1 FROM links WHERE a=? AND b=?',(a,b)).fetchone(): raise ValueError('Connect these child calendars first')
                    start,end=interval(p)
                    available=free(c,kid,start,end) and free(c,other,start,end)
                    if route.endswith('availability'): return self.send({'available':available})
                    if not available: raise ValueError('One of the children is busy at that time')
                    if dt.datetime.fromisoformat(start)<=dt.datetime.now(dt.timezone.utc): raise ValueError('Choose a future time')
                    place=p['place'].strip()
                    if not place: raise ValueError('Choose a meeting place')
                    note=str(p.get('note',''))[:1000]
                    if not c.execute("SELECT 1 FROM requests WHERE sender=? AND receiver=? AND start=? AND end=? AND place=? AND note=? AND status IN ('pending','accepted')",(kid,other,start,end,place,note)).fetchone():
                        c.execute('INSERT INTO requests(sender,receiver,start,end,place,note) VALUES(?,?,?,?,?,?)',(kid,other,start,end,place,note))
                elif route=='/api/respond':
                    c.execute('BEGIN IMMEDIATE')
                    r=c.execute('SELECT * FROM requests WHERE id=?',(p['id'],)).fetchone()
                    if not r: raise ValueError('Request not found')
                    own(c,user,r['receiver'])
                    if r['status']!='pending': raise ValueError('This request has already been answered')
                    if p['accept']:
                        if not all(free(c,k,r['start'],r['end']) for k in [r['sender'],r['receiver']]): raise ValueError('A calendar has changed; this time is no longer free')
                        if dt.datetime.fromisoformat(r['start'])<=dt.datetime.now(dt.timezone.utc): raise ValueError('This playdate time has passed')
                        for k in [r['sender'],r['receiver']]: c.execute('INSERT INTO events(kid,title,start,end,request) VALUES(?,?,?,?,?)',(k,'Playdate · '+r['place'],r['start'],r['end'],r['id']))
                    c.execute('UPDATE requests SET status=? WHERE id=?',('accepted' if p['accept'] else 'declined',r['id']))
                elif route=='/api/import':
                    kid=int(p['kid']); own(c,user,kid)
                    events=p['events']
                    if not isinstance(events,list) or len(events)>500: raise ValueError('Import up to 500 events at a time')
                    for e in events:
                        start,end=interval(e)
                        if not c.execute('SELECT 1 FROM events WHERE kid=? AND start=? AND end=?',(kid,start,end)).fetchone(): c.execute('INSERT INTO events(kid,title,start,end) VALUES(?,?,?,?)',(kid,str(e.get('title','Busy'))[:120],start,end))
                else: return self.send({'error':'Not found'},404)
                c.commit(); self.send({'ok':True})
        except (ValueError,KeyError,TypeError) as e: self.send({'error':str(e)},400)
        except Exception: self.send({'error':'The action could not be completed'},500)

if __name__=='__main__':
    init()
    class LocalServer(ThreadingHTTPServer):
        def server_bind(self):
            # TCP bind without reverse-DNS lookup, which can hang on some local networks.
            from socketserver import TCPServer
            TCPServer.server_bind(self)
            self.server_name='localhost'
            self.server_port=self.server_address[1]
    web_server=LocalServer(('127.0.0.1',8000),Handler)
    print('Playdate is running at http://localhost:8000',flush=True)
    web_server.serve_forever()
