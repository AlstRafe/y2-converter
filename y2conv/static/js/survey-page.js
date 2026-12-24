// 変換のしかた診断（/survey）: 設問は survey-data.js、出し方と採点は survey.js（全サイト共通、元は home-page）。
(() => {
  "use strict";
  const el = document.getElementById("survey");
  const survey = window.SURVEY;
  if (!el || !window.Survey || !survey) return;

  /** 変換のページが残した「いつ何を作ったか」（deck.js の y2.did: 使いみちか、使ったもの → 時刻）。 */
  const did = (() => {
    try {
      return JSON.parse(localStorage.getItem("y2.did")) || {};
    } catch {
      return {}; // 残っていないか、読めない
    }
  })();
  /** 作った跡があれば終わりにする課題。聴き比べや機器での確認が要るものは、自分で印を付ける。 */
  const SHOWN = {
    quiet: "quiet",
    cut: "cut",
    batch: "batch",
    ring: "ring",
    voice: "voice",
    send: "send",
    join: "join",
  };
  const done = (task, since) => task.id in SHOWN && did[SHOWN[task.id]] > since;

  /** 結果の使いみちを、変換のページで最初から選ばれるようにする（deck.js の remember が読む y2.choice）。 */
  function act(result) {
    const type = survey.types.find((t) => t.name[0] === result.type.name[0]);
    if (!type || !type.choice) return null;
    return {
      label: [
        "この形式を最初から選んでおく",
        "이 형식을 기본으로 선택해 두기",
        "Make this my default format",
        "預設選用這個格式",
      ],
      done: [
        "次の変換から、この形式が選ばれています。",
        "다음 변환부터 이 형식이 선택되어 있습니다.",
        "It will be selected from your next conversion.",
        "下次轉檔時會先選好這個格式。",
      ],
      run() {
        try {
          localStorage.setItem("y2.choice", JSON.stringify(type.choice));
        } catch {
          // 保存できない（プライベートモードなど）: 選びなおすだけ
        }
      },
    };
  }

  window.Survey.mount(el, survey, { base: el.dataset.base, home: el.dataset.summary, act, done });
})();
