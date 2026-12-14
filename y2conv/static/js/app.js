// 変換のページ（index.html）: リンクを読み込み → 形式と画質を選ぶ → 変換の進み具合を追う → ダウンロード。
// 文はページの言語でサーバーが渡す（#words）。スクリプトが動かなくてもページは読める（変換だけできない）。
(function () {
  "use strict";
  var tool = document.getElementById("tool");
  if (!tool) return;
  var words = JSON.parse(document.getElementById("words").textContent);
  var $ = function (id) {
    return document.getElementById(id);
  };
  var load = $("load"),
    input = $("url"),
    state = $("state"),
    video = $("video"),
    choose = $("choose"),
    job = $("job"),
    bar = $("bar"),
    jobState = $("job-state"),
    ready = $("ready"),
    download = $("download"),
    again = $("again");
  var canConvert = tool.dataset.can === "1";
  var current = null; // 読み込んだ動画の情報
  var polling = 0;
  var loading = false;

  function say(key, values) {
    var text = words[key] || words.other || "";
    Object.keys(values || {}).forEach(function (name) {
      text = text.replace("{" + name + "}", values[name]);
    });
    return text;
  }

  function show(message, kind) {
    state.textContent = message || "";
    state.className = "state" + (kind ? " " + kind : "");
    state.hidden = !message;
  }

  function clock(seconds) {
    seconds = Math.max(0, Math.round(seconds));
    var h = Math.floor(seconds / 3600),
      m = Math.floor((seconds % 3600) / 60),
      s = seconds % 60;
    var two = function (n) {
      return (n < 10 ? "0" : "") + n;
    };
    return h ? h + ":" + two(m) + ":" + two(s) : m + ":" + two(s);
  }

  function size(bytes) {
    if (bytes == null) return "";
    var units = ["B", "KB", "MB", "GB"],
      i = 0;
    while (bytes >= 1024 && i < units.length - 1) {
      bytes /= 1024;
      i++;
    }
    return (i ? bytes.toFixed(bytes < 10 ? 1 : 0) : bytes) + " " + units[i];
  }

  // JSON を送り、答えの JSON を返す。失敗は {error, message} を投げる。
  function post(url, body) {
    return fetch(url, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    }).then(answer);
  }

  function answer(response) {
    return response
      .json()
      .catch(function () {
        return { error: "offline" };
      })
      .then(function (data) {
        if (!response.ok) throw data;
        return data;
      });
  }

  function fail(error) {
    var message = (error && error.message) || say(error && error.error ? error.error : "offline");
    show(message, "error");
  }

  // --- 読み込み ---------------------------------------------------------------

  function reset(keepInput) {
    current = null;
    polling++;
    video.hidden = true;
    choose.hidden = true;
    job.hidden = true;
    ready.hidden = true;
    again.hidden = true;
    show("");
    if (!keepInput) {
      input.value = "";
      input.focus();
    }
  }

  function fetchInfo() {
    var url = input.value.trim();
    if (!url) {
      show(say("bad_url"), "error");
      input.focus();
      return;
    }
    if (loading) return;
    reset(true);
    loading = true;
    load.setAttribute("aria-busy", "true");
    show(say("loading"), "busy");
    post(tool.dataset.info, { url: url })
      .then(function (info) {
        current = info;
        current.url = url;
        show("");
        fill(info);
      })
      .catch(fail)
      .then(function () {
        loading = false;
        load.removeAttribute("aria-busy");
      });
  }

  function fill(info) {
    $("title").textContent = info.title;
    var meta = [];
    if (info.uploader) meta.push(info.uploader);
    if (info.duration) meta.push(clock(info.duration));
    $("meta").textContent = meta.join(" · ");
    var thumb = $("thumb");
    thumb.hidden = !info.thumbnail;
    if (info.thumbnail) thumb.src = info.thumbnail;
    video.hidden = false;

    var source = $("source");
    source.hidden = !info.best_audio_kbps;
    if (info.best_audio_kbps) source.textContent = say("source_kbps", { kbps: info.best_audio_kbps });

    // 画質: 最高（上限があればその高さまで）と、それより低い高さ
    var limit = info.limits && info.limits.height;
    var heights = (info.heights || []).filter(function (h) {
      return !limit || h <= limit;
    });
    var box = $("heights");
    box.textContent = "";
    var top = heights.length ? heights[0] : limit;
    chip(box, "", words.best + (top ? " (" + top + "p)" : ""), true);
    heights.slice(1).forEach(function (h) {
      if ([2160, 1440, 1080, 720, 480, 360, 240, 144, 4320].indexOf(h) >= 0) chip(box, String(h), h + "p", false);
    });

    var button = choose.querySelector("button[type=submit]");
    var note = $("load-note");
    var tooLong = info.limits && info.limits.seconds && info.duration > info.limits.seconds;
    var blocked = info.is_live ? say("live") : tooLong ? say("too_long") : !canConvert ? say("owner_only") : "";
    button.disabled = !!blocked;
    var busy = info.load ? info.load.running + info.load.waiting : 0;
    note.textContent = blocked || (busy ? say("busy", { n: busy }) : "");
    note.hidden = !note.textContent;
    note.className = "hint" + (blocked ? " error" : "");
    choose.hidden = false;
    again.hidden = false;
    sync();
  }

  function chip(box, value, label, checked) {
    var item = document.createElement("label");
    var radio = document.createElement("input");
    radio.type = "radio";
    radio.name = "height";
    radio.value = value;
    radio.checked = checked;
    var span = document.createElement("span");
    span.textContent = label;
    item.append(radio, span);
    box.append(item);
  }

  function sync() {
    var kind = choose.elements.format.value;
    choose.querySelectorAll(".option").forEach(function (box) {
      box.hidden = box.dataset.for !== kind;
    });
  }

  // --- 変換 -------------------------------------------------------------------

  function start() {
    if (!current) return;
    var form = choose.elements;
    var height = form.height ? form.height.value : "";
    var body = {
      url: current.url,
      format: form.format.value,
      bitrate: Number(form.bitrate.value),
      max_height: height ? Number(height) : null,
      compat: form.compat.checked,
    };
    var button = choose.querySelector("button[type=submit]");
    button.disabled = true;
    show("");
    post(tool.dataset.convert, body)
      .then(function (made) {
        choose.hidden = true;
        job.hidden = false;
        ready.hidden = true;
        bar.removeAttribute("value");
        jobState.textContent = say("queued");
        follow(made.id, ++polling, 0);
      })
      .catch(function (error) {
        button.disabled = false;
        fail(error);
      });
  }

  function follow(id, round, count) {
    if (round !== polling) return; // 別の動画にした
    fetch(tool.dataset.jobs + encodeURIComponent(id), { cache: "no-store" })
      .then(answer)
      .then(function (s) {
        if (round !== polling) return;
        if (s.status === "done") return finish(id, s);
        if (s.status === "error") {
          job.hidden = true;
          choose.hidden = false;
          choose.querySelector("button[type=submit]").disabled = false;
          return show(s.message || say(s.error), "error");
        }
        progress(s);
        setTimeout(follow, count < 30 ? 1000 : 2000, id, round, count + 1);
      })
      .catch(function (error) {
        if (round !== polling) return;
        if (error && error.error === "gone") {
          job.hidden = true;
          return fail(error);
        }
        setTimeout(follow, 3000, id, round, count + 1); // 再起動中など: 少し待ってもう一度
      });
  }

  function progress(s) {
    var text;
    if (s.status === "queued") {
      text = s.ahead ? say("queued_n", { n: s.ahead }) : say("queued");
      bar.removeAttribute("value");
    } else if (s.status === "converting") {
      text = say("converting");
      bar.removeAttribute("value");
    } else {
      text = say("downloading") + (s.percent != null ? " " + Math.floor(s.percent) + "%" : "");
      if (s.percent != null) bar.value = s.percent;
      if (s.eta) text += " · " + say("left", { time: clock(s.eta) });
    }
    jobState.textContent = text;
  }

  function finish(id, s) {
    bar.value = 100;
    jobState.textContent = say("done") + (s.filename ? " · " + s.filename : "");
    download.href = tool.dataset.jobs + encodeURIComponent(id) + "/file";
    download.textContent = say("download") + (s.size ? " (" + size(s.size) + ")" : "");
    $("expires").textContent = s.expires_in != null ? say("expires", { minutes: Math.ceil(s.expires_in / 60) }) : "";
    ready.hidden = false;
    download.focus();
  }

  // --- つなぐ -----------------------------------------------------------------

  load.addEventListener("submit", function (event) {
    event.preventDefault();
    fetchInfo();
  });
  // 貼ったらすぐ読み込む（値が入ってから）
  input.addEventListener("paste", function () {
    setTimeout(function () {
      if (input.value.trim()) fetchInfo();
    }, 0);
  });
  choose.addEventListener("change", sync);
  choose.addEventListener("submit", function (event) {
    event.preventDefault();
    start();
  });
  $("reset").addEventListener("click", function () {
    reset(false);
  });
  // サイト一覧のカードの欄から ?url= で来たとき
  if (input.value.trim()) fetchInfo();
})();
