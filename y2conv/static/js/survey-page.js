// 変換のしかた診断（/survey）: 設問は survey-data.js、出し方と採点は survey.js（全サイト共通、元は home-page）。
(() => {
  "use strict";
  const el = document.getElementById("survey");
  const survey = window.SURVEY;
  if (!el || !window.Survey || !survey) return;

  /** 結果の形式を、変換の欄で最初から選ばれるようにする（app.js の remember が読む y2.choice）。 */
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

  // 変換できる場所（PC アプリと、自分で動かすサーバー）だけ: 公開サイトは案内だけで、選んでおく欄が無い
  const convert = "convert" in el.dataset;
  window.Survey.mount(el, survey, { base: el.dataset.base, home: el.dataset.summary, act: convert ? act : null });
})();
