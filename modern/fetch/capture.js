// Real screens, captured as a visitor sees them: no sign-in, nothing submitted.
const { chromium } = require("playwright"); const fs = require("fs"); fs.mkdirSync("out/web", { recursive: true });
(async () => {
  const b = await chromium.launch(); const log = [];
  const ctx = async (video) => b.newContext({ viewport: { width: 1600, height: 900 }, deviceScaleFactor: 2, locale: "en-US", userAgent: "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36", ...(video ? { recordVideo: { dir: "out/web/" + video, size: { width: 1600, height: 900 } } } : {}) });
  const tidy = async p => { for (const t of ["Reject all", "Reject All", "Decline", "Only necessary", "Necessary only", "Deny"]) { const x = p.getByRole("button", { name: t, exact: false }).first(); if (await x.isVisible().catch(() => 0)) { await x.click().catch(() => 0); await p.waitForTimeout(700); break; } } };
  const shot = async (name, url, find) => { const c = await ctx(); const p = await c.newPage(); try { const r = await p.goto(url, { waitUntil: "domcontentloaded", timeout: 60000 }); await p.waitForTimeout(6000); await tidy(p);
      const info = { name, url, status: r && r.status(), title: await p.title() }; await p.screenshot({ path: `out/web/${name}_top.png` });
      if (find) { const l = p.getByText(find, { exact: false }).first(); if (await l.count()) { await l.scrollIntoViewIfNeeded(); await p.waitForTimeout(700); info.box = await l.boundingBox(); info.text = (await l.innerText()).slice(0, 400); await p.screenshot({ path: `out/web/${name}_find.png` }); } }
      log.push(info); } catch (e) { log.push({ name, url, err: String(e).slice(0, 200) }); } await c.close(); };
  { const c = await ctx("base44_rec"); const p = await c.newPage(); try { await p.goto("https://base44.com/", { waitUntil: "domcontentloaded", timeout: 60000 }); await p.waitForTimeout(6000); await tidy(p); await p.screenshot({ path: "out/web/base44_home.png" });
      const box = p.locator("textarea, [contenteditable=true], input[type=text]").first(); log.push({ name: "base44_home", title: await p.title(), box: await box.boundingBox().catch(() => null), ph: await box.getAttribute("placeholder").catch(() => null) });
      if (await box.isVisible().catch(() => 0)) { await box.click(); await p.waitForTimeout(500); await box.pressSequentially("A booking app for my yoga studio, with class sizes and reminders", { delay: 55 }); await p.waitForTimeout(900); await p.screenshot({ path: "out/web/base44_typed.png" }); }
      const H = await p.evaluate(() => document.body.scrollHeight); for (let y = 0, i = 1; y < Math.min(H, 9000); y += 820, i++) { await p.evaluate(v => scrollTo({ top: v, behavior: "smooth" }), y); await p.waitForTimeout(1500); await p.screenshot({ path: `out/web/base44_s${String(i).padStart(2, "0")}.png` }); } } catch (e) { log.push({ name: "base44", err: String(e).slice(0, 300) }); } await c.close(); }
  await shot("base44_pricing", "https://base44.com/pricing");
  await shot("techcrunch", "https://techcrunch.com/2025/06/18/6-month-old-solo-owned-vibe-coder-base44-sells-to-wix-for-80m-cash/", "retention");
  await shot("ctech", "https://www.calcalistech.com/ctechnews/article/s1iflnlelx");
  await shot("wix_sec", "https://www.sec.gov/Archives/edgar/data/0001576789/000162828026074714/wix-proxystatement2026agm.htm", "Base44 ARR reached");
  await shot("wix_q3", "https://www.stocktitan.net/news/WIX/wix-reports-third-quarter-2026-w39069pm24f0.html", "nearing");
  await shot("lenny", "https://www.lennysnewsletter.com/p/the-base44-bootstrapped-startup-success-story-maor-shlomo");
  fs.writeFileSync("out/web/log.json", JSON.stringify(log, null, 1)); console.log(JSON.stringify(log, null, 1)); await b.close();
})();
