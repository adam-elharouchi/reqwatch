// Films the demo in one take, like the Splits and Redline films: title card, a real pointer using
// the live site, dark caption bars, end card.
//   node tests/visual/film.mjs RUN.txt OUT_DIR
// RUN.txt is the saved output of a real run. The email is preview/digest.html. Overlays exist only here.
import { mkdirSync, readFileSync, rmSync, symlinkSync, writeFileSync } from "node:fs";
import { writeFile } from "node:fs/promises";
import { chromium } from "@playwright/test";

const [, , runFile, out] = process.argv;
const LIVE = "https://adam-elharouchi.github.io/reqwatch/";
const [W, H, FPS] = [1440, 810, 30];
const run = readFileSync(runFile, "utf8").trimEnd();
const email = readFileSync(new URL("../../preview/digest.html", import.meta.url), "utf8");

const overlay = () => {
  const html = `
    <style>
      html { scroll-behavior: smooth; scroll-padding-top: 0 !important; scrollbar-width: none; } #when { scroll-margin-top: 0 !important; } ::-webkit-scrollbar { display: none; }
      .film { position: fixed; pointer-events: none; z-index: 9990; }
      #film-cursor { left: 0; top: 0; width: 26px; height: 26px; z-index: 9999; }
      #film-ring { width: 36px; height: 36px; margin: -18px 0 0 -18px; border: 3px solid #0c1526; border-radius: 50%; z-index: 9998; opacity: 0; transform: scale(.4); transition: opacity .35s, transform .35s; }
      #film-ring.on { opacity: 1; transform: scale(1); }
      #film-caption { left: 36px; bottom: 33px; max-width: 1000px; padding: 14px 22px 14px 18px; border-left: 7px solid #ff7221; background: #0c1526; color: #e6f1f8; outline: 1px solid #364155;
        font: 400 20px/1.45 "B612 Mono", monospace; letter-spacing: .04em; text-transform: uppercase; opacity: 0; transition: opacity .25s; }
      #film-caption.right { left: auto; right: 36px; } #film-caption.on { opacity: 1; }
      #film-cover { inset: 0; z-index: 9995; opacity: 0; transition: opacity .35s; }
      #film-card { inset: 0; z-index: 9996; display: flex; flex-direction: column; justify-content: center; padding: 0 120px; background: #eef7fc; color: #0c1526; opacity: 0; transition: opacity .5s; }
      #film-card.on { opacity: 1; }
      #film-card div { display: flex; align-items: center; font: 700 150px/1.2 "B612", sans-serif; letter-spacing: -.02em; }
      #film-card .mark { --cell: calc(1ch + .16em); position: relative; display: block; overflow: hidden; width: calc(5 * var(--cell)); margin-left: 14px; color: #ff7221; text-indent: .07em; font: 700 132px/1.4 "B612 Mono", monospace; letter-spacing: .16em; white-space: pre; text-overflow: clip;
        background: linear-gradient(#0c1526, #0c1526) 0 50% / 100% 1px no-repeat, repeating-linear-gradient(90deg, #1d273a 0 calc(var(--cell) - 2px), #eef7fc calc(var(--cell) - 2px) var(--cell)); }
      #film-card .mark canvas { position: absolute; inset: 0 auto auto 0; } #film-card .mark.is-folding { color: transparent !important; }
      #film-card p { margin: 34px 0 0; font: 700 25px/1.4 "B612 Mono", monospace; letter-spacing: .06em; text-transform: uppercase; }
      #film-card small { margin-top: 12px; font: 400 18px/1.5 "B612 Mono", monospace; letter-spacing: .03em; color: #46536a; }
    </style>
    <div class="film" id="film-cover"></div><div class="film" id="film-caption"></div><div class="film" id="film-card"></div><div class="film" id="film-ring"></div>
    <svg class="film" id="film-cursor" viewBox="0 0 24 24"><path d="M3 2v17l5-4.5 3.5 7.5 3-1.4-3.5-7.3h6.5z" fill="#0c1526" stroke="#fff" stroke-width="1.6" stroke-linejoin="round"/></svg>`;
  const place = (x, y) => {
    document.getElementById("film-cursor").style.transform = `translate(${x - 3}px, ${y - 2}px)`;
    sessionStorage.film = JSON.stringify([x, y]);
  };
  const install = () => {
    if (!document.body || (document.readyState === "loading" && !document.querySelector("#run"))) return requestAnimationFrame(install);
    if (document.getElementById("film-card")) return;
    document.body.insertAdjacentHTML("beforeend", html);
    place(...JSON.parse(sessionStorage.film ?? "[1040, 520]"));
    addEventListener("mousemove", (e) => place(e.clientX, e.clientY), true);
    addEventListener("mousedown", (e) => {
      const ring = document.getElementById("film-ring");
      Object.assign(ring.style, { left: `${e.clientX}px`, top: `${e.clientY}px` });
      ring.classList.add("on");
      setTimeout(() => ring.classList.remove("on"), 380);
    }, true);
  };
  install();
};

