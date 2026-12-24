// Every page in every language at phone to desktop widths, light and dark: no console errors, nothing wider than the
// screen, a one-line header, no Japanese in the other languages, and the whole convert flow (tests/ui/serve.py).
//   node tests/ui/check.js http://127.0.0.1:5077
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

/** One's own file, converted in the browser: the sample sound, its silence cut off, as an MP3 of the right length. */
async function file(page, where) {
  await page.goto(base + "/?side=file&use=mp3");
  await page.click("#sample");
  await page.waitForSelector("#quiet:not([hidden])");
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

(async () => {
  const browser = await chromium.launch({ executablePath: process.env.CHROMIUM || undefined });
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
      else await link(page, where, mode === "pc");
      await file(page, where);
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
