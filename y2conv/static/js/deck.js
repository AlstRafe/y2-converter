// 変換のページ（index.html）: 手元のファイル（local.js、ブラウザーの中だけで変換）と YouTube のリンク（サーバーか
// PC アプリの API）を、同じラベルと窓で扱う。
//   ファイルかリンクを入れる → 曲名とジャケットを直す → 窓で始めと終わりを決める → 使いみちを選んで変換する
// 文はページの言語でサーバーが渡す（#words）。公開サイト（data-mode="guide"）のリンクは PC アプリへ案内するだけ。
// この端末に残すもの（localStorage）: 最後に選んだ使いみちと音質・画質（y2.choice、診断の結果も書く）、最近作った
// ファイル（y2.made、サーバーから消えるまで）、何をいつ作ったか（y2.did、診断の課題の印）。PC アプリだけのもの（一覧・まとめて・見回り）は pc.js。
(() => {
  "use strict";
  const tool = document.getElementById("tool");
  if (!tool) return;
  const words = JSON.parse(document.getElementById("words").textContent);
  const $ = (id) => document.getElementById(id);
  const { clock } = window.Tape;
  const CHOICE = "y2.choice";
  const MADE = "y2.made";
  const guide = tool.dataset.mode === "guide";
  const pc = tool.dataset.mode === "pc";
  const choose = $("choose");
  const player = $("player");
  const RING = 30;

  let side = tool.dataset.side;
  let link = null; // 読み込んだ YouTube の動画
  const files = []; // 選んだファイル（順）
  let picked = 0;
  let round = 0; // リンクの変換を追う回（別の動画にしたら前の回は捨てる）
  let busy = null; // 動いているファイルの変換（やめるため）
  let shape = 0; // 音の形を読む回

  const current = () => (side === "file" ? files[picked] : link);

  // --- 小さな道具 -------------------------------------------------------------

  function say(key, values) {
    let text = words[key] || words.other || "";
    for (const [name, value] of Object.entries(values || {})) text = text.replace(`{${name}}`, value);
    return text;
  }

  function show(message, kind) {
    const state = $("state");
    state.textContent = message || "";
    state.className = "state" + (kind ? " " + kind : "");
    state.hidden = !message;
  }

  function size(bytes) {
    if (bytes == null) return "";
    const units = ["B", "KB", "MB", "GB"];
    let i = 0;
    while (bytes >= 1024 && i < units.length - 1) {
      bytes /= 1024;
      i++;
    }
    return `${i ? bytes.toFixed(bytes < 10 ? 1 : 0) : Math.round(bytes)} ${units[i]}`;
  }

  /** "1:02:03"・"2:03.5"・"123" → 秒。空は null、読めなければ NaN。 */
  function seconds(text) {
    text = (text || "").trim();
    if (!text) return null;
    if (!/^\d+(:\d{1,2}){0,2}(\.\d+)?$/.test(text)) return NaN;
    return text.split(":").reduce((total, part) => total * 60 + Number(part), 0);
  }

  function kept(key) {
    try {
      return JSON.parse(localStorage.getItem(key) || "null");
    } catch {
      return null;
    }
  }

  function keep(key, value) {
    try {
      localStorage.setItem(key, JSON.stringify(value));
    } catch {
      // 保存できない（プライベートモードなど）: 覚えないだけ
    }
  }

  /** 答えの JSON。失敗は {error, message} を投げる。 */
  const answer = (response) =>
    response
      .json()
      .catch(() => ({ error: "offline" }))
      .then((data) => {
        if (!response.ok) throw data;
        return data;
      });
  const post = (url, body) =>
    fetch(url, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    }).then(answer);

  function fail(error) {
    show(error?.message && error.error ? error.message : say(error?.error || error?.code || "offline"), "error");
  }

  /** 何をいつ作ったか（この端末だけ。診断の課題に、終えた印を付けるため）。 */
  const noted = (...what) =>
    keep("y2.did", { ...kept("y2.did"), ...Object.fromEntries(what.filter(Boolean).map((key) => [key, Date.now()])) });

  // --- 使いみち ---------------------------------------------------------------

  const use = () => choose.elements.use.value;
  const reads = (name) => ["mp3", "voice", "ring", "wav"].includes(name);

  /** 前に選んだもの（診断の結果も）。住所の ?use= が先。 */
  function remember() {
    const asked = new URLSearchParams(location.search).get("use");
    const choice = kept(CHOICE) || {};
    // 前の形（format と compat）も読む
    const name = asked || choice.use || (choice.compat ? "tv" : choice.format) || "mp3";
    pick("use", name);
    pick("bitrate", String(choice.bitrate || 320));
    if (choice.height) pick("height", choice.height);
  }

  function pick(name, value) {
    const found = choose.querySelector(`input[name=${name}][value="${CSS.escape(value)}"]`);
    if (found && !found.disabled) found.checked = true;
    return !!found;
  }

  /** できる大きさの目安。 */
  function about(name, item) {
    const [start, end] = item.range;
    const how = { use: name, bitrate: Number(choose.elements.bitrate.value), start, end };
    if (name === "ring") how.end = Math.min(end, start + RING);
    if (item.source) return window.Local.size(item.source, how);
    const { info } = item;
    const span = how.end - how.start;
    const part = info.duration ? Math.min(1, span / info.duration) : 1;
    if (name === "m4a") return info.audio_bytes * part;
    if (name === "tv") return (info.sizes?.[(info.heights || []).find((h) => h <= 1080)] || 0) * part;
    if (name === "mp4") {
      const height = choose.querySelector("input[name=height]:checked")?.dataset.height;
      return (info.sizes?.[height] || 0) * part;
    }
    return span * { mp3: how.bitrate, voice: 64, ring: 192 }[name] * 125;
  }

  /** 選んだものと、いま入っているものに合わせて、行・欄・大きさを直す。 */
  function sync() {
    const item = current();
    for (const row of choose.querySelectorAll(".use")) {
      const radio = row.querySelector("input");
      const name = radio.value;
      const here = row.dataset.sides.includes(side);
      const no = item?.no?.[name];
      row.hidden = !here || no === "no_picture";
      radio.disabled = row.hidden || !!no;
      row.classList.toggle("off", !!no);
      const bytes = item && !radio.disabled ? about(name, item) : 0;
      row.querySelector(".much").textContent = no ? say(no) : bytes ? size(bytes) : "";
    }
    if (choose.querySelector("input[name=use]:checked:disabled"))
      choose.querySelector("input[name=use]:not(:disabled)").checked = true;
    for (const box of choose.querySelectorAll(".option"))
      box.hidden = box.dataset.use !== use() || (box.dataset.sides || side) !== side;
    for (const radio of choose.querySelectorAll("input[name=height]")) {
      const bytes = item?.info?.sizes?.[radio.dataset.height] || 0;
      const part = item?.info?.duration ? (item.range[1] - item.range[0]) / item.info.duration : 1;
      radio.nextElementSibling.lastChild.textContent = bytes ? size(bytes * part) : "";
    }
    $("adjust").hidden = !reads(use());
    const level = item?.source && reads(use()) ? window.Local.loudness(item.source, ...item.range) : null;
    $("level-note").textContent = level === null ? "" : say("level_now", { n: level.toFixed(1) });
    const button = $("convert");
    const all = side === "file" ? files.filter((f) => f.source).length : 0;
    button.disabled = !item || !!item.blocked || !!busy || (side === "file" && !item.source);
    button.textContent = all > 1 ? say("convert_n", { n: all }) : say("convert");
  }

  /** 使いみちが変わった: 着信は 30 秒と音量・フェード、声は音量をそろえる、をはじめの選択にする。 */
  function changed() {
    const name = use();
    choose.elements.level.checked = name === "ring" || name === "voice";
    choose.elements.fade.checked = name === "ring";
    const item = current();
    if (item) {
      if (name === "ring" && item.range[1] - item.range[0] > RING) {
        item.before = item.range;
        setRange([item.range[0], item.range[0] + RING]);
      } else if (name !== "ring" && item.before) {
        setRange(item.before);
        item.before = null;
      }
    }
    sync();
  }

  // --- 窓と範囲 ---------------------------------------------------------------

  const tape = window.Tape($("tape"), {
    onRange(start, end) {
      const item = current();
      item.range = [start, end];
      item.before = null;
      written();
      sync();
    },
    onSeek(time) {
      if (side !== "file" || player.error || !player.src) return;
      player.currentTime = time;
      listen(true, time);
    },
  });

  function setRange(range) {
    current().range = range;
    tape.range(...range);
    written();
  }

  /** 始めと終わりの欄を、いまの範囲で書く。 */
  function written() {
    const item = current();
    if (!item) return;
    const [start, end] = item.range;
    $("cut-start").value = clock(start, true);
    $("cut-end").value = clock(end, true);
    const cut = start > 0.05 || end < item.duration - 0.05;
    $("cut-note").textContent = cut ? say("range_note", { length: clock(end - start, true) }) : "";
    $("cut-note").classList.remove("error");
    $("full").hidden = !cut;
  }

  /** 欄に入れた時刻を読む。正しくなければそう言って false。 */
  function typed() {
    const item = current();
    const start = seconds($("cut-start").value) ?? 0;
    const end = seconds($("cut-end").value) ?? item.duration;
    const bad = Number.isNaN(start) || Number.isNaN(end) || end <= start || start >= item.duration;
    if (bad) {
      $("cut-note").textContent = say("bad_range");
      $("cut-note").classList.add("error");
      return false;
    }
    item.before = null;
    setRange([start, Math.min(end, item.duration)]);
    sync();
    return true;
  }

  // --- 聴く -------------------------------------------------------------------

  let stopAt = 0;
  function listen(on, from) {
    const item = current();
    if (!on || !item?.source) {
      player.pause();
      return;
    }
    const [start, end] = item.range;
    if (from === undefined) {
      const inside = player.currentTime > start + 0.05 && player.currentTime < end - 0.2;
      if (!inside) player.currentTime = start;
      stopAt = end;
    } else stopAt = from < end ? end : item.duration;
    player.play().catch(() => show(say("no_preview"), "error"));
  }

  function follow() {
    if (player.paused) return;
    if (player.currentTime >= stopAt) {
      player.pause();
      player.currentTime = current()?.range[0] || 0;
    }
    tape.at(player.currentTime);
    tape.turn(true, player.currentTime / (player.duration || 1));
    requestAnimationFrame(follow);
  }
  player.addEventListener("play", () => {
    $("play").classList.add("on");
    $("play").querySelector("span").textContent = say("pause");
    follow();
  });
  player.addEventListener("pause", () => {
    $("play").classList.remove("on");
    $("play").querySelector("span").textContent = say("listen");
    if (!busy) tape.turn(false);
  });

  // --- ラベル（曲名・アーティスト・ジャケット） ----------------------------------

  function label() {
    const item = current();
    for (const id of ["title", "artist", "cut-start", "cut-end"]) $(id).disabled = !item;
    $("title").value = item?.title || "";
    $("artist").value = item?.artist || "";
    $("meta").textContent = item?.meta || "";
    $("cover-tools").hidden = !item?.source;
    $("play").disabled = !item?.source;
    $("play").hidden = side === "link";
    $("quiet").hidden = !(item?.source && item.source.tenths);
    if (!item) {
      $("cut-start").value = $("cut-end").value = $("cut-note").textContent = "";
      $("full").hidden = true;
    }
    cover();
  }

  function cover() {
    const item = current();
    const art = $("art");
    const film = !!item?.source?.video && !item.cover;
    art.hidden = !item?.coverUrl;
    if (item?.coverUrl) art.src = item.coverUrl;
    player.hidden = !film;
    $("shot").hidden = !item?.source?.video;
    $("no-art").hidden = !item?.cover;
    $("cover").classList.toggle("empty", !item?.coverUrl && !film);
  }

  async function setCover(blob) {
    const item = current();
    if (item.coverUrl) URL.revokeObjectURL(item.coverUrl);
    item.cover = blob
      ? { data: new Uint8Array(await blob.arrayBuffer()), mimeType: blob.type || "image/jpeg", kind: "coverFront" }
      : null;
    item.coverUrl = blob ? URL.createObjectURL(blob) : "";
    cover();
  }

  /** いま映っている場面を、真ん中の正方形に切ってジャケットにする。 */
  async function shot() {
    const { videoWidth: w, videoHeight: h } = player;
    if (!w) return show(say("no_preview"), "error");
    const edge = Math.min(w, h);
    const canvas = document.createElement("canvas");
    canvas.width = canvas.height = Math.min(1000, edge);
    canvas
      .getContext("2d")
      .drawImage(player, (w - edge) / 2, (h - edge) / 2, edge, edge, 0, 0, canvas.width, canvas.width);
    const blob = await new Promise((resolve) => canvas.toBlob(resolve, "image/jpeg", 0.9));
    if (blob) await setCover(blob);
  }

  // --- 手元のファイル ----------------------------------------------------------

  const named = (name) => name.replace(/\.[^.]+$/, "");

  function describe(source) {
    const { audio, video, file, duration } = source;
    const said = [clock(duration), size(file.size)];
    if (video) said.push(`${video.width}×${video.height} ${(video.codec || "?").toUpperCase()}`);
    if (audio)
      said.push(`${(audio.codec || "?").replace(/-.*/, "").toUpperCase()} ${Math.round(audio.bitrate / 1000)} kbps`);
    return said.join(" · ");
  }

  async function add(list) {
    const wanted = [...list].filter((file) => file.size);
    if (!wanted.length) return;
    // まだ何も変換していないあいだに 1 つだけ選び直したら、入れ替える
    if (wanted.length === 1 && files.length === 1) drop(0);
    const first = files.length;
    for (const file of wanted) files.push({ file, name: named(file.name), range: [0, 0], title: named(file.name) });
    turn("file");
    await select(first);
    for (const item of files.slice(first + 1)) await ready(item);
    listFiles();
    sync();
  }

  function drop(index) {
    const [gone] = files.splice(index, 1);
    if (gone.source) {
      gone.source.closed = true;
      gone.source.input.dispose?.();
    }
    if (gone.coverUrl) URL.revokeObjectURL(gone.coverUrl);
    if (gone.url) URL.revokeObjectURL(gone.url);
  }

  /** ファイルを読み、画面に出せるようにする（1 度だけ）。 */
  function ready(item) {
    item.reading ??= (async () => {
      try {
        const source = await window.Local.open(item.file);
        const { tags } = source;
        item.duration = source.duration;
        item.range = [0, source.duration];
        item.title = tags.title || item.name;
        item.artist = tags.artist || "";
        item.meta = describe(source);
        item.no = await window.Local.limits(source);
        if (source.image) {
          item.cover = {
            data: new Uint8Array(await source.image.arrayBuffer()),
            mimeType: source.image.type,
            kind: "coverFront",
          };
          item.coverUrl = URL.createObjectURL(source.image);
        }
        item.source = source;
      } catch (error) {
        item.problem = say(error.code || "offline");
      }
    })();
    return item.reading;
  }

  async function select(index) {
    picked = index;
    const item = files[index];
    const mine = ++shape;
    player.pause();
    tape.at(null);
    listFiles();
    if (!item) {
      player.removeAttribute("src");
      tape.load(0);
      label();
      sync();
      return;
    }
    if (!item.source && !item.problem) show(say("reading"), "busy");
    await ready(item);
    if (mine !== shape || side !== "file") return;
    listFiles();
    if (item.problem) {
      show(`${item.file.name}: ${item.problem}`, "error");
      tape.load(0);
      label();
      sync();
      return;
    }
    show("");
    item.url ||= URL.createObjectURL(item.file);
    player.src = item.url;
    tape.load(item.duration, item.source.peaks, window.Local.RATE);
    tape.range(...item.range);
    written();
    label();
    changed();
    if (item.source.audio && !item.source.tenths) await read(item, mine);
  }

  /** 音の形を読みながら描く。 */
  async function read(item, mine) {
    const { source } = item;
    try {
      const done = window.Local.scan(source, () => {
        if (mine !== shape) return;
        tape.load(item.duration, source.peaks, window.Local.RATE);
        tape.range(...item.range);
      });
      await done;
    } catch (error) {
      // 音声を読めない: そのまま取り出す形式（M4A・MP4）だけ残す
      source.peaks = null;
      for (const name of ["mp3", "voice", "ring", "wav"]) item.no[name] = error.code || "no_decoder";
    }
    if (mine !== shape) return;
    label();
    sync();
  }

  function listFiles() {
    const box = $("files");
    box.hidden = files.length < 2;
    box.textContent = "";
    files.forEach((item, index) => {
      const li = document.createElement("li");
      const name = document.createElement("button");
      name.type = "button";
      name.textContent = item.file.name;
      if (index === picked) name.setAttribute("aria-current", "true");
      name.addEventListener("click", () => select(index));
      const note = document.createElement("small");
      note.textContent = item.problem || (item.duration ? clock(item.duration) : "");
      if (item.problem) li.className = "bad";
      const out = document.createElement("button");
      out.type = "button";
      out.className = "remove";
      out.textContent = "×";
      out.setAttribute("aria-label", `${say("remove")}: ${item.file.name}`);
      out.disabled = !!busy;
      out.addEventListener("click", () => {
        drop(index);
        select(Math.min(index < picked ? picked - 1 : picked, files.length - 1));
      });
      li.append(name, note, out);
      box.append(li);
    });
  }

  // --- ファイルの変換 ----------------------------------------------------------

  const results = [];

  async function convertFiles() {
    const jobs = files.filter((item) => item.source);
    const name = use();
    const form = choose.elements;
    player.pause();
    $("job").hidden = false;
    $("stop").hidden = false;
    let ended = "";
    busy = { stop() {} };
    listFiles();
    sync();
    for (const [index, item] of jobs.entries()) {
      const ahead = jobs.length > 1 ? `${index + 1} / ${jobs.length} · ${item.name} · ` : "";
      if (item.no?.[name]) {
        ended = `${item.file.name}: ${say(item.no[name])}`;
        continue;
      }
      const [start, whole] = item.range;
      const end = name === "ring" ? Math.min(whole, start + RING) : whole;
      const how = {
        use: name,
        bitrate: Number(form.bitrate.value),
        start,
        end,
        level: form.level.checked,
        fade: form.fade.checked,
        title: item.title.trim(),
        artist: (item.artist || "").trim(),
        cover: item.cover,
      };
      const began = performance.now();
      const bar = $("bar");
      bar.hidden = false;
      bar.value = 0;
      $("job-state").textContent = ahead + say("converting");
      const job = window.Local.make(item.source, how, (done) => {
        bar.value = done * 100;
        tape.turn(true, done);
        const left = done > 0.05 ? ((performance.now() - began) / done) * (1 - done) : 0;
        $("job-state").textContent =
          ahead +
          `${say("converting")} ${Math.floor(done * 100)}%` +
          (left > 2000 ? " · " + say("left", { time: clock(left / 1000) }) : "");
      });
      busy = job;
      try {
        const blob = await job.done;
        noted(name, jobs.length > 1 && "batch", item.trimmed, end - start < item.duration - 0.5 && "cut");
        result(fileName(how, item), blob, (performance.now() - began) / 1000, end - start);
      } catch (error) {
        ended = say(error.code || "other");
        if (error.code === "stopped") break;
        if (!error.code) console.warn(error);
      }
    }
    busy = null;
    tape.turn(false);
    $("stop").hidden = true;
    $("job-state").textContent = ended || say("done");
    $("job").hidden = !ended;
    $("bar").hidden = true;
    listFiles();
    sync();
    if (!ended) $("out-list").querySelector("a")?.focus();
  }

  /** できるファイルの名前: 曲名（Windows で使えない文字は除く）と、着信なら秒数。 */
  function fileName(how, item) {
    const base =
      (how.title || item.name)
        .replace(/[\s\\/:*?"<>|\p{Cc}]+/gu, " ")
        .trim()
        .slice(0, 120) || "y2";
    const cut = how.use === "ring" ? ` (${Math.round(how.end - how.start)}s)` : "";
    const names = new Set(results.map((r) => r.name));
    const ext = window.Local.USES[how.use].ext;
    let name = `${base}${cut}.${ext}`;
    for (let n = 2; names.has(name); n++) name = `${base}${cut} ${n}.${ext}`;
    return name;
  }

  function result(name, blob, took, span) {
    const url = URL.createObjectURL(blob);
    const item = { name, blob, url };
    results.unshift(item);
    const li = document.createElement("li");
    const title = document.createElement("b");
    title.textContent = name;
    const note = document.createElement("span");
    note.className = "hint";
    note.textContent =
      `${clock(span, true)} · ${size(blob.size)} · ` + say("took", { n: took.toFixed(took < 10 ? 1 : 0) });
    const media = document.createElement(blob.type.startsWith("video") ? "video" : "audio");
    media.controls = true;
    media.preload = "metadata";
    media.src = url;
    const save = document.createElement("a");
    save.className = "button";
    save.href = url;
    save.download = name;
    save.textContent = say("save");
    const row = document.createElement("p");
    row.className = "ready";
    row.append(save);
    const shared = new File([blob], name, { type: blob.type });
    if (navigator.canShare?.({ files: [shared] })) {
      const share = document.createElement("button");
      share.type = "button";
      share.className = "more";
      share.textContent = say("share");
      share.addEventListener("click", () => navigator.share({ files: [shared] }).catch(() => {}));
      row.append(share);
    }
    li.append(title, note, media, row);
    $("out-list").prepend(li);
    $("out").hidden = false;
    $("save-all").hidden = results.length < 2;
  }

  $("save-all").addEventListener("click", async () => {
    const blob = await window.Local.zip([...results].reverse());
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = "Y2 Converter.zip";
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 60000);
  });
  $("stop").addEventListener("click", () => busy?.stop());
  // 変換中か、できたものを保存していないまま閉じようとしたら、ブラウザーに確かめてもらう
  window.addEventListener("beforeunload", (event) => {
    if (busy) event.preventDefault();
  });

  // --- YouTube のリンク --------------------------------------------------------

  let loading = false;
  function readLink() {
    const url = $("url").value.trim();
    if (guide) return handOver(url);
    if (!url) {
      show(say("bad_url"), "error");
      return $("url").focus();
    }
    if (loading) return;
    round++;
    link = null;
    loading = true;
    $("load").setAttribute("aria-busy", "true");
    jobOver();
    tape.load(0);
    label();
    sync();
    show(say("loading"), "busy");
    post(tool.dataset.info, { url })
      .then((info) => {
        show("");
        const duration = info.duration || 0;
        link = {
          url,
          info,
          duration,
          range: [0, duration],
          title: info.title,
          artist: info.uploader || "",
          coverUrl: info.thumbnail || "",
          meta: [duration ? clock(duration) : "", info.heights?.[0] ? `${info.heights[0]}p` : ""]
            .filter(Boolean)
            .join(" · "),
          blocked: info.is_live,
          no: {},
        };
        heights(info);
        const source = $("source");
        source.hidden = !info.best_audio_kbps;
        source.textContent = info.best_audio_kbps ? say("source_kbps", { kbps: info.best_audio_kbps }) : "";
        const waiting = info.load ? info.load.running + info.load.waiting : 0;
        const note = $("load-note");
        note.textContent = info.is_live ? say("live") : waiting ? say("busy", { n: waiting }) : "";
        note.hidden = !note.textContent;
        note.className = "hint" + (info.is_live ? " error" : "");
        if (side === "link") showLink();
      })
      .catch(fail)
      .then(() => {
        loading = false;
        $("load").removeAttribute("aria-busy");
      });
  }

  function showLink() {
    player.pause();
    tape.at(null);
    tape.load(link?.duration || 0);
    if (link) {
      tape.range(...link.range);
      written();
    }
    label();
    if (link) changed();
    else sync();
  }

  /** 画質: 最高と、それより低い高さ。 */
  function heights(info) {
    const box = $("heights");
    box.textContent = "";
    const [top, ...rest] = info.heights || [];
    const chip = (value, text, height) => {
      const item = document.createElement("label");
      const radio = Object.assign(document.createElement("input"), {
        type: "radio",
        name: "height",
        value,
        checked: !value,
      });
      radio.dataset.height = height || "";
      const span = document.createElement("span");
      span.append(text, document.createElement("small"));
      item.append(radio, span);
      box.append(item);
    };
    chip("", say("best") + (top ? ` ${top}p` : ""), top);
    for (const h of rest)
      if ([4320, 2160, 1440, 1080, 720, 480, 360, 240, 144].includes(h)) chip(String(h), `${h}p`, h);
    const before = kept(CHOICE);
    if (before?.height) pick("height", before.height);
  }

  /** 公開サイト: YouTube はここでは変換できない。リンクを整えて PC アプリへ持っていってもらう。 */
  function handOver(text) {
    const id = text.match(/(?:[?&]v=|youtu\.be\/|\/(?:shorts|live|embed)\/)([\w-]{11})(?![\w-])/)?.[1];
    const list = text.match(/[?&]list=([\w-]{10,64})/)?.[1];
    const clean = id
      ? `https://www.youtube.com/watch?v=${id}`
      : list
        ? `https://www.youtube.com/playlist?list=${list}`
        : "";
    $("copy").disabled = !clean;
    $("copy").dataset.link = clean;
    $("copy").textContent = say("copy");
    $("hand-link").textContent = clean || say("hand_empty");
    show(text && !clean ? say("bad_url") : "", "error");
  }

  function convertLink() {
    if (!link) return;
    const name = use();
    const form = choose.elements;
    const height = form.height?.value || "";
    const [start, whole] = link.range;
    const end = name === "ring" ? Math.min(whole || RING, start + RING) : whole;
    const body = {
      url: link.url,
      format: name === "m4a" ? "m4a" : name === "mp4" || name === "tv" ? "mp4" : "mp3",
      bitrate: { voice: 64, ring: 192 }[name] || Number(form.bitrate.value),
      max_height: name === "mp4" && height ? Number(height) : null,
      compat: name === "tv",
      mono: name === "voice",
      level: reads(name) && form.level.checked,
      fade: reads(name) && form.fade.checked,
    };
    if (start > 0.05 || end < link.duration - 0.05) Object.assign(body, { start, end });
    // 直したときだけ送る（直していなければ、アプリの設定どおりに題から分ける）
    if (link.title.trim() && link.title !== link.info.title) body.title = link.title.trim();
    if (link.artist.trim() && link.artist !== (link.info.uploader || "")) body.artist = link.artist.trim();
    $("convert").disabled = true;
    show("");
    post(tool.dataset.convert, body)
      .then((made) => {
        $("job").hidden = false;
        $("bar").hidden = false;
        $("ready").hidden = true;
        $("bar").removeAttribute("value");
        $("job-state").textContent = say("queued");
        watch(made.id, ++round, 0);
      })
      .catch((error) => {
        fail(error);
        sync();
      });
  }

  function jobOver() {
    $("job").hidden = true;
    if ($("ready")) $("ready").hidden = true;
    tape.turn(false);
  }

  function watch(id, mine, count) {
    if (mine !== round) return; // 別の動画にした
    fetch(tool.dataset.jobs + encodeURIComponent(id), { cache: "no-store" })
      .then(answer)
      .then((s) => {
        if (mine !== round) return;
        if (s.status === "done") return finish(id, s);
        if (s.status === "error") {
          jobOver();
          sync();
          return show(s.message || say(s.error), "error");
        }
        progress(s);
        setTimeout(watch, count < 30 ? 1000 : 2000, id, mine, count + 1);
      })
      .catch((error) => {
        if (mine !== round) return;
        if (error?.error === "gone") {
          jobOver();
          sync();
          return fail(error);
        }
        setTimeout(watch, 3000, id, mine, count + 1); // 再起動中など: 少し待ってもう一度
      });
  }

  function progress(s) {
    const bar = $("bar");
    const percent = s.percent != null ? ` ${Math.floor(s.percent)}%` : "";
    const moving = s.status === "preparing" || s.status === "downloading";
    let text;
    if (s.status === "queued")
      text = s.paused ? say("paused") : s.ahead ? say("queued_n", { n: s.ahead }) : say("queued");
    else if (s.status === "converting") text = say("converting");
    else text = say(s.status) + percent;
    if (moving && s.percent != null) bar.value = s.percent;
    else bar.removeAttribute("value");
    if (s.status === "downloading" && s.eta) text += " · " + say("left", { time: clock(s.eta) });
    tape.turn(s.status !== "queued", (s.percent || 0) / 100);
    $("job-state").textContent = text;
  }

  function finish(id, s) {
    $("bar").value = 100;
    tape.turn(false, 1);
    noted(use());
    $("ready").hidden = false;
    sync();
    if (pc) return window.Y2.finished?.(id, s);
    $("job-state").textContent = say("done") + (s.filename ? " · " + s.filename : "");
    const download = $("download");
    download.href = tool.dataset.jobs + encodeURIComponent(id) + "/file";
    download.textContent = say("download") + (s.size ? ` (${size(s.size)})` : "");
    $("expires").textContent = s.expires_in != null ? say("expires", { minutes: Math.ceil(s.expires_in / 60) }) : "";
    download.focus();
    const list = (kept(MADE) || []).filter((item) => item.id !== id);
    list.unshift({
      id,
      name: s.filename || link?.info.title || "",
      size: s.size || null,
      until: Date.now() + (s.expires_in || 0) * 1000,
    });
    keep(MADE, list.slice(0, 5));
    made();
  }

  /** この端末で最近作ったもの（サーバーから消えるまで、5 件まで）。 */
  function made() {
    const box = $("made");
    if (!box || pc) return;
    const now = Date.now();
    const list = (kept(MADE) || []).filter((item) => item && item.until > now && /^[0-9a-f]{32}$/.test(item.id));
    keep(MADE, list);
    $("made-list").textContent = "";
    for (const item of list) {
      const li = document.createElement("li");
      const a = document.createElement("a");
      a.href = tool.dataset.jobs + item.id + "/file";
      a.setAttribute("download", "");
      a.textContent = item.name;
      const note = document.createElement("span");
      note.className = "hint";
      note.textContent =
        (item.size ? size(item.size) + " · " : "") + say("expires", { minutes: Math.ceil((item.until - now) / 60000) });
      li.append(a, " ", note);
      $("made-list").append(li);
    }
    box.hidden = !list.length;
  }

  // --- 面を替える --------------------------------------------------------------

  const tabs = [...tool.querySelectorAll("[role=tab]")];
  function turn(to, focus) {
    if (to === side) return;
    side = to;
    tool.dataset.side = to;
    for (const tab of tabs) {
      const on = tab.id === `tab-${to}`;
      tab.setAttribute("aria-selected", String(on));
      tab.tabIndex = on ? 0 : -1;
      if (on && focus) tab.focus();
    }
    $("side-file").hidden = to !== "file";
    $("side-link").hidden = to !== "link";
    show("");
    if (guide) {
      $("app-only").hidden = to !== "link";
      choose.hidden = to === "link";
    }
    if (to === "link") {
      player.pause();
      shape++;
      showLink();
      if (guide) handOver($("url").value.trim());
    } else if (files.length) select(picked);
    else {
      tape.load(0);
      label();
      sync();
    }
  }
  for (const tab of tabs) {
    tab.addEventListener("click", () => turn(tab.id.slice(4)));
    tab.addEventListener("keydown", (event) => {
      if (event.key !== "ArrowLeft" && event.key !== "ArrowRight") return;
      event.preventDefault();
      turn(side === "file" ? "link" : "file", true);
    });
  }

  // --- つなぐ -----------------------------------------------------------------

  window.Local.set({
    media: new URL(tool.dataset.engine, location.href).href,
    worker: new URL(tool.dataset.worker, location.href).href,
  });
  $("file").addEventListener("change", (event) => {
    add(event.target.files);
    event.target.value = "";
  });
  $("sample").addEventListener("click", async (event) => {
    event.target.disabled = true;
    try {
      await add([await window.Local.sample(say("sample_name"))]);
    } finally {
      event.target.disabled = false;
    }
  });
  // ページのどこに置いてもよい。YouTube のリンクを引いてきたら、リンクとして
  let over = 0;
  const dropping = (on) => tool.classList.toggle("dropping", on);
  document.addEventListener("dragenter", (event) => {
    event.preventDefault();
    if (++over === 1) dropping(true);
  });
  document.addEventListener("dragleave", () => {
    if (--over <= 0) dropping(!!(over = 0));
  });
  document.addEventListener("dragover", (event) => event.preventDefault());
  document.addEventListener("drop", (event) => {
    event.preventDefault();
    dropping(!!(over = 0));
    if (event.dataTransfer.files.length) return add(event.dataTransfer.files);
    const text = event.dataTransfer.getData("text/uri-list") || event.dataTransfer.getData("text/plain");
    if (!text) return;
    turn("link");
    $("url").value = text.split("\n")[0].trim();
    readLink();
  });

  $("load").addEventListener("submit", (event) => {
    event.preventDefault();
    readLink();
  });
  // 貼ったらすぐ読み込む（値が入ってから）
  $("url").addEventListener("paste", () => setTimeout(() => $("url").value.trim() && readLink()));
  if (guide) $("url").addEventListener("input", () => handOver($("url").value.trim()));
  // スマホでは長押しより早い「貼り付け」（読めるブラウザーだけに出す）
  if (navigator.clipboard?.readText) {
    $("paste").hidden = false;
    $("paste").addEventListener("click", () =>
      navigator.clipboard
        .readText()
        .then((text) => {
          $("url").value = (text || "").trim();
          if ($("url").value) readLink();
        })
        .catch(() => {
          show(say("paste_failed"), "error");
          $("url").focus();
        }),
    );
  }
  $("copy")?.addEventListener("click", (event) => {
    const button = event.currentTarget;
    navigator.clipboard
      .writeText(button.dataset.link)
      .then(() => (button.textContent = say("copied")))
      .catch(() => show(button.dataset.link));
  });

  for (const id of ["title", "artist"]) $(id).addEventListener("input", () => (current()[id] = $(id).value));
  $("shot").addEventListener("click", shot);
  $("no-art").addEventListener("click", () => setCover(null));
  $("art-file").addEventListener("change", (event) => {
    const [image] = event.target.files;
    if (image) setCover(image);
    event.target.value = "";
  });
  $("play").addEventListener("click", () => listen(player.paused));
  for (const id of ["cut-start", "cut-end"]) $(id).addEventListener("change", typed);
  $("quiet").addEventListener("click", () => {
    current().before = null;
    current().trimmed = "quiet";
    setRange(window.Local.heard(current().source));
    sync();
  });
  $("full").addEventListener("click", () => {
    current().before = null;
    setRange([0, current().duration]);
    sync();
  });

  choose.addEventListener("change", (event) => {
    if (event.target.name === "use") changed();
    else sync();
  });
  choose.addEventListener("submit", (event) => {
    event.preventDefault();
    if (!current() || busy) return;
    if (!typed()) return $("cut-start").focus();
    const form = choose.elements;
    keep(CHOICE, { use: use(), bitrate: Number(form.bitrate.value), height: form.height?.value || "" });
    if (side === "file") convertFiles();
    else convertLink();
  });

  window.Y2 = { say, show, size, post, answer, words, $, tool };
  remember();
  tape.load(0);
  label();
  changed();
  made();
  if (guide && side === "link") choose.hidden = true;
  // サイト一覧のカードの欄などから ?url= で来たとき
  if (side === "link" && $("url").value.trim()) readLink();
})();