// A real 4/3 scale, not an emulated one: the recording is then 1920 x 1080. 87 px is the window's own bar.
const browser = await chromium.launch({ channel: "chrome", args: ["--force-device-scale-factor=1.3333333", `--window-size=${W},${H + 87}`] });
const context = await browser.newContext({ viewport: null });
const page = await context.newPage();
const size = await page.evaluate(() => [innerWidth, innerHeight]);
if (size[0] !== W || size[1] !== H) throw new Error(`the window is ${size}, not ${W},${H}`);
await page.addInitScript(overlay);

// The board flips when site.js loads, so hold that file until the title card lifts.
let release;
const lifted = new Promise((resolve) => { release = resolve; });
await page.route("**/site.js*", async (route) => { await lifted; await route.continue(); });
await page.route(`${LIVE}film-email`, (route) => route.fulfill({ contentType: "text/html", body: email.replace("<head>", `<head><link rel="stylesheet" href="tokens.css"><script src="flaps.js"></script><style>table { zoom: 1; } body > table { zoom: 1.3; padding-bottom: 90px; }</style>`) }));
await page.route(`${LIVE}film-run`, (route) => route.fulfill({ contentType: "text/html", body: `<!DOCTYPE html><meta charset="utf-8"><link rel="stylesheet" href="tokens.css"><link rel="stylesheet" href="base.css"><link rel="stylesheet" href="site.css"><script src="flaps.js"></script>
  <style>body { background: var(--color-ink); color: var(--color-flap-ink); height: 100vh; overflow: hidden; }
  main { display: grid; grid-template-columns: 860px 1fr; gap: 64px; padding: 40px 64px; }
  pre { margin: 0; height: 630px; overflow: hidden; font: 18px/1.5 var(--font-outlier); }
  .flap { width: calc(2 * var(--cell)); text-overflow: clip; font-size: 100px; font-weight: 700; line-height: 1.35; color: var(--color-accent); }
  aside { align-self: center; } aside div { display: flex; gap: 12px; } aside p { margin-top: 16px; font-size: 20px; }</style>
  <main><pre></pre><aside><div><span class="flap">00</span><span class="flap">00</span></div><p>minutes and seconds</p></aside></main>` }));

