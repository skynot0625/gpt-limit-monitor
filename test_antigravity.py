import json
import queue
import runpy
import time
import unittest
from unittest.mock import Mock, patch
import antigravity_monitor as ag


class MonitorTests(unittest.TestCase):
    url = "https://x.com/_mohansolo/status/2136233307503525904"

    def test_index_failover(self):
        now = ag.planner.posted_at(self.url.rsplit("/", 1)[1]) + 100
        for replies in ([self.url, OSError()], [OSError(), self.url]):
            with patch.object(ag, "public_index", side_effect=replies), patch.object(ag, "reset_post", return_value=True) as verify:
                self.assertEqual(ag.find_post(now), self.url)
                verify.assert_called_once_with(self.url)
        with patch.object(ag, "public_index", side_effect=OSError()), self.assertRaises(ValueError):
            ag.find_post(now, self.url)

    def test_only_unread_no_date(self):
        mod = runpy.run_path("limit-monitor.pyw")
        a = mod["App"].__new__(mod["App"])
        a.set = dict(mod["DEFAULTS"], ag_post=self.url, lang="ko")
        a.ag_quota = a.goal = None
        self.assertEqual(a.timer_rows(time.time()), (("Gemini 리셋 소식", "새 글", "bluetx"),))
        a.set["ag_seen"] = self.url
        self.assertFalse(a.timer_rows(time.time()))
        a.set["ag_post"] = "https://x.com/_mohansolo/status/2129336314948681895"
        self.assertFalse(a.timer_rows(time.time()))

    def test_usage(self):
        out = "Gemini Models\tWeekly Limit Remaining\t99%\t2027-01-04T03:13:24Z"
        self.assertEqual(ag.parse_usage(out)[0], 99)
        self.assertEqual(ag.parse_usage(out.replace("99%", "0%"))[0], 0)
        for bad in ("", out.replace("99%", "101%"), out.replace("Remaining", "Used"),
                    out.replace("Weekly", "Daily"), out.replace("Gemini", "Other")):
            with self.assertRaises(ValueError):
                ag.parse_usage(bad)

    def test_author_and_quota(self):
        record = {"url": self.url, "author_url": "https://x.com/_mohansolo",
                  "html": "<p>Resetting Gemini quota on Antigravity</p>"}
        with patch.object(ag.planner, "read_url", side_effect=lambda url: json.dumps(record)):
            self.assertTrue(ag.reset_post(self.url))
            record["html"] = "<p>Resetting the UI</p>"
            self.assertFalse(ag.reset_post(self.url))
            record["author_url"] = "https://x.com/other"
            with self.assertRaises(ValueError):
                ag.reset_post(self.url)
        self.assertFalse(ag.valid_post(self.url + "/other"))

    def test_schedule_and_independence(self):
        mod = runpy.run_path("limit-monitor.pyw")
        a = mod["App"].__new__(mod["App"])
        a.set = mod["DEFAULTS"].copy()
        a.ag_queue = queue.Queue()
        a.ag_start, a.save = Mock(), Mock()
        now = 1798427000
        a.ag_queue.put((True, now, self.url))
        a.ag_queue.put((False, now, (72, now + 40000)))
        a.ag_poll(now)
        self.assertEqual(a.ag_due, now + 180)
        self.assertEqual(a.ag_next, ag.planner.next_check(now))
        self.assertEqual(a.ag_item(now)["num"], "72")
        self.assertEqual(a.set["ag_post"], self.url)
        self.assertIsNone(a.set["notice"])
        a.ag_start.assert_not_called()
        a.ag_poll(now + 180)
        a.ag_start.assert_called_once_with(False)
        a.ag_queue.put((True, now+181, None))
        a.ag_poll(now + 181)
        self.assertTrue(a.ag_net_error)
        self.assertEqual(a.set["ag_post"], self.url)
        self.assertEqual(a.ag_item(now + 181)["num"], "72")
        a.ag_queue.put((False, now+182, None))
        a.ag_poll(now + 182)
        self.assertEqual(a.ag_item(now + 182)["num"], "–")

    def test_both_views(self):
        mod = runpy.run_path("limit-monitor.pyw")
        now = time.time()
        cls = mod["App"]
        with patch.object(cls, "tick"), patch.object(cls, "save"), patch.object(cls, "place_first"):
            a = cls(settings_path="no-test-settings.json", scale=1.25)
            a.root.withdraw()
            try:
                a.ag_quota, a.ag_at = (99, now+604000), now
                a.data, a.read_at = {10080:(34, now+528000)}, now
                a.data[10080] += (False,)
                a.set.update(ag_post=self.url, notice=["2136995950824673692", int(now+40000)])
                a.checked = True
                for folded in (True, False):
                    for lang in ("ko","en"):
                        for scale in (1, 1.25, 1.5, 2):
                            a.set.update(folded=folded, lang=lang)
                            a.fixed_scale = scale
                            a.rescale()
                            a.draw()
                            w,h = a.size()
                            boxes = [a.cv.bbox(i) for i in a.cv.find_all() if a.cv.type(i)=="text"]
                            self.assertTrue(all(x>=0 and y>=0 and u<=w and v<=h for x,y,u,v in boxes))
                            for label,right,_ in a.timer_rows(now):
                                font = a.font("fs_cap",600)
                                self.assertGreater(w-2*a.m["f_pad_x"]-font.measure(label)-font.measure(right),3)
            finally:
                a.root.destroy()
