/* Study Lock frontend */
const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => [...el.querySelectorAll(s)];
const faNum = n => String(n).replace(/\d/g, d => "۰۱۲۳۴۵۶۷۸۹"[d]);

let api = null;
let state = { page: "dashboard", theme: "dark", planDay: null, histDay: null, settings: {} };
let lockUI = { pauseForm: false };

async function ready() {
  await new Promise(r => {
    if (window.pywebview?.api) return r();
    window.addEventListener("pywebviewready", r);
    // fallback for browser preview
    setTimeout(r, 800);
  });
  api = window.pywebview?.api;
  if (!api) {
    $("#content").innerHTML = `<div class="card"><p>این اپ باید از طریق StudyLock اجرا شود.</p></div>`;
    return;
  }
  const boot = await api.get_bootstrap();
  state.settings = boot.settings || {};
  applyTheme(state.settings.theme || "dark");
  $("#today-j").textContent = boot.today_j || "";
  $$(".nav-btn").forEach(b => b.addEventListener("click", () => navigate(b.dataset.page)));
  $("#modal-ok").onclick = () => $("#modal").classList.add("hidden");

  window.__lockTick = onLockTick;
  window.__lockFinished = onLockFinished;

  if (boot.lock_active && boot.lock_state) {
    showTimer(boot.lock_state);
  } else {
    navigate("dashboard");
  }
}

function applyTheme(theme) {
  state.theme = theme;
  document.documentElement.setAttribute("data-theme", theme);
}

function navigate(page) {
  state.page = page;
  $$(".nav-btn").forEach(b => b.classList.toggle("active", b.dataset.page === page));
  const fn = pages[page];
  if (fn) fn();
}

function showModal(title, body) {
  $("#modal-title").textContent = title;
  $("#modal-body").textContent = body;
  $("#modal").classList.remove("hidden");
}

function esc(s) {
  return String(s ?? "").replace(/[&<>"']/g, c => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
  }[c]));
}

