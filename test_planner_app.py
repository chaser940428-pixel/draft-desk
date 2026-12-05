import json
import threading
import unittest
from copy import deepcopy
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from planner_app import Planner, make_server


class PlannerIntegrationChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = make_server(0)
        cls.url = f'http://127.0.0.1:{cls.server.server_address[1]}'
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown(); cls.server.server_close(); cls.thread.join()

    def post(self, path, body, origin=None):
        headers = {'Content-Type': 'application/json'}
        if origin: headers['Origin'] = origin
        request = Request(self.url + path, json.dumps(body).encode(), headers)
        with urlopen(request, timeout=5) as r:
            return json.load(r)

    def test_occupied_port_cannot_start_second_listener(self):
        with self.assertRaises(OSError):
            duplicate = make_server(self.server.server_address[1])
            duplicate.server_close()

    def test_change_roundtrip_and_original_preserved(self):
        planner = Planner(); w = planner.example(); original = deepcopy(w)
        ahri = next(c for c,n in w['champions'].items() if n == 'Ahri')
        result = self.post('/api/change', {'workspace':w,'revision':1,'operation':'action',
                         'game':1,'action':7,'champion':ahri,'label':'Move Ahri earlier'})
        self.assertEqual(w, original)
        self.assertEqual(result['report']['conflict_count'], 1)
        self.assertEqual(result['report']['games'][2]['conflicts'][0]['sources'][0]['game'], 1)
        restored = self.post('/api/view', {'workspace':result['workspace'], 'revision':1, 'baseline':result['selected']})
        self.assertTrue(restored['report']['ready'])
        self.assertEqual(len(restored['changes']), 1)

    def test_empty_new_plan_and_first_pick_edit(self):
        result = self.post('/api/new', {'title':'Practice','teams':['Alpha','Beta'], 'games':5,'mode':'full-fearless'})
        self.assertFalse(result['report']['ready'])
        self.assertEqual(result['report']['games'][4]['status'], 'conditional')
        changed = self.post('/api/change', {'workspace':result['workspace'],'revision':1,
                         'operation':'first_pick','game':1,'first_pick':'Beta','label':'Beta starts'})
        self.assertEqual(changed['games'][0]['first_pick'], 'Beta')
        self.assertEqual(changed['workspace']['revisions'][0]['games'][0]['first_pick'], 'Alpha')

    def test_comparison_tracks_new_and_disappeared_conflicts(self):
        w = Planner().example()
        ids = {name: cid for cid, name in w['champions'].items()}
        changed = self.post('/api/change', {'workspace':w,'revision':1,
            'operation':'action','game':1,'action':7,'champion':ids['Ahri'],'label':'Earlier Ahri'})
        self.assertEqual(len(changed['impact']['introduced']),1)
        self.assertEqual(changed['impact']['resolved'],[])
        restored = self.post('/api/change', {'workspace':changed['workspace'],'revision':changed['selected'],
            'operation':'action','game':1,'action':7,'champion':ids['Gnar'],'label':'Restore Gnar'})
        self.assertEqual(len(restored['impact']['resolved']),1)
        self.assertEqual(restored['impact']['introduced'],[])
        self.assertTrue(restored['impact']['ready'])

    def test_fork_siblings_and_file_roundtrip(self):
        w = Planner().example()
        result = self.post('/api/change', {'workspace':w,'revision':1,'operation':'fork','label':'Alternate'})
        self.assertTrue(result['report']['ready'])
        self.assertEqual(result['changes'], [])
        imported = self.post('/api/view', json.loads(json.dumps({'workspace':result['workspace'], 'revision':result['selected'],'baseline':1})))
        self.assertEqual(imported['report'], result['report'])

    def test_bad_import_and_invalid_request_are_rejected(self):
        for body in ({}, [], {'workspace':{'revisions':[]}}, {'workspace':Planner().example(),'revision':999}):
            with self.subTest(body_type=type(body).__name__):
                with self.assertRaises(HTTPError) as error: self.post('/api/view', body)
                self.assertEqual(error.exception.code, 400)

    def test_foreign_origin_host_and_private_files_are_blocked(self):
        with self.assertRaises(HTTPError) as error:
            self.post('/api/example', {}, origin='https://example.com')
        self.assertEqual(error.exception.code, 403)
        with self.assertRaises(HTTPError) as error:
            urlopen(Request(self.url + '/api/bootstrap',headers={'Host':'attacker.example'}), timeout=5)
        self.assertEqual(error.exception.code, 403)
        for path in ('/../planner_app.py','/champions.json','/api/not-real'):
            with self.assertRaises(HTTPError) as error: urlopen(self.url+path, timeout=5)
            self.assertEqual(error.exception.code, 404)

    def test_static_files_and_bootstrap_are_served(self):
        for path in ('/', '/planner.js','/planner.css','/api/bootstrap'):
            with urlopen(self.url+path, timeout=5) as r:
                self.assertEqual(r.status,200)
                self.assertIn("frame-ancestors 'none'",r.headers['Content-Security-Policy'])
        with urlopen(self.url+'/api/bootstrap',timeout=5) as r:
            data=json.load(r)
        self.assertGreater(len(data['catalog']['champions']),170)
        self.assertEqual(len(data['order']),20)


if __name__ == '__main__': unittest.main(verbosity=2)
