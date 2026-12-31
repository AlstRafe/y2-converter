// Every page in every language at phone to desktop widths, light and dark: no console errors, nothing wider than the
// screen, a one-line header, no Japanese in the other languages, and the whole convert flow (tests/ui/serve.py).
//   node tests/ui/check.js http://127.0.0.1:5077
const fs = require("fs");
const { chromium } = require("playwright");

const base = process.argv[2] || "http://127.0.0.1:5077";
const LANGS = ["ja", "ko", "en-GB", "zh-TW"];
const WIDTHS = [360, 390, 768, 1024, 1440];
const PAGES = ["/", "/?side=file", "/?side=link", "/survey", "/changes", "/nothing"];
const KANA = /[ぁ-ヿ]/;
const problems = [];

/** Nothing of the tool in Japanese in the other languages, and nothing wider than the screen. */
async function look(page, where, sample) {
  const seen = await page.evaluate(() => ({
    text: document.querySelector("#tool").innerText,
    wide: document.documentElement.scrollWidth - window.innerWidth,
  }));
  if (seen.wide > 0) problems.push(`${where}: ${seen.wide}px wider than the screen`);
  if (!where.startsWith("ja") && KANA.test(seen.text.replace(sample, "")))
    problems.push(`${where}: Japanese in the tool: ${seen.text}`);
}

/** The public site: YouTube goes to the PC app, with the video's own link to copy. */
async function handOver(page, where) {
  await page.fill("#url", "https://youtu.be/dQw4w9WgXcQ?si=abc&t=10");
  if ((await page.innerText("#hand-link")) !== "https://www.youtube.com/watch?v=dQw4w9WgXcQ")
    problems.push(`${where}: the link to copy is ${await page.innerText("#hand-link")}`);
  if (await page.isDisabled("#copy")) problems.push(`${where}: the link cannot be copied`);
  await look(page, `${where} hand over`);
}

/** A YouTube link through the server's (or the PC app's) API. */
async function link(page, where, pc) {
  await page.fill("#url", "https://www.youtube.com/watch?v=dQw4w9WgXcQ");
  await page.click("#load button[type=submit]");
  await page.waitForSelector("#title:not([disabled])");
  await page.click(".use:has(input[value=mp4])");
  if ((await page.locator("#heights label").count()) < 2) problems.push(`${where}: no heights to choose`);
  // a part only: the sizes follow the length (1 minute of 3:33)
  const third = page.locator("#heights label").nth(2);
  const whole = await third.innerText();
  await page.fill("#cut-start", "1:00");
  await page.fill("#cut-end", "2:00");
  await page.press("#cut-end", "Tab");
  const part = await third.innerText();
  if (!/\d/.test(whole) || whole === part) problems.push(`${where}: sizes do not follow the cut (${whole} / ${part})`);
  await page.click("#convert");
  await page.waitForSelector("#ready:not([hidden])", { timeout: 20000 });
  if (pc) {
    await page.click("#open-file");
    await page.waitForSelector("#made-list li button");
    const error = page.locator("#state.error:not([hidden])");
    if (await error.count()) problems.push(`${where}: opening the saved file failed: ${await error.innerText()}`);
  } else {
    const href = await page.getAttribute("#download", "href");
    if (!/\/api\/jobs\/[0-9a-f]{32}\/file$/.test(href)) problems.push(`${where}: download link ${href}`);
  }
  if (!(await page.locator("#made-list li").count())) problems.push(`${where}: the made file is not listed`);
  await look(page, `${where} link`, "見本の動画");
}

/** A conversion goes on while the visitor is on another page: back here it shows again, and can be stopped. */
async function away(page, where) {
  await page.fill("#url", "https://www.youtube.com/watch?v=slowslowslo");
  await page.click("#load button[type=submit]");
  await page.waitForSelector("#convert:not([disabled])");
  await page.click("#convert");
  await page.waitForSelector("#stop:not([hidden])");
  await page.waitForFunction(() => /10%/.test(document.getElementById("job-state").textContent));
  await look(page, `${where} running`, "見本の動画");
  await page.goto(base + "/changes");
  await page.goto(base + "/");
  await page.waitForFunction(() => /10%/.test(document.getElementById("job-state").textContent), null, {
    timeout: 5000,
  });
  if (!(await page.locator("#stop").isVisible())) problems.push(`${where}: back on the page, nothing stops it`);
  await page.click("#stop");
  await page.waitForSelector("#job", { state: "hidden" });
  if (!(await page.innerText("#state"))) problems.push(`${where}: not said that it was stopped`);
  await page.waitForTimeout(1500);
  if (await page.locator("#job").isVisible()) problems.push(`${where}: stopped, but it goes on`);
}