/* ---------- pages ---------- */
const pages = {
  async dashboard() {
    const d = await api.get_dashboard();
    $("#content").innerHTML = `
      <div class="page-enter">
        <div class="header">
          <div>
            <h2>داشبورد</h2>
            <div class="sub">${esc(d.date_j)}</div>
          </div>
          <button class="btn primary" id="go-start">شروع مطالعه</button>
        </div>
        <div class="stat-row">
          ${statCard("مطالعه امروز", d.total_text, "خالص، بدون استپ‌ها", "green")}
          ${statCard("هدف روزانه", "٪" + faNum(d.pct), "هدف: " + d.goal_text, null, d.pct / 100)}
          ${statCard("جلسه‌های امروز", faNum(d.session_count), d.first_start ? "اولین: " + d.first_start : "هنوز شروع نکردی")}
          ${statCard("استپ‌های امروز", faNum(d.pause_count), d.pause_text, "orange")}
        </div>
        <div class="card mb">
          <h3>خط زمانی امروز <span>سبز: مطالعه · نارنجی: استپ</span></h3>
          <canvas class="timeline" id="timeline" height="84"></canvas>
          <div id="sess-list"></div>
        </div>
        <div class="grid-2">
          <div class="card">
            <h3>۷ روز اخیر <span>هدف: ${esc(d.goal_text)}</span></h3>
            <canvas class="bar-chart" id="week"></canvas>
          </div>
          <div class="card">
            <h3>برنامه امروز</h3>
            <div id="today-plans"></div>
          </div>
        </div>
      </div>`;
    $("#go-start").onclick = () => navigate("start");
    requestAnimationFrame(() => {
      Charts.timeline($("#timeline"), d.sessions, d.timeline_hours);
      Charts.weekBars($("#week"), d.week, d.goal);
    });
    $("#sess-list").innerHTML = d.sessions.map(s => `
      <div class="sess-row">
        <div>
          <strong class="color-${s.result_color}">${esc(s.result_text)}</strong>
          <span class="muted"> · خالص ${esc(s.net)}</span>
          ${s.pauses ? `<span class="color-orange"> · ${faNum(s.pauses)} استپ</span>` : ""}
        </div>
        <div><strong class="color-accent">${esc(s.start)} تا ${esc(s.end)}</strong> · ${esc(s.subject)}</div>
      </div>`).join("") || `<p class="muted">جلسه‌ای نیست.</p>`;
    $("#today-plans").innerHTML = d.plans.length
      ? d.plans.map(planRow).join("")
      : `<p class="muted">برای امروز برنامه‌ای نچیدی.</p>
         <button class="btn ghost mt" id="to-plan">برنامه‌ریزی کن</button>`;
    const tp = $("#to-plan"); if (tp) tp.onclick = () => navigate("planner");
    bindPlanStarts();
  },

  async start() {
    const f = await api.get_start_form(null);
    const mons = f.monitors || [];
    $("#content").innerHTML = `
      <div class="page-enter">
        <div class="header">
          <div>
            <h2>شروع مطالعه</h2>
            <div class="sub">درس، زمان، پنجره‌های مجاز و مانیتور را انتخاب کن</div>
          </div>
        </div>
        <div class="grid-start">
          <div class="card">
            <h3>پنجره‌های مجاز <span>چندتا را می‌توانی با هم انتخاب کنی</span></h3>
            <div class="win-list" id="wins"></div>
            <div class="flex-between mt">
              <span class="muted" style="font-size:.8rem">PDF و در صورت نیاز ChatGPT/Gemini</span>
              <button class="btn ghost sm" id="refresh-wins">بروزرسانی لیست</button>
            </div>
          </div>
          <div>
            <div class="card mb">
              <h3>چی می‌خونی؟</h3>
              <div class="field"><label>درس / موضوع</label>
                <input id="subject" value="${esc(f.subject)}" /></div>
              <div id="chips"></div>
              <div class="field"><label>مدت (دقیقه)</label>
                <input id="minutes" type="number" min="5" max="600" step="5" value="${f.default_min}" /></div>
              <div class="field"><label>پومودورو</label>
                <div class="pomo-presets" id="pomo"></div>
              </div>
              ${f.plan_id ? `<p class="color-green">این جلسه به برنامه امروزت وصل می‌شود</p>
                <input type="hidden" id="plan_id" value="${esc(f.plan_id)}" />` : `<input type="hidden" id="plan_id" value="" />`}
            </div>
            <div class="card">
              <h3>مانیتور</h3>
              <div id="mons"></div>
              <label class="flex mt" style="gap:8px">
                <input type="checkbox" id="off-others" ${mons.length > 1 ? "checked" : ""} />
                بقیه مانیتورها خاموش / سیاه شوند
              </label>
              <p class="muted" style="font-size:.78rem;margin-top:6px">اگر مانیتور اصلی را انتخاب کنی، بقیه واقعاً خاموش می‌شوند؛ وگرنه سیاه می‌شوند.</p>
              <button class="btn ghost sm mt" id="id-mons">نشان بده کدام کدام است</button>
            </div>
          </div>
        </div>
        <button class="btn success block mt" id="lock-start">قفل کن و شروع کن</button>
      </div>`;
    renderWins(f.windows || []);
    $("#chips").innerHTML = (f.subjects || []).slice(0, 8).map(s =>
      `<button class="chip" data-s="${esc(s)}">${esc(s)}</button>`).join("");
    $$("#chips .chip").forEach(c => c.onclick = () => $("#subject").value = c.dataset.s);
    const pomo = f.pomodoro || { work: 25, break: 5 };
    $("#pomo").innerHTML = [
      ["classic", "۲۵ / ۵", 25],
      ["long", "۴۵ / ۱۵", 45],
      ["custom", "سفارشی", null],
    ].map(([mode, label, mins]) =>
      `<button class="btn ghost sm ${pomo.mode === mode || (!pomo.mode && mode === "classic") ? "active" : ""}" data-mode="${mode}" data-m="${mins || ""}">${label}</button>`
    ).join("");
    $$("#pomo .btn").forEach(b => b.onclick = () => {
      $$("#pomo .btn").forEach(x => x.classList.remove("active"));
      b.classList.add("active");
      if (b.dataset.m) $("#minutes").value = b.dataset.m;
    });
    $("#mons").innerHTML = mons.map((m, i) => {
      const [l, t, r, b] = m.rect;
      return `<label class="flex" style="margin:6px 0;gap:8px">
        <input type="radio" name="mon" value="${i}" ${i === 0 ? "checked" : ""} />
        مانیتور ${faNum(i + 1)}${m.primary ? " (اصلی)" : ""} — ${faNum(r - l)}×${faNum(b - t)}
      </label>`;
    }).join("") || `<p class="muted">مانیتوری پیدا نشد</p>`;
    $("#refresh-wins").onclick = async () => renderWins(await api.list_windows());
    $("#id-mons").onclick = () => api.identify_monitors();
    $("#lock-start").onclick = startLock;
  },

  async planner() {
    const day = state.planDay;
    const p = await api.get_planner(day);
    state.planDay = p.selected;
    $("#content").innerHTML = `
      <div class="page-enter">
        <div class="header">
          <div>
            <h2>برنامه‌ریزی</h2>
            <div class="sub">برای هر روز درس‌ها، ساعت و مدتشان را بچین</div>
          </div>
        </div>
        <div class="card mb">
          <div class="flex-between mb">
            <div class="flex">
              <button class="btn ghost sm" id="pw">هفته قبل</button>
              <button class="btn ghost sm" id="pt">امروز</button>
              <button class="btn ghost sm" id="pn">هفته بعد</button>
            </div>
            <strong>${esc(p.week_label)}</strong>
          </div>
          <div class="week-strip" id="strip"></div>
        </div>
        <div class="card">
          <h3>${esc(p.selected_j)} <span>برنامه: ${esc(p.planned_text)} · انجام‌شده: ${esc(p.done_text)}</span></h3>
          <div class="grid-start" style="grid-template-columns:1.2fr .7fr .5fr auto;gap:10px;align-items:end">
            <div class="field" style="margin:0"><label>درس / موضوع</label><input id="p-subj" /></div>
            <div class="field" style="margin:0"><label>ساعت</label><input id="p-time" value="${esc(p.default_time)}" style="text-align:center" /></div>
            <div class="field" style="margin:0"><label>مدت</label><input id="p-min" type="number" value="${p.default_min}" min="5" max="600" step="5" /></div>
            <button class="btn primary" id="p-add">افزودن</button>
          </div>
          <div id="p-chips" class="mt"></div>
          <p class="color-red" id="p-err"></p>
          <div id="p-list" class="mt"></div>
          ${p.plans.length ? `<button class="btn ghost sm mt" id="p-copy">کپی این برنامه به فردا</button>` : `<p class="muted">هنوز چیزی برای این روز نچیدی.</p>`}
        </div>
      </div>`;
    $("#strip").innerHTML = p.days.map(d => `
      <div class="day-cell ${d.selected ? "selected" : ""} ${d.is_today ? "today" : ""}" data-iso="${d.iso}">
        <div class="w">${esc(d.weekday)}</div>
        <div class="j">${esc(d.jshort)}</div>
        <div class="m">برنامه ${esc(d.planned_text)}</div>
        <div class="m">انجام ${esc(d.done_text)}</div>
      </div>`).join("");
    $$("#strip .day-cell").forEach(c => c.onclick = () => { state.planDay = c.dataset.iso; navigate("planner"); });
    const shift = days => {
      const d = new Date(p.selected + "T12:00:00");
      d.setDate(d.getDate() + days);
      state.planDay = d.toISOString().slice(0, 10);
      navigate("planner");
    };
    $("#pw").onclick = () => shift(-7);
    $("#pn").onclick = () => shift(7);
    $("#pt").onclick = () => { state.planDay = null; navigate("planner"); };
    $("#p-chips").innerHTML = (p.subjects || []).slice(0, 8).map(s =>
      `<button class="chip" data-s="${esc(s)}">${esc(s)}</button>`).join("");
    $$("#p-chips .chip").forEach(c => c.onclick = () => $("#p-subj").value = c.dataset.s);
    $("#p-list").innerHTML = p.plans.map(planRow).join("");
    bindPlanStarts();
    $$("[data-del-plan]").forEach(b => b.onclick = async () => {
      if (confirm("از برنامه حذف شود؟")) {
        await api.delete_plan(b.dataset.delPlan);
        navigate("planner");
      }
    });
    $("#p-add").onclick = async () => {
      const res = await api.add_plan({
        date: p.selected,
        subject: $("#p-subj").value,
        time: $("#p-time").value,
        minutes: $("#p-min").value,
      });
      if (!res.ok) { $("#p-err").textContent = res.error; return; }
      navigate("planner");
    };
    const copy = $("#p-copy");
    if (copy) copy.onclick = async () => {
      const r = await api.copy_plan_to_tomorrow(p.selected);
      state.planDay = r.next; navigate("planner");
    };
  },

  async history() {
    const h = await api.get_history();
    $("#content").innerHTML = `
      <div class="page-enter">
        <div class="header"><div><h2>تاریخچه</h2><div class="sub">همه روزها، جلسه‌ها و استپ‌ها</div></div></div>
        <div class="stat-row cols-3">
          ${statCard("کل مطالعه", h.total_text, faNum(h.session_count) + " جلسه", "green")}
          ${statCard("۷ روز اخیر", h.week_text, "میانگین روزانه " + h.avg_text)}
          ${statCard("روزهای پشت‌سرهم", faNum(h.streak) + " روز", "هر روز حداقل یک جلسه", "orange")}
        </div>
        <div class="grid-2">
          <div class="card">
            <h3 id="day-title">یک روز را انتخاب کن</h3>
            <div class="flex-between mb">
              <button class="btn danger sm" id="del-sess">حذف جلسه انتخاب‌شده</button>
            </div>
            <table class="table" id="sess-table"><thead><tr>
              <th>وضعیت</th><th>استپ</th><th>خالص</th><th class="right">درس</th><th>بازه</th>
            </tr></thead><tbody></tbody></table>
            <h3 class="mt" id="pause-title">استپ‌ها</h3>
            <table class="table" id="pause-table"><thead><tr>
              <th>از زمان کم شد</th><th class="right">دلیل</th><th>مدت</th><th>از تا</th>
            </tr></thead><tbody></tbody></table>
          </div>
          <div class="card">
            <h3>روزها</h3>
            <table class="table" id="days-table"><thead><tr>
              <th>استپ</th><th>جلسه</th><th>مطالعه خالص</th><th class="right">تاریخ</th>
            </tr></thead><tbody>
              ${h.days.map(d => `<tr data-iso="${d.iso}">
                <td>${faNum(d.pauses)}</td><td>${faNum(d.count)}</td>
                <td>${esc(d.net_text)}</td><td class="right">${esc(d.label)}</td>
              </tr>`).join("") || `<tr><td colspan="4" class="muted">هنوز جلسه‌ای نیست</td></tr>`}
            </tbody></table>
          </div>
        </div>
      </div>`;
    let selectedSess = null;
    const loadDay = async iso => {
      state.histDay = iso;
      $$("#days-table tr").forEach(r => r.classList.toggle("active", r.dataset.iso === iso));
      const det = await api.get_day_detail(iso);
      $("#day-title").textContent = det.title;
      $("#sess-table tbody").innerHTML = det.sessions.map(s => `
        <tr data-id="${s.id}">
          <td class="color-${s.result_color}">${esc(s.result_text)}</td>
          <td>${faNum(s.pauses_count)}</td>
          <td>${esc(s.net_text)}</td>
          <td class="right">${esc(s.subject)}</td>
          <td>${esc(s.range)}</td>
        </tr>`).join("");
      const fillPauses = (sid) => {
        const list = sid ? det.sessions.filter(s => s.id === sid) : det.sessions;
        const rows = [];
        list.forEach(s => s.pauses.forEach(p => rows.push(p)));
        $("#pause-title").textContent = sid && list[0]
          ? `استپ‌های جلسه «${list[0].subject}»` : "همه استپ‌های این روز";
        $("#pause-table tbody").innerHTML = rows.map(p => `
          <tr><td>${p.deduct ? "بله" : "نه"}</td><td class="right">${esc(p.reason)}</td>
          <td>${esc(p.len)}</td><td>${esc(p.range)}</td></tr>`).join("") ||
          `<tr><td colspan="4" class="muted">استپی نیست</td></tr>`;
      };
      fillPauses(null);
      $$("#sess-table tr[data-id]").forEach(r => r.onclick = () => {
        $$("#sess-table tr").forEach(x => x.classList.remove("active"));
        r.classList.add("active");
        selectedSess = r.dataset.id;
        fillPauses(selectedSess);
      });
    };
    $$("#days-table tr[data-iso]").forEach(r => r.onclick = () => loadDay(r.dataset.iso));
    if (h.days.length) {
      const first = state.histDay && h.days.some(d => d.iso === state.histDay)
        ? state.histDay : h.days[0].iso;
      loadDay(first);
    }
    $("#del-sess").onclick = async () => {
      if (!selectedSess) return showModal("Study Lock", "اول یک جلسه انتخاب کن.");
      if (!confirm("این جلسه برای همیشه حذف شود؟")) return;
      const r = await api.delete_session(selectedSess);
      if (!r.ok) return showModal("Study Lock", r.error || "خطا");
      navigate("history");
    };
  },

  async stats() {
    const s = await api.get_stats();
    const maxSub = Math.max(...s.subjects.map(x => x.seconds).concat([1]));
    $("#content").innerHTML = `
      <div class="page-enter">
        <div class="header"><div><h2>آمار</h2><div class="sub">پیشرفت، streak و گزارش هفتگی</div></div></div>
        <div class="stat-row">
          ${statCard("Streak", faNum(s.streak) + " روز", "روزهای متوالی مطالعه", "orange")}
          ${statCard("این هفته", s.week_text, "میانگین " + s.week_avg, "green")}
          ${statCard("۳۰ روز", s.month_text, "میانگین " + s.month_avg)}
          ${statCard("کل", s.total_text, faNum(s.total_sessions) + " جلسه", "accent")}
        </div>
        <div class="grid-2">
          <div class="card">
            <h3>گزارش ۷ روز</h3>
            <canvas class="bar-chart" id="week2"></canvas>
          </div>
          <div class="card">
            <h3>تفکیک درس‌ها <span>۶۰ روز اخیر</span></h3>
            <div class="subject-bars">
              ${s.subjects.map(x => `
                <div class="row">
                  <div title="${esc(x.name)}">${esc(x.name.length > 14 ? x.name.slice(0, 13) + "…" : x.name)}</div>
                  <div class="track"><div class="fill" style="width:${(x.seconds / maxSub) * 100}%"></div></div>
                  <div class="muted">${esc(x.text)}</div>
                </div>`).join("") || `<p class="muted">داده‌ای نیست</p>`}
            </div>
          </div>
        </div>
        <div class="card mt">
          <h3>تقویم ${esc(s.month_title)} <span>heatmap مطالعه</span></h3>
          <div class="heat" id="heat"></div>
        </div>
      </div>`;
    requestAnimationFrame(() => {
      const todayIso = new Date().toISOString().slice(0, 10);
      Charts.weekBars($("#week2"), s.weekly.map(d => ({
        label: d.label,
        jshort: d.jshort,
        seconds: d.seconds,
        text: formatShort(d.seconds),
        is_today: d.iso === todayIso,
      })), s.goal);
    });
    const goal = s.goal || 1;
    $("#heat").innerHTML = s.heatmap.map(c => {
      let lvl = 0;
      if (c.seconds > 0) lvl = 1;
      if (c.seconds >= goal * 0.4) lvl = 2;
      if (c.seconds >= goal * 0.75) lvl = 3;
      if (c.seconds >= goal) lvl = 4;
      return `<div class="heat-cell ${c.is_today ? "today" : ""}" data-l="${lvl}" title="${c.iso}">${c.day_fa}</div>`;
    }).join("");
  },

  async settings() {
    const g = await api.get_settings();
    const st = g.settings;
    const pomo = st.pomodoro || { work: 25, break: 5, mode: "classic" };
    $("#content").innerHTML = `
      <div class="page-enter">
        <div class="header"><div><h2>تنظیمات</h2></div></div>
        <div class="card mb">
          <h3>عمومی</h3>
          <div class="field"><label>هدف مطالعه روزانه (دقیقه)</label>
            <input id="s-goal" type="number" value="${st.goal}" min="10" max="960" step="10" /></div>
          <div class="field"><label>مدت پیش‌فرض هر جلسه (دقیقه)</label>
            <input id="s-def" type="number" value="${st.default_min}" min="5" max="600" step="5" /></div>
          <div class="field"><label>جمله لغو قفل (انگلیسی)</label>
            <input id="s-phrase" value="${esc(st.exit_phrase)}" style="text-align:left;direction:ltr" /></div>
          <div class="toggle"><span>تم روشن</span>
            <input type="checkbox" id="s-theme" ${st.theme === "light" ? "checked" : ""} /></div>
          <div class="toggle"><span>صدای پایان جلسه / یادآوری</span>
            <input type="checkbox" id="s-sound" ${st.sound_enabled !== false ? "checked" : ""} /></div>
          <div class="toggle"><span>یادآوری برنامه امروز</span>
            <input type="checkbox" id="s-rem" ${st.reminders !== false ? "checked" : ""} /></div>
          <div class="field"><label>چند دقیقه قبل از برنامه یادآوری شود</label>
            <input id="s-rem-min" type="number" value="${st.reminder_minutes || 5}" min="1" max="60" /></div>
          <h3 class="mt">پومودورو</h3>
          <div class="grid-start" style="grid-template-columns:1fr 1fr 1fr">
            <div class="field"><label>کار (دقیقه)</label><input id="s-pw" type="number" value="${pomo.work}" /></div>
            <div class="field"><label>استراحت</label><input id="s-pb" type="number" value="${pomo.break}" /></div>
            <div class="field"><label>حالت</label>
              <select id="s-pm">
                <option value="classic" ${pomo.mode === "classic" ? "selected" : ""}>۲۵/۵ کلاسیک</option>
                <option value="long" ${pomo.mode === "long" ? "selected" : ""}>۴۵/۱۵</option>
                <option value="custom" ${pomo.mode === "custom" ? "selected" : ""}>سفارشی</option>
              </select>
            </div>
          </div>
          <p class="color-green" id="s-msg"></p>
          <button class="btn primary" id="s-save">ذخیره</button>
        </div>
        <div class="card mb">
          <h3>بکاپ و خروجی</h3>
          <div class="flex" style="flex-wrap:wrap">
            <button class="btn ghost" id="ex-json">خروجی JSON</button>
            <button class="btn ghost" id="ex-csv">خروجی CSV جلسات</button>
            <button class="btn ghost" id="ex-pause">خروجی CSV استپ‌ها</button>
            <button class="btn ghost" id="im-json">وارد کردن JSON</button>
          </div>
        </div>
        <div class="card">
          <h3>داده‌ها</h3>
          <p class="muted">مسیر فایل داده:</p>
          <p style="word-break:break-all;font-size:.85rem">${esc(g.data_path)}</p>
          <button class="btn ghost mt" id="open-data">باز کردن پوشه داده</button>
        </div>
      </div>`;
    $("#s-theme").onchange = e => applyTheme(e.target.checked ? "light" : "dark");
    $("#s-save").onclick = async () => {
      const payload = {
        goal: $("#s-goal").value,
        default_min: $("#s-def").value,
        exit_phrase: $("#s-phrase").value,
        theme: $("#s-theme").checked ? "light" : "dark",
        sound_enabled: $("#s-sound").checked,
        reminders: $("#s-rem").checked,
        reminder_minutes: $("#s-rem-min").value,
        pomodoro: {
          work: +$("#s-pw").value,
          break: +$("#s-pb").value,
          mode: $("#s-pm").value,
        },
      };
      const r = await api.save_settings(payload);
      if (!r.ok) { $("#s-msg").className = "color-red"; $("#s-msg").textContent = r.error; return; }
      state.settings = r.settings;
      applyTheme(r.settings.theme);
      $("#s-msg").className = "color-green";
      $("#s-msg").textContent = "ذخیره شد";
    };
    const saveExport = async (getter) => {
      const r = await getter();
      const out = await api.save_export_dialog({ content: r.content, filename: r.filename });
      showModal("Study Lock", out.ok ? "ذخیره شد:\n" + out.path : (out.error || "لغو شد"));
    };
    $("#ex-json").onclick = () => saveExport(() => api.export_json());
    $("#ex-csv").onclick = () => saveExport(() => api.export_sessions_csv());
    $("#ex-pause").onclick = () => saveExport(() => api.export_pauses_csv());
    $("#im-json").onclick = async () => {
      const r = await api.import_json_dialog();
      showModal("Study Lock", r.ok ? "داده با موفقیت وارد شد." : (r.error || "خطا"));
    };
    $("#open-data").onclick = () => api.open_data_folder();
  },
};

