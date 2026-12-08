/* Keepstack 的单页客户端。原生 JS，无构建步骤。 */
const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => [...r.querySelectorAll(s)];
const state = { token: localStorage.getItem("keepstack_token"), user: null,
  q: "", mode: "keyword", media: null, sort: "newest",
  tagsInclude: [], tagsExclude: [], collection: null, collectionName: null,
  page: 0 };

// ---------- 接口请求封装 ----------
async function api(path, opts = {}) {
  const { json, ...init } = opts;
  const headers = { ...(init.headers || {}) };
  if (state.token) headers["Authorization"] = "Bearer " + state.token;
  if (json !== undefined) {
    headers["Content-Type"] = "application/json";
    init.body = JSON.stringify(json);
    // fetch 默认走 GET，而带 body 的 GET 会被浏览器直接拒绝，所以只传 json 的调用
    // 在请求发出之前就抛错了——这就是登录点了没反应、只报 “Invalid credentials” 的原因。
    if (!init.method) init.method = "POST";
  }
  const res = await fetch(path, { ...init, headers });
  if (res.status === 401) { logout(); throw new Error("unauthorised"); }
  if (!res.ok) { const t = await res.text(); throw new Error(t || res.statusText); }
  return res.headers.get("content-type")?.includes("json") ? res.json() : res;
}

function toast(msg, kind = "ok") {
  const t = $("#toast"); t.textContent = msg; t.className = "toast " + kind;
  setTimeout(() => t.classList.add("hidden"), 2600);
}
const fmtBytes = (b) => { if (!b) return "0 B"; const u = ["B","KB","MB","GB","TB"]; const i = Math.floor(Math.log(b)/Math.log(1024)); return (b/Math.pow(1024,i)).toFixed(i?1:0)+" "+u[i]; };
const esc = (s) => (s ?? "").toString().replace(/[&<>"]/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));

// ---------- 认证 / 登录态 ----------
$("#login-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  try {
    const r = await api("/api/auth/login", { json: { username: $("#login-user").value, password: $("#login-pass").value } });
    state.token = r.token; localStorage.setItem("keepstack_token", r.token);
    state.user = r.user; enterApp();
  } catch (err) {
    // 401 由 api() 抛出 unauthorised；其余都是传输层或服务端问题，不能报成凭据错误。
    $("#login-error").textContent = err?.message === "unauthorised"
      ? "Invalid credentials"
      : "Sign-in failed: " + (err?.message || "network error");
    $("#login-error").classList.remove("hidden");
  }
});
$("#btn-logout").addEventListener("click", logout);
function logout() { localStorage.removeItem("keepstack_token"); state.token = null; state.user = null;
  $("#app").classList.add("hidden"); $("#login").classList.remove("hidden"); }

function enterApp() {
  $("#login").classList.add("hidden"); $("#app").classList.remove("hidden");
  $("#user-label").textContent = `${state.user.username} (${state.user.role})`;
  const isAdmin = state.user.role === "admin";
  $$(".admin-only").forEach(el => el.classList.toggle("hidden", !isAdmin));
  loadLibrary();
}

// ---------- 视图切换 ----------
// 单一入口：导航、集合卡片、顶栏搜索都走这里。视图和当前可见控件必须同步，
// 否则会出现「控件还看得见、但点击只改了状态、界面上什么也没发生」的情况。
let currentView = "library";

function switchView(view, { reload = true } = {}) {
  currentView = view;
  $$(".nav-item").forEach(b => b.classList.toggle("active", b.dataset.view === view));
  $$(".view").forEach(v => v.classList.add("hidden"));
  $("#view-" + view).classList.remove("hidden");
  if (!reload) return;
  if (view === "library") loadLibrary();
  else if (view === "collections") loadCollections();
  else if (view === "dashboard") loadDashboard();
  else if (view === "users") loadUsers();
  else if (view === "audit") loadAudit();
}

$$(".nav-item").forEach(btn => btn.addEventListener("click", () => switchView(btn.dataset.view)));

