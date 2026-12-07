# -*- coding: utf-8 -*-
import datetime as dt
import json
import os
import sys
import tempfile
import time
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "app"))

from jalali import (  # noqa: E402
    days_in_jmonth, dur, dur_short, en, fa, g2j, hm, j2g, jfmt, jshort,
)
from store import DEFAULT_SETTINGS, Store, pause_secs, session_net  # noqa: E402
from api import Api  # noqa: E402
import paths as app_paths  # noqa: E402


class JalaliTests(unittest.TestCase):
    def test_roundtrip_samples(self):
        for y, m, d in [(2026, 12, 7), (2024, 3, 20), (2025, 3, 21), (2000, 2, 29)]:
            jy, jm, jd = g2j(y, m, d)
            gy, gm, gd = j2g(jy, jm, jd)
            self.assertEqual((gy, gm, gd), (y, m, d))

    def test_fa_en(self):
        self.assertEqual(en(fa("4096")), "4096")
        self.assertIn("۰", fa(0))

    def test_dur(self):
        self.assertIn("دقیقه", dur(120))
        self.assertIn("ساعت", dur(3700))
        self.assertTrue(dur_short(3660))

    def test_jmonth_days(self):
        self.assertEqual(days_in_jmonth(1403, 1), 31)
        self.assertIn(days_in_jmonth(1403, 12), (29, 30))