function formatShort(sec) {
  const m = Math.floor(Math.max(0, sec) / 60);
  const h = Math.floor(m / 60), mm = m % 60;
  return faNum(`${h}:${String(mm).padStart(2, "0")}`);
}

function statCard(label, value, sub, color, progress) {
  return `<div class="card stat">
    <div class="label">${esc(label)}</div>
    <div class="value ${color ? "color-" + color : ""}">${esc(value)}</div>
    ${progress != null ? `<div class="bar"><i style="width:${Math.min(100, progress * 100)}%"></i></div>` : ""}
    <div class="sub">${esc(sub || "")}</div>
  </div>`;
}

function planRow(p) {
  return `<div class="plan-row">
    <div class="flex">
      ${p.done ? "" : `<button class="btn success sm" data-start-plan="${p.id}">شروع</button>`}
      <button class="btn danger sm" data-del-plan="${p.id}">حذف</button>
    </div>
    <div style="text-align:right">
      <div><strong class="color-accent">${esc(p.time_fa)}</strong> · <strong>${esc(p.subject)}</strong></div>
      <div class="muted" style="font-size:.8rem">${esc(p.duration_text)} · <span class="color-${p.status_color}">${esc(p.status)}</span></div>
    </div>
  </div>`;
}

function bindPlanStarts() {
  $$("[data-start-plan]").forEach(b => b.onclick = async () => {
    const f = await api.get_start_form(b.dataset.startPlan);
    state._prefill = f;
    // navigate to start then apply prefill
    await pages.start();
    $("#subject").value = f.subject || "";
    $("#minutes").value = f.default_min;
    $("#plan_id").value = f.plan_id || "";
    $$(".nav-btn").forEach(n => n.classList.toggle("active", n.dataset.page === "start"));
    state.page = "start";
  });
}

