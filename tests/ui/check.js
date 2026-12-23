// Every page in every language at phone to desktop widths, light and dark: no console errors, nothing wider than the
// screen, a one-line header, no Japanese in the other languages, and the whole convert flow (tests/ui/serve.py).
//   node tests/ui/check.js http://127.0.0.1:5077
const { chromium } = require("playwright");

const base = process.argv[2] || "http://127.0.0.1:5077";
const LANGS = ["ja", "ko", "en-GB", "zh-TW"];
const WIDTHS = [360, 390, 768, 1024, 1440];
const PAGES = ["/", "/survey", "/changes", "/nothing"];
const KANA = /[ぁ-ヿ]/;

(async () => {
  const browser = await chromium.launch({ executablePath: process.env.CHROMIUM || undefined });
  const problems = [];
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
      // The flow, once per language and scheme, on a phone
      await page.setViewportSize({ width: 390, height: 800 });
      await page.goto(base + "/");
      await page.fill("#url", "https://www.youtube.com/watch?v=dQw4w9WgXcQ");
      await page.click("#load button[type=submit]");
      await page.waitForSelector("#choose:not([hidden])");
      await page.click("#choose .kinds label:has(input[value=mp4])");
      if ((await page.locator("#heights label").count()) < 2) problems.push(`${lang}: no heights to choose`);
      // a part only: the sizes follow the length (1 minute of 3:33)
      const whole = await page.locator("#heights label").nth(2).innerText();
      await page.click("#cut summary");
      await page.fill("#cut-start", "1:00");
      await page.fill("#cut-end", "2:00");
      const part = await page.locator("#heights label").nth(2).innerText();
      if (!/\d/.test(whole) || whole === part)
        problems.push(`${lang}: sizes do not follow the cut (${whole} / ${part})`);
      await page.click("#choose button[type=submit]");
      await page.waitForSelector("#ready:not([hidden])", { timeout: 20000 });
      const pc = (await page.locator("#open-file").count()) > 0;
      if (pc) {
        await page.click("#open-file");
        await page.waitForSelector("#made-list li button");
      }
      const flow = await page.evaluate(() => ({
        text: document.querySelector("#tool").innerText,
        href: document.querySelector("#download")?.getAttribute("href"),
        made: document.querySelectorAll("#made-list li").length,
        wide: document.documentElement.scrollWidth - window.innerWidth,
        error: document.querySelector("#state:not([hidden])")?.innerText || "",
      }));
      if (pc && flow.error) problems.push(`${lang}: opening the saved file failed: ${flow.error}`);
      if (!pc && !/\/api\/jobs\/[0-9a-f]{32}\/file$/.test(flow.href))
        problems.push(`${lang}: download link ${flow.href}`);
      if (flow.made < 1) problems.push(`${lang} ${scheme}: the made file is not listed`);
      if (flow.wide > 0) problems.push(`${lang} ${scheme}: flow ${flow.wide}px wider than the screen`);
      if (lang !== "ja" && KANA.test(flow.text.replace("見本の動画", "")))
        problems.push(`${lang}: Japanese in the tool: ${flow.text}`);
      await context.close();
    }
  }
  await browser.close();
  if (problems.length) {
    console.error(problems.join("\n"));
    process.exit(1);
  }
  console.log("ok: " + LANGS.length * 2 * WIDTHS.length * PAGES.length + " pages and 8 flows");
})();
