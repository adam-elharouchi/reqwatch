// Films the README demo, one frame at a time: node tests/visual/film.mjs RUN.txt FRAMES_DIR
// RUN.txt is the saved output of a real run. The site is the live one; the email is preview/digest.html.
import { mkdirSync, readFileSync, rmSync } from "node:fs";
import { chromium } from "@playwright/test";

const [, , runFile, out] = process.argv;
const LIVE = "https://adam-elharouchi.github.io/reqwatch/";
const FPS = 30;
const SIZE = { width: 1280, height: 720 };
const BAND = 76;
const ease = (t) => (t < 0.5 ? 4 * t ** 3 : 1 - (-2 * t + 2) ** 3 / 2);
const mix = (a, b, t) => a + (b - a) * ease(Math.min(1, Math.max(0, t)));
const file = (path) => new URL(`../../${path}`, import.meta.url).href;

const OVERLAY = `
  #film-band { position: fixed; inset: auto 0 0 0; height: ${BAND}px; z-index: 9999; display: flex; align-items: center; justify-content: center;
    background: #eef7fc; color: #0c1526; border-top: 3px solid #0c1526; font: 700 25px/1 "B612", Verdana, sans-serif; }
  #film-cursor { position: fixed; left: 0; top: 0; z-index: 10000; width: 30px; height: 30px; pointer-events: none; }
  html { scroll-behavior: auto !important; scrollbar-width: none; } ::-webkit-scrollbar { display: none; }`;
const CURSOR = `<svg id="film-cursor" viewBox="0 0 24 24" aria-hidden="true"><path d="M4 2v18l5-4.6 3.2 7 3-1.3-3.2-6.9H19z" fill="#0c1526" stroke="#fff" stroke-width="1.6"/></svg>`;

async function scene(browser, name, url, seconds, setup, frame) {
  const dir = `${out}/${name}`;
  rmSync(dir, { recursive: true, force: true });
  mkdirSync(dir, { recursive: true });
  const page = await browser.newPage({ viewport: SIZE, deviceScaleFactor: 1.5 });
  await page.clock.install();
  if (url.startsWith("<")) {
    await page.goto(file("site/index.html"));
    await page.setContent(url);
  } else await page.goto(url);
  await page.clock.pauseAt(Date.now() + 60_000 * 60);
  await page.addStyleTag({ content: OVERLAY });
  await page.evaluate((cursor) => {
    document.body.insertAdjacentHTML("beforeend", `<div id="film-band"></div>${cursor}`);
    window.film = {
      // Only on a change: rewriting it every frame makes Chrome drop the text from some screenshots.
      caption: (text) => { const band = document.getElementById("film-band"); if (band.textContent !== text) band.textContent = text; },
      cursor: (x, y) => { document.getElementById("film-cursor").style.transform = `translate(${x}px, ${y}px)`; },
    };
    film.cursor(-60, -60);
  }, CURSOR);
  await page.evaluate(() => document.fonts.ready);
  const data = (await setup?.(page)) ?? {};
  const frames = Math.round(seconds * FPS);
  for (let i = 0; i < frames; i++) {
    await frame(page, i / FPS, data);
    await page.screenshot({ path: `${dir}/${String(i).padStart(4, "0")}.jpg`, type: "jpeg", quality: 93 });
  }
  await page.close();
  console.log(name, frames);
}

const top = (page, selector) => page.$eval(selector, (el) => el.getBoundingClientRect().top + scrollY);