const wait = (ms) => page.waitForTimeout(ms);
const caption = (text, side = "left") => page.evaluate(([text, side]) => {
  const bar = document.getElementById("film-caption");
  if (!text) return bar.classList.remove("on");
  bar.textContent = text;
  bar.className = `film on ${side}`;
}, [text, side]);
const card = (html) => page.evaluate((html) => {
  const el = document.getElementById("film-card");
  if (html) el.innerHTML = html;
  el.classList.toggle("on", Boolean(html));
}, html);
const wordmark = `<div>Req<span class="mark">watch</span></div>`;
const foldWordmark = (wait) => page.evaluate((wait) => Flaps.fold(document.querySelector("#film-card .mark"), { wait, flip: 95, spread: 110 }), wait);
let at = [1040, 520];
const glide = async (x, y, ms = 650) => {
  const [x0, y0] = at;
  const start = Date.now();
  for (let t = 0; t < 1;) {
    t = Math.min(1, (Date.now() - start) / ms);
    const e = t < 0.5 ? 4 * t ** 3 : 1 - (-2 * t + 2) ** 3 / 2;
    await page.mouse.move(x0 + (x - x0) * e, y0 + (y - y0) * e);
    await wait(8);
  }
  at = [x, y];
};
const over = async (locator, ms) => {
  const box = await locator.boundingBox();
  await glide(box.x + Math.min(box.width / 2, 260), box.y + box.height / 2, ms);
};
const click = async (locator) => { await over(locator); await wait(150); await page.mouse.down(); await wait(80); await page.mouse.up(); };
const scrollTo = async (selector, offset) => {
  await page.evaluate(([selector, offset]) => {
    const end = document.querySelector(selector).getBoundingClientRect().top + scrollY - offset;
    const [from, start] = [scrollY, performance.now()];
    const step = (now) => {
      const t = Math.min(1, Math.max(0, (now - start) / 1000));
      window.scrollTo({ top: from + (end - from) * (t < 0.5 ? 4 * t ** 3 : 1 - (-2 * t + 2) ** 3 / 2), behavior: "instant" });
      if (t < 1) requestAnimationFrame(step);
    };
    requestAnimationFrame(step);
  }, [selector, offset]);
  await wait(1150);
};
const cutTo = async (path, color) => {
  await caption(null);
  await page.evaluate((color) => { const el = document.getElementById("film-cover"); el.style.background = color; el.style.opacity = 1; }, color);
  await wait(420);
  await page.goto(LIVE + path);
  await page.waitForSelector("#film-cursor", { state: "attached" });
  await page.evaluate(() => document.fonts.ready);
};

rmSync(out, { recursive: true, force: true });
mkdirSync(`${out}/raw`, { recursive: true });
mkdirSync(`${out}/film`);
const frames = [];
const saving = [];
const cdp = await context.newCDPSession(page);
cdp.on("Page.screencastFrame", ({ data, metadata, sessionId }) => {
  const path = `${out}/raw/${String(frames.length).padStart(5, "0")}.jpg`;
  frames.push({ t: metadata.timestamp, path });
  saving.push(writeFile(path, Buffer.from(data, "base64")));
  cdp.send("Page.screencastFrameAck", { sessionId }).catch(() => {});
});
const marks = {};
const mark = (name) => { marks[name] = +(Date.now() / 1000 - frames[0].t).toFixed(2); };

await page.goto(LIVE, { waitUntil: "commit" });
await page.waitForSelector("#film-cursor", { state: "attached" });
await page.addStyleTag({ content: "#film-card { transition: none !important; }" }).then((tag) => tag.evaluate((el) => { el.id = "film-still"; }));
await card(`${wordmark}<p>Be there when the job lands</p><small>70 job boards · read every hour · emailed twice a day</small>`);
await page.evaluate(() => Promise.all(['400 20px "B612 Mono"', '700 20px "B612 Mono"', '700 20px "B612"', '400 20px "B612"'].map((font) => document.fonts.load(font))));
await wait(300);
await page.waitForFunction(() => typeof Flaps !== "undefined");
await page.evaluate(() => document.getElementById("film-still").remove());
await foldWordmark(450);
await cdp.send("Page.startScreencast", { format: "jpeg", quality: 92, maxWidth: 1920, maxHeight: 1080, everyNthFrame: 1 });

// 1. The title card lifts and the board flips into place.
await wait(4200);
release();
await card(null);
await wait(1900);
await caption("New jobs from 70 companies, on one board", "right");
await wait(1500);
const rows = page.locator(".board li a");
await over(rows.nth(1), 800);
await caption("Every job keeps the time it was first seen", "right");
for (const i of [2, 3, 4]) { await wait(420); await over(rows.nth(i), 320); }
await wait(1100);

// 2. The slider, really dragged.
await caption(null);
await click(page.getByRole("link", { name: "When would I hear?" }));
await wait(1700);
await caption("Drag the hour a job is posted", "right");
await wait(700);
const slider = page.locator("#posted");
const track = await slider.boundingBox();
const y = track.y + track.height / 2;
const xOf = (minute) => track.x + 14 + (track.width - 28) * (minute / 1435);
const dragTo = async (minute, ms) => {
  await glide(xOf(minute), y, ms);
  for (let i = 0; i < 40; i++) {
    const off = minute - Number(await slider.inputValue());
    if (!off) return;
    at = [at[0] + Math.sign(off), y];
    await page.mouse.move(...at);
  }
  throw new Error(`the slider never reached ${minute}`);
};
await glide(xOf(795), y, 700);
await page.mouse.down();
await wait(250);
await dragTo(1010, 1500);
await caption("Posted 16:50? It’s in the morning email", "right");
await wait(2300);
await caption(null);
await dragTo(560, 1900);
await caption("Posted 09:20? In your inbox 13 minutes later", "right");
await wait(900);
await page.mouse.up();
await wait(1700);
mark("slider_end");

