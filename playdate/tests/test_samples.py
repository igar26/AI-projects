import datetime as dt
import sys
import tempfile
import unittest
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import server
from agent import samples,store


class SampleCalendarTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.path=Path(self.temp.name)/'samples.sqlite3'
        self.original=server.DB
        server.DB=self.path
        server.init()
        with store.connect(self.path) as c:
            c.execute("INSERT INTO users(id,name,salt,password) VALUES(1,'parent','s','p'),(2,'other','s','p')")
            c.execute("INSERT INTO kids(id,owner,name,age,code) VALUES(1,1,'Sam',8,'PLAY-ONE'),(2,2,'Other',8,'PLAY-TWO'),(3,1,'Sibling',6,'PLAY-THREE')")

    def tearDown(self):
        server.DB=self.original
        self.temp.cleanup()

    def add(self,kid=1):
        return samples.manage(self.path,1,{'kid':kid,'timezone':'America/Chicago','action':'add'})

    def test_populates_future_activities_and_example_playdates_without_invitations(self):
        self.assertEqual(self.add()['created'],5)
        with store.connect(self.path) as c:
            rows=c.execute('SELECT e.*,s.kind FROM events e JOIN sample_calendar_events s ON s.event=e.id').fetchall()
            self.assertEqual(sum(r['kind']=='playdate' for r in rows),2)
            self.assertTrue(all(dt.datetime.fromisoformat(r['start'])>dt.datetime.now(dt.timezone.utc) for r in rows))
            self.assertEqual(c.execute('SELECT COUNT(*) FROM requests').fetchone()[0],0)
            swim=next(r for r in rows if r['title']=='Swimming lesson')
            self.assertEqual(dt.datetime.fromisoformat(swim['start']).astimezone(ZoneInfo('America/Chicago')).hour,16)

    def test_repeated_add_does_not_duplicate_and_remove_preserves_real_events(self):
        with store.connect(self.path) as c:
            real=c.execute("INSERT INTO events(kid,title,start,end) VALUES(1,'Swimming lesson','2099-01-01T12:00:00+00:00','2099-01-01T13:00:00+00:00')").lastrowid
        self.add()
        self.assertEqual(self.add()['created'],0)
        removed=samples.manage(self.path,1,{'kid':1,'action':'remove'})
        self.assertEqual(removed['removed'],5)
        with store.connect(self.path) as c:
            self.assertEqual([r['id'] for r in c.execute('SELECT id FROM events')],[real])
            self.assertEqual(c.execute('SELECT COUNT(*) FROM sample_calendar_events').fetchone()[0],0)

    def test_existing_busy_time_is_skipped(self):
        zone=ZoneInfo('America/Chicago')
        day=dt.datetime.now(zone).date()+dt.timedelta(days=1)
        start=dt.datetime.combine(day,dt.time(15),zone).astimezone(dt.timezone.utc)
        end=start+dt.timedelta(hours=3)
        with store.connect(self.path) as c:
            c.execute('INSERT INTO events(kid,title,start,end) VALUES(?,?,?,?)',(1,'Existing activity',start.isoformat(),end.isoformat()))
        self.assertEqual(self.add(),{'created':4,'skipped':1})

    def test_authorization_and_child_scoped_removal(self):
        self.add();self.add(3)
        with self.assertRaises(ValueError): samples.manage(self.path,2,{'kid':1,'action':'remove'})
        with self.assertRaises(ValueError): self.add(2)
        samples.manage(self.path,1,{'kid':1,'action':'remove'})
        with store.connect(self.path) as c:
            self.assertEqual(c.execute('SELECT COUNT(*) FROM sample_calendar_events WHERE kid=3').fetchone()[0],5)


if __name__=='__main__':unittest.main()
