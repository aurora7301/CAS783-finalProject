const fs = require('node:fs');
const path = require('node:path');
const { pathToFileURL } = require('node:url');
const { chromium } = require('playwright');
(async () => {
  const browser = await chromium.launch({channel:'chrome'});
  try {
    const context = await browser.newContext({acceptDownloads:false, serviceWorkers:'block'});
    const page = await context.newPage();
    const other = await context.newPage();
    console.log('visibility before', await page.evaluate(()=>document.visibilityState), await other.evaluate(()=>document.visibilityState));
    await page.bringToFront();
    console.log('visibility after', await page.evaluate(()=>document.visibilityState), await other.evaluate(()=>document.visibilityState));
    const formal = path.resolve('codex_results/formal');
    for (const id of fs.readdirSync(formal)) {
      const file = path.join(formal,id,'index.html');
      if (!fs.existsSync(file)) continue;
      await page.goto(pathToFileURL(file).href);
      console.log(id, await page.locator('input,button,select,output').evaluateAll(nodes=>nodes.map(e=>[e.tagName,e.id,e.getAttribute('type'),e.getAttribute('placeholder'),e.getAttribute('aria-label'),e.textContent.trim()].join('|'))));
    }
  } finally { await browser.close(); }
})().catch(e=>{console.error(e);process.exitCode=1;});
