"""Core FoodRescue AI service tests (standard library only)."""
import os
import sys
import tempfile
import unittest
from datetime import timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import server


class FoodRescueTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.previous = server.DB_PATH
        server.DB_PATH = Path(self.temp.name) / 'demo.sqlite3'
        server.init_db()

    def tearDown(self):
        server.DB_PATH = self.previous
        self.temp.cleanup()

    def test_initial_data(self):
        self.assertEqual(len(server.state()['items']), 5)
        self.assertEqual(server.item_status(server.iso(server.utcnow() - timedelta(hours=2))), 'expired')

    def test_create_item_and_analyze(self):
        expiry = server.iso(server.utcnow() + timedelta(hours=3))
        item = server.add_item({'name': 'Bánh cuốn', 'qty': 12, 'unit': 'phần', 'expiry': expiry})
        self.assertTrue(item > 0)
        self.assertGreaterEqual(server.analyze(), 1)
        self.assertTrue(any(p['itemId'] == item for p in server.state()['proposals']))

    def test_approve_and_export(self):
        server.analyze()
        proposal = server.state()['proposals'][0]
        self.assertEqual(server.review(proposal['id'], 'approved'), 'ok')
        self.assertEqual(server.review(proposal['id'], 'approved'), 'already')
        self.assertEqual(server.state()['history'][0]['action'], 'approved')
        self.assertIn('Thời điểm', server.csv_text('history'))


if __name__ == '__main__':
    unittest.main()
