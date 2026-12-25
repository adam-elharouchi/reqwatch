// Screenshots of the sample digest and landing page. Uses the installed Chrome.
import { chromium } from "@playwright/test";
import { fileURLToPath } from "node:url";

const out = new URL("../../screenshots/", import.meta.url);
const shots = [
  ["digest", "digest.html", [390, 640]],
  ["site", "site/index.html", [390, 1440]],
];
const browser = await chromium.launch({ channel: "chrome" });
for (const [name, file, widths] of shots) {
  for (const width of widths) {
    const page = await browser.newPage({ viewport: { width, height: 800 }, deviceScaleFactor: 2 });
    await page.goto(new URL(file, out).href);
    await page.evaluate(() => document.fonts.ready);
    await page.waitForTimeout(name === "site" ? 1200 : 0); // the board stops flipping
    const wide = await page.evaluate(() => document.documentElement.scrollWidth);
    if (wide > width) throw new Error(`${name} is ${wide}px wide at ${width}px`);
    await page.screenshot({ path: fileURLToPath(new URL(`${width}-${name}.png`, out)), fullPage: true });
  }
}
await browser.close();
