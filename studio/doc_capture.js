// Real pages for a documentary, captured as a visitor sees them: nothing signed in, nothing submitted, no wall worked around.
// node studio/doc_capture.js PAGES.json OUTDIR     PAGES: [{id, url, find}]  ->  OUTDIR/<id>.png (3200x1800) + pages.json {id: {ok, box, title, date}}
const { chromium } = require("playwright"); const fs = require("fs");
const [, , list, out] = process.argv; const P = JSON.parse(fs.readFileSync(list)); fs.mkdirSync(out, { recursive: true });
const NO = ["Reject all", "Reject All", "Decline all", "Decline", "Only necessary", "Necessary only", "Deny", "Continue without accepting", "Reject", "No thanks", "Not now", "Close"];
(async () => {
  const b = await chromium.launch(); const log = {};
  for (const { id, url, find } of P) {
    const c = await b.newContext({ viewport: { width: 1600, height: 900 }, deviceScaleFactor: 2, locale: "en-US" }); const p = await c.newPage(); const r = { url, ok: false };
    try {
      const h = await p.goto(url, { waitUntil: "domcontentloaded", timeout: 60000 }); r.status = h && h.status(); await p.waitForTimeout(5000);
      for (const f of [p, ...p.frames()]) for (const t of NO) { const x = f.getByRole("button", { name: t, exact: true }).first(); if (await x.isVisible().catch(() => 0)) { await x.click({ timeout: 2000 }).catch(() => 0); await p.waitForTimeout(500); } }
      r.title = await p.title(); const text = (await p.evaluate(() => document.body.innerText)).slice(0, 200000);
      r.blocked = r.status >= 400 || text.length < 200 || /verify you are human|just a moment|access denied|enable javascript and cookies|unusual traffic/i.test(r.title + " " + text.slice(0, 800));
      // what covers the page (banners, pop-ups) is hidden from the picture; the page itself is never changed
      await p.evaluate(() => { for (const e of document.querySelectorAll("body *")) { const s = getComputedStyle(e); if ((s.position === "fixed" || s.position === "sticky") && s.zIndex !== "auto" && +s.zIndex > 50) { const q = e.getBoundingClientRect(); if (/cookie|consent|gdpr|subscribe|newsletter|sign up|privacy|chat/i.test((e.id + " " + e.className + " " + e.innerText).slice(0, 600)) || (q.width > 500 && q.height > 350) || (q.width > 700 && q.top > 550)) e.style.setProperty("visibility", "hidden", "important"); } } });
      let box = null;
      if (find) {
        const l = p.getByText(find, { exact: false }); const n = Math.min(await l.count(), 12); let best = null;
        for (let i = 0; i < n; i++) { const e = l.nth(i); if (!(await e.isVisible().catch(() => 0))) continue; const q = await e.boundingBox(); if (!q || q.width < 60 || q.height < 10) continue; const px = await e.evaluate(x => parseFloat(getComputedStyle(x).fontSize)); const score = px * (q.height < 420 ? 1 : .2); if (!best || score > best.score) best = { e, score }; }
        if (best) { const y = await best.e.evaluate(e => e.getBoundingClientRect().top + scrollY); await p.evaluate(v => scrollTo(0, Math.max(0, v - 330)), y); await p.waitForTimeout(1200); const q = await best.e.boundingBox(); if (q) box = [q.x / 1600, q.y / 900, q.width / 1600, Math.min(q.height, 400) / 900]; r.found = true; }
      }
      if (!box) { const e = p.locator("h1").first(); const q = await e.boundingBox().catch(() => null); if (q && q.y >= 0 && q.y < 760) box = [q.x / 1600, q.y / 900, q.width / 1600, Math.min(q.height, 400) / 900]; }
      r.box = (box || [.2, .2, .6, .3]).map(v => Math.round(v * 1000) / 1000); await p.screenshot({ path: `${out}/${id}.png` }); r.ok = !r.blocked;
    } catch (e) { r.err = String(e).slice(0, 200); }
    log[id] = r; console.log(id, JSON.stringify(r)); await c.close();
  }
  fs.writeFileSync(`${out}/pages.json`, JSON.stringify(log, null, 1)); await b.close();
})();
