# -*- coding: utf-8 -*-
"""پل API بین فرانت وب و بک‌اند پایتون."""
import ctypes
import datetime as dt
import json
import os
import re
import time
import uuid

import webview

import win32util as w32
from jalali import (
    WEEKDAYS, J_MONTHS, day_of, dur, dur_short, en, fa, hm, j2g,
    jfmt, jparts, jshort, days_in_jmonth,
)
from store import Store, session_net, DEFAULT_SETTINGS
from lock import LockEngine
from notify import toast_quiet
from sounds import play_reminder
from paths import data_dir, data_file, app_dir


# re-export fix - session_net is in store
RESULTS = {
    "completed": ("تکمیل شد", "green"),
    "cancelled": ("لغو شد", "red"),
    "closed": ("پنجره بسته شد", "orange"),
    "interrupted": ("قطع شد", "orange"),
    None: ("در حال اجرا", "accent"),
}


class Api:
    def __init__(self, store: Store):
        self.store = store
        self.window = None
        self.lock = LockEngine(store, on_tick=self._on_tick, on_finish=self._on_finish)
        self._main_geom = None
        self._timer_mode = False
        self._reminder_started = False
        # Prevent pywebview from recursively exposing nested objects
        # (that breaks JS bridge → methods like get_bootstrap become missing).
        self.store._serializable = False
        self.lock._serializable = False

    def set_window(self, window):
        self.window = window
        self._maximized = False
        try:
            self.window._serializable = False
        except Exception:
            pass
        self._start_reminder_loop()

    # ---------- window chrome ----------
    def _hwnd(self):
        """Native WinForms HWND for reliable window commands from JS API thread."""
        try:
            from webview.platforms.winforms import BrowserView
            uid = getattr(self.window, "uid", None)
            form = BrowserView.instances.get(uid) if uid is not None else None
            if form is None and BrowserView.instances:
                form = next(iter(BrowserView.instances.values()))
            if form is not None:
                return int(form.Handle.ToInt32())
        except Exception:
            pass
        return 0

    def window_minimize(self):
        hwnd = self._hwnd()
        if hwnd:
            ctypes.windll.user32.ShowWindow(hwnd, 6)  # SW_MINIMIZE
            return {"ok": True}
        if self.window:
            self.window.minimize()
            return {"ok": True}
        return {"ok": False}

    def window_toggle_maximize(self):
        hwnd = self._hwnd()
        if hwnd:
            # 1=SW_SHOWNORMAL? use IsZoomed
            maximized = bool(ctypes.windll.user32.IsZoomed(hwnd))
            ctypes.windll.user32.ShowWindow(hwnd, 9 if maximized else 3)  # RESTORE / MAXIMIZE
            self._maximized = not maximized
            return {"ok": True, "maximized": self._maximized}
        if not self.window:
            return {"ok": False}
        try:
            if self._maximized:
                self.window.restore()
                self._maximized = False
            else:
                self.window.maximize()
                self._maximized = True
        except Exception:
            pass
        return {"ok": True, "maximized": self._maximized}

    def window_close(self):
        if self.lock.active:
            return {"ok": False, "error": "تا پایان جلسه قفل نمی‌شود بست"}
        hwnd = self._hwnd()
        if hwnd:
            # WM_CLOSE so FormClosing hook still runs
            ctypes.windll.user32.PostMessageW(hwnd, 0x0010, 0, 0)
            return {"ok": True}
        if self.window:
            self.window.destroy()
        return {"ok": True}

    # ---------- helpers ----------
    def _eval(self, js):
        if self.window:
            try:
                self.window.evaluate_js(js)
            except Exception:
                pass

    def _on_tick(self, state):
        if state:
            payload = json.dumps(state, ensure_ascii=False)
            self._eval(f"window.__lockTick && window.__lockTick({payload})")

    def _on_finish(self, result, msg, session, net):
        self._restore_main_window()
        pomo = self.store.settings.get("pomodoro") or {}
        break_min = int(pomo.get("break") or 5)
        offer_break = bool(self.store.settings.get("auto_break", True)) and result == "completed"
        payload = json.dumps({
            "result": result,
            "msg": msg,
            "subject": session.get("subject"),
            "session_id": session.get("id"),
            "net": net,
            "net_text": dur(net),
            "pauses": len(session.get("pauses") or []),
            "offer_break": offer_break,
            "break_min": break_min,
        }, ensure_ascii=False)
        self._eval(f"window.__lockFinished && window.__lockFinished({payload})")

    def _restore_main_window(self):
        self._timer_mode = False
        if self.window and self._main_geom:
            try:
                self.window.resize(self._main_geom["w"], self._main_geom["h"])
                self.window.move(self._main_geom["x"], self._main_geom["y"])
            except Exception:
                try:
                    self.window.resize(1200, 800)
                except Exception:
                    pass
            try:
                self.window.on_top = False
            except Exception:
                pass

    def _enter_timer_window(self, geom):
        self._timer_mode = True
        if not self.window:
            return
        try:
            # save approx main size
            self._main_geom = {"x": 80, "y": 60, "w": 1200, "h": 800}
            self.window.on_top = True
            self.window.resize(geom["w"], geom["h"])
            self.window.move(geom["x"], geom["y"])
        except Exception:
            pass

    # ---------- general ----------
    def get_bootstrap(self):
        today = dt.date.today()
        return {
            "today": today.isoformat(),
            "today_j": jfmt(today),
            "settings": self.store.settings,
            "data_path": data_file(),
            "data_dir": data_dir(),
            "lock_active": self.lock.active,
            "lock_state": self.lock.state() if self.lock.active else None,
        }

    def open_data_folder(self):
        os.startfile(data_dir())
        return {"ok": True}

    def list_windows(self):
        return w32.list_windows()

    def list_monitors(self):
        return w32.list_monitors()

    def identify_monitors(self):
        """Announce monitors via toast (and brief numbered overlays if possible)."""
        mons = w32.list_monitors()
        lines = []
        for i, m in enumerate(mons):
            l, t, r, b = m["rect"]
            tag = "اصلی" if m["primary"] else "فرعی"
            lines.append(f"مانیتور {i + 1} ({tag}): {r - l}×{b - t}")
        toast_quiet("مانیتورها", "\n".join(lines) if lines else "مانیتوری نیست")
        return {"ok": True, "monitors": mons}

    # ---------- dashboard ----------
    def get_dashboard(self):
        today = dt.date.today()
        iso = today.isoformat()
        ss = self.store.sessions_on(iso)
        total = sum(session_net(s) for s in ss)
        goal = self.store.settings["goal"] * 60
        pauses = [p for s in ss for p in s.get("pauses", [])]
        psec = sum(max(0, (p.get("end") or time.time()) - p["start"]) for p in pauses)

        sessions = []
        for s in ss:
            end = s.get("end") or time.time()
            txt, col = RESULTS.get(s.get("result"), RESULTS[None])
            sessions.append({
                "id": s["id"],
                "subject": s.get("subject", ""),
                "start": hm(s["start"]),
                "end": hm(end),
                "net": dur(session_net(s)),
                "net_sec": session_net(s),
                "pauses": len(s.get("pauses", [])),
                "result": s.get("result"),
                "result_text": txt,
                "result_color": col,
                "start_ts": s["start"],
                "end_ts": end,
                "pause_list": [
                    {"start": p["start"], "end": p.get("end") or time.time()}
                    for p in s.get("pauses", [])
                ],
            })

        week = []
        for i in range(6, -1, -1):
            d = today - dt.timedelta(days=i)
            v = self.store.day_total(d.isoformat())
            week.append({
                "iso": d.isoformat(),
                "label": "امروز" if d == today else WEEKDAYS[d.weekday()],
                "jshort": jshort(d),
                "seconds": v,
                "text": dur_short(v),
                "is_today": d == today,
            })

        plans = []
        for p in self.store.plans_on(iso):
            plans.append(self._plan_view(p))

        week_secs = self.store.week_total(today)
        weekly_goal = int(self.store.settings.get("weekly_goal") or 900) * 60
        tip = self._daily_tip(today)
        return {
            "date_j": jfmt(today),
            "total": total,
            "total_text": dur(total),
            "goal": goal,
            "goal_text": dur(goal),
            "pct": int((total / goal * 100) if goal else 0),
            "session_count": len(ss),
            "first_start": hm(ss[0]["start"]) if ss else None,
            "pause_count": len(pauses),
            "pause_text": dur(psec),
            "sessions": sessions,
            "week": week,
            "plans": plans,
            "timeline_hours": self._timeline_hours(ss),
            "focus_score": self.store.focus_score(iso),
            "week_total": week_secs,
            "week_total_text": dur(week_secs),
            "weekly_goal": weekly_goal,
            "weekly_goal_text": dur(weekly_goal),
            "week_goal_pct": int((week_secs / weekly_goal * 100) if weekly_goal else 0),
            "streak": self.store.streak(),
            "favorites": self.store.data.get("favorites") or [],
            "tip": tip,
            "can_undo": bool(self.store._undo),
        }

    def _daily_tip(self, day):
        tips = [
            "قبل از شروع، فقط یک هدف مشخص برای این جلسه بنویس.",
            "موبایل را از دسترس دور کن؛ حتی سایلنت هم وسوسه می‌آورد.",
            "استپ کوتاه با دلیل بهتر از حواس‌پرتی بی‌برنامه است.",
            "بعد از هر جلسه یک جمله خلاصه از چیزی که یاد گرفتی بنویس.",
            "پنجره‌های مجاز را کم نگه دار تا قفل واقعاً کمک کند.",
            "هدف روزانه را واقع‌بینانه بچین تا streak نشکند.",
            "اگر خسته‌ای، جلسه کوتاه‌تر با تمرکز بالاتر بهتر است.",
        ]
        return tips[day.toordinal() % len(tips)]

    def _timeline_hours(self, ss):
        if not ss:
            return {"h0": 8, "h1": 22}
        starts = [time.localtime(s["start"]).tm_hour for s in ss]
        ends = [time.localtime(s.get("end") or time.time()).tm_hour + 1 for s in ss]
        return {"h0": min([8] + starts), "h1": min(24, max([22] + ends))}

    def _plan_view(self, p):
        done = self.store.plan_done(p["id"])
        target = p["minutes"] * 60
        if done >= target * 0.9:
            st, col = "انجام شد", "green"
        elif done > 0:
            st, col = f"{dur(done)} از {dur(target)}", "orange"
        else:
            st, col = "انجام نشده", "muted"
        return {
            "id": p["id"],
            "date": p["date"],
            "time": p["time"],
            "time_fa": fa(p["time"]),
            "subject": p["subject"],
            "minutes": p["minutes"],
            "duration_text": dur(target),
            "done_sec": done,
            "status": st,
            "status_color": col,
            "done": col == "green",
        }

    # ---------- start / lock ----------
    def get_start_form(self, plan_id=None):
        pre = {}
        if plan_id:
            p = next((x for x in self.store.plans if x["id"] == plan_id), None)
            if p:
                rest = max(5, p["minutes"] - int(self.store.plan_done(p["id"]) // 60))
                pre = {"subject": p["subject"], "minutes": rest, "plan_id": p["id"]}
        pomo = self.store.settings.get("pomodoro") or DEFAULT_SETTINGS["pomodoro"]
        return {
            "subjects": self.store.subjects(),
            "favorites": self.store.data.get("favorites") or [],
            "default_min": pre.get("minutes", self.store.settings["default_min"]),
            "subject": pre.get("subject", ""),
            "plan_id": pre.get("plan_id"),
            "windows": w32.list_windows(),
            "monitors": w32.list_monitors(),
            "pomodoro": pomo,
            "notes": "",
        }

    def start_session(self, payload):
        if isinstance(payload, str):
            payload = json.loads(payload)
        subject = payload.get("subject", "")
        minutes = payload.get("minutes")
        windows = payload.get("windows") or []
        mon_index = int(payload.get("mon_index") or 0)
        turn_off = bool(payload.get("turn_off_others"))
        plan_id = payload.get("plan_id")
        notes = payload.get("notes", "")
        result = self.lock.start(
            subject, minutes, windows, mon_index, turn_off, plan_id, notes
        )
        if result.get("ok"):
            self._enter_timer_window(result["timer_geom"])
        return result

    def lock_state(self):
        return self.lock.state()

    def lock_switch(self, hwnd):
        return self.lock.switch_to(hwnd)

    def lock_screenshot(self):
        return self.lock.screenshot()

    def lock_pause(self, payload):
        if isinstance(payload, str):
            payload = json.loads(payload)
        return self.lock.start_pause(
            payload.get("reason", ""),
            payload.get("minutes", 5),
            payload.get("deduct", True),
        )

    def lock_resume(self):
        return self.lock.resume()

    def lock_check_exit(self, text):
        return self.lock.check_exit(text)

    # ---------- planner ----------
    def get_planner(self, day_iso=None):
        today = dt.date.today()
        if day_iso:
            d = dt.date.fromisoformat(day_iso)
        else:
            d = today
        # week starts Saturday
        ws = d - dt.timedelta(days=(d.weekday() - 5) % 7)
        days = []
        for i in range(7):
            day = ws + dt.timedelta(days=i)
            iso = day.isoformat()
            planned = sum(p["minutes"] for p in self.store.plans_on(iso)) * 60
            done = self.store.day_total(iso)
            days.append({
                "iso": iso,
                "weekday": WEEKDAYS[day.weekday()],
                "jshort": jshort(day),
                "planned_text": dur_short(planned),
                "done_text": dur_short(done),
                "selected": day == d,
                "is_today": day == today,
            })
        iso = d.isoformat()
        plans = [self._plan_view(p) for p in self.store.plans_on(iso)]
        planned = sum(p["minutes"] for p in self.store.plans_on(iso)) * 60
        nh = (dt.datetime.now() + dt.timedelta(hours=1)).hour if d == today else 9
        return {
            "selected": iso,
            "selected_j": jfmt(d),
            "week_label": f"هفته {jshort(ws)} تا {jshort(ws + dt.timedelta(days=6))}",
            "days": days,
            "plans": plans,
            "planned_text": dur(planned),
            "done_text": dur(self.store.day_total(iso)),
            "default_time": f"{nh:02d}:00",
            "default_min": self.store.settings["default_min"],
            "subjects": self.store.subjects(),
        }

    def add_plan(self, payload):
        if isinstance(payload, str):
            payload = json.loads(payload)
        subj = (payload.get("subject") or "").strip()
        t = en(payload.get("time") or "").strip()
        day_iso = payload.get("date")
        m = re.match(r"^(\d{1,2})[:.](\d{2})$", t)
        if not subj:
            return {"ok": False, "error": "اسم درس را بنویس"}
        if not m or int(m.group(1)) > 23 or int(m.group(2)) > 59:
            return {"ok": False, "error": "ساعت را مثل 14:30 بنویس"}
        try:
            mins = int(en(str(payload.get("minutes"))))
            assert 1 <= mins <= 600
        except Exception:
            return {"ok": False, "error": "مدت درست نیست"}
        plan = self.store.add_plan(
            day_iso, f"{int(m.group(1)):02d}:{m.group(2)}", subj, mins
        )
        return {"ok": True, "plan": self._plan_view(plan)}

    def delete_plan(self, plan_id):
        self.store.delete_plan(plan_id)
        return {"ok": True, "can_undo": True}

    def edit_plan(self, payload):
        if isinstance(payload, str):
            payload = json.loads(payload)
        plan_id = payload.get("id")
        subject = (payload.get("subject") or "").strip()
        t = en(payload.get("time") or "").strip()
        m = re.match(r"^(\d{1,2})[:.](\d{2})$", t)
        if not subject:
            return {"ok": False, "error": "اسم درس را بنویس"}
        if not m or int(m.group(1)) > 23 or int(m.group(2)) > 59:
            return {"ok": False, "error": "ساعت را مثل 14:30 بنویس"}
        try:
            mins = int(en(str(payload.get("minutes"))))
            assert 1 <= mins <= 600
        except Exception:
            return {"ok": False, "error": "مدت درست نیست"}
        plan = self.store.edit_plan(
            plan_id, subject, f"{int(m.group(1)):02d}:{m.group(2)}", mins
        )
        if not plan:
            return {"ok": False, "error": "برنامه پیدا نشد"}
        return {"ok": True, "plan": self._plan_view(plan)}

    def copy_plan_to_tomorrow(self, day_iso):
        d = dt.date.fromisoformat(day_iso)
        nd = (d + dt.timedelta(days=1)).isoformat()
        for p in self.store.plans_on(day_iso):
            self.store.plans.append({
                "id": uuid.uuid4().hex,
                "date": nd,
                "time": p["time"],
                "subject": p["subject"],
                "minutes": p["minutes"],
            })
        self.store.save()
        return {"ok": True, "next": nd}

    # ---------- history ----------
    def get_history(self):
        today = dt.date.today()
        days_map = {}
        for s in self.store.sessions:
            days_map.setdefault(day_of(s["start"]), []).append(s)
        all_total = sum(session_net(s) for s in self.store.sessions)
        week = sum(self.store.day_total((today - dt.timedelta(days=i)).isoformat())
                   for i in range(7))
        streak = self.store.streak()
        days = []
        for iso in sorted(days_map, reverse=True):
            ss = days_map[iso]
            d = dt.date.fromisoformat(iso)
            days.append({
                "iso": iso,
                "label": f"{WEEKDAYS[d.weekday()]} {jfmt(d, False)}",
                "net_text": dur(sum(session_net(s) for s in ss)),
                "count": len(ss),
                "pauses": sum(len(s.get("pauses", [])) for s in ss),
            })
        return {
            "total_text": dur(all_total),
            "session_count": len(self.store.sessions),
            "week_text": dur(week),
            "avg_text": dur(week / 7),
            "streak": streak,
            "days": days,
        }

    def get_day_detail(self, iso):
        d = dt.date.fromisoformat(iso)
        ss = self.store.sessions_on(iso)
        sessions = []
        for s in ss:
            txt, col = RESULTS.get(s.get("result"), RESULTS[None])
            end = s.get("end") or time.time()
            pauses = []
            for p in s.get("pauses", []):
                pe = p.get("end") or time.time()
                pauses.append({
                    "deduct": bool(p.get("deduct")),
                    "reason": p.get("reason", ""),
                    "len": dur(pe - p["start"]),
                    "range": f"{hm(p['start'])} تا {hm(pe)}",
                })
            sessions.append({
                "id": s["id"],
                "subject": s.get("subject", ""),
                "notes": s.get("notes") or "",
                "result_text": txt,
                "result_color": col,
                "pauses_count": len(pauses),
                "net_text": dur(session_net(s)),
                "range": f"{hm(s['start'])} تا {hm(end)}",
                "pauses": pauses,
            })
        return {
            "iso": iso,
            "title": f"{jfmt(d)}  •  {dur(sum(session_net(s) for s in ss))}",
            "sessions": sessions,
        }

    def delete_session(self, session_id):
        if self.lock.cur and self.lock.cur.get("id") == session_id:
            return {"ok": False, "error": "جلسه فعال را نمی‌شود حذف کرد"}
        self.store.delete_session(session_id)
        return {"ok": True, "can_undo": True}

    def undo_last(self):
        item = self.store.apply_undo()
        if not item:
            return {"ok": False, "error": "چیزی برای بازگردانی نیست"}
        return {"ok": True, "type": item["type"], "can_undo": bool(self.store._undo)}

    def update_session_notes(self, session_id, notes):
        ok = self.store.update_notes(session_id, notes or "")
        return {"ok": ok}

    def search_history(self, query):
        hits = self.store.search_sessions(query)
        out = []
        for s in hits:
            end = s.get("end") or time.time()
            txt, col = RESULTS.get(s.get("result"), RESULTS[None])
            out.append({
                "id": s["id"],
                "subject": s.get("subject", ""),
                "notes": s.get("notes", ""),
                "date": day_of(s["start"]),
                "date_j": jfmt(dt.date.fromisoformat(day_of(s["start"])), False),
                "range": f"{hm(s['start'])} تا {hm(end)}",
                "net_text": dur(session_net(s)),
                "result_text": txt,
                "result_color": col,
            })
        return {"query": query, "sessions": out}

    def toggle_favorite(self, subject):
        favs = self.store.toggle_favorite(subject)
        return {"ok": True, "favorites": favs}

    # ---------- stats ----------
    def get_stats(self):
        today = dt.date.today()
        streak = self.store.streak()
        week = sum(self.store.day_total((today - dt.timedelta(days=i)).isoformat())
                   for i in range(7))
        month = sum(self.store.day_total((today - dt.timedelta(days=i)).isoformat())
                    for i in range(30))
        subjects = [
            {"name": n, "seconds": sec, "text": dur(sec)}
            for n, sec in self.store.subject_totals(60)[:10]
        ]
        # weekly report last 7 days
        weekly = []
        for i in range(6, -1, -1):
            d = today - dt.timedelta(days=i)
            sec = self.store.day_total(d.isoformat())
            weekly.append({
                "iso": d.isoformat(),
                "label": WEEKDAYS[d.weekday()],
                "jshort": jshort(d),
                "seconds": sec,
                "text": dur(sec),
            })
        # jalali month heatmap
        jy, jm, jd = jparts(today)
        dim = days_in_jmonth(jy, jm)
        heat = []
        for day in range(1, dim + 1):
            gy, gm, gd = j2g(jy, jm, day)
            iso = dt.date(gy, gm, gd).isoformat()
            sec = self.store.day_total(iso)
            heat.append({
                "day": day,
                "day_fa": fa(day),
                "iso": iso,
                "seconds": sec,
                "is_today": day == jd,
            })
        goal = self.store.settings["goal"] * 60
        return {
            "streak": streak,
            "week_text": dur(week),
            "week_avg": dur(week / 7),
            "month_text": dur(month),
            "month_avg": dur(month / 30),
            "subjects": subjects,
            "weekly": weekly,
            "heatmap": heat,
            "month_title": f"{J_MONTHS[jm - 1]} {fa(jy)}",
            "goal": goal,
            "total_sessions": len(self.store.sessions),
            "total_text": dur(sum(session_net(s) for s in self.store.sessions)),
        }

    # ---------- settings ----------
    def get_settings(self):
        return {
            "settings": self.store.settings,
            "data_path": data_file(),
        }

    def save_settings(self, payload):
        if isinstance(payload, str):
            payload = json.loads(payload)
        try:
            goal = int(en(str(payload.get("goal"))))
            dm = int(en(str(payload.get("default_min"))))
            phrase = (payload.get("exit_phrase") or "").strip()
            assert goal > 0 and dm > 0 and len(phrase) >= 8
        except Exception:
            return {"ok": False, "error": "مقادیر درست نیستند (جمله لغو حداقل ۸ حرف)"}
        st = self.store.settings
        st["goal"] = goal
        st["default_min"] = dm
        st["exit_phrase"] = phrase
        if "weekly_goal" in payload:
            try:
                st["weekly_goal"] = max(30, int(en(str(payload.get("weekly_goal")))))
            except Exception:
                return {"ok": False, "error": "هدف هفتگی درست نیست"}
        if "theme" in payload:
            st["theme"] = payload["theme"]
        if "sound_enabled" in payload:
            st["sound_enabled"] = bool(payload["sound_enabled"])
        if "reminders" in payload:
            st["reminders"] = bool(payload["reminders"])
        if "auto_break" in payload:
            st["auto_break"] = bool(payload["auto_break"])
        if "reminder_minutes" in payload:
            st["reminder_minutes"] = max(1, min(60, int(payload["reminder_minutes"])))
        if "pomodoro" in payload:
            pomo = payload["pomodoro"] or {}
            st["pomodoro"] = {
                "work": int(pomo.get("work", 25)),
                "break": int(pomo.get("break", 5)),
                "mode": pomo.get("mode", "classic"),
            }
        self.store.save()
        return {"ok": True, "settings": st}

    def export_json(self):
        return {"ok": True, "content": self.store.export_json(), "filename": "study_data_backup.json"}

    def export_sessions_csv(self):
        return {"ok": True, "content": self.store.export_sessions_csv(), "filename": "sessions.csv"}

    def export_pauses_csv(self):
        return {"ok": True, "content": self.store.export_pauses_csv(), "filename": "pauses.csv"}

    def import_json(self, content):
        try:
            self.store.import_json(content)
            return {"ok": True}
        except Exception as e:
            return {"ok": False, "error": str(e)}

    def save_export_dialog(self, payload):
        if isinstance(payload, str):
            payload = json.loads(payload)
        content = payload.get("content", "")
        filename = payload.get("filename", "export.txt")
        path = webview.windows[0].create_file_dialog(
            webview.SAVE_DIALOG,
            directory=data_dir(),
            save_filename=filename,
        ) if webview.windows else None
        if not path:
            # fallback write to data dir
            path = os.path.join(data_dir(), filename)
        if isinstance(path, (tuple, list)):
            path = path[0] if path else None
        if not path:
            return {"ok": False, "error": "لغو شد"}
        with open(path, "w", encoding="utf-8-sig") as f:
            f.write(content)
        return {"ok": True, "path": path}

    def import_json_dialog(self):
        path = webview.windows[0].create_file_dialog(
            webview.OPEN_DIALOG,
            directory=data_dir(),
            file_types=("JSON Files (*.json)",),
        ) if webview.windows else None
        if not path:
            return {"ok": False, "error": "لغو شد"}
        if isinstance(path, (tuple, list)):
            path = path[0]
        with open(path, encoding="utf-8") as f:
            content = f.read()
        return self.import_json(content)

    # ---------- reminders ----------
    def _start_reminder_loop(self):
        if self._reminder_started:
            return
        self._reminder_started = True
        import threading

        def loop():
            while True:
                try:
                    self._check_reminders()
                except Exception:
                    pass
                time.sleep(30)

        threading.Thread(target=loop, daemon=True).start()

    def _check_reminders(self):
        if not self.store.settings.get("reminders", True):
            return
        if self.lock.active:
            return
        today = dt.date.today().isoformat()
        now = dt.datetime.now()
        ahead = int(self.store.settings.get("reminder_minutes", 5))
        reminded = set(self.store.data.get("reminded") or [])
        # clear old reminders not from today
        reminded = {rid for rid in reminded if any(
            p["id"] == rid and p["date"] == today for p in self.store.plans
        )}
        for p in self.store.plans_on(today):
            if p["id"] in reminded:
                continue
            try:
                hh, mm = map(int, p["time"].split(":"))
                target = now.replace(hour=hh, minute=mm, second=0, microsecond=0)
            except Exception:
                continue
            delta = (target - now).total_seconds()
            if 0 <= delta <= ahead * 60:
                toast_quiet("یادآوری مطالعه", f"{p['subject']} ساعت {p['time']} — {p['minutes']} دقیقه")
                play_reminder(self.store.settings.get("sound_enabled", True))
                reminded.add(p["id"])
                self.store.data["reminded"] = list(reminded)
                self.store.save()
