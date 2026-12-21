(() => {
  const API = "api/jobs.json";
  const NEW_HOURS = 48;
  const $ = (id) => document.getElementById(id);
  const state = { jobs: [], sources: {}, active: new Set(), q: "", newOnly: false, sort: { key: "deadline", dir: 1 } };

  const store = {
    get(k, d) { try { return JSON.parse(localStorage.getItem(k)) ?? d; } catch { return d; } },
    set(k, v) { try { localStorage.setItem(k, JSON.stringify(v)); } catch {} },
  };

  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

  function todayKST() {
    const d = new Date(Date.now() + 9 * 3600e3);
    return new Date(Date.UTC(d.getUTCFullYear(), d.getUTCMonth(), d.getUTCDate()));
  }
  function dday(deadline) {
    if (!deadline) return null;
    const diff = Math.round((new Date(deadline + "T00:00:00Z") - todayKST()) / 86400e3);
    return diff === 0 ? "오늘 마감" : diff > 0 ? `D-${diff}` : null;
  }
  // 새 공고: 등록일이 오늘·어제(KST)이거나, 등록일을 모르면 처음 수집한 지 48시간 이내
  const isNew = (j) => {
    if (j.posted_at) return (todayKST() - new Date(j.posted_at + "T00:00:00Z")) / 86400e3 <= 1;
    return Date.now() - new Date(j.first_seen).getTime() < NEW_HOURS * 3600e3;
  };

  // 머리글도 여기서 만들어 HTML·JS 버전이 어긋나도 열이 밀리지 않게 함
  const COLUMNS = [
    ["industry", "c-ind", "업종"], ["company", "c-company", "회사"], ["title", "c-title", "공고 제목"],
    ["location", "c-loc", "지역"], ["career", "c-career", "경력"], ["employment", "c-emp", "고용형태"],
    ["posted", "c-date", "등록일"], ["deadline", "c-date", "마감일"], ["deadline", "c-dday", "D-day"], [null, "c-src", "출처"],
  ];
  $("head").innerHTML = COLUMNS.map(([k, cls, label]) =>
    `<th class="${cls}"${k ? ` data-sort="${k}"` : ""}>${label}</th>`).join("");

  function render() {
    const q = state.q.trim().toLowerCase();
    let items = state.jobs.filter((j) => {
      if (state.active.size && !j.links.some((l) => state.active.has(l.source))) return false;
      if (state.newOnly && !isNew(j)) return false;
      if (q && !`${j.title} ${j.company} ${j.industry || ""} ${j.location} ${j.career}`.toLowerCase().includes(q)) return false;
      return true;
    });
    const { key, dir } = state.sort;
    const val = (j) => key === "posted" ? (j.posted_at || j.first_seen.slice(0, 10))
      : key === "deadline" ? (j.deadline || (dir > 0 ? "9999" : "0000"))
      : (j[key] || "");
    items = [...items].sort((a, b) => dir * String(val(a)).localeCompare(String(val(b)), "ko"));
    $("list").innerHTML = items.map((j) => {
      const dd = dday(j.deadline);
      const soon = dd && (dd === "오늘 마감" || Number(dd.slice(2)) <= 3);
      const links = j.links.map((l) =>
        `<a href="${esc(l.url)}" target="_blank" rel="noopener">${esc((state.sources[l.source] || l.source).replace(/\s*구인.*$/, ""))}</a>`).join("");
      return `<tr id="job-${esc(j.id)}"${isNew(j) ? ' class="is-new"' : ""}>
        <td class="c-ind">${esc(j.industry) || "-"}</td>
        <td class="c-company" title="${esc(j.company)}">${esc(j.company)}</td>
        <td class="c-title">${isNew(j) ? '<span class="badge">NEW</span>' : ""}<a href="${esc(j.links[0]?.url)}" target="_blank" rel="noopener" title="${esc(j.title)}">${esc(j.title)}</a></td>
        <td class="c-loc">${esc(j.location) || "-"}</td>
        <td class="c-career">${esc(j.career) || "-"}</td>
        <td class="c-emp">${esc(j.employment) || "-"}</td>
        <td class="c-date">${esc(j.posted_at) || "-"}</td>
        <td class="c-date">${esc(j.deadline) || "원문 확인"}</td>
        <td class="c-dday${soon ? " soon" : ""}">${dd || "-"}</td>
        <td class="c-src">${links}</td>
      </tr>`;
    }).join("");
    document.querySelectorAll("th[data-sort]").forEach((th) => {
      const on = th.dataset.sort === key && !(key === "deadline" && th.classList.contains("c-dday"));
      th.setAttribute("aria-sort", on ? (dir > 0 ? "ascending" : "descending") : "none");
    });
    $("empty").hidden = items.length > 0;
    $("meta").textContent = `${items.length}건 표시 · 전체 ${state.jobs.length}건 · ${state.updated ? "업데이트 " + state.updated : ""}`;
  }

  function renderChips() {
    const used = new Set(state.jobs.flatMap((j) => j.links.map((l) => l.source)));
    $("sources").innerHTML = Object.entries(state.sources)
      .filter(([k]) => used.has(k))
      .map(([k, label]) => `<button class="chip" data-src="${esc(k)}" aria-pressed="${state.active.has(k)}">${esc(label)}</button>`)
      .join("");
  }

  $("sources").addEventListener("click", (e) => {
    const b = e.target.closest(".chip");
    if (!b) return;
    const k = b.dataset.src;
    state.active.has(k) ? state.active.delete(k) : state.active.add(k);
    b.setAttribute("aria-pressed", state.active.has(k));
    store.set("sources", [...state.active]);
    render();
  });
  $("q").addEventListener("input", (e) => { state.q = e.target.value; render(); });
  $("newOnly").addEventListener("change", (e) => { state.newOnly = e.target.checked; render(); });
  // 열 제목을 누르면 그 열로 정렬, 한 번 더 누르면 반대 방향
  document.querySelector(".grid thead").addEventListener("click", (e) => {
    const th = e.target.closest("th[data-sort]");
    if (!th) return;
    const key = th.dataset.sort;
    const dir = state.sort.key === key ? -state.sort.dir : (key === "posted" ? -1 : 1);
    state.sort = { key, dir };
    store.set("sort3", state.sort);
    render();
  });

  state.active = new Set(store.get("sources", []));
  // 카카오 요약 알림의 "전체 보기" 링크(#new)로 들어오면 새 공고만 표시
  if (location.hash === "#new") { state.newOnly = true; $("newOnly").checked = true; }
  state.sort = store.get("sort3", state.sort);

  fetch(API, { cache: "no-cache" })
    .then((r) => { if (!r.ok) throw new Error(r.status); return r.json(); })
    .then((data) => {
      state.jobs = data.jobs || [];
      state.sources = data.sources || {};
      state.updated = data.updated_at
        ? new Date(data.updated_at).toLocaleString("ko-KR", { timeZone: "Asia/Seoul", dateStyle: "short", timeStyle: "short" })
        : "";
      renderChips();
      render();
      if (location.hash.startsWith("#job-")) document.querySelector(location.hash)?.scrollIntoView();
    })
    .catch(() => { $("meta").textContent = "공고를 불러오지 못했습니다. 잠시 후 다시 시도해 주세요."; });
})();