// ---------- 素材库 / 搜索与筛选 ----------
const PAGE_SIZE = 24;
let searchTimer;
let loadSeq = 0;        // 请求序号：只认最新一次请求的结果
let inflight = null;    // 上一次列表请求的 AbortController

$("#search").addEventListener("input", (e) => {
  state.q = e.target.value; state.page = 0;
  // 顶栏搜索搜的是素材库：当前不在 Library 时先把视图切回去，否则输入之后
  // 页面还停在 Dashboard，用户只会看到「打了字，什么都没变」。
  if (currentView !== "library") switchView("library", { reload: false });
  clearTimeout(searchTimer); searchTimer = setTimeout(loadLibrary, 250);
});
$("#search-mode")?.addEventListener("change", (e) => { state.mode = e.target.value; state.page = 0; loadLibrary(); });
$("#sort").addEventListener("change", (e) => { state.sort = e.target.value; state.page = 0; loadLibrary(); });

function buildParams({ paged = true } = {}) {
  const p = new URLSearchParams({ sort: state.sort });
  if (paged) { p.set("limit", String(PAGE_SIZE)); p.set("offset", String(state.page * PAGE_SIZE)); }
  if (state.q) p.set("q", state.q);
  if (state.mode && state.mode !== "keyword") p.set("mode", state.mode);
  if (state.media) p.set("media_type", state.media);
  if (state.collection) p.set("collection_id", state.collection);
  // 重复的 tags= / exclude_tags= 由后端聚合成「全部命中」与「任一排除」
  state.tagsInclude.forEach((t) => p.append("tags", t));
  state.tagsExclude.forEach((t) => p.append("exclude_tags", t));
  return p;
}

async function loadLibrary() {
  const seq = ++loadSeq;
  // 条件切得快时，慢的旧请求会晚到并把新结果覆盖掉。这里直接中止旧请求，
  // 并且用序号兜住「已经发出但拦不住」的情况。
  if (inflight) inflight.abort();
  const ctrl = new AbortController();
  inflight = ctrl;

  try {
    const data = await api("/api/assets?" + buildParams().toString(), { signal: ctrl.signal });
    if (seq !== loadSeq) return;
    renderMediaFacets(data.facets);
    renderGrid(data.items, data.total);
    renderChips();
    renderPager(data.total);
  } catch (err) {
    if (err?.name === "AbortError" || seq !== loadSeq) return;
    // 旧代码没有这一步：任何接口异常都变成未捕获的 Promise 拒绝，界面停在
    // 上一次的状态，用户只会觉得「点了没反应」。
    renderLibraryError(err);
  } finally {
    if (seq === loadSeq) inflight = null;
  }
}

function renderLibraryError(err) {
  $("#result-title").textContent = "Library";
  $("#grid").innerHTML = `<p class="error">Failed to load: ${esc(err?.message || String(err))}</p>`;
  $("#empty").classList.add("hidden");
  $("#pager").classList.add("hidden");
  $("#filter-bar").classList.toggle("hidden", countFilters() === 0);
}

function renderGrid(items, total) {
  const hasFilters = countFilters() > 0;
  $("#result-title").textContent = hasFilters ? `Results (${total})` : `Library (${total})`;
  $("#empty").classList.toggle("hidden", items.length > 0);
  $("#grid").innerHTML = items.map((a) => `
    <div class="card" data-uuid="${a.uuid}">
      <img class="thumb" loading="lazy" src="/api/assets/${a.uuid}/thumb" alt="${esc(a.alt_text || a.title)}">
      <div class="meta">
        <span class="title" title="${esc(a.title)}">${esc(a.title)}</span>
        <span class="sub"><span class="badge">${esc(a.media_type)}</span><span>${fmtBytes(a.size)}</span></span>
      </div>
    </div>`).join("");
  $$("#grid .card").forEach((c) => c.addEventListener("click", () => openAsset(c.dataset.uuid)));
}

function countFilters() {
  return (state.q ? 1 : 0) + (state.media ? 1 : 0) + (state.collection ? 1 : 0)
    + state.tagsInclude.length + state.tagsExclude.length;
}

