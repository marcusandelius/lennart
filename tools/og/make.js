// Gör delningsbilderna (även tävlingsbilden) för lennart.cam ur tools/og/og.html: server/static/og/lennart-sv.jpg och lennart-en.jpg.
// Kräver Playwright med Chromium. Kör: node tools/og/make.js
const path = require("path");
const fs = require("fs");
const { chromium } = require("playwright");

(async () => {
  const out = path.join(__dirname, "..", "..", "server", "static", "og");
  fs.mkdirSync(out, { recursive: true });
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1200, height: 630 }, deviceScaleFactor: 1 });
  for (const lang of ["sv", "en"]) {
    await page.goto("file://" + path.join(__dirname, "og.html") + "?lang=" + lang);
    await page.evaluate(() => document.fonts.ready);
    await page.waitForTimeout(300);
    await page.screenshot({ path: path.join(out, `lennart-${lang}.jpg`), type: "jpeg", quality: 86 });
    console.log(`lennart-${lang}.jpg`);
  }
  // 16:10 för korten på tävlingssidan, 1600 × 1000 (ritas i 1200 × 750 med skala 4/3).
  const kort = await browser.newPage({ viewport: { width: 1200, height: 750 }, deviceScaleFactor: 4 / 3 });
  for (const lang of ["sv", "en"]) {
    await kort.goto("file://" + path.join(__dirname, "og.html") + "?lang=" + lang + "&format=kort");
    await kort.evaluate(() => document.fonts.ready);
    await kort.waitForTimeout(300);
    await kort.screenshot({ path: path.join(__dirname, `tavlingskort-${lang}.jpg`), type: "jpeg", quality: 90 });
    console.log(`tavlingskort-${lang}.jpg`);
  }
  await browser.close();
})();
