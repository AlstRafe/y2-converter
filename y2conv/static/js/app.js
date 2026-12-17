// 変換のページ（index.html）: リンクを読み込み → 形式と画質を選ぶ → 変換の進み具合を追う → ダウンロード。
// 文はページの言語でサーバーが渡す（#words）。スクリプトが動かなくてもページは読める（変換だけできない）。
// この端末に残すもの（localStorage）: 最後に選んだ形式と音質・画質（y2.choice）、最近作ったファイル（y2.made、
// サーバーから消えるまで）。PC アプリ（data-made）では、ファイルは PC の保存先に移り、一覧はアプリが覚えている
// （/api/made）。「開く」「フォルダーで表示」はアプリが Windows に頼む。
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
  var CHOICE = "y2.choice",
    MADE = "y2.made";
  var pc = !!tool.dataset.made; // PC アプリの中
  var lastMade = null; // PC アプリ: いま完成したファイルの ID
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

  // "1:02:03"・"2:03"・"123" → 秒。空は null、読めなければ NaN。
  function seconds(text) {
    text = (text || "").trim();
    if (!text) return null;
    if (!/^\d+(:\d{1,2}){0,2}(\.\d+)?$/.test(text)) return NaN;
    return text.split(":").reduce(function (total, part) {
      return total * 60 + Number(part);
    }, 0);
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
    var big = $("thumb-link");
    big.hidden = !info.thumbnail;
    if (info.thumbnail) big.href = "https://i.ytimg.com/vi/" + encodeURIComponent(info.id) + "/maxresdefault.jpg";
    video.hidden = false;
    $("cut-start").value = "";
    $("cut-end").value = "";
    $("cut-end").placeholder = info.duration ? clock(info.duration) : "";
    $("cut").open = false;

    var source = $("source");
    source.hidden = !info.best_audio_kbps;
    if (info.best_audio_kbps) source.textContent = say("source_kbps", { kbps: info.best_audio_kbps });

    // 画質: 最高と、それより低い高さ
    var heights = info.heights || [];
    var box = $("heights");
    box.textContent = "";
    var top = heights[0];
    chip(box, "", words.best + (top ? " (" + top + "p)" : ""), true, top);
    heights.slice(1).forEach(function (h) {
      if ([2160, 1440, 1080, 720, 480, 360, 240, 144, 4320].indexOf(h) >= 0) chip(box, String(h), h + "p", false, h);
    });
    remember();
    sizes();

    var button = choose.querySelector("button[type=submit]");
    var note = $("load-note");
    var blocked = info.is_live ? say("live") : "";
    button.disabled = !!blocked;
    var busy = info.load ? info.load.running + info.load.waiting : 0;
    note.textContent = blocked || (busy ? say("busy", { n: busy }) : "");
    note.hidden = !note.textContent;
    note.className = "hint" + (blocked ? " error" : "");
    choose.hidden = false;
    again.hidden = false;
    sync();
  }

  function chip(box, value, label, checked, height) {
    var item = document.createElement("label");
    var radio = document.createElement("input");
    radio.type = "radio";
    radio.name = "height";
    radio.value = value;
    radio.checked = checked;
    radio.dataset.height = height || "";
    var span = document.createElement("span");
    var name = document.createElement("b");
    name.textContent = label;
    span.append(name, document.createElement("small"));
    item.append(radio, span);
    box.append(item);
  }

  // 切り出す長さ（秒）。切り出さないなら動画の長さ。
  function length() {
    var start = seconds($("cut-start").value),
      end = seconds($("cut-end").value);
    var whole = current && current.duration;
    if (start == null && end == null) return whole || null;
    start = start || 0;
    end = end == null ? whole : end;
    return end > start ? end - start : null;
  }

  // 選べるものの横に大きさの目安（切り出すなら、その長さの分）。
  function sizes() {
    if (!current) return;
    var span = length();
    var part = span && current.duration ? Math.min(1, span / current.duration) : 1;
    var about = function (bytes) {
      return bytes ? say("about", { size: size(bytes) }) : "";
    };
    choose.querySelectorAll("input[name=bitrate]").forEach(function (radio) {
      radio.nextElementSibling.lastChild.textContent = span ? about(span * Number(radio.value) * 125) : "";
    });
    choose.querySelectorAll("input[name=height]").forEach(function (radio) {
      var bytes = (current.sizes || {})[radio.dataset.height];
      bytes = bytes ? bytes * part : 0;
      radio.nextElementSibling.lastChild.textContent = about(bytes);
    });
    $("m4a-size").textContent = current.audio_bytes ? about(current.audio_bytes * part) : "";
  }

  // 前に選んだ形式・音質・画質（その動画に無ければ「最高」のまま）
  function remember() {
    var choice = kept(CHOICE);
    if (!choice) return;
    var form = choose.elements;
    [
      ["format", choice.format],
      ["bitrate", String(choice.bitrate)],
      ["height", choice.height],
    ].forEach(function (pair) {
      var found = choose.querySelector("input[name=" + pair[0] + '][value="' + CSS.escape(pair[1] || "") + '"]');
      if (found) found.checked = true;
    });
    form.compat.checked = !!choice.compat;
  }

  // 切り出しの欄の下の文: 何秒を切り出すか、入れ方が違えばそう言う。違うときは "bad" を返す。
  function cutNote() {
    var note = $("cut-note");
    if (!note.dataset.text) note.dataset.text = note.textContent;
    var start = seconds($("cut-start").value),
      end = seconds($("cut-end").value);
    var bad = false,
      text = note.dataset.text;
    if (start != null || end != null) {
      bad = Number.isNaN(start) || Number.isNaN(end) || length() == null;
      text = bad ? say("bad_range") : say("range_note", { length: clock(length()) }) + " · " + text;
    }
    note.textContent = text;
    note.classList.toggle("error", bad);
    return bad ? "bad" : "";
  }

  function sync() {
    var kind = choose.elements.format.value;
    choose.querySelectorAll(".option").forEach(function (box) {
      box.hidden = box.dataset.for !== kind;
    });
    cutNote();
    sizes();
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
    keep(CHOICE, { format: body.format, bitrate: body.bitrate, height: height, compat: body.compat });
    var start = seconds($("cut-start").value),
      end = seconds($("cut-end").value);
    if (start != null || end != null) {
      if (cutNote()) return $("cut-start").focus();
      body.start = start || 0;
      body.end = end == null ? current.duration : end;
    }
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
    if (s.status === "queued" && s.paused) {
      text = say("paused");
      bar.removeAttribute("value");
    } else if (s.status === "queued") {
      text = s.ahead ? say("queued_n", { n: s.ahead }) : say("queued");
      bar.removeAttribute("value");
    } else if (s.status === "preparing") {
      text = say("preparing") + (s.percent != null ? " " + Math.floor(s.percent) + "%" : "");
      if (s.percent != null) bar.value = s.percent;
      else bar.removeAttribute("value");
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
    if (pc) return finishOnPc(id, s);
    bar.value = 100;
    jobState.textContent = say("done") + (s.filename ? " · " + s.filename : "");
    download.href = tool.dataset.jobs + encodeURIComponent(id) + "/file";
    download.textContent = say("download") + (s.size ? " (" + size(s.size) + ")" : "");
    $("expires").textContent = s.expires_in != null ? say("expires", { minutes: Math.ceil(s.expires_in / 60) }) : "";
    ready.hidden = false;
    download.focus();
    var list = (kept(MADE) || []).filter(function (item) {
      return item.id !== id;
    });
    list.unshift({
      id: id,
      name: s.filename || (current && current.title) || "",
      size: s.size || null,
      until: Date.now() + (s.expires_in || 0) * 1000,
    });
    keep(MADE, list.slice(0, 5));
    made();
  }

  // PC アプリ: 保存先に移ったファイル。「開く」「フォルダーで表示」
  function finishOnPc(id, s) {
    bar.value = 100;
    jobState.textContent = say("saved") + (s.filename ? " · " + s.filename : "");
    $("expires").textContent = s.size ? size(s.size) : "";
    lastMade = id;
    ready.hidden = false;
    $("open-file").focus();
    made();
  }

  function openMade(id, how) {
    post(tool.dataset.made + "/" + encodeURIComponent(id) + "/open", { how: how }).catch(function (error) {
      show((error && error.message) || say("missing"), "error");
      made();
    });
  }

  var searched = 0; // 検索の回: 遅れて届いた前の答えは捨てる
  function madeOnPc() {
    var field = $("made-search"),
      q = field ? field.value.trim() : "",
      round = ++searched;
    fetch(tool.dataset.made + (q ? "?q=" + encodeURIComponent(q) : ""))
      .then(answer)
      .then(function (data) {
        if (round !== searched) return;
        var box = $("made"),
          ul = $("made-list");
        ul.textContent = "";
        (data.items || []).forEach(function (item) {
          var li = document.createElement("li");
          var name = document.createElement(item.exists ? "button" : "span");
          name.textContent = item.name;
          var note = document.createElement("span");
          note.className = "hint";
          note.textContent = item.exists
            ? (item.size ? size(item.size) + " · " : "") +
              new Date(item.at * 1000).toLocaleString(document.documentElement.lang, {
                dateStyle: "short",
                timeStyle: "short",
              })
            : say("missing");
          if (item.exists) {
            name.type = "button";
            name.className = "more made-open";
            name.addEventListener("click", function () {
              openMade(item.id, "open");
            });
            var where = document.createElement("button");
            where.type = "button";
            where.className = "more";
            where.textContent = say("show");
            where.addEventListener("click", function () {
              openMade(item.id, "show");
            });
            li.append(name, note, where);
          } else {
            li.className = "gone";
            li.append(name, " ", note);
          }
          ul.append(li);
        });
        $("made-title").textContent = say("made_title");
        $("made-folder").textContent = data.folder || "";
        $("made-none").hidden = !!ul.children.length || !q;
        box.hidden = !ul.children.length && !q;
        folders(data.folders);
      })
      .catch(function () {
        // 一覧が読めない: 出さないだけ
      });
  }

  // PC アプリ: まとめて変換。リンクを動画に広げ（/api/batch）、1 本ずつ順番待ちに入れ、それぞれの進み具合を出す
  function batchOnPc() {
    var form = $("batch-form"),
      list = $("batch-list"),
      note = $("batch-note");
    if (!form) return;
    var rows = [];
    function label(row, s) {
      var name = (s && (s.filename || s.title)) || row.title || row.url;
      var text = say(s ? s.status : "queued");
      if (s && s.status === "downloading" && s.percent != null) text += " " + Math.floor(s.percent) + "%";
      if (s && s.status === "done") text = say("saved");
      if (s && s.status === "error") text = s.message || say("other");
      row.li.textContent = name + " · " + text;
      row.li.className = s ? s.status : "";
    }
    function watch() {
      var open = rows.filter(function (row) {
        return row.id && !row.over;
      });
      note.textContent = say("batch_done", {
        done: rows.filter(function (row) {
          return row.over;
        }).length,
        n: rows.length,
      });
      if (!open.length) {
        made();
        return;
      }
      Promise.all(
        open.map(function (row) {
          return fetch(tool.dataset.jobs + encodeURIComponent(row.id))
            .then(answer)
            .then(function (s) {
              label(row, s);
              if (s.status === "done" || s.status === "error") {
                row.over = true;
                if (s.status === "done") made();
              }
            })
            .catch(function () {
              row.over = true;
            });
        }),
      ).then(function () {
        setTimeout(
          watch,
          open.every(function (row) {
            return row.over;
          })
            ? 0
            : 1000,
        );
      });
    }
    form.addEventListener("submit", function (event) {
      event.preventDefault();
      var kind = form.querySelector("input[name=batch-format]:checked").value;
      note.textContent = say("loading");
      post(tool.dataset.batch, { text: $("batch-text").value })
        .then(function (data) {
          list.textContent = "";
          list.hidden = false;
          rows = data.videos.map(function (video) {
            var li = document.createElement("li");
            list.append(li);
            var row = { url: video.url, title: video.title, li: li };
            label(row, null);
            return row;
          });
          note.textContent = say("batch_found", { n: rows.length });
          // 順に入れる（サーバーの順番待ちが 1 本ずつ変換する）
          return rows.reduce(function (chain, row) {
            return chain.then(function () {
              var body = { url: row.url, format: kind, bitrate: 320 };
              return post(tool.dataset.convert, body)
                .then(function (made) {
                  row.id = made.id;
                })
                .catch(function (error) {
                  row.over = true;
                  label(row, { status: "error", message: error && error.message });
                });
            });
          }, Promise.resolve());
        })
        .then(watch)
        .catch(function (error) {
          note.textContent = (error && error.message) || "";
        });
    });
  }

  // PC アプリ: 音声・動画の保存先（別に選んでいなければ「全部と同じ」）
  function folders(found) {
    if (!found) return;
    ["audio", "video"].forEach(function (which) {
      var span = $("folder-" + which);
      if (!span) return;
      span.textContent = found[which] || say("same_as_all") + " (" + (found.all || "") + ")";
      var undo = document.querySelector('[data-reset="' + which + '"]');
      if (undo) undo.hidden = !found[which];
    });
  }

  // PC アプリ: 保存先と変換の設定（/api/prefs）
  function prefsOnPc() {
    var box = $("prefs");
    if (!box) return;
    function fill(data) {
      box.querySelectorAll("[data-pref]").forEach(function (check) {
        check.checked = !!data.prefs[check.dataset.pref];
      });
      folders(data.folders);
    }
    fetch(box.dataset.api)
      .then(answer)
      .then(fill)
      .catch(function () {});
    box.addEventListener("change", function (event) {
      var check = event.target;
      if (!check.dataset || !check.dataset.pref) return;
      var body = {};
      body[check.dataset.pref] = check.checked;
      post(box.dataset.api, body)
        .then(function (data) {
          fill(data);
          show(say("saved_choice"));
        })
        .catch(function (error) {
          check.checked = !check.checked;
          show((error && error.message) || "", "error");
        });
    });
    box.addEventListener("click", function (event) {
      var button = event.target.closest("button");
      if (!button) return;
      var call = button.dataset.choose
        ? post(tool.dataset.choose, { for: button.dataset.choose })
        : button.dataset.reset
          ? post(box.dataset.reset, { for: button.dataset.reset })
          : null;
      if (!call) return;
      call
        .then(function (data) {
          folders(data.folders);
          if (data.changed) show(say("folder_changed"));
        })
        .catch(function (error) {
          show((error && error.message) || "", "error");
        });
    });
  }

  // PC アプリ: 再生リストの見回り（/api/watch）
  function watchOnPc() {
    var box = $("watch"),
      form = $("watch-form"),
      list = $("watch-list"),
      note = $("watch-note");
    if (!box) return;
    function when(seconds) {
      return new Date(seconds * 1000).toLocaleString(document.documentElement.lang, {
        dateStyle: "short",
        timeStyle: "short",
      });
    }
    function fill(data) {
      list.textContent = "";
      (data.items || []).forEach(function (item) {
        var li = document.createElement("li");
        var name = document.createElement("b");
        name.textContent = (item.title || item.url) + " · " + item.kind.toUpperCase();
        var hint = document.createElement("span");
        hint.className = "hint";
        hint.textContent =
          say("watch_seen", { n: item.count }) +
          " · " +
          say("watch_next", { time: when(item.next) }) +
          (item.problem ? " · " + (words[item.problem] || item.problem) : "");
        var check = document.createElement("button");
        check.type = "button";
        check.className = "more";
        check.textContent = say("check_now");
        check.addEventListener("click", function () {
          check.disabled = true;
          post(box.dataset.api + "/" + item.id + "/check", {})
            .then(function (data) {
              fill(data);
              note.textContent = say("watch_checked", { n: data.started });
            })
            .catch(function (error) {
              check.disabled = false;
              note.textContent = (error && error.message) || "";
            });
        });
        var remove = document.createElement("button");
        remove.type = "button";
        remove.className = "more";
        remove.textContent = say("remove");
        remove.addEventListener("click", function () {
          post(box.dataset.api + "/" + item.id + "/remove", {})
            .then(fill)
            .catch(function () {});
        });
        li.append(name, " ", hint, " ", check, " ", remove);
        list.append(li);
      });
      list.hidden = !list.children.length;
    }
    fetch(box.dataset.api)
      .then(answer)
      .then(fill)
      .catch(function () {});
    form.addEventListener("submit", function (event) {
      event.preventDefault();
      var picked = form.querySelector("input[name=watch-format]:checked");
      note.textContent = say("loading");
      post(box.dataset.api, {
        url: $("watch-url").value.trim(),
        format: picked ? picked.value : "mp3",
        hours: Number($("watch-hours").value),
        everything: $("watch-all").checked,
      })
        .then(function (data) {
          fill(data);
          $("watch-url").value = "";
          note.textContent = say("watch_added");
        })
        .catch(function (error) {
          note.textContent = (error && error.message) || "";
        });
    });
  }

  // この端末で最近作ったもの（サーバーから消えるまで、5 件まで）
  function made() {
    if (pc) return madeOnPc();
    var now = Date.now();
    var list = (kept(MADE) || []).filter(function (item) {
      return item && item.until > now && /^[0-9a-f]{32}$/.test(item.id);
    });
    keep(MADE, list);
    var box = $("made"),
      ul = $("made-list");
    ul.textContent = "";
    list.forEach(function (item) {
      var li = document.createElement("li");
      var a = document.createElement("a");
      a.href = tool.dataset.jobs + item.id + "/file";
      a.setAttribute("download", "");
      a.textContent = item.name;
      var note = document.createElement("span");
      note.className = "hint";
      note.textContent =
        (item.size ? size(item.size) + " · " : "") + say("expires", { minutes: Math.ceil((item.until - now) / 60000) });
      li.append(a, " ", note);
      ul.append(li);
    });
    $("made-title").textContent = say("recent_title");
    box.hidden = !list.length;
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
  choose.addEventListener("input", function (event) {
    if (event.target.name === "start" || event.target.name === "end") sync();
  });
  // スマホでは長押しより早い「貼り付け」（読めるブラウザーだけに出す）
  var paste = $("paste");
  if (navigator.clipboard && navigator.clipboard.readText) {
    paste.hidden = false;
    paste.addEventListener("click", function () {
      navigator.clipboard
        .readText()
        .then(function (text) {
          input.value = (text || "").trim();
          if (input.value) fetchInfo();
        })
        .catch(function () {
          show(say("paste_failed"), "error");
          input.focus();
        });
    });
  }
  made();
  if (pc) {
    $("open-file").addEventListener("click", function () {
      if (lastMade) openMade(lastMade, "open");
    });
    $("show-file").addEventListener("click", function () {
      if (lastMade) openMade(lastMade, "show");
    });
    var pick = $("choose-folder");
    if (pick)
      pick.addEventListener("click", function () {
        post(tool.dataset.choose, {})
          .then(function (data) {
            if (data.changed) show(say("folder_changed"));
            made();
          })
          .catch(function (error) {
            show((error && error.message) || "", "error");
          });
      });
    batchOnPc();
    prefsOnPc();
    watchOnPc();
    var search = $("made-search"),
      typing = 0;
    if (search)
      search.addEventListener("input", function () {
        clearTimeout(typing);
        typing = setTimeout(madeOnPc, 200);
      });
    $("open-folder").addEventListener("click", function () {
      post(tool.dataset.folder, {}).catch(function (error) {
        show((error && error.message) || "", "error");
      });
    });
  }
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