/** One's own file, converted in the browser: the sample sound, its silence cut off, as an MP3 of the right length. */
async function file(page, where) {
  await page.goto(base + "/?side=file&use=mp3&level=1"); // as the search over all sites opens it (y2conv/find.py)
  await page.click("#sample");
  await page.waitForSelector("#quiet:not([hidden])");
  if (!(await page.isChecked("[name=level]"))) problems.push(`${where}: opening a file took the mark off`);
  await page.click("#quiet");
  await page.focus("[data-end=to]");
  await page.keyboard.press("Shift+ArrowLeft");
  await page.fill("#title", "A/B: sample?");
  await page.click("#convert");
  await page.waitForSelector("#out-list li a", { timeout: 30000 });
  const made = await page.evaluate(async () => {
    const save = document.querySelector("#out-list a");
    const sound = document.querySelector("#out-list audio");
    if (!(sound.duration > 0)) await new Promise((resolve) => sound.addEventListener("loadedmetadata", resolve));
    return { name: save.download, length: sound.duration };
  });
  if (made.name !== "A B sample.mp3") problems.push(`${where}: the file is called ${made.name}`);
  if (Math.abs(made.length - 23) > 1) problems.push(`${where}: the MP3 is ${made.length} s long`);
  await look(page, `${where} file`);
}

/** A WAV file of one note. */
function tone(hertz, seconds, rate = 44100) {
  const data = Buffer.alloc(44 + rate * seconds * 2);
  data.write("RIFF", 0);
  data.writeUInt32LE(data.length - 8, 4);
  data.write("WAVEfmt ", 8);
  data.writeUInt32LE(16, 16);
  data.writeUInt16LE(1, 20); // PCM
  data.writeUInt16LE(1, 22); // one channel
  data.writeUInt32LE(rate, 24);
  data.writeUInt32LE(rate * 2, 28);
  data.writeUInt16LE(2, 32);
  data.writeUInt16LE(16, 34);
  data.write("data", 36);
  data.writeUInt32LE(data.length - 44, 40);
  for (let i = 0; i < rate * seconds; i++)
    data.writeInt16LE(Math.round(9000 * Math.sin((2 * Math.PI * hertz * i) / rate)), 44 + i * 2);
  return data;
}

/** What was chosen, once every file has been read: how long each is, or why it cannot be read. */
async function listed(page, count) {
  await page.waitForFunction(
    (n) => {
      const notes = [...document.querySelectorAll("#files li small")];
      return notes.length === n && notes.every((note) => note.textContent);
    },
    count,
    { timeout: 20000 },
  );
  return page.$$eval("#files li", (rows) =>
    rows.map((li) => (li.className === "bad" ? "bad" : li.children[1].innerText)),
  );
}

/** Several at once: a file that cannot be read stops nothing, and two sounds become one MP3 from the button at hand. */
async function several(page, where) {
  await page.goto(base + "/?side=file&use=voice");
  await page.setInputFiles("#file", [
    { name: "broken.mp4", mimeType: "video/mp4", buffer: Buffer.from("not a video") },
    { name: "one.wav", mimeType: "audio/wav", buffer: tone(440, 2) },
    { name: "two.wav", mimeType: "audio/wav", buffer: tone(880, 3, 22050) },
  ]);
  const rows = await listed(page, 3);
  if (rows.join() !== "bad,0:02,0:03") problems.push(`${where}: the three files read as ${rows}`);
  await page
    .waitForFunction(() => document.querySelector("#title").value === "one", null, { timeout: 5000 })
    .catch(() => {
      problems.push(`${where}: the first file that can be read is not open`);
    });
  if (!(await page.$('#state a[href="#help-read"]')))
    problems.push(`${where}: nothing leads from the bad file to what can be read`);
  if (!(await page.isVisible("#dock-go"))) problems.push(`${where}: no convert button at hand on a phone`);
  await page.check("#join-row input");
  await look(page, `${where} several`);
  await page.evaluate(() => scrollTo(0, 0)); // back to the files, away from the button itself
  await page.click("#dock-go", { timeout: 5000 });
  await page.waitForSelector("#out-list li a", { timeout: 30000 });
  await page.waitForSelector("#stop", { state: "hidden" });
  const made = await length(page);
  if ((await page.locator("#out-list li").count()) !== 1 || Math.abs(made - 5) > 0.3)
    problems.push(`${where}: the joined MP3 is ${made} s long`);
}

