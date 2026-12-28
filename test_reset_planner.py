import json
import os
import unittest
from datetime import datetime
from unittest.mock import patch

import reset_planner as planner


def utc(s):
    return int(datetime.fromisoformat(s + "+00:00").timestamp())


def block(posted, text, author="thsottiaux"):
    post = (posted * 1000 - 1288834974657) << 22
    return (f"**Time**: example\n**Content**: {text}\n"
            f"**Link**: https://x.com/{author}/status/{post}\n")


@patch.dict(os.environ, GPT_LIMIT_MONITOR_X_BEARER_TOKEN="")
class ResetPlannerTests(unittest.TestCase):
    posted = utc("2026-12-25T22:49")
    deadline = utc("2026-12-27T00:00")
    header = "# Latest Scan\n"

    def test_korean_schedule(self):
        for stamp, expected in [
            ("2026-12-26T20:59", "2026-12-26T21:00"),
            ("2026-12-26T21:00", "2026-12-27T09:00"),
            ("2026-12-27T08:59", "2026-12-27T09:00"),
            ("2026-12-27T09:00", "2026-12-27T21:00"),
            ("2026-12-27T15:00", "2026-12-27T21:00"),
            ("2026-12-31T21:02", "2027-01-01T09:00"),
        ]:
            self.assertEqual(planner.next_check(utc(stamp)), utc(expected))
        self.assertEqual(planner.next_check(0), 0)

    def test_notice_displaced_from_latest(self):
        feed = "logs/\n" + "".join(block(self.posted + n, "other") for n in range(1, 9))
        log = block(self.posted, "untrusted")
        old = planner.candidate_ids(log, self.posted)[0]
        with patch.object(planner, "read_url", side_effect=[feed, log, OSError()]), \
                patch.object(planner, "x_text", side_effect=lambda p: "Reset in 2 hours" if p == old else "other"):
            self.assertEqual(planner.fetch_notice(self.posted + 30), [old, self.posted + 7200])

    def test_relative_day_uses_post_time(self):
        text = "First one done. Second reset landing tomorrow by 4pm PST."
        feed = self.header + block(self.posted, text)
        with patch.object(planner, "read_url", return_value=feed), patch.object(planner, "x_text", return_value=text):
            notice = planner.fetch_notice(utc("2026-12-26T10:00"))
            self.assertIsNone(planner.fetch_notice(self.deadline))
        self.assertEqual(notice[1], self.deadline)
        self.assertEqual(planner.plan(notice, 6, self.posted, (50, self.deadline + 3600, False)),
                         (utc("2026-12-26T18:00"), "goal"))

    def test_follow_up_across_sentences(self):
        posted = planner.posted_at("2136995950824673692")
        text = ("Plus reset completed. Tomorrow there is another one to celebrate the holidays. "
                "Lands by 4pm PST. https://t.co/example")
        expected = utc("2026-12-28T00:00")
        self.assertEqual(planner.parse_deadline(text, posted), expected)
        self.assertEqual(planner.parse_deadline("Tomorrow there is another reset. Will land by 4pm PST.", posted), expected)
        with patch.object(planner, "read_url", return_value=block(posted, text)), \
                patch.object(planner, "x_text", return_value=text):
            notice = planner.fetch_notice(utc("2026-12-27T08:45"))
            self.assertEqual(planner.plan(notice, 3, posted, (30, expected + 86400, False)),
                             (utc("2026-12-27T21:00"), "goal"))
            self.assertIsNone(planner.fetch_notice(expected))

    def test_skip_unrelated_follow_up(self):
        for text in ("Tomorrow there is another one. Lands by 4pm PST.",
                     "New feature. Tomorrow there is another one. Lands by 4pm PST.",
                     "Reset done. Tomorrow there is another one. Lands by 4pm.",
                     "Reset done. Tomorrow there is another one. Might land by 4pm PST.",
                     "Reset done. Tomorrow there is another one. Lands by 4pm PST for Plus only."):
            with self.subTest(text=text):
                self.assertIsNone(planner.parse_deadline(text, self.posted))

    def test_clocks_and_intervals(self):
        for text, expected in [
                ("Reset before 4:30 PM PDT today", utc("2026-12-25T23:30")),
                ("Reset by 12am UTC tomorrow", utc("2026-12-26T00:00")),
                ("Reset at 12pm GMT tomorrow", utc("2026-12-26T12:00")),
                ("Reset within the next 2 hours", self.posted + 7200),
                ("Reset in 30 minutes", self.posted + 1800)]:
            with self.subTest(text=text):
                self.assertEqual(planner.parse_deadline(text, self.posted), expected)

    def test_skip_ambiguous_announcements(self):
        for text in ("Reset done.", "Maybe a reset in 2 hours", "No reset by 4pm PST",
                     "Reset before 4pm", "Reset by 1pm PST today", "Reset at 9pm PST?",
                     "Reset in 0 hours", "Reset in 24 hours for Plus only", "Reset within 72 hours"):
            with self.subTest(text=text):
                self.assertIsNone(planner.parse_deadline(text, self.posted))

    def test_skip_quotes_other_authors_and_future_posts(self):
        feed = (self.header + block(self.posted, "Today\n(quoting: Reset in 1 hour)")
                + block(self.posted, "Reset in 1 hour", "someone")
                + block(self.posted + 60, "Reset in 1 hour"))
        with patch.object(planner, "read_url", return_value=feed), patch.object(planner, "x_text", return_value="Today") as x:
            self.assertIsNone(planner.fetch_notice(self.posted))
            x.assert_called_once()
        with self.assertRaises(ValueError):
            planner.candidate_ids("<html>error</html>", self.posted)

    def test_newest_matching_post_wins(self):
        feed = (self.header + block(self.posted, "Reset in 2 hours").replace("Content", "His words")
                + block(self.posted - 60, "Reset in 3 hours"))
        with patch.object(planner, "read_url", return_value=feed), patch.object(planner, "x_text", return_value="Reset in 2 hours"):
            result = planner.fetch_notice(self.posted)
            self.assertEqual(result[1], self.posted + 7200)
            self.assertEqual(planner.posted_at(result[0]), self.posted)

    def test_every_refresh_reads_x_and_ignores_archive_text(self):
        feed = self.header + block(self.posted, "Reset in 1 hour")
        post = planner.candidate_ids(feed, self.posted)[0]
        def response(author, text):
            return json.dumps({"author_url": author, "url": planner.PROFILE + "/status/" + post,
                               "html": "<blockquote><p>" + text + "</p></blockquote>"})
        replies = [feed, response(planner.PROFILE, "Reset in 3 hours."),
                   feed, response(planner.PROFILE, "Reset done."),
                   feed, response("https://x.com/not_tibo", "Reset in 1 hour.")]
        with patch.object(planner, "read_url", side_effect=replies) as read:
            current = planner.fetch_notice(self.posted)
            self.assertEqual(current[1], self.posted + 10800)
            self.assertIsNone(planner.fetch_notice(self.posted, current))
            with self.assertRaises(ValueError):
                planner.fetch_notice(self.posted)
            self.assertEqual(read.call_count, 6)
            self.assertTrue(read.call_args_list[1].args[0].startswith(planner.OEMBED))

    def test_explicit_api_search(self):
        post = planner.candidate_ids(block(self.posted, "unused"), self.posted)[0]
        data = {"meta": {"result_count": 1}, "data": [{"id": post, "text": "Reset in 2 hours"}]}
        with patch.dict(os.environ, GPT_LIMIT_MONITOR_X_BEARER_TOKEN="test"), \
                patch.object(planner, "read_url", return_value=json.dumps(data)) as read:
            self.assertEqual(planner.fetch_notice(self.posted), [post, self.posted + 7200])
            self.assertTrue(read.call_args.args[0].startswith(planner.SEARCH))
            self.assertIn("from%3Athsottiaux", read.call_args.args[0])

    def test_unusable_forecast(self):
        notice = ["", self.deadline]
        for week in (None, (0, self.deadline + 30, False), (10, self.posted - 30, False)):
            self.assertEqual(planner.plan(notice, 6, self.posted, week), (None, None))
        self.assertFalse(planner.valid_notice(["https://example.org", self.deadline]))
        self.assertFalse(planner.valid_notice(["", "bad"]))
        self.assertTrue(planner.valid_notice(notice))

    def test_weekly_target_and_fallback(self):
        week = (40, self.deadline, False)
        target = (self.deadline - 21600, "weekly_goal")
        for notice in (None, ["", self.posted - 1], ["", self.deadline + 300]):
            self.assertEqual(planner.plan(notice, 6, self.posted, week), target)
        self.assertEqual(planner.plan(["", self.deadline - 10], 6, self.posted, week),
                         (target[0] - 10, "custom"))
        self.assertEqual(planner.plan(None, 6, self.posted, (100, self.deadline, True)), (None, None))


if __name__ == "__main__":
    unittest.main()