function renderWins(windows) {
  const box = $("#wins");
  if (!box) return;
  box.innerHTML = windows.map((w, i) => {
    const sel = /pdf/i.test(w.title) ? "selected" : "";
    const checked = sel ? "checked" : "";
    return `<button type="button" class="win-item ${sel}" data-i="${i}">
      <input type="checkbox" ${checked} data-hwnd="${w.hwnd}" data-title="${esc(w.title)}" />
      <span>${esc(w.title)}</span>
    </button>`;
  }).join("") || `<p class="muted">پنجره‌ای پیدا نشد</p>`;
  $$(".win-item", box).forEach(item => {
    item.onclick = e => {
      if (e.target.tagName === "INPUT") {
        item.classList.toggle("selected", e.target.checked);
        return;
      }
      const cb = $("input", item);
      cb.checked = !cb.checked;
      item.classList.toggle("selected", cb.checked);
    };
  });
}

async function startLock() {
  const windows = $$("#wins input:checked").map(cb => ({
    hwnd: +cb.dataset.hwnd,
    title: cb.dataset.title,
  }));
  const mon = $("input[name=mon]:checked");
  const res = await api.start_session({
    subject: $("#subject").value,
    minutes: +$("#minutes").value,
    windows,
    mon_index: mon ? +mon.value : 0,
    turn_off_others: $("#off-others").checked,
    plan_id: $("#plan_id").value || null,
  });
  if (!res.ok) return showModal("Study Lock", res.error || "خطا");
  showTimer(res.session);
}

