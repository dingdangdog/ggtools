/* DS3 Achievement Toolbox — WebView2 Frontend Controller (Stitch Layout & Interaction Redesign) */

(function () {
  "use strict";

  const PAGE_SIZE = 5;

  const state = {
    data: null,
    activeNav: "overview",          // overview | guide | gear | keys | drop | save | overlay | settings | about

    // Overview state
    ovTab: "todo",                  // done | todo
    ovTabInitialized: false,
    ovPage: 1,
    ovSelectedAchId: null,
    lastAppliedDropBadge: "",
    runtimePollTimer: 0,

    // Quick drop modal state
    quickModalSelectedKeys: new Set(),
    quickModalCovenantsInitialized: false,

    // Guide page state
    guideFilter: "missing",         // missing | collectible | covenant | all
    guideSearch: "",
    guideSelectedAchId: null,
    guideNgFilter: null,            // null | 0 | 1 | 2
    guideShowCollected: false,

    gearFilter: "missing",
    gearCategory: "all",
    gearTag: "all",
    gearSearch: "",
    gearSelectedId: null,

    keysFilter: "missing",
    keysCategory: "all",
    keysSearch: "",
    keysSelectedId: null,

    // Drop studio state
    dropMode: "covenant",           // covenant | all | all-fair
    dropQuantity: 1,
    dropFocusedKey: "concord",
    dropSelectedCovenants: new Set(),
    dropCovenantsInitialized: false,
    dropBusy: false,

    // Save manager state
    selectedSnapshotId: null,
    renamingSnapshotId: null,
  };

  const $ = (id) => document.getElementById(id);

  const t = (key, vars) => (window.DS3I18N ? window.DS3I18N.t(key, vars) : key);

  function escapeHtml(str) {
    return String(str ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function formatSize(bytes, mb) {
    if (mb && mb >= 0.1) return `${Number(mb).toFixed(1)} MB`;
    const kb = Math.max(1, Math.round((bytes || 0) / 1024));
    return `${kb} KB`;
  }

  function nowStamp() {
    const loc = window.DS3I18N && window.DS3I18N.locale ? window.DS3I18N.locale : "en";
    return new Date().toLocaleTimeString(loc === "zh-CN" ? "zh-CN" : loc === "ja" ? "ja-JP" : "en-US", { hour12: false });
  }

  function api() {
    return window.pywebview && window.pywebview.api ? window.pywebview.api : null;
  }

  async function callApi(method, ...args) {
    const bridge = api();
    if (!bridge || typeof bridge[method] !== "function") {
      return null;
    }
    try {
      return await bridge[method](...args);
    } catch (err) {
      showToast(t("toast.op_failed", { error: err && err.message ? err.message : err }), "error");
      return null;
    }
  }

  let confirmResolver = null;

  function isConfirmModalOpen() {
    const modal = $("confirm-modal");
    return Boolean(modal && !modal.classList.contains("hidden"));
  }

  function closeConfirmModal(result) {
    const modal = $("confirm-modal");
    if (modal) modal.classList.add("hidden");
    if (confirmResolver) {
      const resolve = confirmResolver;
      confirmResolver = null;
      resolve(Boolean(result));
    }
  }

  function showConfirm(options = {}) {
    if (confirmResolver) closeConfirmModal(false);
    const modal = $("confirm-modal");
    const card = $("confirm-modal-card");
    const okBtn = $("btn-ok-confirm-modal");
    const cancelBtn = $("btn-cancel-confirm-modal");
    if (!modal || !card || !okBtn || !cancelBtn) {
      return Promise.resolve(false);
    }
    $("confirm-modal-title").textContent = options.title || t("modal.confirm");
    $("confirm-modal-body").textContent = options.message || "";
    cancelBtn.textContent = options.cancelLabel || t("modal.cancel");
    okBtn.textContent = options.confirmLabel || t("modal.confirm");
    okBtn.className = options.tone === "danger" ? "danger-solid-btn" : "gold-solid-btn";
    card.classList.remove("tone-warn", "tone-danger");
    if (options.tone === "warn" || options.tone === "danger") {
      card.classList.add(`tone-${options.tone}`);
    }
    modal.classList.remove("hidden");
    window.setTimeout(() => okBtn.focus(), 20);
    return new Promise((resolve) => {
      confirmResolver = resolve;
    });
  }

  function showToast(message, kind = "info") {
    const container = $("toast-container");
    if (!container || !message) return;
    const el = document.createElement("div");
    el.className = `toast ${kind}`;
    el.textContent = message;
    container.appendChild(el);
    setTimeout(() => {
      el.style.opacity = "0";
      el.style.transform = "translateY(8px)";
      el.style.transition = "all 0.2s ease";
      setTimeout(() => el.remove(), 220);
    }, 3400);
  }

  /* ── Navigation ── */
  function switchNav(nav, opts = {}) {
    const valid = new Set(["overview", "guide", "gear", "keys", "drop", "save", "overlay", "settings", "about"]);
    if (!valid.has(nav)) nav = "overview";
    state.activeNav = nav;

    document.querySelectorAll(".nav-item[data-nav]").forEach((btn) => {
      const active = btn.dataset.nav === nav;
      btn.classList.toggle("active", active);
      if (active) btn.setAttribute("aria-current", "page");
      else btn.removeAttribute("aria-current");
    });
    document.querySelectorAll(".page").forEach((sec) => {
      sec.classList.toggle("active", sec.id === `page-${nav}`);
    });

    if (nav === "guide" && opts.achId) {
      jumpGuideToAchievement(opts.achId);
    }
    if (nav === "overlay" || nav === "drop") {
      refreshRuntimeStatus();
    }
    if (nav === "settings") {
      renderSettingsPrefs();
    }

    const stage = $("main-stage");
    if (stage) stage.scrollTop = 0;
  }

  /* ── Apply State From Python ── */
  function applyState(payload) {
    if (!payload) return;
    if (payload.i18n && window.DS3I18N) {
      window.DS3I18N.setBundle(payload.i18n);
    }
    state.data = payload;

    if (payload.version) {
      $("app-version").textContent = `v${payload.version}`;
      $("about-version").textContent = t("app.about_ver", { version: payload.version });
    }

    if (!state.ovTabInitialized) {
      state.ovTabInitialized = true;
      const remaining = Number.isFinite(payload.stats.remaining)
        ? payload.stats.remaining
        : Math.max(0, (payload.stats.total || 0) - (payload.stats.unlocked || 0));
      state.ovTab = remaining === 0 ? "done" : "todo";
    }

    if (!state.dropCovenantsInitialized && Array.isArray(payload.covenants)) {
      state.dropCovenantsInitialized = true;
      const allKeys = payload.covenants.map((c) => c.key);
      state.dropSelectedCovenants = new Set(allKeys);
      state.quickModalSelectedKeys = new Set(allKeys);
      state.quickModalCovenantsInitialized = true;
      if (payload.covenants.length > 0) {
        state.dropFocusedKey = payload.covenants[0].key;
      }
    }

    const pathInput = $("drop-path-input");
    if (pathInput && !pathInput.value && payload.drop && payload.drop.data0_path) {
      pathInput.value = payload.drop.data0_path;
    }

    renderTitlebarStatus();
    renderCharacterPicker();
    renderOverview();
    renderDropStudio();
    renderOverlayPanel();
    renderGuidePage();
    renderGearPage();
    renderKeysPage();
    renderSaveManager();
    renderSettingsPrefs();
  }

  /* ── Title Bar Save Status Capsule ── */
  function renderTitlebarStatus() {
    const d = state.data;
    if (!d) return;
    const si = d.save_info || {};
    const dot = $("save-status-dot");
    const label = $("save-status-label");

    if (si.detected) {
      dot.className = "status-dot";
      label.textContent = t("title.save_found", { name: si.file_name || "DS30000.sl2" });
    } else {
      dot.className = "status-dot offline";
      label.textContent = t("title.save_missing");
    }
  }

  /* ── Title Bar Character Switcher ── */
  function renderCharacterPicker() {
    const d = state.data;
    const btnText = $("char-btn-text");
    const dd = $("char-dropdown");
    if (!d) return;

    if (d.character) {
      btnText.textContent = `${d.character.name} Lv${d.character.level} · ${d.character.ng_short}`;
    } else {
      btnText.textContent = t("title.char_none");
    }

    const chars = d.characters || [];
    if (chars.length === 0) {
      dd.innerHTML = `<div class="empty-state" style="padding:14px;">${escapeHtml(t("title.char_empty"))}</div>`;
      return;
    }
    dd.innerHTML = chars
      .map((c) => {
        const active = d.character && d.character.slot_index === c.slot_index;
        return `
          <button class="char-option ${active ? "active" : ""}" data-slot="${c.slot_index}" type="button">
            <span><strong>${escapeHtml(c.name)}</strong></span>
            <span class="muted-text">Lv${c.level} · ${escapeHtml(c.ng_short)}</span>
          </button>
        `;
      })
      .join("");

    dd.querySelectorAll(".char-option").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const slot = Number(btn.dataset.slot);
        dd.classList.add("hidden");
        const res = await callApi("select_slot", slot);
        if (res) {
          applyState(res);
          showToast(t("toast.slot_switched"), "ok");
        }
      });
    });
  }

  /* ── Page 1: Overview (Screen 3_3) ── */
  function renderOverview() {
    const d = state.data;
    if (!d) return;

    const { unlocked, total, remaining, percent } = d.stats;
    $("ov-pct").textContent = `${percent.toFixed(1)}%`;
    $("ov-fraction").textContent = `(${unlocked} / ${total})`;
    $("ov-progress-fill").style.width = `${Math.max(0, Math.min(100, percent))}%`;
    $("ov-done-count").textContent = t("ov.count", { n: unlocked });
    $("ov-todo-count").textContent = t("ov.count", { n: remaining });
    const doneTab = $("ov-tab-done").querySelector("span");
    const todoTab = $("ov-tab-todo").querySelector("span");
    if (doneTab) {
      doneTab.innerHTML = escapeHtml(t("ov.tab_done", { n: "___N___" })).replace("___N___", `<span id="ov-tab-done-num">${unlocked}</span>`);
    }
    if (todoTab) {
      todoTab.innerHTML = escapeHtml(t("ov.tab_todo", { n: "___N___" })).replace("___N___", `<span id="ov-tab-todo-num">${remaining}</span>`);
    }
    $("ov-tab-done-num").textContent = String(unlocked);
    $("ov-tab-todo-num").textContent = String(remaining);

    if (d.character) {
      $("hero-subtitle").textContent = t("hero.subtitle_char", { name: d.character.name, level: d.character.level, ng: d.character.ng_label });
    } else {
      $("hero-subtitle").textContent = t("hero.subtitle");
    }

    const launchBtn = $("btn-launch-game");
    if (launchBtn) {
      const detected = Boolean(d.game && d.game.detected);
      launchBtn.disabled = !detected;
      launchBtn.title = detected ? t("ov.launch_game_tip") : t("ov.launch_game_missing");
    }

    // Update quick utility badges
    const snaps = (d.save_backup && d.save_backup.snapshots) || [];
    $("ov-save-bk-count").textContent = t("ov.snapshots", { n: snaps.length });
    const activeDropBadge = $("ov-active-drop-badge");
    const dropBackup = d.drop && d.drop.backup ? d.drop.backup : null;
    const dropKind = dropBackup && dropBackup.kind ? dropBackup.kind : "";
    if (dropKind === "modified" || dropKind === "modified_no_backup") {
      activeDropBadge.textContent = dropBackup.text || t("drop.status_modified");
      activeDropBadge.classList.remove("hidden");
    } else if (state.lastAppliedDropBadge) {
      activeDropBadge.textContent = state.lastAppliedDropBadge;
      activeDropBadge.classList.remove("hidden");
    } else {
      activeDropBadge.classList.add("hidden");
    }

    $("ov-tab-done").classList.toggle("active", state.ovTab === "done");
    $("ov-tab-done").setAttribute("aria-selected", String(state.ovTab === "done"));
    $("ov-tab-todo").classList.toggle("active", state.ovTab === "todo");
    $("ov-tab-todo").setAttribute("aria-selected", String(state.ovTab === "todo"));

    const filtered = d.achievements.filter((a) => (state.ovTab === "done" ? a.unlocked : !a.unlocked));
    const totalPages = Math.max(1, Math.ceil(filtered.length / PAGE_SIZE));
    if (state.ovPage > totalPages) state.ovPage = totalPages;
    if (state.ovPage < 1) state.ovPage = 1;

    const start = (state.ovPage - 1) * PAGE_SIZE;
    const pageItems = filtered.slice(start, start + PAGE_SIZE);

    const rowsEl = $("ov-ach-rows");
    if (pageItems.length === 0) {
      rowsEl.innerHTML = `<div class="empty-state">${
        state.ovTab === "done"
          ? t("ov.empty_done")
          : t("ov.empty_todo")
      }</div>`;
    } else {
      rowsEl.innerHTML = pageItems
        .map((a) => {
          const isSelected = a.ach_id === state.ovSelectedAchId;
          const progressBadge =
            a.total_count > 0
              ? `<span class="mini-tag ${a.unlocked ? "tag-ok" : "tag-gold"}">${a.owned_count}/${a.total_count}</span>`
              : "";
          const statusHtml = a.unlocked
            ? `<span class="ach-status-pill done">
                 <svg viewBox="0 0 16 16" width="12" height="12" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><polyline points="3 8.5 6.5 12 13 4.5"/></svg>
                 <span>${escapeHtml(t("status.done"))}</span>
               </span>`
            : `<span class="ach-status-pill todo">
                 <svg viewBox="0 0 16 16" width="11" height="11" fill="none" stroke="currentColor" stroke-width="1.8"><circle cx="8" cy="8" r="4"/></svg>
                 <span>${escapeHtml(t("status.todo"))}</span>
               </span>`;

          return `
            <div class="ach-row ${isSelected ? "selected" : ""}" data-ach-id="${escapeHtml(a.ach_id)}" role="button" tabindex="0">
              <div class="ach-row-left">
                <div class="ach-icon-box"><img src="${escapeHtml(a.icon)}" alt="" /></div>
                <div class="ach-row-info">
                  <div class="ach-row-title-line">
                    <span class="ach-row-name">${escapeHtml(a.name)}</span>
                    ${progressBadge}
                  </div>
                  <div class="ach-row-desc">${escapeHtml(a.desc)}</div>
                </div>
              </div>
              ${statusHtml}
            </div>
          `;
        })
        .join("");

      rowsEl.querySelectorAll(".ach-row").forEach((row) => {
        row.addEventListener("click", () => {
          state.ovSelectedAchId = row.dataset.achId;
          renderOverview();
        });
        row.addEventListener("dblclick", () => {
          switchNav("guide", { achId: row.dataset.achId });
        });
      });
    }

    $("ov-page-info").textContent = `${state.ovPage} / ${totalPages}`;
    $("ov-prev-page").disabled = state.ovPage <= 1;
    $("ov-next-page").disabled = state.ovPage >= totalPages;
    $("ov-pager-hint").textContent =
      state.ovTab === "done"
        ? t("ov.pager_done")
        : t("ov.pager_todo");

    renderOverviewGuidePreview();
  }

  function resolvePreviewAchievement() {
    const d = state.data;
    if (!d || !d.achievements.length) return null;

    if (state.ovSelectedAchId) {
      const picked = d.achievements.find((a) => a.ach_id === state.ovSelectedAchId);
      if (picked) return picked;
    }
    if (d.pinned_ach_id) {
      const pinned = d.achievements.find((a) => a.ach_id === d.pinned_ach_id);
      if (pinned) return pinned;
    }
    const firstTodoCollectible = d.achievements.find((a) => !a.unlocked && a.total_count > 0);
    if (firstTodoCollectible) return firstTodoCollectible;
    const firstTodo = d.achievements.find((a) => !a.unlocked);
    return firstTodo || d.achievements[d.achievements.length - 1];
  }

  function renderOverviewGuidePreview() {
    const ach = resolvePreviewAchievement();
    if (!ach) return;

    $("ov-preview-icon").src = ach.icon;
    $("ov-preview-name").textContent = ach.name;
    $("ov-preview-desc").textContent = ach.desc;
    $("ov-preview-guide").textContent = ach.guide || ach.hint || t("ov.guide_fallback");

    const bulletsEl = $("ov-preview-bullets");
    const bullets = [];
    if (ach.missing && ach.missing.length > 0) {
      const top = ach.missing.slice(0, 2);
      for (const m of top) {
        const ng = m.ng_cycle > 0 ? `[${m.ng_label}] ` : "";
        const cov = m.covenant_name ? `（${m.covenant_name}）` : "";
        bullets.push(`${ng}${m.name}${cov}：${m.how}`);
      }
      if (ach.missing.length > 2) {
        bullets.push(t("ov.missing_more", { n: ach.missing.length - 2 }));
      }
    } else if (ach.hint && ach.hint !== ach.guide) {
      bullets.push(ach.hint);
    } else if (ach.unlocked) {
      bullets.push(t("ov.unlocked_stay"));
    }

    bulletsEl.innerHTML = bullets
      .map((b) => `<li><span class="bullet-dot"></span><span class="bullet-text" title="${escapeHtml(b)}">${escapeHtml(b)}</span></li>`)
      .join("");

    const actionsEl = $("ov-preview-actions");
    const isPinned = state.data && state.data.explicit_pinned_id === ach.ach_id;
    const covKeys = ach.missing_covenant_keys || [];
    let btns = `
      <button class="ghost-btn compact-btn" id="ov-pin-btn" type="button">${isPinned ? t("ov.pinned") : t("ov.pin")}</button>
      <button class="ghost-btn compact-btn" id="ov-open-detail-btn" type="button">${escapeHtml(t("ov.open_guide"))}</button>
    `;
    if (covKeys.length > 0) {
      btns += `<button class="gold-outline-btn compact-btn" id="ov-jump-cov-drop" type="button">${escapeHtml(t("ov.farm_covenant"))}</button>`;
    }
    actionsEl.innerHTML = btns;

    $("ov-pin-btn").addEventListener("click", async () => {
      const res = await callApi("toggle_pin", ach.ach_id);
      if (res) {
        applyState(res);
        showToast(isPinned ? t("toast.unpinned") : t("toast.pinned", { name: ach.name }), "ok");
      }
    });
    $("ov-open-detail-btn").addEventListener("click", () => {
      switchNav("guide", { achId: ach.ach_id });
    });
    const jumpBtn = $("ov-jump-cov-drop");
    if (jumpBtn) {
      jumpBtn.addEventListener("click", () => openDropWithCovenants(covKeys));
    }
  }

  /* ── Quick Drop Rate Preset Modal (Screen 3_3) ── */
  function openDropQuickModal() {
    const d = state.data;
    if (!d) return;
    const covs = d.covenants || [];
    const validKeys = new Set(covs.map((c) => c.key));
    if (!state.quickModalCovenantsInitialized && covs.length) {
      state.quickModalSelectedKeys = new Set(validKeys);
      state.quickModalCovenantsInitialized = true;
    } else {
      state.quickModalSelectedKeys = new Set(
        Array.from(state.quickModalSelectedKeys).filter((key) => validKeys.has(key))
      );
    }
    renderDropQuickModal();
    $("drop-quick-modal").classList.remove("hidden");
  }

  function closeDropQuickModal() {
    $("drop-quick-modal").classList.add("hidden");
  }

  function renderDropQuickModal() {
    const d = state.data;
    if (!d) return;
    const covs = d.covenants || [];
    const listEl = $("drop-modal-list");
    listEl.innerHTML = covs
      .map((c) => {
        const active = state.quickModalSelectedKeys.has(c.key);
        const extraPill = c.is_dlc_only ? `<span class="mini-tag tag-muted">DLC2</span>` : "";
        return `
          <label class="modal-preset-item ${active ? "active" : ""}" data-modal-cov="${escapeHtml(c.key)}">
            <div class="modal-preset-left">
              <input type="checkbox" value="${escapeHtml(c.key)}" ${active ? "checked" : ""} />
              <div class="preset-icon-wrap"><img src="${escapeHtml(c.icon)}" alt="" /></div>
              <div class="ach-row-info">
                <div class="ach-row-title-line">
                  <span class="ach-row-name">${escapeHtml(c.name || c.name_zh)}</span>
                  ${extraPill}
                </div>
                <div class="ach-row-desc">${escapeHtml(c.covenant_name)}</div>
              </div>
            </div>
            <span class="mini-tag ${active ? "tag-gold" : "tag-muted"}">${escapeHtml(active ? t("drop.must_drop") : t("drop.unchecked"))}</span>
          </label>
        `;
      })
      .join("");

    listEl.querySelectorAll(".modal-preset-item").forEach((item) => {
      item.addEventListener("click", (e) => {
        e.preventDefault();
        const key = item.dataset.modalCov;
        if (state.quickModalSelectedKeys.has(key)) {
          state.quickModalSelectedKeys.delete(key);
        } else {
          state.quickModalSelectedKeys.add(key);
        }
        renderDropQuickModal();
      });
    });
  }

  /* ── Page 2A: Drop Rate Studio (Screen 3_1 Layout) ── */
  function openDropWithCovenants(keys) {
    if (Array.isArray(keys) && keys.length > 0) {
      state.dropSelectedCovenants = new Set(keys);
      state.dropFocusedKey = keys[0];
      state.dropCovenantsInitialized = true;
    }
    state.dropMode = "covenant";
    switchNav("drop");
    renderDropStudio();
    showToast(t("toast.drop_checked"), "ok");
  }

  function setDropQuantity(qty) {
    const clean = Math.max(1, Math.min(99, Number(qty) || 1));
    state.dropQuantity = clean;
    const inp = $("drop-quantity");
    if (inp && Number(inp.value) !== clean) {
      inp.value = String(clean);
    }
    document.querySelectorAll("#drop-qty-segments .seg-btn").forEach((btn) => {
      btn.classList.toggle("active", Number(btn.dataset.qty) === clean);
      btn.textContent = t("drop.qty_n", { n: btn.dataset.qty });
    });
  }

  function renderDropStudio() {
    const d = state.data;
    if (!d) return;

    const covs = d.covenants || [];
    const pathInput = $("drop-path-input");
    const rawPath = ((pathInput && pathInput.value) || (d.drop && d.drop.data0_path) || "").trim();
    const pathBar = $("drop-path-bar");
    if (pathBar) pathBar.classList.toggle("hidden", Boolean(rawPath));

    const listEl = $("drop-covenant-list");
    if (!listEl) return;
    if (covs.length === 0) {
      listEl.innerHTML = `<div class="empty-state">${escapeHtml(t("drop.empty_items"))}</div>`;
    } else {
      listEl.innerHTML = covs
        .map((c) => {
          const checked = state.dropSelectedCovenants.has(c.key);
          const extraPill = c.is_dlc_only
            ? `<span class="mini-tag tag-muted">DLC2</span>`
            : "";
          const ratePill = checked
            ? `<span class="mini-tag tag-gold">${escapeHtml(t("drop.must_drop"))}</span>`
            : `<span class="mini-tag tag-muted">${escapeHtml(t("drop.unchecked"))}</span>`;

          return `
            <div class="preset-row" data-cov-key="${escapeHtml(c.key)}" role="button" tabindex="0">
              <div class="preset-row-left">
                <button class="preset-check-btn ${checked ? "checked" : ""}" data-toggle-cov="${escapeHtml(c.key)}" type="button" title="${checked ? t("drop.uncheck") : t("drop.check_add")}">${checked ? "✓" : ""}</button>
                <div class="preset-icon-wrap"><img src="${escapeHtml(c.icon)}" alt="" /></div>
                <div class="ach-row-info">
                  <div class="ach-row-name">${escapeHtml(c.name || c.name_zh)}</div>
                  <div class="ach-row-desc">${escapeHtml(c.covenant_name || "")}</div>
                </div>
              </div>
              <div class="preset-row-right">
                ${extraPill}
                ${ratePill}
              </div>
            </div>
          `;
        })
        .join("");

      listEl.querySelectorAll(".preset-row").forEach((row) => {
        row.addEventListener("click", () => {
          const key = row.dataset.covKey;
          if (state.dropSelectedCovenants.has(key)) {
            state.dropSelectedCovenants.delete(key);
          } else {
            state.dropSelectedCovenants.add(key);
          }
          renderDropStudio();
        });
      });
    }

    setDropQuantity(state.dropQuantity);
    setDropBusyUI(state.dropBusy);
    renderDropLiveStatus();
  }

  function renderDropLiveStatus() {
    const d = state.data || {};
    const backup = d.drop && d.drop.backup ? d.drop.backup : {};
    const fileEl = $("drop-file-status");
    const gameEl = $("drop-game-status");
    if (fileEl) {
      fileEl.textContent = backup.text || t("drop.file_missing");
      const kind = backup.kind || "";
      fileEl.className = "mini-tag " + (
        kind === "vanilla" ? "tag-ok" : (kind === "modified" || kind === "modified_no_backup" ? "tag-warn" : "tag-muted")
      );
    }
    if (gameEl) {
      const running = Boolean(d.overlay && d.overlay.game_running);
      gameEl.textContent = running ? t("drop.game_running") : t("drop.game_closed");
      gameEl.className = "mini-tag " + (running ? "tag-warn" : "tag-ok");
    }
  }

  function applyRuntimeStatus(payload) {
    if (!payload || !state.data) return;
    const prevRunning = Boolean(state.data.overlay && state.data.overlay.game_running);
    const prevBackup = state.data.drop && state.data.drop.backup ? state.data.drop.backup : {};
    if (payload.overlay) state.data.overlay = payload.overlay;
    if (payload.drop) state.data.drop = payload.drop;
    const nextRunning = Boolean(state.data.overlay && state.data.overlay.game_running);
    const nextBackup = state.data.drop && state.data.drop.backup ? state.data.drop.backup : {};
    renderDropLiveStatus();
    if (prevRunning !== nextRunning || (state.data.overlay && state.activeNav === "overlay")) {
      renderOverlayPanel();
    }
    if (prevBackup.kind !== nextBackup.kind || prevBackup.text !== nextBackup.text) {
      renderOverview();
    }
  }

  async function refreshRuntimeStatus() {
    const pathInput = $("drop-path-input");
    const rawPath = pathInput ? pathInput.value.trim() : "";
    const res = await callApi("refresh_runtime_status", rawPath);
    if (res) applyRuntimeStatus(res);
    return res;
  }

  function setDropBusyUI(busy, hintText) {
    state.dropBusy = busy;
    const hint = $("drop-busy-hint");
    if (hint) hint.textContent = hintText || (busy ? t("drop.busy") : t("drop.ready"));
    ["btn-drop-apply", "btn-drop-restore", "btn-apply-drop-modal"].forEach((id) => {
      const btn = $(id);
      if (btn) btn.disabled = busy;
    });
  }

  function appendDropLog(text, replace = false) {
    return;
  }

  /* ── Overlay Panel ── */
  function renderOverlayPanel() {
    const d = state.data;
    if (!d || !d.overlay) return;
    const ov = d.overlay;
    const prefs = d.prefs || {};
    const level = ov.status_level || "";
    const overlayReady = ov.status === "windowed" || ov.status === "borderless";
    const idleWindowed = ov.status === "not_running" && Boolean(ov.already_windowed_cfg);
    const previewReady = overlayReady || idleWindowed;

    const iconBox = $("ovl-mode-icon-box");
    iconBox.className = `ovl-status-icon ${level}`.trim();
    $("ovl-mode-text").textContent = ov.status_short || t("ovl.detecting");
    $("ovl-mode-text").className = `ovl-status-value ${level}`.trim();
    $("ovl-hud-text").textContent = !ov.game_running
      ? t("ovl.hud_idle")
      : (overlayReady ? t("ovl.hud_ready") : t("ovl.hud_blocked"));
    $("ovl-passthrough-pill").textContent = prefs.mini_click_through
      ? t("ovl.passthrough_on")
      : t("ovl.passthrough_off");
    const hint = ov.next_hint || "";
    $("ovl-next-hint").textContent = hint;
    $("ovl-next-hint").classList.toggle("hidden", !hint);

    const showPrimary = Boolean(ov.show_windowed_btn || ov.show_fill_btn || ov.show_restore_btn);
    $("btn-ovl-primary").classList.toggle("hidden", !showPrimary);
    const primary = $("btn-ovl-primary-label");
    if (ov.show_windowed_btn) primary.textContent = t("ovl.set_windowed");
    else if (ov.show_fill_btn) primary.textContent = t("ovl.fill");
    else if (ov.show_restore_btn) primary.textContent = t("ovl.restore_window");
    else primary.textContent = t("ovl.redetect");

    $("btn-ovl-passthrough-label").textContent = prefs.mini_click_through
      ? t("ovl.disable_pass")
      : t("ovl.enable_pass");

    const chip = $("ovl-preview-chip");
    chip.textContent = idleWindowed
      ? t("ovl.preview_idle")
      : (previewReady ? t("ovl.preview_ok") : t("ovl.preview_need"));
    chip.className = `ovl-preview-chip ${previewReady ? "ok" : level}`.trim();

    $("ovl-preview-block").classList.toggle("hidden", previewReady);
    $("ovl-preview-widget").classList.toggle("hidden", !previewReady);
    $("ovl-preview-block-title").textContent = t("ovl.block_fullscreen");
    $("ovl-preview-block-text").textContent = t("ovl.block_text");

    const pinned = (d.achievements || []).find((a) => a.ach_id === d.pinned_ach_id)
      || (d.achievements || []).find((a) => !a.unlocked)
      || (d.achievements || [])[0];
    if (pinned) {
      $("ovl-widget-ach-name").textContent = pinned.name;
      $("ovl-widget-ach-progress").textContent = pinned.total_count > 0
        ? `${pinned.owned_count}/${pinned.total_count}`
        : (pinned.unlocked ? t("ov.done") : t("ov.todo"));
      const firstMissing = (pinned.missing && pinned.missing[0]) ? pinned.missing[0].name : "";
      $("ovl-widget-ach-hint").textContent = firstMissing
        ? t("ovl.widget_target", { name: firstMissing })
        : (pinned.desc || t("ovl.widget_hint"));
    }
    $("ovl-widget-pass").classList.toggle("hidden", !prefs.mini_click_through);
    $("ovl-preview-foot-left").textContent = ov.game_running ? t("ovl.game_running") : t("ovl.game_closed");
    $("ovl-preview-foot-right").textContent = ov.monitor_label || ov.config_line || "";
  }

  /* ── Page 3: Achievement Guide ── */
  function jumpGuideToAchievement(achId) {
    const d = state.data;
    if (!d) return;
    const ach = d.achievements.find((a) => a.ach_id === achId);
    if (!ach) return;

    if (state.guideFilter === "missing" && ach.unlocked && ach.missing.length === 0) {
      state.guideFilter = ach.collect_category ? "collectible" : "all";
    } else if (state.guideFilter === "collectible" && !ach.collect_category) {
      state.guideFilter = "all";
    } else if (state.guideFilter === "covenant" && !ach.is_covenant_related) {
      state.guideFilter = "all";
    }
    state.guideSelectedAchId = achId;
    state.guideNgFilter = null;
    state.guideShowCollected = false;
    renderGuidePage();
  }

  function getFilteredGuideAchievements() {
    const d = state.data;
    if (!d) return [];
    const q = state.guideSearch.trim().toLowerCase();

    return d.achievements.filter((a) => {
      if (state.guideFilter === "missing" && a.unlocked && a.missing.length === 0) return false;
      if (state.guideFilter === "collectible" && !a.collect_category) return false;
      if (state.guideFilter === "covenant" && !a.is_covenant_related) return false;
      if (!q) return true;
      if (a.name.toLowerCase().includes(q) || a.desc.toLowerCase().includes(q) || a.guide.toLowerCase().includes(q)) {
        return true;
      }
      return (
        (a.missing || []).some((m) => m.name.toLowerCase().includes(q) || m.how.toLowerCase().includes(q)) ||
        (a.owned || []).some((m) => m.name.toLowerCase().includes(q))
      );
    });
  }

  function renderGuidePage() {
    const d = state.data;
    if (!d) return;

    document.querySelectorAll("#guide-filter-pills .filter-pill").forEach((pill) => {
      pill.classList.toggle("active", pill.dataset.filter === state.guideFilter);
    });

    const chipsEl = $("guide-collectible-chips");
    chipsEl.innerHTML = (d.collectible_chips || [])
      .map(
        (c) => `
        <button class="col-chip ${c.done ? "done" : ""}" data-chip-ach="${escapeHtml(c.ach_id)}" type="button">
          ${escapeHtml(c.label)} ${c.owned}/${c.total}
        </button>
      `
      )
      .join("");
    chipsEl.querySelectorAll(".col-chip").forEach((btn) => {
      btn.addEventListener("click", () => jumpGuideToAchievement(btn.dataset.chipAch));
    });

    const items = getFilteredGuideAchievements();
    if (!items.some((a) => a.ach_id === state.guideSelectedAchId)) {
      state.guideSelectedAchId = items.length ? items[0].ach_id : null;
    }

    const listEl = $("guide-list-pane");
    if (items.length === 0) {
      listEl.innerHTML = `<div class="empty-state">${escapeHtml(t("guide.empty"))}</div>`;
    } else {
      listEl.innerHTML = items
        .map((a) => {
          const active = a.ach_id === state.guideSelectedAchId;
          const pinned = d.explicit_pinned_id === a.ach_id;
          const sub =
            a.total_count > 0
              ? (a.unlocked ? t("guide.progress_done", { owned: a.owned_count, total: a.total_count }) : t("guide.progress_missing", { owned: a.owned_count, total: a.total_count, n: a.missing.length }))
              : a.unlocked
              ? t("guide.steam_unlocked")
              : t("guide.locked");
          return `
            <div class="guide-list-item ${active ? "active" : ""}" data-guide-ach="${escapeHtml(a.ach_id)}">
              <img class="guide-list-icon" src="${escapeHtml(a.icon)}" alt="" />
              <div class="guide-list-meta">
                <div class="guide-list-name">${pinned ? "★ " : ""}${escapeHtml(a.name)}</div>
                <div class="guide-list-sub">${escapeHtml(sub)}</div>
              </div>
              <span class="mini-tag ${a.unlocked ? "tag-ok" : "tag-gold"}">${a.unlocked ? t("guide.tag_done") : t("guide.tag_todo")}</span>
            </div>
          `;
        })
        .join("");

      listEl.querySelectorAll(".guide-list-item").forEach((el) => {
        el.addEventListener("click", () => {
          state.guideSelectedAchId = el.dataset.guideAch;
          state.guideNgFilter = null;
          state.guideShowCollected = false;
          renderGuidePage();
        });
      });
    }

    renderGuideDetail();
  }

  function gearItems() {
    const d = state.data || {};
    return Array.isArray(d.gear && d.gear.items) ? d.gear.items : [];
  }

  function filteredGearItems() {
    const q = state.gearSearch.trim().toLowerCase();
    return gearItems().filter((item) => {
      if (state.gearFilter === "missing" && item.owned) return false;
      if (state.gearFilter === "owned" && !item.owned) return false;
      if (state.gearCategory === "armor" && !String(item.category || "").startsWith("armor_")) return false;
      if (state.gearCategory !== "all" && state.gearCategory !== "armor" && item.category !== state.gearCategory) return false;
      if (state.gearTag !== "all") {
        const tags = item.tags || [];
        if (state.gearTag === "drop") {
          if (!tags.includes("drop") && !tags.includes("drop_chance") && !tags.includes("drop_guaranteed")) return false;
        } else if (!tags.includes(state.gearTag)) {
          return false;
        }
      }
      if (!q) return true;
      return [item.name, item.name_en, item.how, item.category_label, ...(item.tag_labels || [])].some((v) => String(v || "").toLowerCase().includes(q));
    });
  }

  function renderGearPage() {
    const pane = $("gear-list-pane");
    const detail = $("gear-detail-pane");
    const summary = $("gear-summary");
    if (!pane || !detail) return;
    const gear = (state.data && state.data.gear) || {};
    if (summary) {
      summary.textContent = t("gear.summary", {
        owned: gear.owned_count || 0,
        total: gear.total_count || 0,
        missing: Math.max(0, (gear.total_count || 0) - (gear.owned_count || 0)),
      });
    }
    document.querySelectorAll("#gear-status-pills .filter-pill").forEach((pill) => {
      pill.classList.toggle("active", pill.dataset.filter === state.gearFilter);
    });
    document.querySelectorAll("#gear-category-pills .filter-pill").forEach((pill) => {
      pill.classList.toggle("active", pill.dataset.filter === state.gearCategory);
    });
    const dropFamily = state.gearTag === "drop" || state.gearTag === "drop_chance" || state.gearTag === "drop_guaranteed";
    document.querySelectorAll("#gear-tag-pills .filter-pill").forEach((pill) => {
      const key = pill.dataset.filter;
      pill.classList.toggle("active", key === state.gearTag || (key === "drop" && dropFamily));
    });
    const dropToolbar = $("gear-drop-toolbar");
    if (dropToolbar) dropToolbar.classList.toggle("hidden", !dropFamily);
    document.querySelectorAll("#gear-drop-pills .filter-pill").forEach((pill) => {
      pill.classList.toggle("active", pill.dataset.filter === state.gearTag);
    });
    const items = filteredGearItems();
    if (!items.some((item) => item.item_id === state.gearSelectedId)) {
      state.gearSelectedId = items.length ? items[0].item_id : null;
    }
    if (!items.length) {
      pane.innerHTML = `<div class="empty-state">${escapeHtml(t("gear.empty"))}</div>`;
      detail.innerHTML = `<div class="empty-state">${escapeHtml(gear.scan_ok ? t("gear.empty") : t("gear.need_save"))}</div>`;
      return;
    }
    pane.innerHTML = items.map((item) => {
      const active = item.item_id === state.gearSelectedId;
      const status = item.owned ? t("gear.owned") : t("gear.missing");
      const tags = (item.tag_labels || [])
        .map((label) => `<span class="mini-tag tag-gold">${escapeHtml(label)}</span>`)
        .join("");
      return `<div class="guide-list-item${active ? " active" : ""}" data-gear-id="${item.item_id}">
        <img class="guide-list-icon" src="${escapeHtml(item.icon)}" alt="" />
        <div class="guide-list-meta">
          <div class="guide-list-name">${escapeHtml(item.name)}</div>
          <div class="guide-list-sub">${escapeHtml(item.category_label)} · <span class="${item.owned ? "gear-status-owned" : "gear-status-missing"}">${escapeHtml(status)}</span>${tags}</div>
        </div>
      </div>`;
    }).join("");
    pane.querySelectorAll("[data-gear-id]").forEach((row) => {
      row.addEventListener("click", () => {
        state.gearSelectedId = Number(row.dataset.gearId);
        renderGearPage();
      });
    });
    const selected = items.find((item) => item.item_id === state.gearSelectedId) || items[0];
    const status = selected.owned ? t("gear.owned") : t("gear.missing");
    detail.innerHTML = `
      <div class="detail-header">
        <div class="detail-header-left">
          <img class="gear-detail-icon" src="${escapeHtml(selected.icon)}" alt="" />
          <div>
            <h3>${escapeHtml(selected.name)}</h3>
            <div class="muted-text">${escapeHtml(selected.name_en)} · ${escapeHtml(selected.category_label)}</div>
            <div class="gear-status-line">
              <span class="${selected.owned ? "gear-status-owned" : "gear-status-missing"}">${escapeHtml(status)}</span>
              ${(selected.tag_labels || []).map((label) => `<span class="mini-tag tag-gold">${escapeHtml(label)}</span>`).join("")}
            </div>
          </div>
        </div>
      </div>
      <div class="collectible-card${selected.owned ? " owned" : ""}">
        <div class="collectible-how">${escapeHtml(selected.how)}</div>
      </div>
      <p class="muted-text">${escapeHtml(t("gear.detect_note"))}</p>
    `;
  }

  function keyItems() {
    const d = state.data || {};
    return Array.isArray(d.keys && d.keys.items) ? d.keys.items : [];
  }

  function keyStatusText(item) {
    const base = item.owned ? t("keys.owned") : t("keys.missing");
    if ((item.total || 1) > 1) return `${base} ${item.collected || 0}/${item.total}`;
    return base;
  }

  function filteredKeyItems() {
    const q = state.keysSearch.trim().toLowerCase();
    return keyItems().filter((item) => {
      if (state.keysFilter === "missing" && item.owned) return false;
      if (state.keysFilter === "owned" && !item.owned) return false;
      if (state.keysCategory !== "all" && item.category !== state.keysCategory) return false;
      if (!q) return true;
      return [item.name, item.name_en, item.how, item.category_label].some((v) => String(v || "").toLowerCase().includes(q));
    });
  }

  function renderKeysPage() {
    const pane = $("keys-list-pane");
    const detail = $("keys-detail-pane");
    const summary = $("keys-summary");
    if (!pane || !detail) return;
    const keys = (state.data && state.data.keys) || {};
    if (summary) {
      summary.textContent = t("keys.summary", {
        owned: keys.owned_count || 0,
        total: keys.total_count || 0,
        missing: Math.max(0, (keys.total_count || 0) - (keys.owned_count || 0)),
      });
    }
    document.querySelectorAll("#keys-status-pills .filter-pill").forEach((pill) => {
      pill.classList.toggle("active", pill.dataset.filter === state.keysFilter);
    });
    document.querySelectorAll("#keys-category-pills .filter-pill").forEach((pill) => {
      pill.classList.toggle("active", pill.dataset.filter === state.keysCategory);
    });
    const items = filteredKeyItems();
    if (!items.some((item) => item.item_id === state.keysSelectedId)) {
      state.keysSelectedId = items.length ? items[0].item_id : null;
    }
    if (!items.length) {
      pane.innerHTML = `<div class="empty-state">${escapeHtml(t("keys.empty"))}</div>`;
      detail.innerHTML = `<div class="empty-state">${escapeHtml(keys.scan_ok ? t("keys.empty") : t("keys.need_save"))}</div>`;
      return;
    }
    pane.innerHTML = items.map((item) => {
      const active = item.item_id === state.keysSelectedId;
      const status = keyStatusText(item);
      return `<div class="guide-list-item${active ? " active" : ""}" data-keys-id="${item.item_id}">
        <img class="guide-list-icon" src="${escapeHtml(item.icon)}" alt="" />
        <div class="guide-list-meta">
          <div class="guide-list-name">${escapeHtml(item.name)}</div>
          <div class="guide-list-sub">${escapeHtml(item.category_label)} · <span class="${item.owned ? "gear-status-owned" : "gear-status-missing"}">${escapeHtml(status)}</span></div>
        </div>
      </div>`;
    }).join("");
    pane.querySelectorAll("[data-keys-id]").forEach((row) => {
      row.addEventListener("click", () => {
        state.keysSelectedId = Number(row.dataset.keysId);
        renderKeysPage();
      });
    });
    const selected = items.find((item) => item.item_id === state.keysSelectedId) || items[0];
    const status = keyStatusText(selected);
    detail.innerHTML = `
      <div class="detail-header">
        <div class="detail-header-left">
          <img class="gear-detail-icon" src="${escapeHtml(selected.icon)}" alt="" />
          <div>
            <h3>${escapeHtml(selected.name)}</h3>
            <div class="muted-text">${escapeHtml(selected.name_en)} · ${escapeHtml(selected.category_label)}</div>
            <div class="gear-status-line">
              <span class="${selected.owned ? "gear-status-owned" : "gear-status-missing"}">${escapeHtml(status)}</span>
            </div>
          </div>
        </div>
      </div>
      <div class="collectible-card${selected.owned ? " owned" : ""}">
        <div class="collectible-how">${escapeHtml(selected.how)}</div>
      </div>
      <p class="muted-text">${escapeHtml(t("keys.detect_note"))}</p>
    `;
  }

  function renderGuideDetail() {
    const d = state.data;
    const pane = $("guide-detail-pane");
    const ach = d && state.guideSelectedAchId ? d.achievements.find((a) => a.ach_id === state.guideSelectedAchId) : null;

    if (!ach) {
      pane.innerHTML = `<div class="empty-state">${escapeHtml(t("guide.pick"))}</div>`;
      return;
    }

    const isPinned = d.explicit_pinned_id === ach.ach_id;
    const covKeys = ach.missing_covenant_keys || [];
    const pct = ach.total_count > 0 ? Math.round((ach.owned_count / ach.total_count) * 100) : ach.unlocked ? 100 : 0;

    let itemsSection = "";
    if (ach.total_count > 0) {
      const missingList = (ach.missing || []).filter((m) =>
        state.guideNgFilter === null ? true : m.ng_cycle === state.guideNgFilter
      );
      const ownedList = state.guideShowCollected ? ach.owned || [] : [];

      const ngBtns = [
        { val: null, label: t("guide.ng_all") },
        { val: 0, label: t("guide.ng1") },
        { val: 1, label: t("guide.ng2") },
        { val: 2, label: t("guide.ng3") },
      ]
        .map(
          (b) =>
            `<button class="filter-pill ${state.guideNgFilter === b.val ? "active" : ""}" data-ng="${
              b.val === null ? "all" : b.val
            }" type="button">${b.label}</button>`
        )
        .join("");

      const missingHtml =
        missingList.length > 0
          ? missingList
              .map(
                (m) => `
              <div class="collectible-card">
                <div class="collectible-top">
                  <span class="collectible-name">${escapeHtml(m.name)} <span class="muted-text">${escapeHtml(m.name_en)}</span></span>
                  <div class="btn-row">
                    ${m.ng_cycle > 0 ? `<span class="mini-tag tag-gold">${escapeHtml(m.ng_label)}</span>` : ""}
                    ${m.covenant_name ? `<span class="mini-tag tag-warn">${escapeHtml(t("guide.covenant_tag", { name: m.covenant_name }))}</span>` : ""}
                  </div>
                </div>
                <div class="collectible-how">${escapeHtml(m.how)}</div>
              </div>
            `
              )
              .join("")
          : `<div class="empty-state" style="padding:18px;">${escapeHtml(t("guide.no_missing"))}</div>`;

      const ownedHtml = ownedList
        .map(
          (m) => `
          <div class="collectible-card owned">
            <div class="collectible-top">
              <span class="collectible-name">✓ ${escapeHtml(m.name)} <span class="muted-text">${escapeHtml(m.name_en)}</span></span>
              <span class="mini-tag tag-ok">${escapeHtml(t("guide.owned"))}</span>
            </div>
          </div>
        `
        )
        .join("");

      itemsSection = `
        <div class="ng-toolbar">
          <div class="filter-pills" id="guide-ng-pills">${ngBtns}</div>
          <button class="ghost-btn compact-btn" id="guide-toggle-owned" type="button">
            ${state.guideShowCollected ? t("guide.hide_owned") : t("guide.show_owned", { n: (ach.owned || []).length })}
          </button>
        </div>
        <div class="item-card-list">
          ${missingHtml}
          ${ownedHtml}
        </div>
      `;
    }

    pane.innerHTML = `
      <div class="detail-header">
        <div class="detail-header-left">
          <img class="detail-icon" src="${escapeHtml(ach.icon)}" alt="" />
          <div>
            <h3 class="detail-title">${escapeHtml(ach.name)}</h3>
            <p class="detail-desc">${escapeHtml(ach.desc)}</p>
          </div>
        </div>
        <div class="btn-row">
          <button class="ghost-btn compact-btn" id="detail-pin-btn" type="button">${isPinned ? t("ov.pinned") : t("ov.pin")}</button>
          ${
            covKeys.length > 0
              ? `<button class="gold-solid-btn compact-btn" id="detail-cov-drop-btn" type="button">${escapeHtml(t("guide.farm"))}</button>`
              : ""
          }
        </div>
      </div>

      ${
        ach.total_count > 0
          ? `<div style="margin-top:12px;">
               <div style="display:flex; justify-content:space-between; font-size:12px; color:var(--text-sub); margin-bottom:5px;">
                 <span>${escapeHtml(t("guide.collect_progress"))}</span>
                 <span>${ach.owned_count} / ${ach.total_count} (${pct}%)</span>
               </div>
               <div class="gold-progress-track"><div class="gold-progress-fill" style="width:${pct}%;"></div></div>
             </div>`
          : ""
      }

      <div class="detail-guide-card">
        <strong style="color:var(--gold-bright);">${escapeHtml(t("guide.tips"))}</strong>${escapeHtml(ach.guide)}
        ${ach.hint && ach.hint !== ach.guide ? `<div style="margin-top:6px; color:var(--text-sub);">${escapeHtml(ach.hint)}</div>` : ""}
      </div>

      ${itemsSection}
    `;

    $("detail-pin-btn").addEventListener("click", async () => {
      const res = await callApi("toggle_pin", ach.ach_id);
      if (res) {
        applyState(res);
        showToast(isPinned ? t("toast.unpinned") : t("toast.pinned", { name: ach.name }), "ok");
      }
    });

    const covBtn = $("detail-cov-drop-btn");
    if (covBtn) {
      covBtn.addEventListener("click", () => openDropWithCovenants(covKeys));
    }

    pane.querySelectorAll("#guide-ng-pills .filter-pill").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.guideNgFilter = btn.dataset.ng === "all" ? null : Number(btn.dataset.ng);
        renderGuideDetail();
      });
    });

    const toggleOwnedBtn = $("guide-toggle-owned");
    if (toggleOwnedBtn) {
      toggleOwnedBtn.addEventListener("click", () => {
        state.guideShowCollected = !state.guideShowCollected;
        renderGuideDetail();
      });
    }
  }

  /* ── Page 4A: Save Detection & Backup Manager (Screen 3_2 Layout) ── */
  function renderSaveManager() {
    const d = state.data;
    if (!d) return;
    const si = d.save_info || {};
    const sb = d.save_backup || { backup_dir: "", snapshots: [] };

    const iconBox = $("save-detect-icon-box");
    const fileBadge = $("save-detect-file-badge");
    if (si.detected) {
      iconBox.className = "summary-icon-box ok";
      $("save-detect-title").textContent = si.is_custom_path ? t("save.custom_loaded") : t("save.detected");
      fileBadge.textContent = si.file_name || "DS30000.sl2";
      fileBadge.className = "status-pill ok";
    } else {
      iconBox.className = "summary-icon-box warn";
      $("save-detect-title").textContent = t("save.not_found_title");
      fileBadge.textContent = t("save.not_found");
      fileBadge.className = "status-pill warn";
    }

    if (si.detected && d.character) {
      $("save-detect-sub").textContent =
        t("save.char_line", { name: d.character.name, level: d.character.level, ng: d.character.ng_label, size: si.size_mb, mtime: si.mtime_str || t("save.unknown") });
    } else if (si.detected) {
      $("save-detect-sub").textContent = t("save.file_line", { size: si.size_mb, mtime: si.mtime_str || t("save.unknown") });
    } else {
      $("save-detect-sub").textContent = t("save.need_browse");
    }

    $("save-steam-id-label").textContent = si.steam_folder_id ? t("save.folder_id", { id: si.steam_folder_id }) : t("save.steam_id");
    $("input-save-path").value = si.path || "";
    $("input-backup-dir").value = sb.backup_dir || "";

    $("chk-auto-startup-bk").checked = Boolean(sb.auto_backup_on_startup);
    $("chk-lock-game-running").checked = Boolean(sb.lock_while_game_running);

    const snaps = sb.snapshots || [];
    if (!snaps.some((s) => s.snapshot_id === state.selectedSnapshotId)) {
      state.selectedSnapshotId = snaps.length ? snaps[0].snapshot_id : null;
    }

    const listEl = $("backup-list");
    if (snaps.length === 0) {
      listEl.innerHTML = `<div class="empty-state">${escapeHtml(t("save.empty"))}</div>`;
    } else {
      listEl.innerHTML = snaps
        .map((s) => {
          const selected = s.snapshot_id === state.selectedSnapshotId;
          const charMeta = s.character_name
            ? `${s.character_name} Lv.${s.character_level}`
            : t("save.copy");
          return `
            <div class="backup-row ${selected ? "selected" : ""}" data-snap-id="${escapeHtml(s.snapshot_id)}" role="button" tabindex="0">
              <div class="backup-row-left">
                <div class="backup-icon-box ${s.is_auto ? "auto" : ""}">
                  ${
                    s.is_auto
                      ? `<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2"><polyline points="1 4 1 10 7 10"/><path d="M3.51 15a9 9 0 1 0 2.13-9.36L1 10"/></svg>`
                      : `<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2"><path d="M21 16V8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73l7 4a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16z"/></svg>`
                  }
                </div>
                <div class="ach-row-info">
                  <div class="ach-row-title-line">
                    <span class="ach-row-name">${escapeHtml(s.name)}</span>
                    ${s.is_auto ? `<span class="mini-tag tag-ok">${escapeHtml(t("save.auto"))}</span>` : ""}
                  </div>
                  <div class="backup-meta-mono">${escapeHtml(s.created_at)} · ${formatSize(s.size_bytes, s.size_mb)} · ${escapeHtml(charMeta)}</div>
                </div>
              </div>
              <div class="backup-row-actions">
                <button class="inline-chip-btn gold" data-snap-apply="${escapeHtml(s.snapshot_id)}" type="button">${escapeHtml(t("save.apply_short"))}</button>
                <button class="inline-chip-btn" data-snap-rename="${escapeHtml(s.snapshot_id)}" type="button">${escapeHtml(t("save.rename"))}</button>
                <button class="inline-chip-btn" data-snap-reveal="${escapeHtml(s.snapshot_id)}" type="button">${escapeHtml(t("save.locate"))}</button>
              </div>
            </div>
          `;
        })
        .join("");

      listEl.querySelectorAll(".backup-row").forEach((row) => {
        row.addEventListener("click", async (e) => {
          const snapId = row.dataset.snapId;
          if (e.target.closest("[data-snap-apply]")) {
            state.selectedSnapshotId = snapId;
            renderSaveManager();
            await applySelectedBackup(snapId);
            return;
          }
          if (e.target.closest("[data-snap-rename]")) {
            const target = snaps.find((s) => s.snapshot_id === snapId);
            if (target) openRenameModal(target.snapshot_id, target.name);
            return;
          }
          if (e.target.closest("[data-snap-reveal]")) {
            state.selectedSnapshotId = snapId;
            renderSaveManager();
            const res = await callApi("reveal_snapshot", snapId);
            if (res && res.message) showToast(res.message, res.ok ? "ok" : "error");
            return;
          }
          state.selectedSnapshotId = snapId;
          renderSaveManager();
        });
      });
    }

    // Selected snapshot detail card
    const selectedSnap = snaps.find((s) => s.snapshot_id === state.selectedSnapshotId) || null;
    const autoTag = $("snapshot-detail-auto-tag");
    const hashEl = $("detail-bk-hash");
    const btnReveal = $("btn-reveal-selected-bk");
    const btnDelete = $("btn-delete-selected-bk");
    const btnApply = $("btn-apply-selected-bk");

    if (selectedSnap) {
      $("detail-bk-name").textContent = selectedSnap.name;
      const charPart = selectedSnap.character_name
        ? `${selectedSnap.character_name} Lv.${selectedSnap.character_level}${selectedSnap.ng_label ? ` (${selectedSnap.ng_label})` : ""}`
        : t("save.copy_short");
      $("detail-bk-meta").textContent =
        `${selectedSnap.created_at} · ${charPart}`;
      hashEl.textContent = selectedSnap.sha256 ? `SHA-256: ${selectedSnap.sha256.slice(0, 16)}… · ${formatSize(selectedSnap.size_bytes, selectedSnap.size_mb)}` : "";
      hashEl.classList.toggle("hidden", !selectedSnap.sha256);
      autoTag.classList.toggle("hidden", !selectedSnap.is_auto);

      btnReveal.disabled = false;
      btnDelete.disabled = false;
      btnApply.disabled = false;
    } else {
      $("detail-bk-name").textContent = t("save.no_snapshot");
      $("detail-bk-meta").textContent = t("save.no_snapshot_hint");
      hashEl.classList.add("hidden");
      autoTag.classList.add("hidden");
      btnReveal.disabled = true;
      btnDelete.disabled = true;
      btnApply.disabled = true;
    }
  }

  function openRenameModal(snapshotId, currentName) {
    state.renamingSnapshotId = snapshotId;
    const inp = $("input-rename-snapshot");
    inp.value = currentName || "";
    $("rename-modal").classList.remove("hidden");
    setTimeout(() => {
      inp.focus();
      inp.select();
    }, 20);
  }

  function closeRenameModal() {
    state.renamingSnapshotId = null;
    $("rename-modal").classList.add("hidden");
  }

  /* ── Settings: language only ── */
  function renderSettingsPrefs() {
    const d = state.data;
    if (!d) return;
    const langSelect = $("set-lang-select");
    if (langSelect) langSelect.value = d.locale_preference || (d.i18n && d.i18n.preference) || "system";
  }

  /* ── Helper: Check game running warning if policy enabled ── */
  async function checkGameRunningGuard(actionLabel) {
    await refreshRuntimeStatus();
    const d = state.data;
    const lockEnabled = d && d.save_backup ? d.save_backup.lock_while_game_running : true;
    const running = d && d.overlay ? d.overlay.game_running : false;
    if (lockEnabled && running) {
      return showConfirm({
        title: t("confirm.game_running_title"),
        message: t("confirm.game_running", { action: actionLabel }),
        confirmLabel: t("modal.continue"),
        tone: "warn",
      });
    }
    return true;
  }

  async function applySelectedBackup(snapId) {
    const snaps = (state.data && state.data.save_backup && state.data.save_backup.snapshots) || [];
    const snap = snaps.find((s) => s.snapshot_id === snapId);
    if (!snap) return;
    await refreshRuntimeStatus();
    const running = state.data && state.data.overlay ? state.data.overlay.game_running : false;
    if (running) {
      showToast(t("api.apply_game_running"), "error");
      return;
    }
    const ok = await showConfirm({
      title: t("confirm.apply_snap_title"),
      message: t("confirm.apply_snap", { name: snap.name }),
      confirmLabel: t("modal.apply_confirm"),
      tone: "danger",
    });
    if (!ok) return;
    const res = await callApi("apply_save_backup", snapId);
    if (res) {
      if (res.state) applyState(res.state);
      showToast(res.message, res.ok ? "ok" : "error");
    }
  }

  /* ── Wire Static Event Listeners ── */
  function bindEvents() {
    // Sidebar nav
    document.querySelectorAll(".nav-item[data-nav]").forEach((btn) => {
      btn.addEventListener("click", () => switchNav(btn.dataset.nav));
    });

    // Titlebar controls
    $("win-min").addEventListener("click", () => callApi("window_minimize"));
    $("win-max").addEventListener("click", () => callApi("window_toggle_maximize"));
    $("win-close").addEventListener("click", () => callApi("window_close"));
    $("titlebar").addEventListener("dblclick", (e) => {
      if (e.target.closest(".no-drag")) return;
      callApi("window_toggle_maximize");
    });

    $("btn-goto-save-mgr").addEventListener("click", () => switchNav("save"));
    $("btn-refresh").addEventListener("click", async () => {
      const res = await callApi("refresh", true);
      if (res) {
        applyState(res);
        showToast(t("toast.refreshed"), "ok");
      }
    });
    $("btn-mini-hud").addEventListener("click", () => callApi("switch_to_mini"));

    // Character dropdown toggle
    $("char-btn").addEventListener("click", (e) => {
      e.stopPropagation();
      $("char-dropdown").classList.toggle("hidden");
    });
    document.addEventListener("click", () => {
      $("char-dropdown").classList.add("hidden");
    });

    // Overview interactions
    $("ov-tab-done").addEventListener("click", () => {
      state.ovTab = "done";
      state.ovPage = 1;
      renderOverview();
    });
    $("ov-tab-todo").addEventListener("click", () => {
      state.ovTab = "todo";
      state.ovPage = 1;
      renderOverview();
    });
    $("stat-done-btn").addEventListener("click", () => {
      state.ovTab = "done";
      state.ovPage = 1;
      renderOverview();
    });
    $("stat-todo-btn").addEventListener("click", () => {
      state.ovTab = "todo";
      state.ovPage = 1;
      renderOverview();
    });
    $("btn-launch-game").addEventListener("click", async () => {
      const btn = $("btn-launch-game");
      if (!btn || btn.disabled) return;
      const res = await callApi("launch_game");
      if (res) {
        if (res.state) applyState(res.state);
        showToast(res.message, res.ok ? "ok" : "error");
      }
    });
    $("ov-prev-page").addEventListener("click", () => {
      if (state.ovPage > 1) {
        state.ovPage -= 1;
        renderOverview();
      }
    });
    $("ov-next-page").addEventListener("click", () => {
      state.ovPage += 1;
      renderOverview();
    });
    $("ov-guide-more").addEventListener("click", () => {
      const preview = resolvePreviewAchievement();
      switchNav("guide", { achId: preview ? preview.ach_id : null });
    });
    $("quick-open-drop-modal").addEventListener("click", openDropQuickModal);
    $("quick-open-save-mgr").addEventListener("click", () => switchNav("save"));
    $("quick-open-overlay").addEventListener("click", () => switchNav("overlay"));

    // Quick drop modal events
    $("btn-close-drop-modal").addEventListener("click", closeDropQuickModal);
    $("btn-cancel-drop-modal").addEventListener("click", closeDropQuickModal);
    $("drop-quick-modal").addEventListener("click", (e) => {
      if (e.target === $("drop-quick-modal")) closeDropQuickModal();
    });
    $("drop-modal-select-all").addEventListener("click", () => {
      const all = (state.data && state.data.covenants ? state.data.covenants : []).map((c) => c.key);
      state.quickModalSelectedKeys = new Set(all);
      renderDropQuickModal();
    });
    $("drop-modal-select-none").addEventListener("click", () => {
      state.quickModalSelectedKeys = new Set();
      renderDropQuickModal();
    });
    $("btn-drop-modal-full").addEventListener("click", () => {
      const keys = Array.from(state.quickModalSelectedKeys);
      closeDropQuickModal();
      if (keys.length) {
        openDropWithCovenants(keys);
      } else {
        switchNav("drop");
        renderDropStudio();
      }
    });
    $("btn-apply-drop-modal").addEventListener("click", async () => {
      const keys = Array.from(state.quickModalSelectedKeys);
      if (!keys.length) {
        showToast(t("api.need_covenant"), "error");
        return;
      }
      if (!(await checkGameRunningGuard(t("drop.apply")))) return;
      closeDropQuickModal();
      state.dropSelectedCovenants = new Set(keys);
      state.dropFocusedKey = keys[0];
      state.dropMode = "covenant";
      renderDropStudio();
      const ok = await runDropBuild();
      if (ok) {
        if (keys.length === 1) {
          const cov = (state.data && state.data.covenants || []).find((c) => c.key === keys[0]);
          state.lastAppliedDropBadge = cov ? `${cov.covenant_name} · 100%` : t("drop.must_qty", { qty: state.dropQuantity });
        } else {
          state.lastAppliedDropBadge = t("modal.drop_badge_n", { n: keys.length });
        }
        renderOverview();
      }
    });

    // Drop studio segmented quantity & mode controls
    document.querySelectorAll("#drop-qty-segments .seg-btn").forEach((btn) => {
      btn.addEventListener("click", () => setDropQuantity(Number(btn.dataset.qty)));
    });
    $("drop-quantity").addEventListener("change", () => {
      setDropQuantity(Number($("drop-quantity").value));
    });
    $("drop-select-all").addEventListener("click", () => {
      const all = (state.data && state.data.covenants ? state.data.covenants : []).map((c) => c.key);
      state.dropSelectedCovenants = new Set(all);
      renderDropStudio();
    });

    $("drop-select-none").addEventListener("click", () => {
      state.dropSelectedCovenants = new Set();
      renderDropStudio();
    });

    $("drop-browse-btn").addEventListener("click", async () => {
      const res = await callApi("browse_data0");
      if (res && res.path) {
        $("drop-path-input").value = res.path;
        if (res.state) applyState(res.state);
      }
    });

    $("drop-path-input").addEventListener("input", () => {
      renderDropStudio();
      refreshRuntimeStatus();
    });

    $("btn-drop-apply").addEventListener("click", async () => {
      if (!(await checkGameRunningGuard(t("drop.apply")))) return;
      await runDropBuild();
    });

    $("btn-drop-restore").addEventListener("click", async () => {
      if (!(await checkGameRunningGuard(t("drop.restore_simple")))) return;
      const path = $("drop-path-input").value.trim();
      setDropBusyUI(true, t("toast.restoring"));
      const res = await callApi("restore_drop_mod", path);
      setDropBusyUI(false);
      if (res) {
        if (res.state) applyState(res.state);
        if (res.ok) {
          state.lastAppliedDropBadge = "";
          renderOverview();
          renderDropLiveStatus();
        }
        showToast(res.message, res.ok ? "ok" : "error");
      }
    });

    // Overlay panel controls
    $("btn-ovl-primary").addEventListener("click", async () => {
      const ov = state.data && state.data.overlay ? state.data.overlay : {};
      let method = "refresh_overlay_status";
      if (ov.show_windowed_btn) method = "write_borderless_xml";
      else if (ov.show_fill_btn) method = "fill_ds3_screen";
      else if (ov.show_restore_btn) method = "restore_ds3_window";
      const res = await callApi(method);
      if (res) {
        if (res.state) applyState(res.state);
        else applyState(res);
        if (res.message) showToast(res.message, res.ok === false ? "error" : "ok");
        else if (method === "refresh_overlay_status") showToast(t("toast.overlay_refreshed"), "ok");
      }
    });
    $("btn-ovl-refresh").addEventListener("click", async () => {
      const res = await callApi("refresh_overlay_status");
      if (res) {
        applyState(res);
        showToast(t("toast.overlay_refreshed"), "ok");
      }
    });
    $("btn-ovl-mini").addEventListener("click", () => callApi("switch_to_mini"));
    $("btn-ovl-passthrough").addEventListener("click", async () => {
      const res = await callApi("toggle_passthrough");
      if (res) applyState(res);
    });
    $("btn-ovl-reset-pos").addEventListener("click", async () => {
      const res = await callApi("reset_mini_pos");
      if (res) {
        if (res.state) applyState(res.state);
        showToast(res.message || t("toast.mini_reset"), "ok");
      }
    });

    // Save manager events
    $("btn-scan-save-path").addEventListener("click", async () => {
      const res = await callApi("reset_save_path");
      if (res) {
        if (res.state) applyState(res.state);
        showToast(res.message || t("toast.save_rescanned"), res.ok ? "ok" : "error");
      }
    });

    $("btn-browse-save").addEventListener("click", async () => {
      const res = await callApi("browse_save_file");
      if (res) {
        if (res.state) applyState(res.state);
        if (res.message) showToast(res.message, res.ok ? "ok" : "error");
      }
    });

    $("btn-open-save-dir").addEventListener("click", async () => {
      const res = await callApi("open_save_dir");
      if (res && !res.ok && res.message) showToast(res.message, "error");
    });

    $("btn-browse-backup-dir").addEventListener("click", async () => {
      const res = await callApi("browse_backup_dir");
      if (res) {
        if (res.state) applyState(res.state);
        if (res.message) showToast(res.message, res.ok ? "ok" : "error");
      }
    });

    $("btn-open-backup-dir").addEventListener("click", async () => {
      const res = await callApi("open_backup_dir");
      if (res && !res.ok && res.message) showToast(res.message, "error");
    });

    const handleCreateBackup = async (nameText) => {
      const res = await callApi("create_save_backup", nameText || "");
      if (res) {
        if (res.snapshot_id) state.selectedSnapshotId = res.snapshot_id;
        if (res.state) applyState(res.state);
        if (res.ok) $("input-backup-name").value = "";
        showToast(res.message, res.ok ? "ok" : "error");
      }
    };

    $("btn-create-backup").addEventListener("click", () => {
      handleCreateBackup($("input-backup-name").value.trim());
    });
    $("input-backup-name").addEventListener("keydown", (e) => {
      if (e.key === "Enter") {
        e.preventDefault();
        handleCreateBackup($("input-backup-name").value.trim());
      }
    });

    $("btn-apply-selected-bk").addEventListener("click", async () => {
      if (!state.selectedSnapshotId) return;
      await applySelectedBackup(state.selectedSnapshotId);
    });

    $("btn-reveal-selected-bk").addEventListener("click", async () => {
      if (!state.selectedSnapshotId) return;
      const res = await callApi("reveal_snapshot", state.selectedSnapshotId);
      if (res && res.message) showToast(res.message, res.ok ? "ok" : "error");
    });

    $("btn-delete-selected-bk").addEventListener("click", async () => {
      if (!state.selectedSnapshotId) return;
      const ok = await showConfirm({
        title: t("confirm.delete_snap_title"),
        message: t("confirm.delete_snap"),
        confirmLabel: t("modal.delete_confirm"),
        tone: "danger",
      });
      if (!ok) return;
      const res = await callApi("delete_save_backup", state.selectedSnapshotId);
      if (res) {
        state.selectedSnapshotId = null;
        if (res.state) applyState(res.state);
        showToast(res.message, res.ok ? "ok" : "error");
      }
    });

    const savePolicyChange = async () => {
      const res = await callApi(
        "update_backup_prefs",
        $("chk-auto-startup-bk").checked,
        $("chk-lock-game-running").checked
      );
      if (res) {
        if (res.state) applyState(res.state);
        showToast(res.message, "ok");
      }
    };
    $("chk-auto-startup-bk").addEventListener("change", savePolicyChange);
    $("chk-lock-game-running").addEventListener("change", savePolicyChange);

    // Rename snapshot modal events
    $("btn-close-rename-modal").addEventListener("click", closeRenameModal);
    $("btn-cancel-rename-modal").addEventListener("click", closeRenameModal);
    $("rename-modal").addEventListener("click", (e) => {
      if (e.target === $("rename-modal")) closeRenameModal();
    });
    const confirmRename = async () => {
      const snapId = state.renamingSnapshotId;
      const newName = $("input-rename-snapshot").value.trim();
      if (!snapId || !newName) {
        showToast(t("toast.name_empty"), "error");
        return;
      }
      const res = await callApi("rename_save_backup", snapId, newName);
      closeRenameModal();
      if (res) {
        if (res.state) applyState(res.state);
        showToast(res.message, res.ok ? "ok" : "error");
      }
    };
    $("btn-confirm-rename-modal").addEventListener("click", confirmRename);
    $("input-rename-snapshot").addEventListener("keydown", (e) => {
      if (e.key === "Enter") {
        e.preventDefault();
        confirmRename();
      }
    });

    $("btn-close-confirm-modal").addEventListener("click", () => closeConfirmModal(false));
    $("btn-cancel-confirm-modal").addEventListener("click", () => closeConfirmModal(false));
    $("btn-ok-confirm-modal").addEventListener("click", () => closeConfirmModal(true));
    $("confirm-modal").addEventListener("click", (e) => {
      if (e.target === $("confirm-modal")) closeConfirmModal(false);
    });

    $("set-lang-select").addEventListener("change", async () => {
      const res = await callApi("set_locale", $("set-lang-select").value);
      if (res) {
        applyState(res);
        if (res.message) showToast(res.message, "ok");
      }
    });
    $("btn-open-maingamers").addEventListener("click", async () => {
      const res = await callApi("open_website");
      if (res && res.message) showToast(res.message, res.ok ? "ok" : "error");
    });

    // Guide filters & search
    document.querySelectorAll("#guide-filter-pills .filter-pill").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.guideFilter = btn.dataset.filter;
        renderGuidePage();
      });
    });

    const searchInput = $("guide-search");
    const searchClear = $("guide-search-clear");
    searchInput.addEventListener("input", () => {
      state.guideSearch = searchInput.value;
      searchClear.classList.toggle("hidden", !state.guideSearch);
      renderGuidePage();
    });
    searchClear.addEventListener("click", () => {
      searchInput.value = "";
      state.guideSearch = "";
      searchClear.classList.add("hidden");
      renderGuidePage();
    });

    document.querySelectorAll("#gear-status-pills .filter-pill").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.gearFilter = btn.dataset.filter;
        renderGearPage();
      });
    });
    document.querySelectorAll("#gear-category-pills .filter-pill").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.gearCategory = btn.dataset.filter;
        renderGearPage();
      });
    });
    document.querySelectorAll("#gear-tag-pills .filter-pill").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.gearTag = btn.dataset.filter;
        renderGearPage();
      });
    });
    document.querySelectorAll("#gear-drop-pills .filter-pill").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.gearTag = btn.dataset.filter;
        renderGearPage();
      });
    });
    const gearSearch = $("gear-search");
    const gearSearchClear = $("gear-search-clear");
    if (gearSearch && gearSearchClear) {
      gearSearch.addEventListener("input", () => {
        state.gearSearch = gearSearch.value;
        gearSearchClear.classList.toggle("hidden", !state.gearSearch);
        renderGearPage();
      });
      gearSearchClear.addEventListener("click", () => {
        gearSearch.value = "";
        state.gearSearch = "";
        gearSearchClear.classList.add("hidden");
        renderGearPage();
      });
    }
    document.querySelectorAll("#keys-status-pills .filter-pill").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.keysFilter = btn.dataset.filter;
        renderKeysPage();
      });
    });
    document.querySelectorAll("#keys-category-pills .filter-pill").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.keysCategory = btn.dataset.filter;
        renderKeysPage();
      });
    });
    const keysSearch = $("keys-search");
    const keysSearchClear = $("keys-search-clear");
    if (keysSearch && keysSearchClear) {
      keysSearch.addEventListener("input", () => {
        state.keysSearch = keysSearch.value;
        keysSearchClear.classList.toggle("hidden", !state.keysSearch);
        renderKeysPage();
      });
      keysSearchClear.addEventListener("click", () => {
        keysSearch.value = "";
        state.keysSearch = "";
        keysSearchClear.classList.add("hidden");
        renderKeysPage();
      });
    }

    // Global keyboard shortcuts
    window.addEventListener("keydown", async (e) => {
      if (e.key === "Escape") {
        if (isConfirmModalOpen()) {
          closeConfirmModal(false);
          return;
        }
        closeDropQuickModal();
        closeRenameModal();
        return;
      }
      if (e.key === "Enter" && isConfirmModalOpen()) {
        const tag = (e.target && e.target.tagName) || "";
        if (tag !== "BUTTON" && tag !== "INPUT" && tag !== "TEXTAREA") {
          e.preventDefault();
          closeConfirmModal(true);
        }
      }
      if (e.key === "F5") {
        e.preventDefault();
      }
    });
  }

  async function runDropBuild() {
    const path = ($("drop-path-input") && $("drop-path-input").value.trim()) || "";
    const quantity = state.dropQuantity;
    const covKeys = Array.from(state.dropSelectedCovenants);
    if (!covKeys.length) {
      showToast(t("api.need_covenant"), "error");
      return false;
    }

    setDropBusyUI(true, t("toast.installing"));
    const res = await callApi("apply_drop_mod", path, "covenant", covKeys, "", quantity);
    setDropBusyUI(false);
    if (res) {
      if (res.state) applyState(res.state);
      if (res.ok) {
        state.lastAppliedDropBadge = t("drop.must_qty", { qty: quantity });
        renderOverview();
      }
      showToast(res.message, res.ok ? "ok" : "error");
      return Boolean(res.ok);
    }
    return false;
  }

  /* ── Python Push Hooks ── */
  window.__DS3_ON_STATE__ = function (payload) {
    applyState(payload);
  };
  window.__DS3_ON_TOAST__ = function (msg, kind) {
    showToast(msg, kind || "info");
  };
  window.__DS3_OPEN_TAB__ = function (tab) {
    if (tab === "drop") switchNav("drop");
    else if (tab === "overlay") switchNav("overlay");
    else if (tab === "save") switchNav("save");
    else if (tab === "toolbox") switchNav("overview");
    else if (tab === "guide") switchNav("guide");
    else if (tab === "gear") switchNav("gear");
    else if (tab === "keys") switchNav("keys");
    else if (tab === "settings") switchNav("settings");
    else if (tab === "about") switchNav("about");
    else switchNav("overview");
  };

  /* ── Boot ── */
  async function boot() {
    bindEvents();
    const initial = await callApi("get_state");
    if (initial) {
      applyState(initial);
      if (initial.initial_tab && initial.initial_tab !== "overview") {
        window.__DS3_OPEN_TAB__(initial.initial_tab);
      }
    }
    if (!state.runtimePollTimer) {
      state.runtimePollTimer = window.setInterval(() => {
        refreshRuntimeStatus();
      }, 1500);
    }
  }

  if (window.pywebview && window.pywebview.api) {
    boot();
  } else {
    window.addEventListener("pywebviewready", boot, { once: true });
  }
})();