class StoreTests(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.mkdtemp()
        self.path = os.path.join(self.td, "study_data.json")
        self.store = Store(self.path)

    def test_defaults(self):
        self.assertEqual(self.store.settings["goal"], DEFAULT_SETTINGS["goal"])
        self.assertEqual(self.store.settings["theme"], "dark")

    def test_session_net_with_pause(self):
        now = time.time()
        s = {
            "id": "1", "start": now - 3600, "end": now, "subject": "AI",
            "pauses": [{"start": now - 1800, "end": now - 1500, "min": 5,
                        "reason": "x", "deduct": True}],
        }
        self.assertAlmostEqual(session_net(s), 3300, delta=1)
        self.assertAlmostEqual(pause_secs(s), 300, delta=1)

    def test_persist_and_reload(self):
        now = time.time()
        self.store.sessions.append({
            "id": "abc", "start": now - 600, "end": now, "last_seen": now,
            "subject": "ریاضی", "planned_min": 10, "plan_id": None,
            "windows": ["PDF"], "pauses": [], "result": "completed", "notes": "فصل ۲",
        })
        self.store.save()
        s2 = Store(self.path)
        self.assertEqual(len(s2.sessions), 1)
        self.assertEqual(s2.sessions[0]["notes"], "فصل ۲")

    def test_close_unfinished(self):
        now = time.time()
        self.store.sessions.append({
            "id": "u", "start": now - 100, "end": None, "last_seen": now - 40,
            "subject": "X", "planned_min": 5, "pauses": [
                {"start": now - 30, "end": None, "min": 2, "reason": "r", "deduct": True}
            ], "result": None,
        })
        self.store.save()
        s2 = Store(self.path)
        self.assertIsNotNone(s2.sessions[-1]["end"])
        self.assertEqual(s2.sessions[-1]["result"], "interrupted")
        self.assertIsNotNone(s2.sessions[-1]["pauses"][0]["end"])

    def test_plans_and_subjects(self):
        today = dt.date.today().isoformat()
        p = self.store.add_plan(today, "14:30", "فیزیک", 45)
        self.assertEqual(p["subject"], "فیزیک")
        self.assertEqual(len(self.store.plans_on(today)), 1)
        self.store.sessions.append({
            "id": "s1", "start": time.time() - 100, "end": time.time(),
            "subject": "شیمی", "pauses": [], "planned_min": 5,
        })
        self.assertIn("شیمی", self.store.subjects())
        self.store.delete_plan(p["id"])
        self.assertEqual(len(self.store.plans_on(today)), 0)

    def test_streak(self):
        today = dt.date.today()
        for i in range(3):
            d = today - dt.timedelta(days=i)
            ts = dt.datetime.combine(d, dt.time(10, 0)).timestamp()
            self.store.sessions.append({
                "id": f"d{i}", "start": ts, "end": ts + 1800,
                "subject": "A", "pauses": [], "planned_min": 30,
            })
        self.store.save()
        self.assertGreaterEqual(self.store.streak(), 3)

    def test_export_import(self):
        self.store.sessions.append({
            "id": "e", "start": time.time() - 10, "end": time.time(),
            "subject": "Exp", "pauses": [], "planned_min": 1,
        })
        blob = self.store.export_json()
        csv_s = self.store.export_sessions_csv()
        self.assertIn("Exp", csv_s)
        empty = Store(os.path.join(self.td, "empty.json"))
        empty.import_json(blob)
        self.assertEqual(len(empty.sessions), 1)

    def test_weekly_goal_setting(self):
        self.store.settings["weekly_goal"] = 900
        self.store.save()
        s2 = Store(self.path)
        self.assertEqual(s2.settings.get("weekly_goal"), 900)

    def test_undo_buffer(self):
        self.store.push_undo("session", {"id": "x", "subject": "old"})
        item = self.store.pop_undo()
        self.assertEqual(item["type"], "session")
        self.assertIsNone(self.store.pop_undo())


class PathsTests(unittest.TestCase):
    def test_portable_data_dir(self):
        os.environ.pop("STUDYLOCK_INSTALLED", None)
        os.environ["STUDYLOCK_PORTABLE"] = "1"
        try:
            d = app_paths.data_dir()
            self.assertTrue(d.endswith("data") or d.replace("\\", "/").endswith("/data"))
            self.assertNotIn("AppData\\Local\\StudyLock", d.replace("/", "\\"))
        finally:
            os.environ.pop("STUDYLOCK_PORTABLE", None)

    def test_installed_data_dir(self):
        os.environ["STUDYLOCK_INSTALLED"] = "1"
        os.environ.pop("STUDYLOCK_PORTABLE", None)
        try:
            d = app_paths.data_dir()
            self.assertIn("StudyLock", d)
            self.assertTrue(os.path.isdir(d))
        finally:
            os.environ.pop("STUDYLOCK_INSTALLED", None)


class ApiTests(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.mkdtemp()
        self.path = os.path.join(self.td, "study_data.json")
        # seed two days
        store = Store(self.path)
        today = dt.date.today()
        for i, sub in enumerate(["AI", "ریاضی", "AI"]):
            d = today - dt.timedelta(days=i % 2)
            ts = dt.datetime.combine(d, dt.time(9 + i, 0)).timestamp()
            store.sessions.append({
                "id": f"id{i}", "start": ts, "end": ts + 2400,
                "last_seen": ts + 2400, "subject": sub, "planned_min": 40,
                "plan_id": None, "windows": [], "pauses": [],
                "result": "completed", "notes": f"note-{sub}",
            })
        store.add_plan(today.isoformat(), "18:00", "شب", 60)
        store.save()
        self.api = Api(store)

    def test_dashboard_and_stats(self):
        d = self.api.get_dashboard()
        self.assertIn("focus_score", d)
        self.assertIn("week_goal_pct", d)
        st = self.api.get_stats()
        self.assertGreaterEqual(st["total_sessions"], 3)
        self.assertTrue(st["subjects"])

    def test_history_search(self):
        r = self.api.search_history("AI")
        self.assertTrue(any(s["subject"] == "AI" for s in r["sessions"]))
        r2 = self.api.search_history("note-ریاضی")
        self.assertTrue(r2["sessions"])

    def test_update_session_notes(self):
        sid = self.api.store.sessions[0]["id"]
        r = self.api.update_session_notes(sid, "یادداشت جدید")
        self.assertTrue(r["ok"])
        self.assertEqual(
            next(s for s in self.api.store.sessions if s["id"] == sid)["notes"],
            "یادداشت جدید",
        )

    def test_settings_weekly(self):
        r = self.api.save_settings({
            "goal": 120, "default_min": 30,
            "exit_phrase": "I give up and stop studying",
            "weekly_goal": 600, "theme": "light",
        })
        self.assertTrue(r["ok"])
        self.assertEqual(r["settings"]["weekly_goal"], 600)

    def test_edit_plan(self):
        p = self.api.store.plans[0]
        r = self.api.edit_plan({
            "id": p["id"], "subject": "به‌روز", "time": "19:15", "minutes": 50,
        })
        self.assertTrue(r["ok"])
        self.assertEqual(self.api.store.plans[0]["subject"], "به‌روز")
        self.assertEqual(self.api.store.plans[0]["time"], "19:15")


if __name__ == "__main__":
    unittest.main()