function renderMediaFacets(facets) {
  // 每次筛选都会重建这排按钮，如果焦点正好停在其中一个上，重建会把焦点丢回
  // body，连按键盘就没有承接点了。记住是哪个值，重建后补回去。
  const focused = document.activeElement?.closest?.("#facet-media li > button");
  const focusValue = focused ? focused.dataset.media : null;

  $("#facet-media").innerHTML = (facets.media_types || []).map((m) => {
    const on = state.media === m.value;
    return `<li><button type="button" class="${on ? "active" : ""}" data-media="${esc(m.value)}"
      aria-pressed="${on}"><span>${esc(m.value)}</span><span class="count">${m.count}</span></button></li>`;
  }).join("");
  $$("#facet-media li > button").forEach((btn) => btn.addEventListener("click", () => {
    state.media = state.media === btn.dataset.media ? null : btn.dataset.media;
    state.page = 0;
    loadLibrary();
  }));

  if (focusValue) {
    const same = $$("#facet-media li > button").find((b) => b.dataset.media === focusValue);
    same?.focus({ preventScroll: true });
  }
}

// ---------- 生效条件 chips ----------
function filterItems() {
  const items = [];
  if (state.q) items.push({ kind: "q", label: `“${state.q}”`, value: state.q, cls: "neutral" });
  if (state.collection) items.push({ kind: "collection", label: state.collectionName || "collection", value: String(state.collection), cls: "neutral" });
  if (state.media) items.push({ kind: "media", label: state.media, value: state.media, cls: "neutral" });
  state.tagsInclude.forEach((t) => items.push({ kind: "in", label: "+" + t, value: t, cls: "" }));
  state.tagsExclude.forEach((t) => items.push({ kind: "out", label: "−" + t, value: t, cls: "exclude" }));
  return items;
}

function renderChips() {
  const items = filterItems();
  $("#filter-bar").classList.toggle("hidden", items.length === 0);
  $("#filter-chips").innerHTML = items.map((it) =>
    `<span class="chip has-btn ${it.cls}" data-kind="${it.kind}" data-value="${esc(it.value)}">${esc(it.label)}<button type="button" title="remove">×</button></span>`).join("");
  $$("#filter-chips .chip button").forEach((btn) => btn.addEventListener("click", () => {
    const chip = btn.closest(".chip");
    removeFilter(chip.dataset.kind, chip.dataset.value);
  }));
}

function removeFilter(kind, value) {
  if (kind === "q") { state.q = ""; $("#search").value = ""; }
  else if (kind === "collection") { state.collection = null; state.collectionName = null; }
  else if (kind === "media") state.media = null;
  else if (kind === "in") state.tagsInclude = state.tagsInclude.filter((t) => t !== value);
  else if (kind === "out") state.tagsExclude = state.tagsExclude.filter((t) => t !== value);
  state.page = 0;
  loadLibrary();
  if (kind === "in" || kind === "out") renderTagList(lastTags, lastTagTotal, $("#tag-search").value.trim());
}

$("#btn-clear-filters").addEventListener("click", () => {
  state.q = ""; $("#search").value = "";
  state.media = null; state.collection = null; state.collectionName = null;
  state.tagsInclude = []; state.tagsExclude = []; state.page = 0;
  loadLibrary();
  renderTagList(lastTags, lastTagTotal, $("#tag-search").value.trim());
});

// ---------- 分页 ----------
function renderPager(total) {
  const pages = Math.max(1, Math.ceil(total / PAGE_SIZE));
  if (state.page > pages - 1) state.page = pages - 1;
  $("#pager").classList.toggle("hidden", total === 0);
  $("#page-prev").disabled = state.page <= 0;
  $("#page-next").disabled = state.page >= pages - 1;
  $("#page-info").textContent = `Page ${state.page + 1} / ${pages} · ${total} assets`;
}

$("#page-prev").addEventListener("click", () => { if (state.page > 0) { state.page -= 1; loadLibrary(); } });
$("#page-next").addEventListener("click", () => { state.page += 1; loadLibrary(); });

// ---------- 标签选择器 ----------
// 标签数量没有上限，所以不做平铺长列表：点开是带滚动条的小窗口，敲字母
// 按前缀过滤（走后端 LIKE 前缀查询，标签上万也不卡）。
let tagTimer;
let tagSeq = 0;
let lastTags = [];
let lastTagTotal = 0;

