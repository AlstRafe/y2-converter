const $ = (id) => document.getElementById(id);
let current = null;   // {url, info}
let polling = null;

const LABELS = { 4320: "8K", 2160: "4K", 1440: "2K", 1080: "Full HD", 720: "HD" };

function showMsg(text, kind = "error") {
  const m = $("msg");
  m.textContent = text;
  m.className = "msg" + (kind === "info" ? " info" : "");
  m.hidden = !text;
}

function fmtDuration(s) {
  if (!s) return "";
  const h = Math.floor(s / 3600), m = Math.floor((s % 3600) / 60), sec = s % 60;
  const pad = (n) => String(n).padStart(2, "0");
  return h ? `${h}:${pad(m)}:${pad(sec)}` : `${m}:${pad(sec)}`;
}

function fmtBytes(n) {
  if (!n) return "";
  const u = ["B", "KB", "MB", "GB"]; let i = 0;
  while (n >= 1024 && i < u.length - 1) { n /= 1024; i++; }
  return `${n.toFixed(i ? 1 : 0)} ${u[i]}`;
}

async function api(path, body) {
  const res = await fetch(path, body ? {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
  } : undefined);
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.detail || `エラー (${res.status})`);
  return data;
}

$("search").addEventListener("submit", async (e) => {
  e.preventDefault();
  const url = $("url").value.trim();
  if (!url) return;
  stopPolling();
  $("result").hidden = true;
  $("go").disabled = true;
  showMsg("動画情報を取得中…", "info");
  try {
    const info = await api("/api/info", { url });
    current = { url, info };
    render(info);
    showMsg("");
  } catch (err) {
    showMsg(err.message);
  } finally {
    $("go").disabled = false;
  }
});

// Paste a link -> start immediately (like most converter sites).
$("url").addEventListener("paste", () => setTimeout(() => $("search").requestSubmit(), 0));

function render(info) {
  $("thumb").src = info.thumbnail || "";
  $("thumb").hidden = !info.thumbnail;
  $("title").textContent = info.title;
  $("meta").textContent = [info.uploader, fmtDuration(info.duration)].filter(Boolean).join(" ・ ");

  const mp3 = $("mp3-table").tBodies[0];
  mp3.innerHTML = "";
  info.mp3_bitrates.forEach((kbps, i) => {
    const tr = mp3.insertRow();
    tr.insertCell().innerHTML = `MP3 ${kbps}kbps` + (i === 0 ? '<span class="badge">最高音質</span>' : "");
    tr.insertCell().textContent = info.duration ? "約 " + fmtBytes(info.duration * kbps * 125) : "";
    tr.insertCell().appendChild(convButton({ format: "mp3", bitrate: kbps }));
  });

  const mp4 = $("mp4-table").tBodies[0];
  mp4.innerHTML = "";
  const heights = info.heights.length ? info.heights : [null];
  heights.forEach((h, i) => {
    const tr = mp4.insertRow();
    const label = h ? `${h}p` + (LABELS[h] ? ` (${LABELS[h]})` : "") : "最高画質";
    tr.insertCell().innerHTML = `MP4 ${label}` + (i === 0 ? '<span class="badge">最高画質</span>' : "");
    tr.insertCell().textContent = "";
    tr.insertCell().appendChild(convButton({ format: "mp4", max_height: h }));
  });

  $("job").hidden = true;
  $("result").hidden = false;
}

function convButton(opts) {
  const b = document.createElement("button");
  b.className = "conv";
  b.textContent = "変換";
  b.onclick = () => startJob(opts);
  return b;
}

document.querySelectorAll(".tab").forEach((t) => t.addEventListener("click", () => {
  document.querySelectorAll(".tab").forEach((x) => x.classList.toggle("active", x === t));
  const mp3 = t.dataset.tab === "mp3";
  $("mp3-table").hidden = !mp3;
  $("mp4-pane").hidden = mp3;
}));

async function startJob(opts) {
  if (!current) return;
  stopPolling();
  setButtons(false);
  $("job").hidden = false;
  $("dl").hidden = true;
  setBar(null);
  $("job-text").textContent = "準備中…";
  try {
    const { job_id } = await api("/api/convert", { url: current.url, compat: $("compat").checked, ...opts });
    polling = setInterval(() => poll(job_id), 800);
  } catch (err) {
    $("job-text").textContent = err.message;
    setButtons(true);
  }
}

async function poll(id) {
  let j;
  try { j = await api(`/api/jobs/${id}`); } catch (err) { $("job-text").textContent = err.message; stopPolling(); setButtons(true); return; }
  if (j.status === "downloading") {
    setBar(j.percent);
    const extra = [j.speed ? fmtBytes(j.speed) + "/s" : "", j.eta != null ? `残り ${j.eta} 秒` : ""].filter(Boolean).join(" ・ ");
    $("job-text").textContent = `ダウンロード中 ${j.percent != null ? j.percent.toFixed(1) + "%" : ""} ${extra}`;
  } else if (j.status === "converting") {
    setBar(null);
    $("job-text").textContent = "ffmpeg で変換・結合中…";
  } else if (j.status === "done") {
    stopPolling(); setButtons(true); setBar(100);
    $("job-text").textContent = `完了: ${j.filename} (${fmtBytes(j.size)})`;
    const a = $("dl");
    a.href = `/api/jobs/${id}/file`;
    a.hidden = false;
  } else if (j.status === "error") {
    stopPolling(); setButtons(true); setBar(0);
    $("job-text").textContent = "エラー: " + j.error;
  }
}

function setBar(pct) {
  const f = $("bar-fill");
  f.classList.toggle("indeterminate", pct == null);
  if (pct != null) f.style.width = pct + "%";
}
function setButtons(enabled) { document.querySelectorAll(".conv").forEach((b) => (b.disabled = !enabled)); }
function stopPolling() { if (polling) clearInterval(polling); polling = null; }
