# -*- coding: utf-8 -*-
"""موتور قفل تمرکز."""
import os
import threading
import time
import uuid

import win32util as w32
from store import session_net
from sounds import play_finish
from notify import toast_quiet


class LockEngine:
    CHECK_MS = 0.2

    def __init__(self, store, on_tick=None, on_finish=None):
        self.store = store
        self.on_tick = on_tick  # callback(state_dict)
        self.on_finish = on_finish  # callback(result, msg, session)
        self.active = False
        self.paused = False
        self.switched = False
        self.cur = None
        self.allowed = []  # [(hwnd, title)]
        self.last = None
        self.overlays = []
        self.overlay_hwnds = set()
        self.hook = None
        self._hook_proc = w32.HOOKPROC(self._kb_proc)
        self._thread = None
        self._stop = threading.Event()
        self.mon = None
        self.total_secs = 0
        self.end_time = 0
        self.pause = None
        self.pause_until = 0
        self._last_save = 0
        self._lock = threading.Lock()

    def start(self, subject, minutes, windows, mon_index=0, turn_off_others=False,
              plan_id=None, notes=""):
        with self._lock:
            if self.active:
                return {"ok": False, "error": "جلسه فعال است"}
            allowed = []
            for w in windows:
                hwnd = int(w["hwnd"])
                if w32.is_window(hwnd):
                    allowed.append((hwnd, w.get("title", "")))
            if not allowed:
                return {"ok": False, "error": "حداقل یک پنجره مجاز انتخاب کن"}
            try:
                minutes = int(minutes)
                assert 1 <= minutes <= 600
            except Exception:
                return {"ok": False, "error": "مدت درست نیست"}

            now = time.time()
            self.cur = {
                "id": uuid.uuid4().hex,
                "start": now,
                "end": None,
                "last_seen": now,
                "subject": subject.strip() or "بدون عنوان",
                "planned_min": minutes,
                "plan_id": plan_id,
                "windows": [t for _, t in allowed],
                "pauses": [],
                "result": None,
                "notes": (notes or "").strip(),
            }
            self.store.sessions.append(self.cur)
            self.store.save()
            self._last_save = now

            self.allowed = allowed
            self.last = allowed[0][0]
            mons = w32.list_monitors()
            self.mon = mons[min(mon_index, len(mons) - 1)] if mons else None
            self.total_secs = minutes * 60
            self.end_time = now + self.total_secs
            self.switched = False
            self.paused = False
            self.pause = None

            delay = 0.4
            if turn_off_others and len(mons) > 1 and self.mon:
                if self.mon["primary"]:
                    self.switched = w32.display_switch("/internal")
                    delay = 2.5
                else:
                    self._make_overlays(mons)

            self.active = True
            self._stop.clear()
            self.install_hook()
            self._thread = threading.Thread(target=self._loop, args=(delay,), daemon=True)
            self._thread.start()
            return {
                "ok": True,
                "session": self._session_view(),
                "timer_geom": self._timer_geom(),
            }

    def _make_overlays(self, mons):
        for m in mons:
            if m["rect"] == self.mon["rect"]:
                continue
            hwnd = w32.create_overlay(m["rect"])
            if hwnd:
                self.overlays.append(hwnd)
                self.overlay_hwnds.add(hwnd)

    def _place_windows(self):
        if not self.active or not self.mon:
            return
        mons = w32.list_monitors()
        mon = next((m for m in mons if m["rect"] == self.mon["rect"]), None)
        if mon is None:
            mon = next((m for m in mons if m["primary"]), mons[0] if mons else None)
        if not mon:
            return
        self.mon = mon
        for h, _ in reversed(self.allowed):
            if w32.is_window(h):
                w32.move_to_monitor(h, mon)
        w32.force_foreground(self.last)

    def _timer_geom(self):
        if not self.mon:
            return {"x": 100, "y": 40, "w": 360, "h": 520}
        l, t, r, b = self.mon["work"]
        w, h = 360, 560
        return {"x": r - w - 12, "y": t + 12, "w": w, "h": h}

    def _session_view(self):
        if not self.cur:
            return None
        now = time.time()
        remaining = max(0, self.end_time - (now if not self.paused or self.pause.get("deduct", True)
                                            else self.pause["start"]))
        if self.paused and not self.pause.get("deduct", True):
            remaining = max(0, self.end_time - self.pause["start"])
        elif self.paused and self.pause.get("deduct", True):
            remaining = max(0, self.end_time - now)
        else:
            remaining = max(0, self.end_time - now)
        pause_left = max(0, self.pause_until - now) if self.paused else 0
        return {
            "id": self.cur["id"],
            "subject": self.cur["subject"],
            "planned_min": self.cur["planned_min"],
            "windows": [{"hwnd": h, "title": t} for h, t in self.allowed],
            "active": self.active,
            "paused": self.paused,
            "remaining": remaining,
            "total": self.total_secs,
            "pause_left": pause_left,
            "pause_reason": (self.pause or {}).get("reason", ""),
            "exit_phrase": self.store.settings.get("exit_phrase", ""),
            "geom": self._timer_geom(),
        }

    def state(self):
        with self._lock:
            return self._session_view()

    def switch_to(self, hwnd):
        hwnd = int(hwnd)
        if any(h == hwnd for h, _ in self.allowed):
            self.last = hwnd
            w32.force_foreground(hwnd)
            return {"ok": True}
        return {"ok": False}

    def screenshot(self):
        try:
            os.startfile("ms-screenclip:")
            return {"ok": True}
        except Exception:
            return {"ok": False, "error": "کلید PrtScn را بزن"}

    def start_pause(self, reason, minutes=5, deduct=True):
        with self._lock:
            if not self.active or self.paused:
                return {"ok": False, "error": "نمی‌شود"}
            reason = (reason or "").strip()
            if not reason:
                return {"ok": False, "error": "اول دلیلش را بنویس"}
            mins = max(1, min(10, int(minutes)))
            now = time.time()
            self.paused = True
            self.pause = {
                "start": now, "end": None, "min": mins,
                "reason": reason, "deduct": bool(deduct),
            }
            self.cur["pauses"].append(self.pause)
            self.store.save()
            self.pause_until = now + mins * 60
            self.remove_hook()
            for h in self.overlays:
                w32.hide_overlay(h)
            return {"ok": True, "state": self._session_view()}

    def resume(self):
        with self._lock:
            if not self.paused:
                return {"ok": False}
            now = time.time()
            self.pause["end"] = now
            if not self.pause["deduct"]:
                self.end_time += now - self.pause["start"]
            self.paused = False
            self.store.save()
            for h in self.overlays:
                w32.show_overlay(h)
            self.install_hook()
            w32.force_foreground(self.last)
            return {"ok": True, "state": self._session_view()}

    def check_exit(self, text):
        phrase = self.store.settings.get("exit_phrase", "").strip().lower()
        if (text or "").strip().lower() == phrase:
            self.finish("cancelled", "قفل لغو شد.")
            return {"ok": True, "exited": True}
        return {"ok": True, "exited": False}

    def is_allowed(self, fg):
        if not fg or fg in self.overlay_hwnds:
            return False
        root = w32.get_ancestor_rootowner(fg)
        handles = {h for h, _ in self.allowed}
        if fg in handles or root in handles:
            self.last = root if root in handles else fg
            return True
        pid = w32.pid_of(fg)
        if pid == w32.MY_PID:
            return True
        return w32.exe_of(pid) in w32.ALWAYS_ALLOWED_EXES

    def _kb_proc(self, nCode, wParam, lParam):
        try:
            if nCode == 0 and self.active and not self.paused:
                kb = w32.ctypes.cast(lParam, w32.ctypes.POINTER(w32.KBDLLHOOKSTRUCT)).contents
                vk = kb.vkCode
                alt = bool(kb.flags & 0x20)
                ctrl = bool(w32.user32.GetAsyncKeyState(0x11) & 0x8000)
                shift = bool(w32.user32.GetAsyncKeyState(0x10) & 0x8000)
                if (vk in (0x5B, 0x5C)
                        or (vk == 0x09 and alt)
                        or (vk == 0x1B and (alt or (ctrl and not shift)))
                        or (vk == 0x73 and alt)):
                    return 1
        except Exception:
            pass
        return w32.user32.CallNextHookEx(None, nCode, wParam, lParam)

    def install_hook(self):
        if not self.hook:
            self.hook = w32.user32.SetWindowsHookExW(
                13, self._hook_proc, w32.kernel32.GetModuleHandleW(None), 0)

    def remove_hook(self):
        if self.hook:
            w32.user32.UnhookWindowsHookEx(self.hook)
            self.hook = None

    def release_lock(self):
        self.active = False
        self._stop.set()
        self.remove_hook()
        for h in self.overlays:
            try:
                w32.destroy_overlay(h)
            except Exception:
                pass
        self.overlays, self.overlay_hwnds = [], set()
        if self.switched:
            w32.display_switch("/extend")
            self.switched = False

    def finish(self, result, msg):
        with self._lock:
            if not self.cur:
                return
            self.release_lock()
            now = time.time()
            if self.paused and self.pause and self.pause.get("end") is None:
                self.pause["end"] = now
            self.paused = False
            s = self.cur
            s["end"] = now
            s["last_seen"] = now
            s["result"] = result
            self.store.save()
            self.cur = None
            play_finish(self.store.settings.get("sound_enabled", True))
            toast_quiet("Study Lock", f"{msg}\n{s['subject']} — خالص {int(session_net(s)//60)} دقیقه")
            session_copy = dict(s)
            net = session_net(s)
        if self.on_finish:
            try:
                self.on_finish(result, msg, session_copy, net)
            except Exception:
                pass

    def _loop(self, delay):
        time.sleep(delay)
        self._place_windows()
        while not self._stop.is_set() and self.active:
            try:
                self._tick_once()
            except Exception:
                pass
            if self.on_tick and self.active:
                try:
                    self.on_tick(self._session_view())
                except Exception:
                    pass
            time.sleep(self.CHECK_MS)

    def _tick_once(self):
        now = time.time()
        if now - self._last_save > 15 and self.cur:
            self.cur["last_seen"] = now
            self.store.save()
            self._last_save = now

        if self.paused:
            if now >= self.pause_until:
                self.resume()
            else:
                if self.pause.get("deduct", True):
                    left = self.end_time - now
                else:
                    left = self.end_time - self.pause["start"]
                if left <= 0:
                    self.finish("completed", "وقت تموم شد، آفرین!")
            return

        remaining = self.end_time - now
        if remaining <= 0:
            self.finish("completed", "وقت تموم شد، آفرین!")
            return

        self.allowed = [(h, t) for h, t in self.allowed if w32.is_window(h)]
        if not self.allowed:
            self.finish("closed", "پنجره‌های مجاز بسته شدن، جلسه تموم شد.")
            return
        if not w32.is_window(self.last):
            self.last = self.allowed[0][0]
        if not self.is_allowed(w32.get_foreground()):
            w32.force_foreground(self.last)
