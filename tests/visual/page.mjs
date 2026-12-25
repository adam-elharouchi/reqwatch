// Checks on the built sample page: the slider's answers, keyboard use, and the page without scripts.
import assert from "node:assert/strict";
import { chromium } from "@playwright/test";

const url = new URL("../../screenshots/site/index.html", import.meta.url).href;
const browser = await chromium.launch({ channel: "chrome" });
const page = await browser.newPage({ viewport: { width: 1280, height: 800 } });
await page.goto(url);
const read = () =>
  page.evaluate(() => [
    ...["t-posted", "t-spotted", "t-emailed"].map((id) => document.getElementById(id).dateTime),
    ...["n-emailed", "n-wait"].map((id) => document.getElementById(id).textContent),
  ]);
for (const [minute, ...expected] of [
  [0, "00:00", "00:33", "09:33", "the same day", "9 h 33 min"],
  [570, "09:30", "09:33", "09:33", "the same day", "0 h 3 min"],
  [575, "09:35", "10:33", "16:33", "the same day", "6 h 58 min"],
  [795, "13:15", "13:33", "16:33", "the same day", "3 h 18 min"],
  [995, "16:35", "17:33", "09:33", "the next day", "16 h 58 min"],
  [1435, "23:55", "00:33", "09:33", "the next day", "9 h 38 min"],
]) {
  await page.$eval("#posted", (el, value) => {
    el.value = value;
    el.dispatchEvent(new Event("input"));
  }, minute);
  assert.deepEqual(await read(), expected);
}
await page.focus("#posted");
await page.keyboard.press("Home");
await page.keyboard.press("ArrowRight");
assert.equal((await read())[0], "00:05");

// The board folds into place: the real text is there throughout, and the drawing over it goes away.
await page.evaluate(() => scrollTo(0, 0));
await page.reload();
await page.waitForSelector(".board .is-folding canvas", { state: "attached" });
assert.match(await page.locator(".board .job").first().textContent(), /Data Analyst/);
await page.waitForFunction(() => !document.querySelector(".board .is-folding, .board canvas"), null, { timeout: 5000 });
// The slider's tiles fold on from where they are and stop on the right time.
await page.$eval("#posted", (el) => { el.scrollIntoView({ block: "center" }); });
await page.waitForFunction(() => !document.querySelector(".clocks .is-folding"), null, { timeout: 5000 });
for (const minute of [1010, 560]) {
  await page.$eval("#posted", (el, value) => { el.value = value; el.dispatchEvent(new Event("input")); }, minute);
  await page.waitForTimeout(100);
}
assert.equal(await page.locator("#t-posted").textContent(), "0920");
await page.waitForFunction(() => !document.querySelector(".clocks .is-folding, .clocks canvas"), null, { timeout: 3000 });
const calm = await browser.newPage({ reducedMotion: "reduce" });
await calm.goto(url);
await calm.waitForTimeout(200);
assert.equal(await calm.locator(".is-folding, .flap canvas").count(), 0);
await calm.close();

const row = page.locator(".board li a").first();
assert.match(await row.getAttribute("aria-label"), new RegExp((await row.locator(".job").textContent()).slice(0, 12)));

// Every time and the big figures are fully visible: a cut-off time is worse than none.
const cutOff = () =>
  page.$$eval(".time, .clocks .flap, .log__total .flap", (els) =>
    els.filter((el) => {
      const text = document.createRange();
      text.selectNodeContents(el);
      return el.offsetWidth && text.getBoundingClientRect().width > el.offsetWidth + 1;
    }).map((el) => el.textContent));
for (const width of [320, 390, 641, 768, 961, 1280, 1920]) {
  await page.setViewportSize({ width, height: 800 });
  assert.deepEqual(await cutOff(), [], `cut off at ${width}px`);
}

// The longest "Last check" value must not squeeze the log's labels into a sliver.
await page.$eval(".log td", (el) => { el.textContent = "Dec 24, 22:02 ET, 12 boards failed"; });
for (const width of [320, 390, 961, 1280, 1920]) {
  await page.setViewportSize({ width, height: 800 });
  const lines = await page.$$eval(".log th", (els) => els.map((el) => {
    const text = document.createRange();
    text.selectNodeContents(el);
    return new Set([...text.getClientRects()].map((box) => Math.round(box.top))).size;
  }));
  assert.ok(Math.max(...lines) <= 2, `log labels take ${lines} lines at ${width}px`);
}

const context = await browser.newContext({ javaScriptEnabled: false });
const plain = await context.newPage();
await plain.goto(url);
assert.equal(await plain.locator("#t-emailed").textContent(), "1633");
assert.ok((await plain.locator(".board li").count()) > 0);
await browser.close();
console.log("page checks passed");