function pickerOpen() { return !$("#tag-picker-pop").classList.contains("hidden"); }

// 弹层方向与高度。下方放不下就改为向上弹，并把最大高度压进视口，
// 否则侧栏靠下时列表会被窗口底边切掉一块。
function positionPicker(ensureVisible = false) {
  const pop = $("#tag-picker-pop");
  const tog = $("#tag-picker-toggle");
  if (!pop || pop.classList.contains("hidden")) return;
  if (ensureVisible) {
    // 窗口很矮时触发器本身可能就在视口外，此时它的 rect 毫无参考价值，
    // 先滚到可见再量。
    const tb = tog.getBoundingClientRect();
    if (tb.bottom > window.innerHeight || tb.top < 0) tog.scrollIntoView({ block: "nearest" });
  }
  pop.classList.remove("drop-up");
  pop.style.maxHeight = "";
  const margin = 8;
  const natural = pop.offsetHeight;
  const t = tog.getBoundingClientRect();
  const below = window.innerHeight - t.bottom - margin * 2;
  const above = t.top - margin * 2;
  if (natural > below && above > below) {
    pop.classList.add("drop-up");
    pop.style.maxHeight = Math.max(160, Math.floor(above)) + "px";
  } else {
    pop.style.maxHeight = Math.max(160, Math.floor(below)) + "px";
  }
  // 横向别越出窗口右边
  const r = pop.getBoundingClientRect();
  const over = Math.ceil(r.right - (window.innerWidth - margin));
  if (over > 0) { pop.style.right = "auto"; pop.style.left = `-${over}px`; }
  else { pop.style.right = ""; pop.style.left = ""; }
}
window.addEventListener("resize", () => positionPicker());

function setPickerOpen(open) {
  $("#tag-picker-pop").classList.toggle("hidden", !open);
  $("#tag-picker-toggle").setAttribute("aria-expanded", String(open));
  if (open) {
    // 不自动聚焦搜索框。真 input 一旦拿到焦点，输入光标就在弹层里一直闪，
    // 看上去像在要求你先打字。先把焦点放在弹层容器上，用户点输入框、或者
    // 直接敲字母时才进入输入状态（下面有输入转发）。
    positionPicker(true);
    $("#tag-picker-pop").focus({ preventScroll: true });
    refreshTagList();
  } else {
    // 关闭后把焦点还给触发按钮，否则焦点会掉到 body，键盘用户丢失位置。
    // 但如果用户是点了页面上别的控件、靠外部点击把弹层关掉的，就别抢焦点。
    const active = document.activeElement;
    const owned = !active || active === document.body ||
      active === $("#tag-picker-toggle") || $("#tag-picker-pop").contains(active);
    if (owned) $("#tag-picker-toggle").focus({ preventScroll: true });
  }
}

// 在弹层任意位置开始敲字，自动进入搜索框并把打下的这个字符带进去。
$("#tag-picker-pop").addEventListener("keydown", (e) => {
  if (document.activeElement === $("#tag-search")) return;
  if (e.ctrlKey || e.metaKey || e.altKey || e.key.length !== 1) return;
  const input = $("#tag-search");
  input.value += e.key;
  input.focus({ preventScroll: true });
  input.dispatchEvent(new Event("input"));
  e.preventDefault();
});

$("#tag-picker-toggle").addEventListener("click", (e) => { e.stopPropagation(); setPickerOpen(!pickerOpen()); });
$("#tag-picker-pop").addEventListener("click", (e) => e.stopPropagation());
document.addEventListener("click", () => { if (pickerOpen()) setPickerOpen(false); });
document.addEventListener("keydown", (e) => { if (e.key === "Escape" && pickerOpen()) setPickerOpen(false); });

$("#tag-search").addEventListener("input", () => {
  clearTimeout(tagTimer);
  tagTimer = setTimeout(refreshTagList, 180);
});