/* ---------- timer UI ---------- */
function showTimer(s) {
  $("#app").classList.add("hidden");
  const t = $("#timer");
  t.classList.remove("hidden");
  lockUI.pauseForm = false;
  renderTimer(s);
}

function hideTimer() {
  $("#timer").classList.add("hidden");
  $("#app").classList.remove("hidden");
}

function renderTimer(s) {
  if (!s) return;
  const rem = Math.max(0, s.remaining | 0);
  const h = Math.floor(rem / 3600), m = Math.floor((rem % 3600) / 60), sec = rem % 60;
  const clock = h > 0
    ? `${pad(h)}:${pad(m)}:${pad(sec)}`
    : `${pad(m)}:${pad(sec)}`;
  const frac = s.total ? (1 - rem / s.total) : 0;
  const pauseLeft = Math.max(0, s.pause_left | 0);
  const pm = Math.floor(pauseLeft / 60), ps = pauseLeft % 60;

  let pauseHtml = "";
  if (s.paused) {
    pauseHtml = `<div class="pause-box">
      <div class="color-orange" style="font-weight:700">استپ · برگشت خودکار تا ${faNum(pad(pm) + ":" + pad(ps))}</div>
      <div class="muted" style="margin:6px 0">${esc(s.pause_reason)}</div>
      <button class="btn success block" id="t-resume">همین الان ادامه بده</button>
    </div>`;
  } else if (lockUI.pauseForm) {
    pauseHtml = `<div class="pause-box">
      <div class="field"><label>دلیل استپ</label><input id="t-reason" /></div>
      <div class="field"><label>دقیقه (۱ تا ۱۰)</label>
        <input id="t-pmin" type="number" min="1" max="10" value="5" /></div>
      <label class="flex" style="gap:8px;margin-bottom:8px">
        <input type="checkbox" id="t-deduct" checked /> از زمان اصلی کم شود
      </label>
      <p class="color-red" id="t-perr"></p>
      <div class="timer-actions">
        <button class="btn ghost" id="t-pcancel">انصراف</button>
        <button class="btn success" id="t-pstart">شروع استپ</button>
      </div>
    </div>`;
  }

  $("#timer").innerHTML = `
    <div class="subject">${esc(s.subject)}</div>
    <div class="clock ${s.paused ? "warn" : ""}" id="t-clock">${clock}</div>
    <div class="timer-progress"><i style="width:${Math.min(100, frac * 100)}%;background:${s.paused ? "var(--orange)" : "var(--green)"}"></i></div>
    <div class="timer-wins">
      ${(s.windows || []).map(w => {
        const title = w.title.length > 36 ? w.title.slice(0, 34) + "…" : w.title;
        return `<button class="btn ghost sm" data-sw="${w.hwnd}" style="text-align:right">${esc(title)}</button>`;
      }).join("")}
    </div>
    ${s.paused ? "" : `<div class="timer-actions">
      <button class="btn ghost" id="t-shot">اسکرین‌شات</button>
      <button class="btn warn" id="t-pause">استپ</button>
    </div>`}
    ${pauseHtml}
    <div class="exit-box">
      <div class="muted" style="font-size:.78rem">برای لغو قفل این را تایپ کن:</div>
      <div class="phrase">${esc(s.exit_phrase)}</div>
      <input id="t-exit" style="direction:ltr" autocomplete="off" />
    </div>`;

  $$("[data-sw]").forEach(b => b.onclick = () => api.lock_switch(+b.dataset.sw));
  const shot = $("#t-shot"); if (shot) shot.onclick = () => api.lock_screenshot();
  const pause = $("#t-pause"); if (pause) pause.onclick = () => { lockUI.pauseForm = true; renderTimer(s); };
  const resume = $("#t-resume"); if (resume) resume.onclick = async () => {
    const r = await api.lock_resume();
    if (r.state) renderTimer(r.state);
  };
  const pcancel = $("#t-pcancel"); if (pcancel) pcancel.onclick = () => { lockUI.pauseForm = false; renderTimer(s); };
  const pstart = $("#t-pstart"); if (pstart) pstart.onclick = async () => {
    const r = await api.lock_pause({
      reason: $("#t-reason").value,
      minutes: +$("#t-pmin").value,
      deduct: $("#t-deduct").checked,
    });
    if (!r.ok) { $("#t-perr").textContent = r.error; return; }
    lockUI.pauseForm = false;
    renderTimer(r.state);
  };
  const exit = $("#t-exit");
  if (exit) exit.addEventListener("input", async () => {
    const r = await api.lock_check_exit(exit.value);
    // finish handled by callback
  });
}

