/* DS3 Achievement Toolbox — WebView2 Frontend Controller (Stitch Layout & Interaction Redesign) */

(function () {
  "use strict";

  const PAGE_SIZE = 5;

  const state = {
    data: null,
    activeNav: "overview",          // overview | toolbox | guide | settings | about
    activeToolTab: "drop",          // drop | overlay
    activeSettingsTab: "save",      // save | prefs

    // Overview state
    ovTab: "done",                  // done | todo
    ovTabInitialized: false,
    ovPage: 1,
    ovSelectedAchId: null,
    lastAppliedDropBadge: "",

    // Quick drop modal state
    quickModalSelectedKey: "concord",

    // Guide page state
    guideFilter: "missing",         // missing | collectible | covenant | all
    guideSearch: "",
    guideSelectedAchId: null,
    guideNgFilter: null,            // null | 0 | 1 | 2
    guideShowCollected: false,

    // Drop studio state
    dropMode: "covenant",           // covenant | all | all-fair
    dropQuantity: 1,
    dropCategoryFilter: "all",      // all | needed | miracle | ring
    dropFocusedKey: "concord",
    dropSelectedCovenants: new Set(),
    dropCovenantsInitialized: false,
    dropBusy: false,

    // Save manager state
    selectedSnapshotId: null,
    renamingSnapshotId: null,
  };

  const $ = (id) => document.getElementById(id);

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
    return new Date().toLocaleTimeString("zh-CN", { hour12: false });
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
      showToast(`操作失败：${err && err.message ? err.message : err}`, "error");
      return null;
    }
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
    const valid = new Set(["overview", "toolbox", "guide", "settings", "about"]);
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

    if (nav === "toolbox" && opts.toolTab) {
      switchToolTab(opts.toolTab);
    }
    if (nav === "settings" && opts.settingsTab) {
      switchSettingsTab(opts.settingsTab);
    }
    if (nav === "guide" && opts.achId) {
      jumpGuideToAchievement(opts.achId);
    }
    if (nav === "toolbox" && state.activeToolTab === "overlay") {
      callApi("refresh_overlay_status").then((res) => {
        if (res) applyState(res);
      });
    }
    if (nav === "settings") {
      callApi("refresh_overlay_status").then((res) => {
        if (res) applyState(res);
      });
    }

    const stage = $("main-stage");
    if (stage) stage.scrollTop = 0;
  }

  function switchToolTab(toolTab) {
    state.activeToolTab = toolTab === "overlay" ? "overlay" : "drop";
    document.querySelectorAll(".subtab-btn[data-tool-tab]").forEach((btn) => {
      btn.classList.toggle("active", btn.dataset.toolTab === state.activeToolTab);
    });
    $("tool-panel-drop").classList.toggle("active", state.activeToolTab === "drop");
    $("tool-panel-overlay").classList.toggle("active", state.activeToolTab === "overlay");

    const isDrop = state.activeToolTab === "drop";
    $("toolbox-page-title").textContent = isDrop ? "道具掉落率修改" : "迷你浮窗与全屏适配";
    $("toolbox-page-subtitle").textContent = isDrop
      ? "按誓约一键生成离线必掉 Mod 包（仅改 Data0.bdt 副本怪物掉落组，不注入进程）。"
      : "零注入纯 Win32 无边框全屏适配，配合右上角穿透迷你 HUD（F8/F9/F10）实时追踪成就。";
    $("toolbox-offline-tag").classList.toggle("hidden", !isDrop);
    $("drop-header-actions").classList.toggle("hidden", !isDrop);

    if (!isDrop) {
      callApi("refresh_overlay_status").then((res) => {
        if (res) applyState(res);
      });
    }
  }

  function switchSettingsTab(settingsTab) {
    state.activeSettingsTab = settingsTab === "prefs" ? "prefs" : "save";
    document.querySelectorAll(".subtab-btn[data-settings-tab]").forEach((btn) => {
      btn.classList.toggle("active", btn.dataset.settingsTab === state.activeSettingsTab);
    });
    $("settings-panel-save").classList.toggle("active", state.activeSettingsTab === "save");
    $("settings-panel-prefs").classList.toggle("active", state.activeSettingsTab === "prefs");

    const isSave = state.activeSettingsTab === "save";
    $("settings-page-title").textContent = isSave ? "存档检测与备份管理" : "悬浮与显示偏好";
    $("settings-page-subtitle").textContent = isSave
      ? "自动扫描存档路径，支持自定义只读分析、一键命名备份与快照对比。"
      : "窗口置顶、透明度、迷你穿透浮窗停靠位置与本机只读数据源诊断。";
    $("save-header-actions").classList.toggle("hidden", !isSave);
  }

  /* ── Apply State From Python ── */
  function applyState(payload) {
    if (!payload) return;
    state.data = payload;

    if (payload.version) {
      $("app-version").textContent = `v${payload.version}`;
      $("about-version").textContent = `版本 v${payload.version} · WebView2 暗黑鎏金界面`;
    }

    if (!state.ovTabInitialized) {
      state.ovTabInitialized = true;
      state.ovTab = payload.stats.unlocked > 0 ? "done" : "todo";
    }

    if (!state.dropCovenantsInitialized && Array.isArray(payload.covenants)) {
      state.dropCovenantsInitialized = true;
      const rec = payload.recommended_covenants || [];
      const keys = rec.length > 0 ? rec : payload.covenants.filter((c) => !c.is_dlc_only).map((c) => c.key);
      state.dropSelectedCovenants = new Set(keys);
      if (rec.length > 0) {
        state.dropFocusedKey = rec[0];
        state.quickModalSelectedKey = rec[0];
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
    renderSaveManager();
    renderSettingsPrefs();
  }

  /* ── Title Bar Save Status Capsule & Snapshot Preview Banner ── */
  function renderTitlebarStatus() {
    const d = state.data;
    if (!d) return;
    const si = d.save_info || {};
    const dot = $("save-status-dot");
    const label = $("save-status-label");
    const previewBar = $("snapshot-preview-bar");

    if (si.preview_snapshot_id) {
      dot.className = "status-dot preview";
      label.textContent = `快照预览: ${si.preview_snapshot_name || si.file_name}`;
      previewBar.classList.remove("hidden");
      $("snapshot-preview-label").textContent = `当前正在只读预览历史快照「${si.preview_snapshot_name || si.file_name}」，成就与物品缺口均基于该副本解析`;
    } else if (si.detected) {
      dot.className = "status-dot";
      label.textContent = `已检测存档: ${si.file_name || "DS30000.sl2"}`;
      previewBar.classList.add("hidden");
    } else {
      dot.className = "status-dot offline";
      label.textContent = "未检测到游戏存档";
      previewBar.classList.add("hidden");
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
      btnText.textContent = "未检测到角色";
    }

    const chars = d.characters || [];
    if (chars.length === 0) {
      dd.innerHTML = `<div class="empty-state" style="padding:14px;">未在 %APPDATA%\\DarkSoulsIII 找到存档</div>`;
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
          showToast("已切换当前只读分析角色", "ok");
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
    $("ov-done-count").textContent = `${unlocked} 项`;
    $("ov-todo-count").textContent = `${remaining} 项`;
    $("ov-tab-done-num").textContent = String(unlocked);
    $("ov-tab-todo-num").textContent = String(remaining);

    if (d.character) {
      $("hero-subtitle").textContent = `全成就 · 一站式指南与辅助工具  ·  ${d.character.name} Lv${d.character.level}（${d.character.ng_label}）`;
    } else {
      $("hero-subtitle").textContent = "全成就 · 一站式指南与辅助工具";
    }

    // Update quick utility badges
    const snaps = (d.save_backup && d.save_backup.snapshots) || [];
    $("ov-save-bk-count").textContent = `${snaps.length} 快照`;
    const activeDropBadge = $("ov-active-drop-badge");
    if (state.lastAppliedDropBadge) {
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
          ? "当前尚未检测到已解锁的 Steam 成就，可切换到「未完成成就」查看攻略。"
          : "恭喜！全部 43 项成就均已达成，传火圆满！"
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
                 <span>已完成</span>
               </span>`
            : `<span class="ach-status-pill todo">
                 <svg viewBox="0 0 16 16" width="11" height="11" fill="none" stroke="currentColor" stroke-width="1.8"><circle cx="8" cy="8" r="4"/></svg>
                 <span>未完成</span>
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
        ? "切换「未完成成就」查看攻略指南 · 点击刷新右侧"
        : "点击条目刷新右侧指南 · 双击查看全量缺口";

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
    $("ov-preview-guide").textContent = ach.guide || ach.hint || "查看完整成就指南以了解详细步骤。";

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
        bullets.push(`还有其余 ${ach.missing.length - 2} 项缺口，点击「查看更多」查看完整清单`);
      }
    } else if (ach.hint && ach.hint !== ach.guide) {
      bullets.push(ach.hint);
    } else if (ach.unlocked) {
      bullets.push("该成就已解锁，无需再为此项停留。");
    }

    bulletsEl.innerHTML = bullets
      .map((b) => `<li><span class="bullet-dot"></span><span class="bullet-text" title="${escapeHtml(b)}">${escapeHtml(b)}</span></li>`)
      .join("");

    const actionsEl = $("ov-preview-actions");
    const isPinned = state.data && state.data.explicit_pinned_id === ach.ach_id;
    const covKeys = ach.missing_covenant_keys || [];
    let btns = `
      <button class="ghost-btn compact-btn" id="ov-pin-btn" type="button">${isPinned ? "★ 已钉选浮窗" : "☆ 钉选到浮窗"}</button>
      <button class="ghost-btn compact-btn" id="ov-open-detail-btn" type="button">查看完整攻略</button>
    `;
    if (covKeys.length > 0) {
      btns += `<button class="gold-outline-btn compact-btn" id="ov-jump-cov-drop" type="button">去刷取誓约道具 →</button>`;
    }
    actionsEl.innerHTML = btns;

    $("ov-pin-btn").addEventListener("click", async () => {
      const res = await callApi("toggle_pin", ach.ach_id);
      if (res) {
        applyState(res);
        showToast(isPinned ? "已取消浮窗钉选" : `已将「${ach.name}」钉选到迷你浮窗`, "ok");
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
    const covs = (d.covenants || []).filter((c) => !c.is_dlc_only);
    if (!covs.some((c) => c.key === state.quickModalSelectedKey) && covs.length) {
      const rec = d.recommended_covenants || [];
      state.quickModalSelectedKey = rec[0] || covs[0].key;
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
    const covs = (d.covenants || []).filter((c) => !c.is_dlc_only);
    const listEl = $("drop-modal-list");
    listEl.innerHTML = covs
      .map((c) => {
        const active = c.key === state.quickModalSelectedKey;
        const needTag = c.needed
          ? `<span class="mini-tag tag-warn">需约 ${c.required_count} 个</span>`
          : `<span class="mini-tag tag-ok">已齐</span>`;
        return `
          <label class="modal-preset-item ${active ? "active" : ""}" data-modal-cov="${escapeHtml(c.key)}">
            <div class="modal-preset-left">
              <input type="radio" name="quick-drop-preset" value="${escapeHtml(c.key)}" ${active ? "checked" : ""} />
              <div class="ach-row-info">
                <div class="ach-row-title-line">
                  <span class="ach-row-name">${escapeHtml(c.covenant_name)} · ${escapeHtml(c.name_zh)}</span>
                  ${needTag}
                </div>
                <div class="ach-row-desc">${escapeHtml(c.summary_hint)}</div>
              </div>
            </div>
            <span class="mini-tag tag-gold">100% 必掉</span>
          </label>
        `;
      })
      .join("");

    listEl.querySelectorAll(".modal-preset-item").forEach((item) => {
      item.addEventListener("click", () => {
        state.quickModalSelectedKey = item.dataset.modalCov;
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
    switchNav("toolbox", { toolTab: "drop" });
    renderDropStudio();
    showToast("已按成就缺口自动勾选对应誓约道具", "ok");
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
    });
    updateDropSummaryMetrics();
  }

  function setDropMode(mode) {
    state.dropMode = mode;
    document.querySelectorAll("#drop-mode-list .mode-seg-btn").forEach((btn) => {
      btn.classList.toggle("active", btn.dataset.mode === mode);
    });
    updateDropSummaryMetrics();
  }

  function updateDropSummaryMetrics() {
    const modeLabelMap = {
      covenant: "100% 必掉",
      all: "全怪必掉 · 誓约优先",
      "all-fair": "全怪必掉 · 保权重",
    };
    const count = state.dropSelectedCovenants.size;
    $("drop-summary-mode").textContent = modeLabelMap[state.dropMode] || "100% 必掉";
    $("drop-summary-qty").textContent = `(单次 x${state.dropQuantity} · 已选 ${count} 项)`;
    $("drop-detail-badge").textContent =
      state.dropMode === "all-fair"
        ? `保留权重 · x${state.dropQuantity}`
        : `100% 必掉 · x${state.dropQuantity}`;
  }

  function renderDropStudio() {
    const d = state.data;
    if (!d) return;

    const covs = d.covenants || [];
    const rec = d.recommended_covenants || [];

    // Summary Strip: Data0 file status
    const rawPath = ($("drop-path-input").value || (d.drop && d.drop.data0_path) || "").trim();
    const fileBox = $("drop-file-icon-box");
    if (rawPath) {
      const parts = rawPath.split(/[\\/]/);
      const shortName = parts.slice(-2).join("\\") || rawPath;
      $("drop-file-summary").textContent = shortName;
      $("drop-file-summary").title = rawPath;
      fileBox.className = "summary-icon-box ok";
    } else {
      $("drop-file-summary").textContent = "未定位 Data0.bdt";
      $("drop-file-summary").title = "";
      fileBox.className = "summary-icon-box warn";
    }

    // Linkage inline hint
    if (rec.length > 0) {
      $("drop-link-summary").textContent = `当前存档有 ${rec.length} 种誓约成就缺口`;
    } else if (d.character) {
      $("drop-link-summary").textContent = "本体全成就誓约奖励已集齐 ✓";
    } else {
      $("drop-link-summary").textContent = "可自由勾选誓约道具打包";
    }

    // Backup badge
    const bk = d.drop ? d.drop.backup : null;
    const badge = $("drop-backup-badge");
    if (bk) {
      badge.textContent = bk.text;
      badge.className = `status-pill ${bk.level || ""}`;
    }

    // Filter tab counters & active state
    $("cov-cnt-all").textContent = String(covs.length);
    $("cov-cnt-needed").textContent = String(rec.length);
    document.querySelectorAll("#drop-filter-tabs .underline-tab").forEach((tab) => {
      tab.classList.toggle("active", tab.dataset.covFilter === state.dropCategoryFilter);
    });

    // Filtered rows
    const filtered = covs.filter((c) => {
      if (state.dropCategoryFilter === "needed") return c.needed;
      if (state.dropCategoryFilter === "miracle") return c.category === "miracle";
      if (state.dropCategoryFilter === "ring") return c.category === "ring";
      return true;
    });

    if (!covs.some((c) => c.key === state.dropFocusedKey) && covs.length) {
      state.dropFocusedKey = covs[0].key;
    }

    const listEl = $("drop-covenant-list");
    if (filtered.length === 0) {
      listEl.innerHTML = `<div class="empty-state">当前分类下没有需要刷取的誓约道具 ✓</div>`;
    } else {
      listEl.innerHTML = filtered
        .map((c) => {
          const checked = state.dropSelectedCovenants.has(c.key);
          const focused = c.key === state.dropFocusedKey;
          const needPill = c.is_dlc_only
            ? `<span class="mini-tag tag-muted">DLC2 可选</span>`
            : c.needed
            ? `<span class="mini-tag tag-warn">需约 ${c.required_count} 个</span>`
            : `<span class="mini-tag tag-ok">已集齐</span>`;
          const ratePill = checked
            ? `<span class="mini-tag tag-gold">100% 必掉</span>`
            : `<span class="mini-tag tag-muted">未勾选</span>`;

          return `
            <div class="preset-row ${focused ? "focused" : ""}" data-cov-key="${escapeHtml(c.key)}" role="button" tabindex="0">
              <div class="preset-row-left">
                <button class="preset-check-btn ${checked ? "checked" : ""}" data-toggle-cov="${escapeHtml(c.key)}" type="button" title="${checked ? "取消勾选" : "勾选加入 Mod 包"}">${checked ? "✓" : ""}</button>
                <div class="preset-icon-wrap"><img src="${escapeHtml(c.icon)}" alt="" /></div>
                <div class="ach-row-info">
                  <div class="ach-row-name">${escapeHtml(c.covenant_name)} · ${escapeHtml(c.name_zh)}</div>
                  <div class="ach-row-desc">${escapeHtml(c.summary_hint)}</div>
                </div>
              </div>
              <div class="preset-row-right">
                ${needPill}
                ${ratePill}
              </div>
            </div>
          `;
        })
        .join("");

      listEl.querySelectorAll(".preset-row").forEach((row) => {
        row.addEventListener("click", (e) => {
          const key = row.dataset.covKey;
          const toggleBtn = e.target.closest("[data-toggle-cov]");
          state.dropFocusedKey = key;
          if (toggleBtn) {
            if (state.dropSelectedCovenants.has(key)) {
              state.dropSelectedCovenants.delete(key);
            } else {
              state.dropSelectedCovenants.add(key);
            }
          }
          renderDropStudio();
        });
      });
    }

    // Right Detail Panel for focused covenant
    const focusedCov = covs.find((c) => c.key === state.dropFocusedKey) || covs[0];
    if (focusedCov) {
      const checked = state.dropSelectedCovenants.has(focusedCov.key);
      $("drop-detail-icon").src = focusedCov.icon;
      $("drop-detail-title").textContent = `${focusedCov.covenant_name} · ${focusedCov.name_zh}`;
      $("drop-detail-subtitle").textContent = focusedCov.badge_text || focusedCov.enemy_hint;
      $("drop-detail-route").textContent = focusedCov.route || focusedCov.enemy_hint;
      const toggleBtn = $("drop-detail-toggle-btn");
      toggleBtn.textContent = checked ? "✓ 已勾选" : "+ 勾选此项";
      toggleBtn.className = checked ? "inline-chip-btn gold" : "inline-chip-btn";
    }

    setDropQuantity(state.dropQuantity);
    setDropMode(state.dropMode);
    setDropBusyUI(state.dropBusy);
  }

  function setDropBusyUI(busy, hintText) {
    state.dropBusy = busy;
    $("drop-busy-hint").textContent = hintText || (busy ? "处理中，请稍候…" : "就绪");
    ["btn-drop-inspect", "btn-drop-generate", "btn-drop-install", "btn-drop-restore"].forEach((id) => {
      const btn = $(id);
      if (btn) btn.disabled = busy;
    });
  }

  function appendDropLog(text, replace = false) {
    const el = $("drop-log");
    if (!el) return;
    const stamped = `[${nowStamp()}] ${text}`;
    el.textContent = replace ? stamped : `${el.textContent}\n${stamped}`;
    el.scrollTop = el.scrollHeight;
  }

  /* ── Page 2B: Overlay Panel ── */
  function renderOverlayPanel() {
    const d = state.data;
    if (!d || !d.overlay) return;
    const ov = d.overlay;

    const badge = $("ovl-win-badge");
    badge.textContent = ov.status_short;
    badge.className = `status-pill ${ov.status_level}`;

    $("ovl-diag-box").innerHTML = `
      <div><strong>窗口状态：</strong>${escapeHtml(ov.status_text)}</div>
      <div style="margin-top:4px; color:var(--text-sub);">${escapeHtml(ov.config_line)}</div>
    `;

    const prefs = d.prefs;
    $("ovl-pref-summary").innerHTML = `
      <div>窗口置顶：<strong>${prefs.topmost ? "开启（悬浮在游戏上方）" : "关闭（普通桌面窗口）"}</strong></div>
      <div>当前透明度：<strong>${Math.round(prefs.alpha * 100)}%</strong> &nbsp;·&nbsp; 停靠位置：<strong>${prefs.dock_side === "right" ? "屏幕右侧" : "屏幕左侧"}</strong></div>
      <div>迷你浮窗状态：<strong>${prefs.mini_click_through ? "穿透锁定 (F9 可解锁)" : "已解锁可拖动"}</strong></div>
    `;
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
      listEl.innerHTML = `<div class="empty-state">当前筛选条件下没有匹配的成就。</div>`;
    } else {
      listEl.innerHTML = items
        .map((a) => {
          const active = a.ach_id === state.guideSelectedAchId;
          const pinned = d.explicit_pinned_id === a.ach_id;
          const sub =
            a.total_count > 0
              ? `${a.owned_count}/${a.total_count} · ${a.unlocked ? "已完成" : `缺 ${a.missing.length} 项`}`
              : a.unlocked
              ? "Steam 已解锁"
              : "未解锁";
          return `
            <div class="guide-list-item ${active ? "active" : ""}" data-guide-ach="${escapeHtml(a.ach_id)}">
              <img class="guide-list-icon" src="${escapeHtml(a.icon)}" alt="" />
              <div class="guide-list-meta">
                <div class="guide-list-name">${pinned ? "★ " : ""}${escapeHtml(a.name)}</div>
                <div class="guide-list-sub">${escapeHtml(sub)}</div>
              </div>
              <span class="mini-tag ${a.unlocked ? "tag-ok" : "tag-gold"}">${a.unlocked ? "完成" : "待做"}</span>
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

  function renderGuideDetail() {
    const d = state.data;
    const pane = $("guide-detail-pane");
    const ach = d && state.guideSelectedAchId ? d.achievements.find((a) => a.ach_id === state.guideSelectedAchId) : null;

    if (!ach) {
      pane.innerHTML = `<div class="empty-state">请从左侧选择一项成就查看详细攻略与收集缺口。</div>`;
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
        { val: null, label: "全部周目" },
        { val: 0, label: "一周目" },
        { val: 1, label: "二周目" },
        { val: 2, label: "三周目" },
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
                    ${m.covenant_name ? `<span class="mini-tag tag-warn">誓约 · ${escapeHtml(m.covenant_name)}</span>` : ""}
                  </div>
                </div>
                <div class="collectible-how">${escapeHtml(m.how)}</div>
              </div>
            `
              )
              .join("")
          : `<div class="empty-state" style="padding:18px;">当前筛选下没有缺失项目 ✓</div>`;

      const ownedHtml = ownedList
        .map(
          (m) => `
          <div class="collectible-card owned">
            <div class="collectible-top">
              <span class="collectible-name">✓ ${escapeHtml(m.name)} <span class="muted-text">${escapeHtml(m.name_en)}</span></span>
              <span class="mini-tag tag-ok">已拥有</span>
            </div>
          </div>
        `
        )
        .join("");

      itemsSection = `
        <div class="ng-toolbar">
          <div class="filter-pills" id="guide-ng-pills">${ngBtns}</div>
          <button class="ghost-btn compact-btn" id="guide-toggle-owned" type="button">
            ${state.guideShowCollected ? "隐藏已收集" : `显示已收集 (${(ach.owned || []).length})`}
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
          <button class="ghost-btn compact-btn" id="detail-pin-btn" type="button">${isPinned ? "★ 已钉选浮窗" : "☆ 钉选到浮窗"}</button>
          ${
            covKeys.length > 0
              ? `<button class="gold-solid-btn compact-btn" id="detail-cov-drop-btn" type="button">去掉落助手刷取誓约 →</button>`
              : ""
          }
        </div>
      </div>

      ${
        ach.total_count > 0
          ? `<div style="margin-top:12px;">
               <div style="display:flex; justify-content:space-between; font-size:12px; color:var(--text-sub); margin-bottom:5px;">
                 <span>收集进度</span>
                 <span>${ach.owned_count} / ${ach.total_count} (${pct}%)</span>
               </div>
               <div class="gold-progress-track"><div class="gold-progress-fill" style="width:${pct}%;"></div></div>
             </div>`
          : ""
      }

      <div class="detail-guide-card">
        <strong style="color:var(--gold-bright);">攻略与要点：</strong>${escapeHtml(ach.guide)}
        ${ach.hint && ach.hint !== ach.guide ? `<div style="margin-top:6px; color:var(--text-sub);">${escapeHtml(ach.hint)}</div>` : ""}
      </div>

      ${itemsSection}
    `;

    $("detail-pin-btn").addEventListener("click", async () => {
      const res = await callApi("toggle_pin", ach.ach_id);
      if (res) {
        applyState(res);
        showToast(isPinned ? "已取消浮窗钉选" : `已将「${ach.name}」钉选到迷你浮窗`, "ok");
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
    if (si.preview_snapshot_id) {
      iconBox.className = "summary-icon-box gold";
      $("save-detect-title").textContent = `正在只读预览历史快照：${si.preview_snapshot_name || si.file_name}`;
      fileBadge.textContent = "只读快照";
      fileBadge.className = "status-pill warn";
    } else if (si.detected) {
      iconBox.className = "summary-icon-box ok";
      $("save-detect-title").textContent = si.is_custom_path ? "已加载自定义游戏存档（只读）" : "已检测到有效游戏存档";
      fileBadge.textContent = si.file_name || "DS30000.sl2";
      fileBadge.className = "status-pill ok";
    } else {
      iconBox.className = "summary-icon-box warn";
      $("save-detect-title").textContent = "未自动检测到 Dark Souls III 存档";
      fileBadge.textContent = "未找到";
      fileBadge.className = "status-pill warn";
    }

    if (si.detected && d.character) {
      $("save-detect-sub").textContent =
        `角色：${d.character.name} (Lv.${d.character.level} · ${d.character.ng_label}) · 文件大小 ${si.size_mb} MB · 最后写入 ${si.mtime_str || "未知"}`;
    } else if (si.detected) {
      $("save-detect-sub").textContent = `文件大小 ${si.size_mb} MB · 最后写入 ${si.mtime_str || "未知"} · 未读取到有效角色槽位`;
    } else {
      $("save-detect-sub").textContent = "请启动游戏保存进度，或点击下方「浏览」手动选择 DS30000.sl2 文件";
    }

    $("save-steam-id-label").textContent = si.steam_folder_id ? `目录 ID: ${si.steam_folder_id}` : "Steam ID: --";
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
      listEl.innerHTML = `<div class="empty-state">暂无本地存档快照。点击右上角「+ 一键备份当前存档」或在上方输入备注创建首份只读快照。</div>`;
    } else {
      listEl.innerHTML = snaps
        .map((s) => {
          const selected = s.snapshot_id === state.selectedSnapshotId;
          const isPreviewing = si.preview_snapshot_id === s.snapshot_id;
          const charMeta = s.character_name
            ? `${s.character_name} Lv.${s.character_level}`
            : "只读副本";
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
                    ${isPreviewing ? `<span class="mini-tag tag-gold">预览中</span>` : ""}
                    ${s.is_auto ? `<span class="mini-tag tag-ok">自动</span>` : ""}
                  </div>
                  <div class="backup-meta-mono">${escapeHtml(s.created_at)} · ${formatSize(s.size_bytes, s.size_mb)} · ${escapeHtml(charMeta)} · 成就 ${s.unlocked_count}/${s.total_count}</div>
                </div>
              </div>
              <div class="backup-row-actions">
                <button class="inline-chip-btn" data-snap-rename="${escapeHtml(s.snapshot_id)}" type="button">重命名</button>
                <button class="inline-chip-btn gold" data-snap-reveal="${escapeHtml(s.snapshot_id)}" type="button">定位文件</button>
              </div>
            </div>
          `;
        })
        .join("");

      listEl.querySelectorAll(".backup-row").forEach((row) => {
        row.addEventListener("click", async (e) => {
          const snapId = row.dataset.snapId;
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
    const btnPreview = $("btn-preview-selected-bk");
    const btnDelete = $("btn-delete-selected-bk");

    if (selectedSnap) {
      $("detail-bk-name").textContent = selectedSnap.name;
      const charPart = selectedSnap.character_name
        ? `${selectedSnap.character_name} Lv.${selectedSnap.character_level}${selectedSnap.ng_label ? ` (${selectedSnap.ng_label})` : ""}`
        : "存档副本";
      $("detail-bk-meta").textContent =
        `${selectedSnap.created_at} · 成就进度 ${selectedSnap.unlocked_count} / ${selectedSnap.total_count} · ${charPart}`;
      hashEl.textContent = selectedSnap.sha256 ? `SHA-256: ${selectedSnap.sha256.slice(0, 16)}… · ${formatSize(selectedSnap.size_bytes, selectedSnap.size_mb)}` : "";
      hashEl.classList.toggle("hidden", !selectedSnap.sha256);
      autoTag.classList.toggle("hidden", !selectedSnap.is_auto);

      btnReveal.disabled = false;
      btnPreview.disabled = false;
      btnDelete.disabled = false;
      btnPreview.textContent =
        si.preview_snapshot_id === selectedSnap.snapshot_id ? "退出只读预览" : "只读分析此快照";
    } else {
      $("detail-bk-name").textContent = "尚未创建本地快照";
      $("detail-bk-meta").textContent = "点击上方「+ 一键备份当前存档」即可留存只读副本";
      hashEl.classList.add("hidden");
      autoTag.classList.add("hidden");
      btnReveal.disabled = true;
      btnPreview.disabled = true;
      btnDelete.disabled = true;
      btnPreview.textContent = "只读分析此快照";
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

  /* ── Page 4B: Settings Preferences & Diagnostics ── */
  function renderSettingsPrefs() {
    const d = state.data;
    if (!d) return;

    const topBtn = $("set-topmost-btn");
    topBtn.textContent = d.prefs.topmost ? "开启" : "关闭";
    topBtn.classList.toggle("on", !!d.prefs.topmost);

    $("set-alpha-btn").textContent = `${Math.round(d.prefs.alpha * 100)}%`;
    $("set-dock-btn").textContent = d.prefs.dock_side === "right" ? "屏幕右侧" : "屏幕左侧";

    const rows = [
      ["存档文件（只读）", d.paths.save_path || "未自动检测到 DS30000.sl2"],
      ["Steam 成就缓存（只读）", d.paths.steam_stats_path || (d.steam_error || "未检测到 Steam 成就缓存")],
      ["Data0.bdt 检测路径", (d.drop && d.drop.data0_path) || "未自动检测到游戏目录"],
      ["本地存档备份目录", (d.save_backup && d.save_backup.backup_dir) || ""],
      ["Mod 输出目录", d.paths.output_dir || ""],
    ];

    $("settings-diag-list").innerHTML = rows
      .map(
        ([k, v]) => `
        <div class="kv-row">
          <span class="kv-key">${escapeHtml(k)}</span>
          <span class="kv-val">${escapeHtml(v)}</span>
        </div>
      `
      )
      .join("");
  }

  /* ── Helper: Check game running warning if policy enabled ── */
  function checkGameRunningGuard(actionLabel) {
    const d = state.data;
    const lockEnabled = d && d.save_backup ? d.save_backup.lock_while_game_running : true;
    const running = d && d.overlay ? d.overlay.game_running : false;
    if (lockEnabled && running) {
      return window.confirm(
        `检测到《黑暗之魂 3》正在运行中。\n\n为避免文件占用或进度不同步，建议在营火保存并退出至标题画面后再执行「${actionLabel}」。\n是否仍要继续？`
      );
    }
    return true;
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

    $("btn-goto-save-mgr").addEventListener("click", () => switchNav("settings", { settingsTab: "save" }));
    $("btn-refresh").addEventListener("click", async () => {
      const res = await callApi("refresh", true);
      if (res) {
        applyState(res);
        showToast("已刷新存档与 Steam 成就缓存", "ok");
      }
    });
    $("btn-mini-hud").addEventListener("click", () => callApi("switch_to_mini"));
    $("btn-exit-snapshot-preview").addEventListener("click", async () => {
      const res = await callApi("exit_snapshot_preview");
      if (res && res.state) {
        applyState(res.state);
        showToast("已恢复分析实时游戏存档", "ok");
      }
    });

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
    $("ov-tools-more").addEventListener("click", () => switchNav("toolbox", { toolTab: "drop" }));
    $("quick-open-drop-modal").addEventListener("click", openDropQuickModal);
    $("quick-open-save-mgr").addEventListener("click", () => switchNav("settings", { settingsTab: "save" }));
    $("quick-open-overlay").addEventListener("click", () => switchNav("toolbox", { toolTab: "overlay" }));

    // Quick drop modal events
    $("btn-close-drop-modal").addEventListener("click", closeDropQuickModal);
    $("btn-cancel-drop-modal").addEventListener("click", closeDropQuickModal);
    $("drop-quick-modal").addEventListener("click", (e) => {
      if (e.target === $("drop-quick-modal")) closeDropQuickModal();
    });
    $("btn-drop-modal-full").addEventListener("click", () => {
      const k = state.quickModalSelectedKey;
      closeDropQuickModal();
      openDropWithCovenants([k]);
    });
    $("btn-apply-drop-modal").addEventListener("click", async () => {
      const key = state.quickModalSelectedKey;
      const cov = (state.data && state.data.covenants || []).find((c) => c.key === key);
      closeDropQuickModal();
      state.dropSelectedCovenants = new Set([key]);
      state.dropFocusedKey = key;
      state.dropMode = "covenant";
      renderDropStudio();
      const ok = await runDropBuild(false);
      if (ok && cov) {
        state.lastAppliedDropBadge = `${cov.covenant_name} · 100%`;
        renderOverview();
      }
    });

    // Toolbox subtabs
    $("tool-tab-drop").addEventListener("click", () => switchToolTab("drop"));
    $("tool-tab-overlay").addEventListener("click", () => switchToolTab("overlay"));

    // Drop studio category tabs
    document.querySelectorAll("#drop-filter-tabs .underline-tab").forEach((tab) => {
      tab.addEventListener("click", () => {
        state.dropCategoryFilter = tab.dataset.covFilter;
        renderDropStudio();
      });
    });

    // Drop studio segmented quantity & mode controls
    document.querySelectorAll("#drop-qty-segments .seg-btn").forEach((btn) => {
      btn.addEventListener("click", () => setDropQuantity(Number(btn.dataset.qty)));
    });
    $("drop-quantity").addEventListener("change", () => {
      setDropQuantity(Number($("drop-quantity").value));
    });
    document.querySelectorAll("#drop-mode-list .mode-seg-btn").forEach((btn) => {
      btn.addEventListener("click", () => setDropMode(btn.dataset.mode));
    });
    $("drop-detail-toggle-btn").addEventListener("click", () => {
      const key = state.dropFocusedKey;
      if (!key) return;
      if (state.dropSelectedCovenants.has(key)) state.dropSelectedCovenants.delete(key);
      else state.dropSelectedCovenants.add(key);
      renderDropStudio();
    });

    $("drop-auto-select").addEventListener("click", () => {
      const rec = (state.data && state.data.recommended_covenants) || [];
      if (rec.length === 0) {
        showToast("当前角色没有未完成的誓约成就缺口", "info");
        return;
      }
      state.dropSelectedCovenants = new Set(rec);
      state.dropFocusedKey = rec[0];
      renderDropStudio();
      showToast(`已按成就缺口勾选 ${rec.length} 种誓约道具`, "ok");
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
        appendDropLog(`已选择参数文件：${res.path}`);
      }
    });

    $("drop-scan-btn").addEventListener("click", async () => {
      const res = await callApi("scan_data0");
      if (res && res.path) {
        $("drop-path-input").value = res.path;
        if (res.state) applyState(res.state);
        appendDropLog(`已自动定位：${res.path}`);
        showToast(`已定位到：${res.path}`, "ok");
      } else {
        showToast("未自动找到 Data0.bdt，请手动点击「浏览」选择", "error");
      }
    });

    $("drop-path-input").addEventListener("input", () => renderDropStudio());

    $("btn-drop-inspect").addEventListener("click", async () => {
      const path = $("drop-path-input").value.trim();
      setDropBusyUI(true, "正在只读解析 Data0.bdt…");
      appendDropLog("正在只读检查 ItemLotParam 掉率表，请稍候…", true);
      const res = await callApi("inspect_data0", path);
      setDropBusyUI(false);
      if (res) {
        appendDropLog(res.report || res.message, true);
        showToast(res.message, res.ok ? "ok" : "error");
      }
    });

    $("btn-drop-generate").addEventListener("click", async () => {
      await runDropBuild(false);
    });

    $("btn-drop-install").addEventListener("click", async () => {
      if (!checkGameRunningGuard("替换安装 Data0.bdt")) return;
      const ok = window.confirm(
        "确认要自动备份原版 Data0.bdt 并替换到游戏目录吗？\n\n挂着修改后的 Data0.bdt 请务必全程离线，联机前点击「还原原版 Data0.bdt」。"
      );
      if (!ok) return;
      await runDropBuild(true);
    });

    $("btn-drop-restore").addEventListener("click", async () => {
      if (!checkGameRunningGuard("还原原版 Data0.bdt")) return;
      const ok = window.confirm("确定要从备份还原原版 Data0.bdt 吗？");
      if (!ok) return;
      const path = $("drop-path-input").value.trim();
      setDropBusyUI(true, "正在还原原版 Data0.bdt…");
      const res = await callApi("restore_drop_mod", path);
      setDropBusyUI(false);
      if (res) {
        appendDropLog(res.log || res.message, true);
        if (res.state) applyState(res.state);
        if (res.ok) {
          state.lastAppliedDropBadge = "";
          renderOverview();
        }
        showToast(res.message, res.ok ? "ok" : "error");
      }
    });

    $("btn-drop-open-out").addEventListener("click", () => callApi("open_output_dir"));

    // Overlay panel controls
    $("btn-ovl-xml").addEventListener("click", async () => {
      const res = await callApi("write_borderless_xml");
      if (res) {
        if (res.state) applyState(res.state);
        showToast(res.message, res.ok ? "ok" : "error");
      }
    });
    $("btn-ovl-toggle").addEventListener("click", async () => {
      const res = await callApi("toggle_ds3_borderless");
      if (res) {
        if (res.state) applyState(res.state);
        showToast(res.message, res.ok ? "ok" : "info");
      }
    });
    $("btn-ovl-refresh").addEventListener("click", async () => {
      const res = await callApi("refresh_overlay_status");
      if (res) {
        applyState(res);
        showToast("已刷新游戏窗口状态", "ok");
      }
    });
    $("btn-ovl-mini").addEventListener("click", () => callApi("switch_to_mini"));

    // Settings subtabs
    $("settings-tab-save").addEventListener("click", () => switchSettingsTab("save"));
    $("settings-tab-prefs").addEventListener("click", () => switchSettingsTab("prefs"));

    // Save manager events (Screen 3_2)
    $("btn-scan-save-path").addEventListener("click", async () => {
      const res = await callApi("reset_save_path");
      if (res) {
        if (res.state) applyState(res.state);
        showToast(res.message || "已重新自动扫描存档", res.ok ? "ok" : "error");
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

    $("btn-quick-backup").addEventListener("click", () => {
      handleCreateBackup($("input-backup-name").value.trim());
    });
    $("btn-create-named-backup").addEventListener("click", () => {
      handleCreateBackup($("input-backup-name").value.trim());
    });
    $("input-backup-name").addEventListener("keydown", (e) => {
      if (e.key === "Enter") {
        e.preventDefault();
        handleCreateBackup($("input-backup-name").value.trim());
      }
    });

    $("btn-reveal-selected-bk").addEventListener("click", async () => {
      if (!state.selectedSnapshotId) return;
      const res = await callApi("reveal_snapshot", state.selectedSnapshotId);
      if (res && res.message) showToast(res.message, res.ok ? "ok" : "error");
    });

    $("btn-preview-selected-bk").addEventListener("click", async () => {
      if (!state.selectedSnapshotId) return;
      const si = (state.data && state.data.save_info) || {};
      if (si.preview_snapshot_id === state.selectedSnapshotId) {
        const res = await callApi("exit_snapshot_preview");
        if (res && res.state) {
          applyState(res.state);
          showToast("已恢复分析实时游戏存档", "ok");
        }
        return;
      }
      const res = await callApi("preview_snapshot", state.selectedSnapshotId);
      if (res) {
        if (res.state) applyState(res.state);
        showToast(res.message, res.ok ? "ok" : "error");
      }
    });

    $("btn-delete-selected-bk").addEventListener("click", async () => {
      if (!state.selectedSnapshotId) return;
      const ok = window.confirm("确定要删除这份本地备份快照吗？（不会影响你的游戏原存档）");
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
        showToast("备份名称不能为空", "error");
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

    // Display prefs toggles
    const toggleTopmost = async () => {
      const res = await callApi("toggle_topmost");
      if (res) applyState(res);
    };
    const cycleAlpha = async () => {
      const res = await callApi("cycle_alpha");
      if (res) applyState(res);
    };
    const toggleDock = async () => {
      const res = await callApi("toggle_dock");
      if (res) applyState(res);
    };

    $("ovl-toggle-topmost").addEventListener("click", toggleTopmost);
    $("ovl-cycle-alpha").addEventListener("click", cycleAlpha);
    $("ovl-toggle-dock").addEventListener("click", toggleDock);
    $("set-topmost-btn").addEventListener("click", toggleTopmost);
    $("set-alpha-btn").addEventListener("click", cycleAlpha);
    $("set-dock-btn").addEventListener("click", toggleDock);
    $("set-refresh-btn").addEventListener("click", async () => {
      const res = await callApi("refresh", true);
      if (res) {
        applyState(res);
        showToast("已完成只读扫描", "ok");
      }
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

    // Global keyboard shortcuts
    window.addEventListener("keydown", async (e) => {
      if (e.key === "Escape") {
        closeDropQuickModal();
        closeRenameModal();
        return;
      }
      if (e.key === "F5") {
        e.preventDefault();
        const res = await callApi("refresh", true);
        if (res) {
          applyState(res);
          showToast("已刷新存档与成就状态", "ok");
        }
      }
    });
  }

  async function runDropBuild(install) {
    const path = $("drop-path-input").value.trim();
    const quantity = state.dropQuantity;
    const extraGoods = $("drop-extra-goods").value.trim();
    const covKeys = Array.from(state.dropSelectedCovenants);

    setDropBusyUI(true, install ? "正在备份并安装到游戏目录…" : "正在生成离线 Mod 包…");
    appendDropLog(install ? "正在备份原版 Data0.bdt 并生成修改包…" : "正在解析并生成 Mod Engine 外挂包…", true);

    const method = install ? "install_drop_mod" : "generate_drop_mod";
    const res = await callApi(method, path, state.dropMode, covKeys, extraGoods, quantity);
    setDropBusyUI(false);
    if (res) {
      appendDropLog(res.log || res.message, true);
      if (res.state) applyState(res.state);
      if (res.ok) {
        state.lastAppliedDropBadge =
          state.dropMode === "all-fair" ? `保权重 · x${quantity}` : `100% 必掉 · x${quantity}`;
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
    if (tab === "drop") switchNav("toolbox", { toolTab: "drop" });
    else if (tab === "overlay") switchNav("toolbox", { toolTab: "overlay" });
    else if (tab === "guide") switchNav("guide");
    else if (tab === "settings" || tab === "save") switchNav("settings", { settingsTab: "save" });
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
  }

  if (window.pywebview && window.pywebview.api) {
    boot();
  } else {
    window.addEventListener("pywebviewready", boot, { once: true });
  }
})();
