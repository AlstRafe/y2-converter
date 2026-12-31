// PC アプリ（Hangar）の中だけ: 保存したファイルの一覧と「開く」「フォルダーで表示」、まとめて変換、再生リストの見回り、
// 保存先と変換の設定。変換そのものは deck.js。ファイルを開くのはアプリが Windows に頼む（/api/made/…/open）。
(function () {
  "use strict";
  var Y2 = window.Y2;
  if (!Y2) return;
  var { say, show, size, post, answer, words, $, tool } = Y2;
  var lastMade = null; // いま完成したファイルの ID

  // PC アプリ: 保存先に移ったファイル。「開く」「フォルダーで表示」
  Y2.finished = function (id, s, quiet) {
    if (quiet) return made(); // 手元のファイルの変換中: 一覧に足すだけ
    $("job-state").textContent = say("saved") + (s.filename ? " · " + s.filename : "");
    $("expires").textContent = s.size ? size(s.size) : "";
    lastMade = id;
    if (!document.activeElement || document.activeElement === document.body) $("open-file").focus();
    made();
  };

  function openMade(id, how) {
    post(tool.dataset.made + "/" + encodeURIComponent(id) + "/open", { how: how }).catch(function (error) {
      show((error && error.message) || say("missing"), "error");
      made();
    });
  }

  var searched = 0; // 検索の回: 遅れて届いた前の答えは捨てる
  function made() {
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
      $("batch-stop").hidden = !open.length;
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
    $("batch-stop").addEventListener("click", function () {
      Y2.stopLinks(true);
    });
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
  var typing = 0;
  $("made-search").addEventListener("input", function () {
    clearTimeout(typing);
    typing = setTimeout(made, 200);
  });
  $("open-folder").addEventListener("click", function () {
    post(tool.dataset.folder, {}).catch(function (error) {
      show((error && error.message) || "", "error");
    });
  });
  made();
  batchOnPc();
  prefsOnPc();
  watchOnPc();
})();