function pad(n) { return String(n).padStart(2, "0"); }

function onLockTick(s) {
  if (!$("#timer") || $("#timer").classList.contains("hidden")) return;
  // soft update clock without killing focus on inputs
  if (document.activeElement && ["t-exit", "t-reason", "t-pmin"].includes(document.activeElement.id)) {
    const rem = Math.max(0, s.remaining | 0);
    const h = Math.floor(rem / 3600), m = Math.floor((rem % 3600) / 60), sec = rem % 60;
    const clock = h > 0 ? `${pad(h)}:${pad(m)}:${pad(sec)}` : `${pad(m)}:${pad(sec)}`;
    const el = $("#t-clock");
    if (el) {
      el.textContent = clock;
      el.classList.toggle("warn", !!s.paused);
    }
    return;
  }
  // if pause form open and not paused yet, keep form
  if (lockUI.pauseForm && !s.paused) {
    const rem = Math.max(0, s.remaining | 0);
    const h = Math.floor(rem / 3600), m = Math.floor((rem % 3600) / 60), sec = rem % 60;
    const el = $("#t-clock");
    if (el) el.textContent = h > 0 ? `${pad(h)}:${pad(m)}:${pad(sec)}` : `${pad(m)}:${pad(sec)}`;
    return;
  }
  renderTimer(s);
}

function onLockFinished(payload) {
  hideTimer();
  showModal("Study Lock",
    `${payload.msg}\n\nدرس: ${payload.subject}\nمطالعه خالص: ${payload.net_text}\nاستپ‌ها: ${faNum(payload.pauses)}`);
  navigate("dashboard");
}

ready().catch(err => {
  console.error(err);
  $("#content").innerHTML = `<div class="card"><p class="color-red">خطا در راه‌اندازی: ${esc(err.message || err)}</p></div>`;
});