// 3. The rest of the page.
await caption(null);
await scrollTo(".names", -70);
await caption("70 companies on Greenhouse, Lever and Ashby", "right");
await glide(520, 330, 700);
await glide(980, 470, 1100);
await wait(1100);
await caption(null);
await scrollTo(".rules", 40);
await caption("Reposts tagged · broken boards ignored · no double emails", "right");
await glide(1120, 240, 700);
await wait(900);
await glide(1120, 560, 900);
await wait(1500);
await caption(null);
await scrollTo(".log", 85);
await caption("It publishes its own numbers, every hour", "right");
await glide(1010, 330, 700);
await wait(2400);
await caption(null);
await scrollTo("#run", 215);
await caption("Run your own: the code is on GitHub");
await glide(980, 560, 700);
await wait(1700);
await glide(985, 640, 400);

// 4. A real run, sped up.
await cutTo("film-run", "#0c1526");
await caption("One hourly run · sped up", "right");
const command = "$ python -m reqwatch.ingest --once --no-email";
for (let i = 2; i <= command.length; i++) { await page.evaluate((text) => { document.querySelector("pre").textContent = text; }, command.slice(0, i)); await wait(34); }
await wait(300);
await page.evaluate(async ([command, text, seconds]) => {
  const lines = text.split("\n");
  const read = lines.findIndex((line) => line.includes("boards read")) + 1;
  const pre = document.querySelector("pre");
  const animate = (ms, draw) => new Promise((resolve) => {
    const start = performance.now();
    const step = (now) => { const t = Math.min(1, Math.max(0, (now - start) / ms)); draw(t); if (t < 1) requestAnimationFrame(step); else resolve(); };
    requestAnimationFrame(step);
  });
  await animate(3000, (t) => {
    const clock = Math.round(seconds * t);
    document.querySelectorAll("aside .flap").forEach((el, i) => {
      const text = String([Math.floor(clock / 60), clock % 60][i]).padStart(2, "0");
      if (el.textContent !== text) Flaps.fold(el, { text, from: el.textContent, flip: 45, spread: 0 });
    });
  });
  await animate(1800, (t) => { pre.textContent = [command, ...lines.slice(0, Math.round(read * t))].join("\n"); pre.scrollTo({ top: pre.scrollHeight, behavior: "instant" }); });
}, [command, run, 77]);
await caption("70 boards · 20,446 jobs · 77 seconds", "right");
mark("run_result");
await wait(3200);

// 5. The digest.
await cutTo("film-email", "#ff7221");
await caption("The jobs that match your filter land in your inbox", "right");
mark("email");
const titles = page.locator("td p a");
await over(titles.first(), 800);
await wait(1700);
await caption("When it was spotted, where, and a link to apply", "right");
await over(titles.nth(1), 600);
await wait(900);
await scrollTo("h1", -330);
await over(titles.nth(2), 600);
await wait(1100);
await caption("09:30 and 16:30 Eastern · never an empty email", "right");
await over(titles.nth(3), 600);
await wait(2300);
await caption(null);

// 6. The end card.
await card(`${wordmark}<p>adam-elharouchi.github.io/reqwatch</p><small>Python · Postgres · GitHub Actions · Resend</small>`);
await foldWordmark(150);
await wait(4600);
await cdp.send("Page.stopScreencast");
mark("end");
await Promise.all(saving);
await browser.close();

// The browser sends a frame only when something changes: repeat them to a steady 30 a second.
const total = Math.floor(marks.end * FPS);
for (let i = 0, j = 0; i < total; i++) {
  while (j + 1 < frames.length && frames[j + 1].t <= frames[0].t + i / FPS) j++;
  symlinkSync(frames[j].path, `${out}/film/${String(i).padStart(5, "0")}.jpg`);
}
writeFileSync(`${out}/marks.json`, JSON.stringify(marks));
console.log({ captured: frames.length, film: total, ...marks });
