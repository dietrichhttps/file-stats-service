async function fetchJson(url, options = {}) {
  const res = await fetch(url, {
    headers: { "Content-Type": "application/json", ...(options.headers || {}) },
    ...options,
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    const detail = data.detail || res.statusText || "Ошибка запроса";
    throw new Error(typeof detail === "string" ? detail : JSON.stringify(detail));
  }
  return data;
}

function setText(id, value) {
  const el = document.getElementById(id);
  if (el) el.textContent = value ?? "—";
}

function renderDownloadStatus(data) {
  const labels = {
    idle: "ожидание",
    running: "скачивание",
    done: "завершено",
    error: "ошибка",
  };
  setText("status-value", labels[data.status] || data.status);
  setText("started-value", data.started_at_nsk || "—");
  setText("progress-value", data.message || "—");

  const err = document.getElementById("error-value");
  if (data.error_message) {
    err.textContent = data.error_message;
    err.classList.remove("hidden");
  } else {
    err.textContent = "";
    err.classList.add("hidden");
  }

  const btn = document.getElementById("start-btn");
  if (btn) btn.disabled = data.status === "running";
}

function initDownloadPage() {
  const btn = document.getElementById("start-btn");
  let timer = null;

  async function refresh() {
    try {
      const data = await fetchJson("/api/download/status");
      renderDownloadStatus(data);
      if (data.status === "running") {
        timer = setTimeout(refresh, 1500);
      }
    } catch (e) {
      setText("progress-value", e.message);
    }
  }

  btn.addEventListener("click", async () => {
    btn.disabled = true;
    try {
      const data = await fetchJson("/api/download/start", { method: "POST" });
      renderDownloadStatus(data);
      clearTimeout(timer);
      timer = setTimeout(refresh, 1000);
    } catch (e) {
      setText("progress-value", e.message);
      btn.disabled = false;
    }
  });

  refresh();
}

function digitHeaders() {
  return Array.from({ length: 10 }, (_, i) => String(i));
}

function initFilesPage() {
  const body = document.getElementById("files-body");
  const pager = document.getElementById("pager");
  const selectPage = document.getElementById("select-page");
  const selectAll = document.getElementById("select-all");
  const calcBtn = document.getElementById("calc-btn");
  const statsPanel = document.getElementById("stats-panel");

  let page = 1;
  let pageSize = window.PAGE_SIZE || 20;
  let totalPages = 1;
  let selected = new Set();
  let selectAllMode = false;

  function syncRowChecks() {
    body.querySelectorAll('input[type="checkbox"][data-name]').forEach((cb) => {
      cb.checked = selectAllMode || selected.has(cb.dataset.name);
    });
    const pageChecks = [...body.querySelectorAll('input[type="checkbox"][data-name]')];
    selectPage.checked =
      pageChecks.length > 0 && pageChecks.every((cb) => cb.checked);
  }

  async function loadPage(p) {
    page = p;
    const data = await fetchJson(`/api/files?page=${page}&page_size=${pageSize}`);
    totalPages = data.total_pages;
    pageSize = data.page_size;

    if (!data.items.length) {
      body.innerHTML = '<tr><td colspan="3">Файлов пока нет. Сначала скачайте каталог.</td></tr>';
    } else {
      body.innerHTML = data.items
        .map(
          (item) => `
        <tr>
          <td><input type="checkbox" data-name="${item.name}" /></td>
          <td><code>${item.name}</code></td>
          <td>${item.downloaded_at_nsk}</td>
        </tr>`
        )
        .join("");
    }

    pager.innerHTML = "";
    const prev = document.createElement("button");
    prev.textContent = "←";
    prev.disabled = page <= 1;
    prev.onclick = () => loadPage(page - 1);
    pager.appendChild(prev);

    for (let i = 1; i <= totalPages; i++) {
      if (totalPages > 9 && Math.abs(i - page) > 2 && i !== 1 && i !== totalPages) {
        if (i === 2 || i === totalPages - 1) {
          const dots = document.createElement("span");
          dots.textContent = "…";
          pager.appendChild(dots);
        }
        continue;
      }
      const b = document.createElement("button");
      b.textContent = String(i);
      if (i === page) b.classList.add("active");
      b.onclick = () => loadPage(i);
      pager.appendChild(b);
    }

    const next = document.createElement("button");
    next.textContent = "→";
    next.disabled = page >= totalPages;
    next.onclick = () => loadPage(page + 1);
    pager.appendChild(next);

    const info = document.createElement("span");
    info.className = "info";
    info.textContent = `Всего: ${data.total}`;
    pager.appendChild(info);

    syncRowChecks();
  }

  body.addEventListener("change", (e) => {
    const t = e.target;
    if (!(t instanceof HTMLInputElement) || !t.dataset.name) return;
    if (selectAllMode) {
      selectAllMode = false;
      selectAll.checked = false;
      selected = new Set(
        [...body.querySelectorAll('input[type="checkbox"][data-name]:checked')].map(
          (cb) => cb.dataset.name
        )
      );
      return;
    }
    if (t.checked) selected.add(t.dataset.name);
    else selected.delete(t.dataset.name);
    syncRowChecks();
  });

  selectPage.addEventListener("change", () => {
    const checks = [...body.querySelectorAll('input[type="checkbox"][data-name]')];
    if (selectPage.checked) {
      checks.forEach((cb) => {
        cb.checked = true;
        selected.add(cb.dataset.name);
      });
      selectAllMode = false;
      selectAll.checked = false;
    } else {
      checks.forEach((cb) => {
        cb.checked = false;
        selected.delete(cb.dataset.name);
      });
    }
  });

  selectAll.addEventListener("change", () => {
    selectAllMode = selectAll.checked;
    if (selectAllMode) {
      selected.clear();
      selectPage.checked = true;
    } else {
      selectPage.checked = false;
    }
    syncRowChecks();
  });

  function renderStats(data) {
    statsPanel.classList.remove("hidden");
    document.getElementById("stats-summary").textContent =
      `Выбрано файлов: ${data.selected_count}`;

    const digits = digitHeaders();
    document.getElementById("total-head").innerHTML =
      digits.map((d) => `<th>${d}</th>`).join("");
    document.getElementById("total-row").innerHTML =
      digits.map((d) => `<td>${data.total.counts[d] || 0}</td>`).join("");

    const tbody = document.getElementById("per-file-body");
    tbody.innerHTML = data.files
      .map((f) => {
        const cells = digits.map((d) => `<td>${f.counts[d] || 0}</td>`).join("");
        return `<tr><td><code>${f.name}</code></td>${cells}</tr>`;
      })
      .join("");
  }

  calcBtn.addEventListener("click", async () => {
    calcBtn.disabled = true;
    try {
      let payload;
      if (selectAllMode) {
        payload = { mode: "all" };
      } else if (selected.size) {
        payload = { mode: "ids", ids: [...selected] };
      } else {
        const pageIds = [...body.querySelectorAll('input[type="checkbox"][data-name]:checked')].map(
          (cb) => cb.dataset.name
        );
        if (!pageIds.length) {
          alert("Выберите хотя бы один файл");
          return;
        }
        payload = { mode: "ids", ids: pageIds };
      }
      const data = await fetchJson("/api/files/stats", {
        method: "POST",
        body: JSON.stringify(payload),
      });
      renderStats(data);
    } catch (e) {
      alert(e.message);
    } finally {
      calcBtn.disabled = false;
    }
  });

  loadPage(1).catch((e) => {
    body.innerHTML = `<tr><td colspan="3">${e.message}</td></tr>`;
  });
}

window.initDownloadPage = initDownloadPage;
window.initFilesPage = initFilesPage;
