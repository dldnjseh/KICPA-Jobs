(() => {
  const API = "api/jobs.json";
  const NEW_HOURS = 48;
  const $ = (id) => document.getElementById(id);
  const state = { jobs: [], sources: {}, active: new Set(), q: "", newOnly: false, sort: "recent" };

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

  function render() {
    const q = state.q.trim().toLowerCase();
    let items = state.jobs.filter((j) => {
      if (state.active.size && !j.links.some((l) => state.active.has(l.source))) return false;
      if (state.newOnly && !isNew(j)) return false;
      if (q && !`${j.title} ${j.company} ${j.location} ${j.career}`.toLowerCase().includes(q)) return false;
      return true;
    });
    if (state.sort === "deadline") {
      items = [...items].sort((a, b) => (a.deadline || "9999").localeCompare(b.deadline || "9999"));
    }
    $("list").innerHTML = items.map((j) => {
      const dd = dday(j.deadline);
      const facts = [
        j.location && `<li>📍 ${esc(j.location)}</li>`,
        j.career && `<li>${esc(j.career)}</li>`,
        j.employment && `<li>${esc(j.employment)}</li>`,
        j.deadline ? `<li>마감 ${esc(j.deadline)} ${dd ? `<span class="dday">${dd}</span>` : ""}</li>` : `<li>마감 원문 확인</li>`,
        j.posted_at && `<li>등록 ${esc(j.posted_at)}</li>`,
      ].filter(Boolean).join("");
      const links = j.links.map((l) =>
        `<a href="${esc(l.url)}" target="_blank" rel="noopener">${esc(state.sources[l.source] || l.source)}</a>`).join("");
      return `<li class="job" id="job-${esc(j.id)}">
        <h2>${isNew(j) ? '<span class="badge">NEW</span>' : ""}<a href="${esc(j.links[0]?.url)}" target="_blank" rel="noopener">${esc(j.title)}</a></h2>
        <div class="company">${esc(j.company)}</div>
        <ul class="facts">${facts}</ul>
        <div class="links">${links}</div>
      </li>`;
    }).join("");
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
  $("sort").addEventListener("change", (e) => { state.sort = e.target.value; store.set("sort", state.sort); render(); });

  state.active = new Set(store.get("sources", []));
  // 카카오 요약 알림의 "전체 보기" 링크(#new)로 들어오면 새 공고만 표시
  if (location.hash === "#new") { state.newOnly = true; $("newOnly").checked = true; }
  state.sort = store.get("sort", "recent");
  $("sort").value = state.sort;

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