/** How long the newest file plays. */
const length = (page) =>
  page.evaluate(async () => {
    const sound = document.querySelector("#out-list audio, #out-list video");
    if (!(sound.duration > 0)) await new Promise((resolve) => sound.addEventListener("loadedmetadata", resolve));
    return sound.duration;
  });

/** A screen recording (WebM, no length in its header) made into an MP4 that fits in 10 MB, and its sound into an M4A:
 *  Chromium on Linux has no AAC encoder of its own, so this is the one in static/vendor. */
async function film(page, where) {
  await page.goto(base + "/?side=file&use=send");
  await page.click("h1"); // sound may start only after a touch
  await page.evaluate(async () => {
    const canvas = Object.assign(document.createElement("canvas"), { width: 640, height: 360 });
    const pen = canvas.getContext("2d");
    const audio = new AudioContext();
    const note = audio.createOscillator();
    const ear = audio.createMediaStreamDestination();
    note.connect(ear);
    note.start();
    let n = 0;
    const draw = setInterval(() => {
      pen.fillStyle = `hsl(${(n * 3) % 360} 80% 50%)`;
      pen.fillRect(0, 0, 640, 360);
      pen.fillStyle = "#000";
      pen.fillRect((n++ * 7) % 600, 150, 40, 40);
    }, 33);
    const recorder = new MediaRecorder(
      new MediaStream([...canvas.captureStream(30).getTracks(), ...ear.stream.getTracks()]),
      { mimeType: "video/webm" },
    );
    const parts = [];
    recorder.ondataavailable = ({ data }) => parts.push(data);
    recorder.start();
    await new Promise((resolve) => setTimeout(resolve, 2500));
    await new Promise((resolve) => {
      recorder.onstop = resolve;
      recorder.stop();
    });
    clearInterval(draw);
    const files = new DataTransfer();
    files.items.add(new File(parts, "screen.webm", { type: "video/webm" }));
    const input = document.querySelector("#file");
    input.files = files.files;
    input.dispatchEvent(new Event("change", { bubbles: true }));
  });
  await page.waitForSelector("#title:not([disabled])");
  for (const [use, name] of [
    ["send", "screen.mp4"],
    ["m4a", "screen.m4a"],
  ]) {
    if (await page.isDisabled(`input[value=${use}]`)) {
      problems.push(`${where}: “${use}” cannot be chosen: ${await page.innerText(`.use:has([value=${use}]) .much`)}`);
      continue;
    }
    await page.click(`.use:has(input[value=${use}])`);
    if (use === "send") await page.click("#mb label:first-child");
    await page.click("#convert");
    await page.waitForSelector(`#out-list a[download="${name}"]`, { timeout: 60000 });
    await page.waitForSelector("#stop", { state: "hidden" });
    const [saved] = await Promise.all([page.waitForEvent("download"), page.click(`#out-list a[download="${name}"]`)]);
    const made = fs.readFileSync(await saved.path());
    if (made.length > 10e6) problems.push(`${where}: ${name} is ${made.length} bytes`);
    // What was made is opened again by the page itself (this Chromium may not play H.264 or AAC)
    await page.setInputFiles("#file", { name, mimeType: "video/mp4", buffer: made });
    await page
      .waitForFunction(
        (said) => document.querySelector("#meta").textContent.includes(said),
        use === "send" ? "AVC" : "AAC",
        { timeout: 10000 },
      )
      .catch(() => problems.push(`${where}: ${name} reads as something else`));
    const [, seconds] = /^0:0(\d)/.exec(await page.innerText("#meta")) || [];
    if (!(seconds >= 2 && seconds <= 3)) problems.push(`${where}: ${name} is ${await page.innerText("#meta")}`);
  }
}

/** What moves by itself once a page has opened (layout shift): a first visitor gets the scripts a moment after the first
 *  screen, so they are held back here. What they fill in needs its place in the page from the start. */
