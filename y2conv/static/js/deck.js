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
  /** 着信の長さ（秒）。iPhone が着信音にできるのは、30 秒より短い音だけ（iOS 26）。 */
  const RING = 29;
  /** ジャケットの画像の一辺（px）。これより大きい画像は縮めてから入れる。 */
  const COVER = 1200;

  let side = tool.dataset.side;
  let link = null; // 読み込んだ YouTube の動画
  const files = []; // 選んだファイル（順）
  let picked = 0;
  let running = null; // 進み具合を追っているリンクの変換（サーバーの仕事の ID）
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
    if (message?.endsWith(say("unreadable"))) {
      // AVI や WMV は動画なのに読めない。どれなら読めるかは「困ったとき」にある
      const help = document.createElement("a");
      help.href = "#help-read";
      help.textContent = say("readable");
      state.append(" ", help);
    }
    // 画面の下のボタンから変換したとき、ずっと上に出たままにしない
    if (kind === "error" && state.getBoundingClientRect().bottom < 0) state.scrollIntoView({ block: "center" });
  }

  function size(bytes) {
    if (bytes == null) return "";
    const units = ["B", "KB", "MB", "GB"];
    let i = 0;
    while (bytes >= 1024 && i < units.length - 1) {
      bytes /= 1024;
      i++;
    }
    return `${i ? bytes.toFixed(bytes < 10 ? 1 : 0) : Math.round(bytes)}\u00a0${units[i]}`;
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
    if (choice.limit) pick("limit", String(choice.limit));
    if (choice.height) pick("height", choice.height);
  }

  /** 住所の level=1・fade=1・join=1 は、その印を付けて開く（全サイトの検索の答え。find.py）。 */
  function marked() {
    const asked = new URLSearchParams(location.search);
    for (const name of ["level", "fade", "join"]) if (asked.get(name)) choose.elements[name].checked = true;
  }

  function pick(name, value) {
    const found = choose.querySelector(`input[name=${name}][value="${CSS.escape(value)}"]`);
    if (found && !found.disabled) found.checked = true;
    return !!found;
  }

  /** 「送る」の上限（MB）。 */
  const limit = () => Number(choose.elements.limit.value);
  /** 「送る」でできる映像（local.js の fit）。収まらなければ null。 */
  const plan = (item) =>
    window.Local.fit(item.source, { limit: limit(), start: item.range[0], end: item.range[1] || item.duration });
  /** ``name`` で変換できるもの（いまの面で）。 */
  const able = (name) =>
    (side === "file" ? files : [link]).filter((item) => (item?.source || item?.info) && !item.no[name]);
  /** つなげて 1 本にするか。 */
  const joining = () =>
    side === "file" && window.Local.JOINS.includes(use()) && choose.elements.join.checked && able(use()).length > 1;

  /** できる大きさの目安。 */
  function about(name, item) {
    const [start, end] = item.range;
    const how = { use: name, bitrate: Number(choose.elements.bitrate.value), limit: limit(), start, end };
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

  /** 使いみちの行の右端: できる大きさ（「送る」は映像の細かさも）。 */
  function much(name, list) {
    const plans = name === "send" ? list.map(plan) : [];
    if (plans.length && !plans.some(Boolean)) return say("no_room");
    const bytes = list.reduce((sum, item) => sum + about(name, item), 0);
    if (!bytes) return "";
    const [one] = plans;
    const fine = plans.length === 1 ? ` · ${Math.min(one.width, one.height)}p${one.rate > 35 ? "60" : ""}` : "";
    return size(bytes) + fine;
  }

  /** 選んだものと、いま入っているものに合わせて、行・欄・大きさを直す。いくつも選んでいれば、合わせた大きさ。 */
  function sync() {
    const item = current();
    const all = (side === "file" ? files : [link]).filter((one) => one?.source || one?.info);
    for (const row of choose.querySelectorAll(".use")) {
      const radio = row.querySelector("input");
      const name = radio.value;
      const list = able(name);
      const no = all.length && !list.length ? (item?.no?.[name] ?? all[0].no[name]) : "";
      row.hidden = !row.dataset.sides.includes(side) || no === "no_picture";
      radio.disabled = row.hidden || !!no;
      row.classList.toggle("off", !!no);
      row.querySelector(".much").textContent = no ? say(no) : radio.disabled ? "" : much(name, list);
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
    const ready = able(use()).length;
    $("adjust").hidden = !reads(use());
    $("join-row").hidden = side !== "file" || ready < 2 || !window.Local.JOINS.includes(use());
    $("files").classList.toggle("joining", joining());
    const level = item?.source && reads(use()) ? window.Local.loudness(item.source, ...item.range) : null;
    $("level-note").textContent = level === null ? "" : say("level_now", { n: level.toFixed(1) });
    const button = $("convert");
    // 開いているファイルが読めなくても、ほかに読めたものがあれば変換できる
    button.disabled =
      !!busy ||
      !ready ||
      !!item?.blocked ||
      (side === "link" && !!item?.sent) ||
      (use() === "send" && ready === 1 && !plan(able("send")[0]));
    button.textContent = joining()
      ? say("convert_joined", { n: ready })
      : side === "file" && ready > 1
        ? say("convert_n", { n: ready })
        : say("convert");
    docked();
  }

  // --- 画面の下のボタン ---------------------------------------------------------
  // スマホでは、ファイルを選んだところから変換のボタンまで 2 画面ぶんある。ボタンもできたものも見えていない間、
  // いまの使いみちと大きさ、変換のボタン（変換中は進み具合とやめるボタン）を画面の下に出す。

  const dock = $("dock");
  const seen = new Set();
  function docked() {
    const button = $("convert");
    const on = !!busy || !!running;
    dock.hidden = !!seen.size || (button.disabled && !on);
    if (dock.hidden) return;
    const row = choose.querySelector(`.use:has(input[value="${use()}"])`);
    const code = Object.assign(row.querySelector(".code").cloneNode(true), { id: "" });
    const much = document.createElement("span");
    much.textContent = joining() ? "" : row.querySelector(".much").textContent;
    $("dock-use").replaceChildren(code, much);
    $("dock-use").hidden = $("dock-go").hidden = on;
    $("dock-state").hidden = $("dock-stop").hidden = !on;
    $("dock-go").textContent = button.textContent;
  }
  const eye = new IntersectionObserver((entries) => {
    for (const { target, isIntersecting } of entries) seen[isIntersecting ? "add" : "delete"](target);
    docked();
  });
  for (const id of ["convert", "job", "out"]) eye.observe($(id));

  /** 進み具合を、変換のボタンの下と、画面の下と、タブの名前に。``part`` は 0〜1、undefined なら終わり。 */
  const { title: page_name } = document;
  function moved(text, part) {
    $("job-state").textContent = $("dock-state").textContent = text;
    $("bar").value = (part || 0) * 100;
    dock.style.setProperty("--part", part || 0);
    document.title = part === undefined ? page_name : `${Math.floor(part * 100)}% · ${page_name}`;
  }

  let chosen = "";
  /** 使いみちが変わったか、開いているものが変わった: 着信は 29 秒と音量・フェード、声は音量をそろえる、をはじめの
      選択にする。使いみちが同じ間は、人が付け外しした印のまま（次のファイルを開いても消さない）。 */
  function changed() {
    const name = use();
    if (name !== chosen) {
      choose.elements.level.checked = name === "ring" || name === "voice";
      choose.elements.fade.checked = name === "ring";
    }
    chosen = name;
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

  /** 大きな写真は縮めた JPEG に: そのまま入れると、1 曲ごとに何 MB も増える。画像として読めなければ null。 */
  async function small(blob) {
    if (/jpeg|png/.test(blob.type) && blob.size < 5e5) return blob;
    const picture = await createImageBitmap(blob).catch(() => null);
    if (!picture) return null;
    const scale = Math.min(1, COVER / Math.max(picture.width, picture.height));
    const canvas = document.createElement("canvas");
    canvas.width = Math.max(1, Math.round(picture.width * scale));
    canvas.height = Math.max(1, Math.round(picture.height * scale));
    const pen = canvas.getContext("2d");
    pen.fillStyle = "#ffffff"; // 透けた PNG を黒くしない
    pen.fillRect(0, 0, canvas.width, canvas.height);
    pen.drawImage(picture, 0, 0, canvas.width, canvas.height);
    return new Promise((resolve) => canvas.toBlob(resolve, "image/jpeg", 0.9));
  }

  async function setCover(image) {
    const item = current();
    const blob = image && (await small(image));
    if (image && !blob) return show(say("bad_image"), "error");
    if (item.coverUrl) URL.revokeObjectURL(item.coverUrl);
    item.cover = blob
      ? { data: new Uint8Array(await blob.arrayBuffer()), mimeType: blob.type || "image/jpeg", kind: "coverFront" }
      : null;
    item.coverUrl = blob ? URL.createObjectURL(blob) : "";
    if (item === current()) cover();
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
    return said.map((part) => part.replaceAll(" ", "\u00a0")).join("\u00a0· ");
  }

  async function add(list) {
    const wanted = [...list].filter((file) => file.size);
    if (!wanted.length) return show(say("unreadable"), "error");
    // まだ何も変換していないあいだに 1 つだけ選び直したら、入れ替える
    if (wanted.length === 1 && files.length === 1 && !busy) drop(0);
    const first = files.length;
    for (const file of wanted) files.push({ file, name: named(file.name), range: [0, 0], title: named(file.name) });
    turn("file");
    // 音の形を描くのには時間がかかる。残りのファイルは、それを待たずに読む
    const opened = select(first);
    for (const item of files.slice(first + 1)) {
      await ready(item);
      listFiles();
      sync();
    }
    await opened;
    // 開いたものが読めなければ、読めたものを開く（読めなかったことは、文と一覧に残す）
    const bad = files[picked]?.problem;
    const next = bad ? files.findIndex((item) => item.source) : -1;
    if (next < 0) return;
    const { file } = files[picked];
    await select(next);
    show(`${file.name}: ${bad}`, "error");
  }

  /** 置かれたか貼られたもの。画像は、曲を開いていればそのジャケットに。 */
  function take(list) {
    const all = [...list];
    const media = all.filter((file) => !file.type.startsWith("image/"));
    if (all.length && !media.length && side === "file" && current()?.source) return setCover(all[0]);
    return add(media.length ? media : all);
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
    const at = [...box.querySelectorAll("button")].indexOf(document.activeElement);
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
      const up = document.createElement("button");
      up.type = "button";
      up.className = "up";
      up.textContent = "↑";
      up.setAttribute("aria-label", `${say("move_up")}: ${item.file.name}`);
      up.disabled = !index || !!busy;
      up.addEventListener("click", () => {
        const open = files[picked];
        files.splice(index - 1, 0, ...files.splice(index, 1));
        picked = files.indexOf(open);
        listFiles();
        const row = box.children[index - 1];
        (row.querySelector(".up:enabled") || row.querySelector("button")).focus();
      });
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
      li.append(name, note, up, out);
      box.append(li);
    });
    // 作り直した一覧でも、キーボードの位置を失わない
    if (at >= 0) [...box.querySelectorAll("button")].at(Math.min(at, files.length * 3 - 1))?.focus();
  }

  // --- ファイルの変換 ----------------------------------------------------------

  const results = []; // 作った順

  /** 変換のあいだ、スマホの画面を消さない（消えると変換も止まる）。使えないブラウザーでは何もしない。 */
  const awake = () => navigator.wakeLock?.request("screen").catch(() => null);

  async function convertFiles() {
    const name = use();
    const form = choose.elements;
    const together = joining();
    let quit = false;
    let job = null;
    let last = null;
    let ended = "";
    player.pause();
    busy = {
      stop() {
        quit = true;
        job?.stop();
      },
    };
    $("job").hidden = $("stop").hidden = $("bar").hidden = false;
    moved(say("reading"), 0);
    listFiles();
    sync();
    const lock = awake();
    await Promise.all(files.map(ready)); // 押したときにまだ読んでいたファイルも一緒に
    const jobs = [];
    for (const item of files) {
      if (item.source && !item.no[name]) jobs.push(item);
      else ended = `${item.file.name}: ${item.source ? say(item.no[name]) : item.problem}`;
    }
    const work = together && jobs.length > 1 ? [jobs] : jobs.map((item) => [item]);
    for (const [index, group] of work.entries()) {
      const [item] = group;
      const ahead = work.length > 1 ? `${index + 1} / ${work.length} · ${item.name} · ` : "";
      const pieces = group.map(({ source, range: [start, end] }) => ({
        source,
        start,
        end: name === "ring" ? Math.min(end, start + RING) : end,
      }));
      const [{ start, end }] = pieces;
      const how = {
        use: name,
        bitrate: Number(form.bitrate.value),
        limit: limit(),
        start,
        end,
        level: form.level.checked,
        fade: form.fade.checked,
        title: item.title.trim(),
        artist: (item.artist || "").trim(),
        cover: item.cover,
      };
      const span = pieces.reduce((sum, piece) => sum + piece.end - piece.start, 0);
      const began = performance.now();
      const tell = (done) => {
        tape.turn(true, done);
        const left = done > 0.05 ? ((performance.now() - began) / done) * (1 - done) : 0;
        moved(
          `${ahead}${say("converting")} ${Math.floor(done * 100)}%` +
            (left > 2000 ? " · " + say("left", { time: clock(left / 1000) }) : ""),
          (index + done) / work.length,
        );
      };
      if (quit) break;
      tell(0);
      job = group.length > 1 ? window.Local.join(pieces, how, tell) : window.Local.make(item.source, how, tell);
      try {
        const blob = await job.done;
        noted(
          name,
          jobs.length > 1 && (group.length > 1 ? "join" : "batch"),
          item.trimmed,
          end - start < item.duration - 0.5 && "cut",
        );
        last = result(fileName(how, item), blob, (performance.now() - began) / 1000, span, last);
      } catch (error) {
        if (quit) break;
        ended = say(error.code || "other");
        if (!error.code) console.warn(error);
      }
    }
    if (quit) ended = say("stopped");
    busy = null;
    lock?.then((held) => held?.release());
    tape.turn(false);
    moved(ended || say("done"));
    $("stop").hidden = $("bar").hidden = true;
    $("job").hidden = !ended;
    listFiles();
    sync();
    if (!ended) $("out-list").querySelector("a").focus();
    if (running) $("job").hidden = $("stop").hidden = $("bar").hidden = false;
    else next();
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

  /** できたものを一覧へ: 新しいものが上。まとめて作ったものは、``after`` の下に順に。 */
  function result(name, blob, took, span, after) {
    const url = URL.createObjectURL(blob);
    const item = { name, blob, url, saved: false };
    results.push(item);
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
    save.addEventListener("click", () => (item.saved = true));
    const row = document.createElement("p");
    row.className = "ready";
    row.append(save);
    const shared = new File([blob], name, { type: blob.type });
    if (navigator.canShare?.({ files: [shared] })) {
      const share = document.createElement("button");
      share.type = "button";
      share.className = "more";
      share.textContent = say("share");
      share.addEventListener("click", () =>
        navigator
          .share({ files: [shared] })
          .then(() => (item.saved = true))
          .catch(() => {}),
      );
      row.append(share);
    }
    li.append(title, note, media, row);
    if (after) after.after(li);
    else $("out-list").prepend(li);
    $("out").hidden = false;
    $("save-all").hidden = results.length < 2;
    return li;
  }

  $("save-all").addEventListener("click", async () => {
    const blob = await window.Local.zip(results);
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = "Y2 Converter.zip";
    a.click();
    for (const item of results) item.saved = true;
    setTimeout(() => URL.revokeObjectURL(a.href), 60000);
  });
  for (const id of ["stop", "dock-stop"])
    $(id).addEventListener("click", () => (busy ? busy.stop() : running && stopLinks()));
  $("stop-all")?.addEventListener("click", () => stopLinks(true));
  // 変換中か、できたものを保存していないまま閉じようとしたら、ブラウザーに確かめてもらう
  window.addEventListener("beforeunload", (event) => {
    if (busy || results.some((item) => !item.saved)) event.preventDefault();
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
    link = null;
    loading = true;
    $("load").setAttribute("aria-busy", "true");
    if (!running) jobOver(); // 前にできたものの知らせを片づける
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
    const sent = link;
    sent.sent = true; // 終わるまで、同じ動画の「変換する」は押せない（別の動画は順番待ちに入れられる）
    sync();
    show("");
    post(tool.dataset.convert, body)
      .then((made) => {
        if (running) return; // 前の変換を追っている。終わったら次へ（next）
        pursue(made.id);
        $("job").scrollIntoView({ block: "nearest" }); // 画面の下のボタンから始めたとき
      })
      .catch((error) => {
        sent.sent = false;
        fail(error);
        sync();
      });
  }

  // --- 動いている変換（リンク） ----------------------------------------------------
  // 変換はサーバー（PC アプリ）で続く。別の動画を読み込んでも、ほかのサイトへ移って戻っても、進み具合と「やめる」を出す。

  function pursue(id) {
    running = id;
    $("job").hidden = $("stop").hidden = $("bar").hidden = false;
    $("ready").hidden = true;
    moved(say("queued"), 0);
    $("bar").removeAttribute("value");
    docked();
    watch(id, 0);
  }

  function jobOver() {
    running = null;
    if (link) link.sent = false;
    $("job").hidden = $("stop").hidden = $("stop-all").hidden = $("ready").hidden = true;
    moved("");
    tape.turn(false);
    sync();
  }

  /** ほかに待っている・動いている変換があれば、それを追う。 */
  function next() {
    if (guide || running || busy) return;
    fetch(tool.dataset.jobs, { cache: "no-store" })
      .then(answer)
      .then(({ jobs }) => {
        if (jobs.length && !running && !busy) pursue(jobs[0].id);
      })
      .catch(() => {}); // 出さないだけ
  }

  function watch(id, count) {
    if (running !== id) return;
    fetch(tool.dataset.jobs + encodeURIComponent(id), { cache: "no-store" })
      .then(answer)
      .then((s) => {
        if (running !== id) return;
        if (s.status === "done") return finish(id, s);
        if (s.status === "error") {
          jobOver();
          show(s.message || say(s.error), s.error === "stopped" ? "" : "error");
          return next();
        }
        progress(s);
        setTimeout(watch, count < 30 ? 1000 : 2000, id, count + 1);
      })
      .catch((error) => {
        if (running !== id) return;
        if (error?.error === "gone") {
          jobOver();
          fail(error);
          return next();
        }
        setTimeout(watch, 3000, id, count + 1); // 再起動中など: 少し待ってもう一度
      });
  }

  function progress(s) {
    if (busy) return; // 手元のファイルの変換が、同じ場所に出ている
    const percent = s.percent != null ? ` ${Math.floor(s.percent)}%` : "";
    const known = (s.status === "preparing" || s.status === "downloading") && s.percent != null;
    let text;
    if (s.status === "queued")
      text = s.paused ? say("paused") : s.ahead ? say("queued_n", { n: s.ahead }) : say("queued");
    else if (s.status === "converting") text = say("converting");
    else text = say(s.status) + percent;
    if (s.status === "downloading" && s.eta) text += " · " + say("left", { time: clock(s.eta) });
    if (s.title && s.title !== link?.info.title)
      text = `${s.title.length > 32 ? s.title.slice(0, 30) + "…" : s.title} · ${text}`;
    if (s.waiting) text += " · " + say("waiting", { n: s.waiting });
    $("stop-all").hidden = !s.waiting;
    moved(text, known ? s.percent / 100 : 0);
    if (!known) $("bar").removeAttribute("value");
    tape.turn(s.status !== "queued", (s.percent || 0) / 100);
  }

  /** やめる（``all``: 待っているものも）。 */
  function stopLinks(all) {
    const stop = (id) => post(`${tool.dataset.jobs}${encodeURIComponent(id)}/stop`, {}).catch(() => {}); // もう終わっていた
    const jobs = all
      ? fetch(tool.dataset.jobs, { cache: "no-store" })
          .then(answer)
          .then((now) => now.jobs.map((job) => job.id).reverse()) // 待っているものから: 次が始まらないように
      : Promise.resolve([running]);
    return jobs
      .then((ids) => Promise.all(ids.map(stop)))
      .then(() => {
        if (!running) return;
        jobOver();
        show(say("stopped"));
        next();
      })
      .catch(fail);
  }

  function finish(id, s) {
    running = null;
    if (link) link.sent = false;
    noted(use());
    if (busy) return pc && window.Y2.finished?.(id, s, true);
    moved("");
    $("bar").value = 100;
    $("stop").hidden = $("stop-all").hidden = true;
    tape.turn(false, 1);
    $("ready").hidden = false;
    sync();
    next();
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

  window.Local.set(
    Object.fromEntries(
      Object.entries({ media: "engine", help: "help", mp3: "mp3", aac: "aac" }).map(([key, name]) => [
        key,
        new URL(tool.dataset[name], location.href).href,
      ]),
    ),
  );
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
    if (event.dataTransfer.files.length) return take(event.dataTransfer.files);
    linked(event.dataTransfer.getData("text/uri-list") || event.dataTransfer.getData("text/plain"));
  });
  function linked(text) {
    if (!text) return;
    turn("link");
    $("url").value = text.split("\n")[0].trim();
    readLink();
  }
  // Ctrl+V も、文字を書く欄の外ならどこでも: ファイル、ジャケットの画像、YouTube のリンク
  document.addEventListener("paste", (event) => {
    if (event.target.closest?.("textarea, input:not([type=file], [type=radio], [type=checkbox])")) return;
    if (event.clipboardData.files.length) {
      event.preventDefault();
      return take(event.clipboardData.files);
    }
    const text = event.clipboardData.getData("text/plain").trim();
    if (/^https?:\/\/(\S+\.)?(youtube\.com|youtu\.be)\//i.test(text)) linked(text);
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
    if (!current() || busy || $("convert").disabled) return;
    if ((side === "link" || current().source) && !typed()) return $("cut-start").focus();
    const form = choose.elements;
    keep(CHOICE, {
      use: use(),
      bitrate: Number(form.bitrate.value),
      limit: limit(),
      height: form.height?.value || "",
    });
    if (side === "file") convertFiles();
    else convertLink();
  });

  window.Y2 = { say, show, size, post, answer, words, $, tool, stopLinks };
  remember();
  tape.load(0);
  label();
  changed();
  marked();
  made();
  // サイト一覧のカードの欄などから ?url= で来たとき
  if (side === "link" && $("url").value.trim()) readLink();
  next(); // ほかのサイトへ移って戻ったとき: 動いている変換の続き
})();