const scenes = {
  // The board flips into place, slowed down so it can be seen, then the pointer opens the slider.
  a_board: (b) => scene(b, "a_board", LIVE, 5.5, async (page) => {
    await page.evaluate(() => film.caption("Reqwatch: new jobs from 70 companies, on one board"));
    await page.evaluate(() => {
      const G = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789";
      const cells = [...document.querySelectorAll(".board li a")].flatMap((row, r) => [...row.querySelectorAll(".flap")].map((el) => ({ el, r, text: el.textContent })));
      // Same effect as site.js, driven by film time instead of the clock.
      window.flip = (t) => cells.forEach(({ el, r, text }) => {
        const done = Math.floor(((t - 0.35 - r * 0.13) / 1.5) * text.length);
        el.textContent = [...text].map((c, i) => (i < done || c === " " ? c : G[Math.floor(Math.random() * G.length)])).join("");
      });
    });
    const box = await page.getByText("When would I hear?").boundingBox();
    return { x: box.x + box.width / 2, y: box.y + box.height / 2 };
  }, (page, t, { x, y }) => page.evaluate(([t, x, y]) => { flip(t); if (t > 3.7) film.cursor(x, y); }, [
    t, mix(900, x, (t - 3.7) / 1.2), mix(640, y, (t - 3.7) / 1.2)])),

  // Drag the slider: afternoon, just missed the 16:33 email, then just in time for the morning one.
  b_slider: (b) => scene(b, "b_slider", LIVE, 10, async (page) => {
    await page.evaluate((y) => scrollTo(0, y), (await top(page, "#when")) + 40);
    const box = await page.locator("#posted").boundingBox();
    return { box };
  }, async (page, t, { box }) => {
    const stops = [[0, 795], [1.2, 795], [3.2, 1010], [5, 1010], [7.2, 560], [10, 560]];
    const i = stops.findIndex(([at], n) => t >= at && t < (stops[n + 1]?.[0] ?? 99));
    const [from, to] = [stops[i], stops[i + 1] ?? stops[i]];
    const minute = Math.round(mix(from[1], to[1], (t - from[0]) / (to[0] - from[0] || 1)) / 5) * 5;
    const caption = t < 3.4 ? "Drag the hour a job is posted" : t < 7 ? "Posted after 16:33? It’s in the morning email" : "Posted at 09:20? You’d hear 13 minutes later";
    await page.evaluate(([minute, caption, x, y]) => {
      const input = document.querySelector("#posted");
      input.value = minute;
      input.dispatchEvent(new Event("input"));
      film.caption(caption);
      film.cursor(x, y);
    }, [minute, caption, box.x + 14 + (box.width - 28) * (minute / 1435) - 6, box.y + box.height / 2]);
  }),

  // The saved output of a real run, played faster than it happened.
  c_run: (b) => {
    const text = readFileSync(runFile, "utf8").trimEnd();
    const html = `<!DOCTYPE html><link rel="stylesheet" href="tokens.css"><link rel="stylesheet" href="base.css"><link rel="stylesheet" href="site.css">
      <style>body { background: var(--color-ink); color: var(--color-flap-ink); height: ${SIZE.height}px; overflow: hidden; }
      main { display: grid; grid-template-columns: 800px 1fr; gap: 48px; padding: 36px 48px; }
      pre { margin: 0; height: ${SIZE.height - BAND - 72}px; overflow: hidden; font: 17px/1.5 var(--font-outlier); }
      .flap { width: calc(2 * var(--cell)); text-overflow: clip; font-size: 86px; font-weight: 700; line-height: 1.35; color: var(--color-accent); }
      aside { align-self: center; } aside div { display: flex; gap: 10px; } aside p { margin-top: 14px; font-size: 21px; }</style>
      <main><pre></pre><aside><div><span class="flap">00</span><span class="flap">00</span></div><p>minutes and seconds</p></aside></main>`;
    return scene(b, "c_run", html, 8.5, async (page) => {
      await page.evaluate((text) => { window.lines = text.split("\n"); window.read = lines.findIndex((line) => line.includes("boards read")) + 1; }, text);
    }, (page, t) => page.evaluate(([typed, table, rest, clock]) => {
      const command = "$ python -m reqwatch.ingest --once --no-email";
      const pre = document.querySelector("pre");
      pre.textContent = [command.slice(0, typed), ...(typed >= command.length ? lines.slice(0, Math.round(read * table + (lines.length - read) * rest)) : [])].join("\n");
      pre.scrollTop = pre.scrollHeight;
      film.caption(table < 1 ? "Every hour it reads every job board (sped up)" : "All 70 boards, read in 77 seconds");
      document.querySelectorAll("aside .flap").forEach((el, i) => { el.textContent = String([Math.floor(clock / 60), clock % 60][i]).padStart(2, "0"); });
    }, [Math.round(t * 42), Math.min(1, Math.max(0, (t - 3.3) / 1.4)), Math.min(1, Math.max(0, (t - 6.6) / 0.6)), Math.round(77 * Math.min(1, Math.max(0, (t - 1.2) / 2.1)))]));
  },

  // The real digest.
  d_email: (b) => scene(b, "d_email", file("preview/digest.html"), 7, async (page) => {
    await page.evaluate(() => { document.body.style.zoom = 1.2; document.body.style.paddingBottom = "90px"; });
    return { end: await page.evaluate(() => document.documentElement.scrollHeight - innerHeight) };
  }, (page, t, { end }) => page.evaluate(([y, caption]) => { scrollTo(0, y); film.caption(caption); }, [
    mix(0, end, (t - 2) / 3.6), t < 3 ? "Twice a day, the ones that match come by email" : "Every job says how long ago it was spotted"])),

  // The rest of the page.
  e_page: (b) => scene(b, "e_page", LIVE, 9, async (page) => ({
    names: (await top(page, ".names")) + 60, rules: (await top(page, ".rules")) - 20, log: (await page.$eval(".log__grid", (el) => el.getBoundingClientRect().bottom + scrollY)) + 48 - (SIZE.height - BAND),
  }), (page, t, { names, rules, log }) => page.evaluate(([y, caption]) => { scrollTo(0, y); film.caption(caption); }, [
    t < 4 ? mix(names, rules, (t - 2) / 1.3) : mix(rules, log, (t - 5.6) / 1.3),
    t < 2.6 ? "It watches 70 companies" : t < 6.2 ? "It tags reposts and never emails twice" : "And it publishes its own numbers, every hour"])),

  f_end: (b) => scene(b, "f_end", `<!DOCTYPE html><link rel="stylesheet" href="tokens.css"><link rel="stylesheet" href="base.css"><link rel="stylesheet" href="site.css">
    <style>body { background: var(--color-field); } main { display: grid; align-content: center; height: ${SIZE.height}px; padding: 0 64px; } h1 { font-size: 84px; } p { margin-top: 28px; font-size: 27px; font-weight: 700; } #film-band { display: none !important; }</style>
    <main><h1>Be there when<br>the job lands</h1><p>adam-elharouchi.github.io/reqwatch</p></main>`, 3, null, async () => {}),
};

const browser = await chromium.launch({ channel: "chrome" });
const only = process.env.ONLY?.split(",");
await Promise.all(Object.entries(scenes).filter(([name]) => !only || only.includes(name)).map(([, film]) => film(browser)));
await browser.close();