async function refreshTagList() {
  const seq = ++tagSeq;
  const q = $("#tag-search").value.trim();
  try {
    const data = await api("/api/tags?" + new URLSearchParams({ q, limit: "500" }).toString());
    if (seq !== tagSeq) return;
    lastTags = data.tags || [];
    lastTagTotal = data.total || 0;
    renderTagList(lastTags, lastTagTotal, q);
  } catch (err) {
    $("#tag-list").innerHTML = `<p class="error">${esc(err?.message || String(err))}</p>`;
  }
}

function renderTagList(tags, total, q) {
  if (!tags.length) {
    $("#tag-list").innerHTML = `<p class="muted">${q ? "No tag matches “" + esc(q) + "”" : "No tags yet"}</p>`;
  } else {
    $("#tag-list").innerHTML = tags.map((t) => {
      const inc = state.tagsInclude.includes(t.value);
      const exc = state.tagsExclude.includes(t.value);
      return `<div class="tag-row ${inc ? "is-in" : ""} ${exc ? "is-out" : ""}" data-tag="${esc(t.value)}">
        <span class="tag-name" title="${esc(t.value)}">${esc(t.value)}</span>
        <span class="tag-count">${t.count}</span>
        <button type="button" data-act="in" title="Include this tag">+</button>
        <button type="button" data-act="out" class="neg" title="Exclude this tag">−</button>
      </div>`;
    }).join("");
    $$("#tag-list .tag-row button").forEach((btn) => btn.addEventListener("click", (e) => {
      e.stopPropagation();
      toggleTag(btn.closest(".tag-row").dataset.tag, btn.dataset.act);
    }));
  }
  // 「+ include · − exclude」原先常驻在侧栏里占一行，现在跟着弹层走：
  // 只在用户真的在挑标签时才出现，工具条本身保持一行高度。
  const hint = "+ include · − exclude";
  $("#tag-list-foot").textContent =
    (q ? `showing ${tags.length} of ${total} tags` : `${total} tags`) + ` · ${hint}`;
  updatePickerLabel();
  // 结果条数变了，弹层自然高度也变了，重新决定朝上还是朝下。
  if (pickerOpen()) positionPicker();
}

function toggleTag(name, act) {
  if (act === "in") {
    if (state.tagsInclude.includes(name)) state.tagsInclude = state.tagsInclude.filter((t) => t !== name);
    else {
      state.tagsInclude = [...state.tagsInclude, name];
      // 同一标签同时「包含」与「排除」结果必然为空，所以加入一侧就从另一侧移除
      state.tagsExclude = state.tagsExclude.filter((t) => t !== name);
    }
  } else if (state.tagsExclude.includes(name)) {
    state.tagsExclude = state.tagsExclude.filter((t) => t !== name);
  } else {
    state.tagsExclude = [...state.tagsExclude, name];
    state.tagsInclude = state.tagsInclude.filter((t) => t !== name);
  }
  state.page = 0;
  // 重渲染会销毁原来那个按钮，焦点会掉到 body；把焦点还给同一行的同一按钮，
  // 这样连点几个标签时键盘和读屏都不会中断。
  const focusedAct = document.activeElement?.dataset?.act || null;
  renderTagList(lastTags, lastTagTotal, $("#tag-search").value.trim());
  if (focusedAct) {
    const same = $$("#tag-list .tag-row button").find(
      (b) => b.dataset.act === focusedAct && b.closest(".tag-row").dataset.tag === name);
    (same || $("#tag-picker-pop")).focus({ preventScroll: true });
  }
  loadLibrary();
}

function updatePickerLabel() {
  const inc = state.tagsInclude.length;
  const exc = state.tagsExclude.length;
  $("#tag-picker-label").textContent = (inc + exc) === 0
    ? "Filter by tag…"
    : `${inc} included · ${exc} excluded`;
}

