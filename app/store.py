# -*- coding: utf-8 -*-
"""ذخیره جلسات، برنامه و تنظیمات."""
import csv
import datetime as dt
import io
import json
import os
import time
import uuid

from jalali import day_of

DEFAULT_SETTINGS = {
    "goal": 180,
    "weekly_goal": 900,
    "default_min": 45,
    "exit_phrase": "I give up and stop studying",
    "theme": "dark",
    "sound_enabled": True,
    "reminders": True,
    "reminder_minutes": 5,
    "auto_break": True,
    "pomodoro": {"work": 25, "break": 5, "mode": "classic"},
}


def pause_secs(s):
    total = 0
    for p in s.get("pauses", []):
        e = p.get("end") or time.time()
        total += max(0, e - p["start"])
    return total


def session_net(s):
    end = s.get("end") or time.time()
    return max(0, (end - s["start"]) - pause_secs(s))


class Store:
    def __init__(self, path):
        self.path = path
        self.data = {
            "sessions": [],
            "plans": [],
            "settings": dict(DEFAULT_SETTINGS),
            "reminded": [],  # plan ids reminded today
            "favorites": [],
        }
        self._undo = []  # in-memory undo stack
        if os.path.exists(path):
            try:
                with open(path, encoding="utf-8") as fh:
                    d = json.load(fh)
                self.data["sessions"] = d.get("sessions", [])
                self.data["plans"] = d.get("plans", [])
                self.data["settings"].update(d.get("settings", {}))
                # ensure nested pomodoro defaults
                pomo = dict(DEFAULT_SETTINGS["pomodoro"])
                pomo.update(self.data["settings"].get("pomodoro") or {})
                self.data["settings"]["pomodoro"] = pomo
                self.data["reminded"] = d.get("reminded", [])
                self.data["favorites"] = d.get("favorites", [])
            except Exception:
                try:
                    os.replace(path, path + ".broken")
                except Exception:
                    pass
        self._close_unfinished()

    @property
    def sessions(self):
        return self.data["sessions"]

    @property
    def plans(self):
        return self.data["plans"]

    @property
    def settings(self):
        return self.data["settings"]

    def save(self):
        tmp = self.path + ".tmp"
        os.makedirs(os.path.dirname(self.path) or ".", exist_ok=True)
        try:
            with open(tmp, "w", encoding="utf-8") as fh:
                json.dump(self.data, fh, ensure_ascii=False, indent=1)
            os.replace(tmp, self.path)
        except Exception:
            pass

    def _close_unfinished(self):
        changed = False
        for s in self.sessions:
            if s.get("end") is None:
                s["end"] = s.get("last_seen", s["start"])
                s["result"] = "interrupted"
                for p in s.get("pauses", []):
                    if p.get("end") is None:
                        p["end"] = min(s["end"], p["start"] + p.get("min", 0) * 60)
                changed = True
        if changed:
            self.save()

    def sessions_on(self, iso):
        return sorted([s for s in self.sessions if day_of(s["start"]) == iso],
                      key=lambda s: s["start"])

    def day_total(self, iso):
        return sum(session_net(s) for s in self.sessions_on(iso))

    def plans_on(self, iso):
        return sorted([p for p in self.plans if p["date"] == iso], key=lambda p: p["time"])

    def plan_done(self, plan_id):
        return sum(session_net(s) for s in self.sessions if s.get("plan_id") == plan_id)

    def subjects(self, n=12):
        seen = []
        for s in reversed(self.sessions):
            sub = s.get("subject")
            if sub and sub not in seen:
                seen.append(sub)
        for p in reversed(self.plans):
            if p["subject"] not in seen:
                seen.append(p["subject"])
        return seen[:n]

    def streak(self):
        today = dt.date.today()
        streak, dd = 0, today
        if self.day_total(dd.isoformat()) == 0:
            dd -= dt.timedelta(days=1)
        while self.day_total(dd.isoformat()) > 0:
            streak += 1
            dd -= dt.timedelta(days=1)
        return streak

    def subject_totals(self, days=30):
        cutoff = (dt.date.today() - dt.timedelta(days=days)).isoformat()
        totals = {}
        for s in self.sessions:
            if day_of(s["start"]) < cutoff:
                continue
            sub = s.get("subject") or "بدون عنوان"
            totals[sub] = totals.get(sub, 0) + session_net(s)
        return sorted(totals.items(), key=lambda x: -x[1])

    def export_json(self):
        return json.dumps(self.data, ensure_ascii=False, indent=2)

    def import_json(self, text):
        d = json.loads(text)
        if not isinstance(d, dict):
            raise ValueError("invalid")
        self.data["sessions"] = d.get("sessions", self.data["sessions"])
        self.data["plans"] = d.get("plans", self.data["plans"])
        if "settings" in d:
            self.data["settings"].update(d["settings"])
        self.save()

    def export_sessions_csv(self):
        buf = io.StringIO()
        w = csv.writer(buf)
        w.writerow(["id", "date", "subject", "start", "end", "net_seconds",
                    "planned_min", "result", "pauses", "windows"])
        for s in self.sessions:
            w.writerow([
                s.get("id"), day_of(s["start"]), s.get("subject", ""),
                time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(s["start"])),
                time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(s["end"])) if s.get("end") else "",
                int(session_net(s)), s.get("planned_min", ""),
                s.get("result", ""), len(s.get("pauses", [])),
                " | ".join(s.get("windows") or []),
            ])
        return buf.getvalue()

    def export_pauses_csv(self):
        buf = io.StringIO()
        w = csv.writer(buf)
        w.writerow(["session_id", "subject", "start", "end", "minutes",
                    "reason", "deduct"])
        for s in self.sessions:
            for p in s.get("pauses", []):
                pe = p.get("end")
                w.writerow([
                    s.get("id"), s.get("subject", ""),
                    time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(p["start"])),
                    time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(pe)) if pe else "",
                    p.get("min", ""), p.get("reason", ""),
                    "yes" if p.get("deduct") else "no",
                ])
        return buf.getvalue()

    def add_plan(self, date_iso, time_str, subject, minutes):
        plan = {
            "id": uuid.uuid4().hex,
            "date": date_iso,
            "time": time_str,
            "subject": subject,
            "minutes": minutes,
        }
        self.plans.append(plan)
        self.save()
        return plan

    def delete_plan(self, plan_id):
        plan = next((p for p in self.plans if p["id"] == plan_id), None)
        if plan:
            self.push_undo("plan", plan)
        self.data["plans"] = [p for p in self.plans if p["id"] != plan_id]
        self.save()

    def delete_session(self, session_id):
        sess = next((s for s in self.sessions if s["id"] == session_id), None)
        if sess:
            self.push_undo("session", sess)
        self.data["sessions"] = [s for s in self.sessions if s["id"] != session_id]
        self.save()

    def update_notes(self, session_id, notes):
        for s in self.sessions:
            if s["id"] == session_id:
                s["notes"] = notes
                self.save()
                return True
        return False

    def edit_plan(self, plan_id, subject=None, time_str=None, minutes=None):
        for p in self.plans:
            if p["id"] == plan_id:
                if subject is not None:
                    p["subject"] = subject
                if time_str is not None:
                    p["time"] = time_str
                if minutes is not None:
                    p["minutes"] = minutes
                self.save()
                return p
        return None

    def push_undo(self, kind, payload):
        self._undo.append({"type": kind, "payload": payload, "ts": time.time()})
        self._undo = self._undo[-20:]

    def pop_undo(self):
        if not self._undo:
            return None
        return self._undo.pop()

    def apply_undo(self):
        item = self.pop_undo()
        if not item:
            return None
        if item["type"] == "session":
            self.sessions.append(item["payload"])
            self.sessions.sort(key=lambda s: s.get("start", 0))
            self.save()
            return item
        if item["type"] == "plan":
            self.plans.append(item["payload"])
            self.save()
            return item
        return None

    def search_sessions(self, query, limit=50):
        q = (query or "").strip().lower()
        if not q:
            return []
        hits = []
        for s in reversed(self.sessions):
            blob = " ".join([
                s.get("subject") or "",
                s.get("notes") or "",
                s.get("result") or "",
                " ".join(s.get("windows") or []),
                " ".join(p.get("reason", "") for p in s.get("pauses", [])),
            ]).lower()
            if q in blob:
                hits.append(s)
            if len(hits) >= limit:
                break
        return hits

    def toggle_favorite(self, subject):
        subject = (subject or "").strip()
        if not subject:
            return self.data.get("favorites", [])
        favs = list(self.data.get("favorites") or [])
        if subject in favs:
            favs.remove(subject)
        else:
            favs.insert(0, subject)
        self.data["favorites"] = favs[:12]
        self.save()
        return self.data["favorites"]

    def week_total(self, end_day=None):
        end_day = end_day or dt.date.today()
        return sum(
            self.day_total((end_day - dt.timedelta(days=i)).isoformat())
            for i in range(7)
        )

    def focus_score(self, iso=None):
        """0-100 score: goal progress + low pause ratio + session completion."""
        iso = iso or dt.date.today().isoformat()
        ss = self.sessions_on(iso)
        goal = max(1, self.settings.get("goal", 180) * 60)
        total = sum(session_net(s) for s in ss)
        progress = min(1.0, total / goal)
        if not ss:
            return 0
        pause = sum(pause_secs(s) for s in ss)
        gross = sum(max(0, (s.get("end") or time.time()) - s["start"]) for s in ss)
        focus_ratio = 1.0 if gross <= 0 else max(0, 1 - pause / gross)
        completed = sum(1 for s in ss if s.get("result") == "completed")
        completion = completed / len(ss)
        score = 100 * (0.55 * progress + 0.30 * focus_ratio + 0.15 * completion)
        return int(round(min(100, score)))
