import datetime as dt
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import server
from agent import model, planner, service, store


class AgentTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = Path(self.temp.name) / 'test.sqlite3'
        self.old_db = server.DB
        server.DB = self.path
        server.init()
        with store.connect(self.path) as c:
            c.execute("INSERT INTO users(id,name,salt,password) VALUES(1,'parent','s','p'),(2,'outsider','s','p')")
            c.execute("INSERT INTO kids(id,owner,name,age,code) VALUES(1,1,'Sam',8,'PLAY-ONE'),(2,2,'Other',9,'PLAY-TWO'),(3,1,'Sibling',6,'PLAY-THREE')")

    def tearDown(self):
        server.DB = self.old_db
        self.temp.cleanup()

    def demo(self, scenario='happy'):
        return service.demo(self.path, 1, {'kid': 1, 'scenario': scenario, 'timezone': 'America/Chicago'})

    def draft(self, conversation):
        return service.draft(self.path, 1, {'thread': conversation['id'], 'option': conversation['options'][0]['id'], 'place': 'Maple Park', 'note': 'Bring scooters'})['drafts'][0]

    def count_requests(self):
        with store.connect(self.path) as c:
            return c.execute('SELECT COUNT(*) FROM requests').fetchone()[0]

    def test_approval_is_durable_and_send_is_idempotent(self):
        conversation = self.demo()
        draft = self.draft(conversation)
        self.assertEqual(self.count_requests(), 0)
        restored = service.load(self.path, 1, conversation['id'])
        self.assertEqual(restored['drafts'][0]['status'], 'review')
        with service.SqliteSaver.from_conn_string(service.checkpoints(self.path)) as saver:
            checkpoint = service.review_graph(self.path, 1, saver).get_state({'configurable': {'thread_id': 'review:' + draft['id']}})
            self.assertTrue(checkpoint.tasks[0].interrupts)
        first = service.approve(self.path, 1, {'draft': draft['id'], 'approve': True})
        second = service.approve(self.path, 1, {'draft': draft['id'], 'approve': True})
        self.assertEqual(first['result'], second['result'])
        self.assertEqual(self.count_requests(), 1)
        with store.connect(self.path) as c:
            self.assertEqual(c.execute('SELECT COUNT(*) FROM events').fetchone()[0], 0)

    def test_cancel_never_sends(self):
        draft = self.draft(self.demo())
        self.assertEqual(service.approve(self.path, 1, {'draft': draft['id'], 'approve': False})['result']['status'], 'cancelled')
        service.approve(self.path, 1, {'draft': draft['id'], 'approve': True})
        self.assertEqual(self.count_requests(), 0)

    def test_changed_calendar_blocks_send_and_recovers(self):
        conversation = self.demo('conflict')
        draft = self.draft(conversation)
        service.simulate_conflict(self.path, 1, {'thread': conversation['id']})
        result = service.approve(self.path, 1, {'draft': draft['id'], 'approve': True})
        self.assertEqual(result['result']['status'], 'stale')
        self.assertEqual(self.count_requests(), 0)
        fresh = service.refresh_times(self.path, 1, {'thread': conversation['id']})
        self.assertTrue(fresh['options'])
        self.assertTrue(all(o['start'] >= draft['payload']['end'] for o in fresh['options']))

    def test_no_times_when_both_calendars_busy(self):
        conversation = self.demo()
        search = conversation['search']
        with store.connect(self.path) as c:
            c.execute('INSERT INTO events(kid,title,start,end) VALUES(?,?,?,?)', (1, 'Busy', planner.timestamp(search['window_start']).isoformat(), planner.timestamp(search['window_end']).isoformat()))
        self.assertEqual(service.refresh_times(self.path, 1, {'thread': conversation['id']})['options'], [])

    def test_missing_details_and_model_outage_are_saved(self):
        missing = self.demo('missing')
        self.assertEqual(missing['status'], 'needs_input')
        self.assertEqual(missing['options'], [])
        outage = self.demo('model_failure')
        self.assertEqual(outage['status'], 'error')
        self.assertEqual(self.count_requests(), 0)
        self.assertIn('simulated model outage', service.load(self.path, 1, outage['id'])['error'])

    def test_authorization_and_option_validation(self):
        conversation = self.demo()
        draft = self.draft(conversation)
        for operation in [lambda: service.load(self.path, 2, conversation['id']),
                          lambda: service.approve(self.path, 2, {'draft': draft['id'], 'approve': True}),
                          lambda: service.open_thread(self.path, 2, {'kid': 1}),
                          lambda: service.draft(self.path, 1, {'thread': conversation['id'], 'option': 'made-up', 'place': 'Park'})]:
            with self.assertRaises(ValueError): operation()
        with self.assertRaises(ValueError):
            service.approve(self.path, 1, {'draft': draft['id'], 'approve': 'yes'})
        with self.assertRaises(ValueError):
            service.open_thread(self.path, 1, {'kid': 3, 'thread': conversation['id']})
        self.assertEqual(self.count_requests(), 0)

    def test_read_tools_do_not_reveal_private_events(self):
        conversation = self.demo()
        search = conversation['search']
        with store.connect(self.path) as c:
            c.execute('INSERT INTO events(kid,title,start,end) VALUES(?,?,?,?)', (search['other'], 'SECRET MEDICAL DETAIL', planner.timestamp(search['window_start']).isoformat(), planner.timestamp(search['window_end']).isoformat()))
        result = planner.search(self.path, 1, 1, **search)
        self.assertNotIn('SECRET', json.dumps(result))
        with self.assertRaises(ValueError): planner.search(self.path, 1, 3, **search)

    def test_tool_error_recovery_and_step_limit(self):
        conversation = service.open_thread(self.path, 1, {'kid': 1})
        calls = iter([model.Decision(tool_calls=[model.ToolCall(name='not_a_tool', arguments_json='{}')], reply=None),
                      model.Decision(tool_calls=[model.ToolCall(name='list_connections', arguments_json='{}')], reply=None),
                      model.Decision(tool_calls=[], reply='Please add a connection first.')])
        result = service.message(self.path, 1, {'thread': conversation['id'], 'message': 'Find a friend'}, background=False, decision_fn=lambda _: next(calls))
        self.assertEqual(result['activity'][0]['status'], 'error')
        self.assertEqual(result['activity'][1]['status'], 'ok')
        self.assertIn('add a connection', result['messages'][-1]['content'])
        endless = lambda _: model.Decision(tool_calls=[model.ToolCall(name='list_connections', arguments_json='{}')], reply=None)
        result = service.message(self.path, 1, {'thread': conversation['id'], 'message': 'Try again'}, background=False, decision_fn=endless)
        self.assertIn('step limit', result['reply'])
        self.assertEqual(result['turns'], planner.MAX_TURNS)

    def test_new_message_invalidates_old_review_and_keeps_conversation(self):
        conversation = self.demo()
        draft = self.draft(conversation)
        reply = lambda _: model.Decision(tool_calls=[], reply='How long would you like to play?')
        result = service.message(self.path, 1, {'thread': conversation['id'], 'message': 'Actually change the day'}, background=False, decision_fn=reply)
        self.assertEqual(result['drafts'][0]['status'], 'cancelled')
        self.assertEqual(result['mode'], 'demo')  # Explicit test decision, not a live Codex run.
        self.assertGreaterEqual(len(result['messages']), 4)
        self.assertTrue(result['previous_search'])
        self.assertEqual(service.approve(self.path, 1, {'draft': draft['id'], 'approve': True})['result']['status'], 'cancelled')

    def test_busy_conversation_rejects_second_turn(self):
        conversation = service.open_thread(self.path, 1, {'kid': 1})
        with store.connect(self.path) as c:
            c.execute('UPDATE agent_threads SET busy_until=? WHERE id=?', (dt.datetime.now().timestamp()+300, conversation['id']))
        with self.assertRaises(ValueError):
            service.message(self.path, 1, {'thread': conversation['id'], 'message': 'Second request'}, background=False)

    def test_time_limits_and_midnight_boundaries(self):
        conversation = self.demo()
        args = conversation['search']
        multi = {**args, 'window_end': (planner.timestamp(args['window_start'])+dt.timedelta(days=2,hours=5)).isoformat(), 'daily_start_hour': 13, 'daily_end_hour': 18}
        result = planner.search(self.path, 1, 1, **multi)
        for option in result['options']:
            self.assertGreaterEqual(planner.timestamp(option['start']).astimezone(ZoneInfo('America/Chicago')).hour,13)
            self.assertLessEqual(planner.timestamp(option['end']).astimezone(ZoneInfo('America/Chicago')).hour,18)
        for hours in (0, 6.5, 1.25):
            with self.assertRaises(ValueError): planner.search(self.path, 1, 1, **{**args, 'hours': hours})
        with self.assertRaises(ValueError): planner.search(self.path, 1, 1, **{**args, 'window_end': (planner.timestamp(args['window_start'])+dt.timedelta(days=15)).isoformat()})
        with self.assertRaises(ValueError): planner.timestamp('2030-01-01T13:00:00')


if __name__ == '__main__':
    unittest.main()