// ---------- 导出 CSV ----------
$("#btn-export").addEventListener("click", async () => {
  const btn = $("#btn-export");
  const original = btn.textContent;
  btn.disabled = true; btn.textContent = "Exporting…";
  try {
    // 导出的是「全部匹配」，不带分页参数，与列表共用同一套筛选条件
    const res = await api("/api/assets/export.csv?" + buildParams({ paged: false }).toString());
    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `keepstack-assets-${new Date().toISOString().slice(0, 10)}.csv`;
    document.body.appendChild(a); a.click(); a.remove();
    URL.revokeObjectURL(url);
    toast("CSV exported");
  } catch (err) {
    if (err?.message === "unauthorised") return;
    toast("Export failed: " + (err?.message || String(err)), "error");
  } finally {
    btn.disabled = false; btn.textContent = original;
  }
});

// ---------- 素材详情抽屉 ----------
const drawer = $("#drawer");
$("#drawer-close").addEventListener("click", closeDrawer);
$(".drawer-backdrop").addEventListener("click", closeDrawer);
function closeDrawer() { drawer.classList.add("hidden"); document.body.classList.remove("modal-open"); }

async function openAsset(uuid) {
  drawer.classList.remove("hidden");
  document.body.classList.add("modal-open");
  $("#drawer-body").innerHTML = '<p class="muted">Loading...</p>';
  const [d, meta, sim] = await Promise.all([
    api("/api/assets/" + uuid),
    api("/api/assets/" + uuid + "/metadata"),
    api("/api/assets/" + uuid + "/similar"),
  ]);
  const a = d.asset;
  const canEdit = ["admin","editor","contributor"].includes(state.user.role);
  const preview = a.media_type === "image"
    ? `<img class="detail-preview" src="/api/assets/${uuid}/preview" alt="${esc(a.alt_text||a.title)}">`
    : `<img class="detail-preview" src="/api/assets/${uuid}/thumb" alt="${esc(a.title)}">`;
  const dc = a.dublin_core || {};
  $("#drawer-body").innerHTML = `
    ${preview}
    <h2 class="detail-title">${esc(a.title)}</h2>
    <p class="muted">${a.media_type} &middot; ${a.ext?.toUpperCase()} &middot; ${fmtBytes(a.size)} ${a.width?`&middot; ${a.width}&times;${a.height}`:""}</p>
    <div class="btn-row">
      <a class="btn" href="/api/assets/${uuid}/file" download>Download</a>
      ${canEdit?`<button class="btn" id="d-share">Create share link</button>`:""}
      ${["admin","editor"].includes(state.user.role)?`<button class="btn btn-danger" id="d-delete">Delete</button>`:""}
    </div>

    ${canEdit ? `<div class="detail-section"><h4>Edit metadata</h4>
      <div class="edit-grid">
        <label>Title<input id="e-title" value="${esc(a.title)}"></label>
        <label>Description<textarea id="e-description" rows="2">${esc(a.description)}</textarea></label>
        <label>Alt text (accessibility)<input id="e-alt_text" value="${esc(a.alt_text)}"></label>
        <label>Creator<input id="e-dc_creator" value="${esc(a.dc_creator)}"></label>
        <label>Rights / license<input id="e-rights_statement" value="${esc(a.rights_statement)}"></label>
        <label>Retention until<input id="e-retention_until" type="date" value="${esc((a.retention_until||'').slice(0,10))}"></label>
      </div>
      <div class="btn-row"><button class="btn btn-primary" id="d-save">Save changes</button></div></div>` : ""}

    <div class="detail-section"><h4>Tags</h4>
      <div class="tag-row" id="tag-row">
        ${d.tags.map(t => `<span class="tag ${t.source==='ai'?'ai':''}">${esc(t.name)}${canEdit?`<span class="rm" data-tag="${esc(t.name)}">&times;</span>`:""}</span>`).join("")}
        ${canEdit?`<input class="tag-add" id="tag-add" placeholder="+ add tag">`:""}
      </div></div>

    ${sim.items.length?`<div class="detail-section"><h4>Similar assets</h4>
      <div class="similar-strip">${sim.items.slice(0,8).map(s=>`<img src="/api/assets/${s.uuid}/thumb" data-uuid="${s.uuid}" title="${esc(s.title)}">`).join("")}</div></div>`:""}

    <div class="detail-section"><h4>Dublin Core</h4>
      ${Object.entries(dc).filter(([,v])=>v).map(([k,v])=>`<div class="field-row"><span class="k">${k}</span><span class="v">${esc(v)}</span></div>`).join("")}
      <div class="btn-row"><a class="btn btn-ghost" href="/oai?verb=GetRecord&metadataPrefix=oai_dc&identifier=oai::${a.uuid}" target="_blank">View OAI-PMH XML</a></div>
    </div>

    ${Object.keys(meta.exif||{}).length||Object.keys(meta.iptc||{}).length?`<div class="detail-section"><h4>Embedded metadata (EXIF / IPTC)</h4>
      <div class="kv-scroll">${[...Object.entries(meta.iptc||{}),...Object.entries(meta.exif||{})].slice(0,40).map(([k,v])=>`<div class="field-row"><span class="k">${esc(k)}</span><span class="v">${esc(typeof v==='object'?JSON.stringify(v):v)}</span></div>`).join("")}</div></div>`:""}

    ${d.versions.length?`<div class="detail-section"><h4>Versions</h4>${d.versions.map(v=>`<div class="field-row"><span class="k">v${v.version_no}</span><span class="v">${esc(v.note||'')} &middot; ${fmtBytes(v.size)} &middot; ${(v.created_at||'').slice(0,10)}</span></div>`).join("")}</div>`:""}
  `;

  // 绑定详情面板里的交互事件
  $$("#drawer-body .similar-strip img").forEach(img => img.addEventListener("click", () => openAsset(img.dataset.uuid)));
  if (canEdit) {
    $("#d-save")?.addEventListener("click", async () => {
      const body = {};
      ["title","description","alt_text","dc_creator","rights_statement","retention_until"].forEach(f => { const el = $("#e-"+f); if (el) body[f] = el.value; });
      await api("/api/assets/"+uuid, { method: "PATCH", json: body });
      toast("Saved"); openAsset(uuid); loadLibrary();
    });
    $("#tag-add")?.addEventListener("keydown", async (e) => {
      if (e.key === "Enter" && e.target.value.trim()) {
        await api("/api/assets/"+uuid+"/tags", { json: { name: e.target.value.trim() } });
        openAsset(uuid);
      }
    });
    $$("#tag-row .rm").forEach(rm => rm.addEventListener("click", async () => {
      await api("/api/assets/"+uuid+"/tags/"+encodeURIComponent(rm.dataset.tag), { method: "DELETE" });
      openAsset(uuid);
    }));
    $("#d-share")?.addEventListener("click", async () => {
      const r = await api("/api/shares", { json: { target_type: "asset", target_id: a.id, permission: "download" } });
      await navigator.clipboard?.writeText(r.url).catch(()=>{});
      toast("Share link copied: " + r.url);
    });
  }
  $("#d-delete")?.addEventListener("click", async () => {
    if (!confirm("Delete this asset?")) return;
    await api("/api/assets/"+uuid, { method: "DELETE" });
    toast("Deleted"); closeDrawer(); loadLibrary();
  });
}

