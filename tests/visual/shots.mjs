// Screenshots of the sample digest at phone and desktop width. Uses the installed Chrome.
import { chromium } from "@playwright/test";
import { fileURLToPath } from "node:url";

const out = new URL("../../screenshots/", import.meta.url);
const browser = await chromium.launch({ channel: "chrome" });
for (const width of [390, 640]) {
  const page = await browser.newPage({ viewport: { width, height: 800 }, deviceScaleFactor: 2 });
  await page.goto(new URL("digest.html", out).href);
  const wide = await page.evaluate(() => document.documentElement.scrollWidth);
  if (wide > width) throw new Error(`digest is ${wide}px wide at ${width}px`);
  await page.screenshot({ path: fileURLToPath(new URL(`${width}-digest.png`, out)), fullPage: true });
}
await browser.close();
