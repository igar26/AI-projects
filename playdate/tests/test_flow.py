import http.cookiejar
import json
import sys
import tempfile
import threading
import unittest
import urllib.request
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import server

class Flow(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp=tempfile.TemporaryDirectory()
        server.DB=Path(cls.temp.name)/'test.sqlite3'
        server.init()
        cls.http=server.ThreadingHTTPServer(('127.0.0.1',0),server.Handler)
        cls.url='http://127.0.0.1:'+str(cls.http.server_port)
        threading.Thread(target=cls.http.serve_forever,daemon=True).start()
    @classmethod
    def tearDownClass(cls):
        cls.http.shutdown();cls.http.server_close();cls.temp.cleanup()
    def test_parent_flow(self):
        def client(): return urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
        a,b=client(),client()
        def call(c,path,data=None):
            req=urllib.request.Request(self.url+'/api/'+path,data=json.dumps(data).encode() if data is not None else None,headers={'Content-Type':'application/json'})
            try:
                with c.open(req) as r:return json.load(r)
            except urllib.error.HTTPError as error:
                error.close()
                raise
        call(a,'signup',{'name':'parent-a','password':'password-a'})
        call(b,'signup',{'name':'parent-b','password':'password-b'})
        call(a,'kids',{'name':'Ava','age':6});call(b,'kids',{'name':'Max','age':7})
        ka=call(a,'state')['kids'][0];kb=call(b,'state')['kids'][0]
        call(a,'connect',{'kid':ka['id'],'code':kb['code']})
        call(a,'kids',{'name':'Sibling','age':8})
        sibling=call(a,'state')['kids'][1]
        connections=call(a,'state')['connections']
        self.assertEqual([k['id'] for k in connections if ka['id'] in (k['a'],k['b'])],[kb['id']])
        self.assertEqual([k for k in connections if sibling['id'] in (k['a'],k['b'])],[])
        self.assertEqual([k['id'] for k in call(b,'state')['connections'] if kb['id'] in (k['a'],k['b'])],[ka['id']])
        p={'kid':ka['id'],'other':kb['id'],'start':'2099-01-01T14:00:00Z','end':'2099-01-01T15:00:00Z','place':'Common place · Park'}
        self.assertTrue(call(a,'availability',p)['available'])
        call(a,'request',p)
        request=call(b,'state')['requests'][0]
        with self.assertRaises(urllib.error.HTTPError):call(a,'respond',{'id':request['id'],'accept':True})
        call(b,'respond',{'id':request['id'],'accept':True})
        self.assertFalse(call(a,'availability',p)['available'])
        self.assertEqual(len(call(a,'state')['events']),1)
        self.assertEqual(len(call(b,'state')['events']),1)
        with self.assertRaises(urllib.error.HTTPError):call(b,'respond',{'id':request['id'],'accept':True})
        with self.assertRaises(urllib.error.HTTPError):call(a,'import',{'kid':kb['id'],'events':[]})
        self.assertNotIn('events',call(client(),'state'))
        # A pending invitation must fail if a later import occupies the receiver.
        p.update(start='2099-01-02T14:00:00Z',end='2099-01-02T15:00:00Z')
        call(a,'request',p)
        r=call(b,'state')['requests'][0]
        call(b,'import',{'kid':kb['id'],'events':[{'title':'Private lesson','start':p['start'],'end':p['end']}]})
        with self.assertRaises(urllib.error.HTTPError):call(b,'respond',{'id':r['id'],'accept':True})
        self.assertEqual(len(call(a,'state')['events']),1)
        self.assertNotIn('Private lesson',json.dumps(call(a,'state')))

if __name__=='__main__':unittest.main()
