"""Offline tests. Never pair or contact a bridge."""
import copy
import io
import random
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch

import hue_flux as hue


WIDTHS = [2, 2, 3, 4, 3, 2, 2]
SERVICES = {"strip": [{"start": sum(WIDTHS[:i]), "length": w} for i, w in enumerate(WIDTHS)]}


def layout(groups):
    return [{"channel_id": idx, "members": [
        {"index": i, "service": {"rid": "strip", "rtype": "entertainment"}} for i in group
    ]} for idx, group in enumerate(groups)]


class FluxTests(unittest.TestCase):
    def setUp(self):
        self.base = dict(id="original", status="inactive", channels=layout([[0, 1], [2], [3], [4], [5, 6]]))
        self.temp = {}
        self.seven = layout([[i] for i in range(7)])
        self.post_channels = self.seven

    def request(self, method, path, creds, body=None):
        root = hue.ROOT + hue.CONFIG
        if path == root and method == "GET":
            return [self.base]
        if method == "POST":
            self.assertEqual(path, root)
            self.temp.update(copy.deepcopy(body), id="new", status="inactive", channels=self.post_channels)
            return [{"rid": "new", "rtype": hue.CONFIG}]
        self.assertEqual(path, root + "/new")
        if method == "GET":
            return [copy.deepcopy(self.temp)]
        if method == "DELETE":
            self.temp.clear()
            return []
        self.assertEqual(method, "PUT")
        self.temp.update(body)
        self.temp["channels"] = self.seven
        return []

    def scan(self, reply, limit=1):
        with patch.object(hue, "request", self.request), patch.object(hue.time, "sleep"), \
                patch("builtins.input", return_value=reply), redirect_stdout(io.StringIO()):
            return hue.scan({}, self.base, SERVICES, limit)

    def test_preset_keeps_only_on_request(self):
        area = self.scan("BEHALTEN")
        self.assertEqual(hue.score(area, SERVICES)[0], 7)
        points = area["locations"]["service_locations"][0]["positions"]
        self.assertEqual(tuple(p[k] for p in points for k in "xyz"), hue.PRESET)
        self.assertEqual(len(self.base["channels"]), 5)

    def test_cleanup(self):
        self.assertIsNone(self.scan(""))
        self.assertFalse(self.temp)

    def test_no_gain(self):
        self.post_channels = self.base["channels"]
        self.assertIsNone(self.scan("BEHALTEN"))
        self.assertFalse(self.temp)

    def test_deep_improves(self):
        self.post_channels = self.base["channels"]
        self.assertEqual(len(self.scan("BEHALTEN", 250)["channels"]), 7)

    def test_busy(self):
        self.base["status"] = "active"
        with self.assertRaises(RuntimeError):
            self.scan("")
        self.assertFalse(self.temp)

    def test_reject_foreign_or_duplicate(self):
        self.base["channels"][0]["members"][0]["index"] = 1
        self.assertEqual(hue.score(self.base, SERVICES)[0], 0)
        self.base["channels"][0]["members"][0]["service"]["rid"] = "other"
        self.assertFalse(hue.channels(self.base, SERVICES))

    def test_animation(self):
        self.assertEqual(hue.widths_for(self.base, range(5), SERVICES), [4, 3, 4, 3, 4])
        self.assertEqual(hue.levels(0, WIDTHS), [0]*7)
        self.assertEqual(hue.levels(4, WIDTHS), [1]*7)
        self.assertEqual(hue.levels(1, WIDTHS), hue.levels(9, WIDTHS))
        self.assertEqual(hue.levels(1, WIDTHS), hue.levels(7, WIDTHS))

    def test_search_bounds(self):
        trials, seen, rng = [], set(), random.Random(42)
        for _ in range(500):
            v = hue.candidate(trials, seen, rng)
            self.assertNotIn(v, seen)
            self.assertTrue(all(-1 <= x <= 1 for x in v))
            trials.append(((5, -66), v))
            seen.add(v)


if __name__ == "__main__":
    unittest.main()