async function still(browser) {
  for (const width of [390, 1366]) {
    const context = await browser.newContext({ viewport: { width, height: 760 }, locale: "ja" });
    await context.addCookies([{ name: "lang", value: "ja", url: base }]);
    await context.addInitScript(() => {
      window.moved = [];
      new PerformanceObserver((list) => {
        for (const entry of list.getEntries()) {
          const node = entry.sources[0] && entry.sources[0].node;
          const element = node && (node.nodeType === 1 ? node : node.parentElement);
          window.moved.push([entry.value, element ? `${element.tagName}.${element.className}` : "?"]);
        }
      }).observe({ type: "layout-shift", buffered: true });
    });
    const page = await context.newPage();
    await page.route(/./, async (route) => {
      if (route.request().resourceType() === "script") await new Promise((resolve) => setTimeout(resolve, 500));
      await route.continue().catch(() => {}); // the page has moved on
    });
    for (const path of PAGES) {
      await page.goto(base + path);
      await page.waitForTimeout(400);
      const moved = await page.evaluate(() => window.moved);
      const sum = moved.reduce((all, [value]) => all + value, 0);
      if (sum > 0.02) problems.push(`${width}px ${path}: moves while loading (${sum.toFixed(3)}): ${moved[0][1]}`);
    }
    await context.close();
  }
}

(async () => {
  const browser = await chromium.launch({ executablePath: process.env.CHROMIUM || undefined });
  await still(browser);
  for (const lang of LANGS) {
    for (const scheme of ["light", "dark"]) {
      const context = await browser.newContext({ colorScheme: scheme, reducedMotion: "reduce" });
      await context.addCookies([{ name: "lang", value: lang, url: base }]);
      const page = await context.newPage();
      page.on("console", (m) => {
        // the 404 page's own status is reported as a failed load; anything else is a problem
        if (m.type() !== "error" || (page.url().endsWith("/nothing") && /status of 404/.test(m.text()))) return;
        problems.push(`${lang} ${page.url()}: console ${m.text()}`);
      });
      page.on("response", (r) => {
        if (r.status() >= 400 && r.request().resourceType() !== "document")
          problems.push(`${lang}: ${r.status()} ${r.url()}`);
      });
      page.on("pageerror", (e) => problems.push(`${lang} ${page.url()}: ${e}`));
      for (const width of WIDTHS) {
        await page.setViewportSize({ width, height: 800 });
        for (const path of PAGES) {
          await page.goto(base + path);
          const found = await page.evaluate(() => {
            const header = document.querySelector(".ln").getBoundingClientRect().height;
            const wide = document.documentElement.scrollWidth - window.innerWidth;
            const over = [...document.querySelectorAll("main *, header *")]
              .filter((el) => el.getBoundingClientRect().right > window.innerWidth + 1 && el.getClientRects().length)
              .slice(0, 3)
              .map((el) => el.tagName + "." + el.className);
            return { header, wide, over, text: document.body.innerText };
          });
          const where = `${lang} ${scheme} ${width}px ${path}`;
          if (found.wide > 0) problems.push(`${where}: ${found.wide}px wider than the screen ${found.over}`);
          if (found.header > 62) problems.push(`${where}: header is ${found.header}px tall (wrapped?)`);
          if (lang !== "ja" && KANA.test(found.text))
            problems.push(`${where}: Japanese: ${found.text.match(/.{0,20}[ぁ-ヿ].{0,20}/)[0]}`);
        }
      }
      // The flows, once per language and scheme, on a phone
      await page.setViewportSize({ width: 390, height: 800 });
      const where = `${lang} ${scheme}`;
      await page.goto(base + "/?side=link");
      const mode = await page.getAttribute("#tool", "data-mode");
      if (mode === "guide") await handOver(page, where);
      else {
        await link(page, where, mode === "pc");
        await away(page, where);
      }
      await file(page, where);
      await several(page, where);
      if (lang === LANGS[0] && scheme === "light") await film(page, where);
      await context.close();
    }
  }
  await browser.close();
  if (problems.length) {
    console.error(problems.join("\n"));
    process.exit(1);
  }
  console.log(
    "ok: " + LANGS.length * 2 * WIDTHS.length * PAGES.length + " pages, and the flows in each language, light and dark",
  );
})();