// ---------- 上传 ----------
const uploadModal = $("#upload-modal");
$("#btn-upload").addEventListener("click", () => { uploadModal.classList.remove("hidden"); document.body.classList.add("modal-open"); });
$("#upload-cancel").addEventListener("click", () => { uploadModal.classList.add("hidden"); document.body.classList.remove("modal-open"); loadLibrary(); });
$(".modal-backdrop").addEventListener("click", () => { uploadModal.classList.add("hidden"); document.body.classList.remove("modal-open"); });
const dz = $("#dropzone"), fileInput = $("#file-input");
dz.addEventListener("click", () => fileInput.click());
dz.addEventListener("dragover", e => { e.preventDefault(); dz.classList.add("drag"); });
dz.addEventListener("dragleave", () => dz.classList.remove("drag"));
dz.addEventListener("drop", e => { e.preventDefault(); dz.classList.remove("drag"); uploadFiles(e.dataTransfer.files); });
fileInput.addEventListener("change", () => uploadFiles(fileInput.files));

async function uploadFiles(files) {
  const list = $("#upload-list");
  for (const file of files) {
    const row = document.createElement("div");
    row.className = "upload-item"; row.innerHTML = `<span>${esc(file.name)}</span><span>uploading...</span>`;
    list.prepend(row);
    const fd = new FormData(); fd.append("files", file); fd.append("run_ai", $("#ai-toggle").checked);
    try {
      const r = await api("/api/assets", { method: "POST", body: fd });
      const created = r.created[0];
      row.classList.add(created.duplicate ? "dup" : "ok");
      row.lastChild.textContent = created.duplicate ? "duplicate (deduped)" : "done";
    } catch (err) { row.classList.add("err"); row.lastChild.textContent = "failed"; }
  }
}

