// カセットの窓: 音の形（無ければ時間の目盛り）と、切り出す始めと終わりのつまみ、いま鳴っているところ。
//   const tape = Tape(el, { onRange(start, end), onSeek(time) })
//   tape.load(duration, peaks, rate) / tape.draw() / tape.range(start, end) / tape.at(time) / tape.turn(on, part)
// つまみはキーでも動く（← → で 0.1 秒、Shift で 1 秒、PageUp / PageDown で 10 秒、Home / End で端まで）。
(() => {
  "use strict";
  const BAR = 3;
  const GAP = 2;
  /** つまみどうしの間（秒）。 */
  const LEAST = 0.2;

  function clock(seconds, tenth) {
    const all = tenth ? Math.round(seconds * 10) / 10 : Math.round(seconds);
    const h = Math.floor(all / 3600);
    const m = Math.floor((all % 3600) / 60);
    const s = all - h * 3600 - m * 60;
    const two = (n) => String(n).padStart(2, "0");
    const part = tenth && s % 1 ? s.toFixed(1).padStart(4, "0") : two(Math.round(s));
    return (h ? `${h}:${two(m)}` : m) + ":" + part;
  }

  /** 目盛りの間隔（秒）: ``most`` 本までに収まるもの。 */
  const step = (duration, most) =>
    [1, 2, 5, 10, 15, 30, 60, 120, 300, 600, 900, 1800, 3600].find((s) => duration / s <= most) || 7200;

  function Tape(el, { onRange, onSeek }) {
    const canvas = el.querySelector("canvas");
    const pen = canvas.getContext("2d");
    const from = el.querySelector("[data-end=from]");
    const to = el.querySelector("[data-end=to]");
    const head = el.querySelector(".head");
    const box = canvas.parentElement;
    let duration = 0;
    let peaks = null;
    let rate = 1;
    let start = 0;
    let end = 0;

    function draw() {
      const { width, height } = box.getBoundingClientRect();
      if (!width) return;
      const dense = Math.min(3, window.devicePixelRatio || 1);
      if (canvas.width !== Math.round(width * dense) || canvas.height !== Math.round(height * dense)) {
        canvas.width = Math.round(width * dense);
        canvas.height = Math.round(height * dense);
      }
      const look = getComputedStyle(el);
      const [on, off] = [look.getPropertyValue("--wave"), look.getPropertyValue("--wave-off")];
      pen.setTransform(dense, 0, 0, dense, 0, 0);
      pen.clearRect(0, 0, width, height);
      pen.font = `11px ${look.getPropertyValue("--mono")}`;
      const wide = pen.measureText(clock(duration)).width + 8;
      const every = step(duration, Math.max(2, Math.min(10, width / (wide + 14))));
      const middle = height / 2;
      const room = height - 34;
      if (!duration) {
        pen.fillStyle = off;
        pen.fillRect(0, middle - 1, width, 2);
        return;
      }
      const inside = (x) => (x / width) * duration >= start && (x / width) * duration <= end;
      if (peaks) {
        let top = 0;
        for (const peak of peaks) if (peak > top) top = peak;
        for (let x = 0; x < width; x += BAR + GAP) {
          const a = Math.floor((x / width) * duration * rate);
          const b = Math.max(a + 1, Math.floor(((x + BAR + GAP) / width) * duration * rate));
          let size = 0;
          for (let i = a; i < b && i < peaks.length; i++) if (peaks[i] > size) size = peaks[i];
          const tall = Math.max(2, (size / (top || 1)) * room);
          pen.fillStyle = inside(x + BAR / 2) ? on : off;
          pen.fillRect(x, middle - tall / 2, BAR, tall);
        }
      } else {
        // 音の形がわからない（YouTube の動画は変換するまで音が無い）: 物差しだけ
        for (let i = 0; (i * every) / 5 <= duration; i++) {
          const x = Math.min(width - 2, ((i * every) / 5 / duration) * width);
          const tall = i % 5 ? 14 : 34;
          pen.fillStyle = inside(x) ? on : off;
          pen.fillRect(x, middle - tall / 2, 2, tall);
        }
      }
      pen.fillStyle = off;
      for (let t = 0; t < duration; t += every) {
        const x = (t / duration) * width;
        if (x + wide < width) pen.fillText(clock(t), x + 2, height - 3);
      }
    }

    function place() {
      const percent = (t) => (duration ? (t / duration) * 100 : 0) + "%";
      box.style.setProperty("--from", percent(start));
      box.style.setProperty("--to", percent(end));
      for (const [handle, value, low, high] of [
        [from, start, 0, end - LEAST],
        [to, end, start + LEAST, duration],
      ]) {
        handle.setAttribute("aria-valuemin", Math.max(0, low).toFixed(1));
        handle.setAttribute("aria-valuemax", high.toFixed(1));
        handle.setAttribute("aria-valuenow", value.toFixed(1));
        handle.setAttribute("aria-valuetext", clock(value, true));
      }
    }

    /** 範囲を決める。``told``: 自分で動かしたとき（画面の欄にも書く）。 */
    function range(a, b, told) {
      const low = Math.max(0, Math.min(a, b, duration));
      const high = Math.min(duration, Math.max(a, b, low));
      start = Math.min(low, Math.max(0, duration - LEAST));
      end = Math.max(high, Math.min(duration, start + LEAST));
      place();
      draw();
      if (told) onRange(start, end);
    }

    const time = (event) => {
      const { left, width } = box.getBoundingClientRect();
      return Math.max(0, Math.min(1, (event.clientX - left) / width)) * duration;
    };
    const tidy = (t) => Math.round(t * 10) / 10;

    for (const handle of [from, to]) {
      handle.addEventListener("pointerdown", (event) => {
        if (!duration) return;
        event.preventDefault();
        event.stopPropagation();
        handle.focus();
        handle.setPointerCapture(event.pointerId);
        const move = (e) => {
          const t = tidy(time(e));
          if (handle === from) range(Math.min(t, end - LEAST), end, true);
          else range(start, Math.max(t, start + LEAST), true);
        };
        handle.addEventListener("pointermove", move);
        const drop = () => handle.removeEventListener("pointermove", move);
        handle.addEventListener("pointerup", drop, { once: true });
        handle.addEventListener("pointercancel", drop, { once: true });
      });
      handle.addEventListener("keydown", (event) => {
        const by = { ArrowLeft: -0.1, ArrowDown: -0.1, ArrowRight: 0.1, ArrowUp: 0.1, PageDown: -10, PageUp: 10 };
        let t = handle === from ? start : end;
        if (event.key === "Home") t = 0;
        else if (event.key === "End") t = duration;
        else if (event.key in by) t += by[event.key] * (event.shiftKey ? 10 : 1);
        else return;
        event.preventDefault();
        t = tidy(t);
        if (handle === from) range(Math.max(0, Math.min(t, end - LEAST)), end, true);
        else range(start, Math.max(t, start + LEAST), true);
      });
    }

    // 窓の中: 押したところから聴く。引きずったら、そこを切り出す範囲に
    box.addEventListener("pointerdown", (event) => {
      if (!duration || event.button) return;
      const first = event.clientX;
      const t = time(event);
      let pulled = false;
      const move = (e) => {
        if (!pulled && Math.abs(e.clientX - first) < 6) return;
        pulled = true;
        range(tidy(t), tidy(time(e)), true);
      };
      const done = () => {
        window.removeEventListener("pointermove", move);
        window.removeEventListener("pointerup", up);
        window.removeEventListener("pointercancel", done);
      };
      const up = () => {
        done();
        if (!pulled) onSeek(t);
      };
      window.addEventListener("pointermove", move);
      window.addEventListener("pointerup", up);
      window.addEventListener("pointercancel", done);
    });

    new ResizeObserver(draw).observe(box);
    new MutationObserver(draw).observe(document.documentElement, { attributeFilter: ["data-theme"] });
    matchMedia("(prefers-color-scheme: dark)").addEventListener("change", draw);

    return {
      load(seconds, shape, perSecond) {
        duration = seconds || 0;
        peaks = shape || null;
        rate = perSecond || 1;
        el.classList.toggle("loaded", !!duration);
        range(0, duration);
      },
      draw,
      range: (a, b) => range(a, b),
      get: () => [start, end],
      at(t) {
        head.hidden = t === null;
        if (t !== null) box.style.setProperty("--at", (duration ? (t / duration) * 100 : 0) + "%");
      },
      /** リールを回す。``part``: どこまで進んだか（左のテープが減り、右に巻き取られる）。 */
      turn(on, part) {
        el.classList.toggle("turning", on);
        if (part !== undefined) el.style.setProperty("--part", Math.max(0, Math.min(1, part)).toFixed(3));
      },
    };
  }

  window.Tape = Tape;
  window.Tape.clock = clock;
})();