// ---------- 集合 ----------
async function loadCollections() {
  const data = await api("/api/collections");
  $("#collection-list").innerHTML = data.collections.map(c =>
    `<div class="collection-card" data-id="${c.id}"><span class="n">${esc(c.name)}</span><span class="muted">${c.asset_count} assets</span><span class="muted">${esc(c.description||"")}</span></div>`).join("")
    || '<p class="muted">No collections yet.</p>';
  $$("#collection-list .collection-card").forEach(card => card.addEventListener("click", () => {
    state.collection = card.dataset.id;
    state.collectionName = card.querySelector(".n")?.textContent || "collection";
    state.media = null;
    state.tagsInclude = []; state.tagsExclude = []; state.page = 0;
    switchView("library");
  }));
}
$("#btn-new-collection").addEventListener("click", async () => {
  const name = prompt("Collection name"); if (!name) return;
  await api("/api/collections", { json: { name } }); loadCollections();
});

// ---------- 概览看板 ----------
async function loadDashboard() {
  const s = await api("/api/stats");
  const cards = [
    ["Total assets", s.total_assets], ["Storage used", fmtBytes(s.total_bytes)],
    ["Saved by dedup", fmtBytes(s.dedup_saved_bytes)], ["Tags", s.tags], ["Collections", s.collections],
    ...Object.entries(s.by_type).map(([k,v]) => [k.charAt(0).toUpperCase()+k.slice(1), v]),
  ];
  $("#stat-cards").innerHTML = cards.map(([l,n]) => `<div class="stat-card"><div class="n">${n}</div><div class="l">${l}</div></div>`).join("");
}
$("#btn-fixity").addEventListener("click", async () => {
  $("#fixity-result").textContent = "Checking...";
  const r = await api("/api/admin/fixity", { method: "POST" });
  $("#fixity-result").textContent = r.ok ? `All ${r.checked} blobs verified. Integrity intact.` : `${r.failures.length} of ${r.checked} failed fixity.`;
});

// ---------- 用户管理 ----------
async function loadUsers() {
  const data = await api("/api/users");
  $("#user-rows").innerHTML = data.users.map(u =>
    `<tr><td>${esc(u.username)}</td><td>${esc(u.email||"")}</td><td>${u.role}</td><td>${u.is_active?"Yes":"No"}</td><td>${(u.last_login||"").slice(0,16).replace("T"," ")}</td></tr>`).join("");
}
$("#btn-new-user").addEventListener("click", async () => {
  const username = prompt("Username"); if (!username) return;
  const password = prompt("Temporary password"); if (!password) return;
  const role = prompt("Role (admin/editor/contributor/viewer)", "contributor") || "viewer";
  await api("/api/users", { json: { username, password, role } }); loadUsers();
});

// ---------- 审计日志 ----------
async function loadAudit() {
  const data = await api("/api/audit");
  $("#audit-rows").innerHTML = data.entries.map(e =>
    `<tr><td>${(e.ts||"").slice(0,19).replace("T"," ")}</td><td>${esc(e.username||"-")}</td><td>${esc(e.action)}</td>
     <td>${esc(e.target_type||"")} ${esc((e.target_id||"").slice(0,8))}</td><td>${esc(e.detail||"")}</td><td>${esc(e.ip||"")}</td></tr>`).join("");
}

// ---------- 启动：有 token 就恢复会话 ----------
(async function boot() {
  if (state.token) {
    try { state.user = await api("/api/auth/me"); enterApp(); return; } catch {}
  }
  $("#login").classList.remove("hidden");
})();
