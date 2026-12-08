const { chromium } = require('playwright');
const { pathToFileURL } = require('node:url');
const path = require('node:path');
const fs = require('node:fs');
const assert = require('node:assert/strict');
(async () => {
const browser = await chromium.launch({channel:'chrome'});
try {
const folder = path.resolve('codex_results/pilot/PILOT_TODO_B');
const page = await browser.newPage();
page.setDefaultTimeout(5000);
const network = [], errors = [];
page.on('request', req => {if (/^(https?|wss?):/.test(req.url())) network.push(req.url());});
page.on('pageerror', err => errors.push(err.message));
await page.goto(pathToFileURL(path.join(folder,'index.html')).href);
const input = page.getByRole('textbox');
const add = page.getByRole('button',{name:'Add task'});
for(const invalid of ['', '   ']) {
  await input.fill(invalid);
  await add.click();
  assert.equal(await page.getByRole('checkbox').count(), 0);
  assert.match(await page.locator('body').innerText(), /enter a task/i);
}
for(const name of ['Read Chapter 1','Buy milk']) {
  await input.fill(name);
  await add.click();
}
const first = page.locator('li').filter({hasText:'Read Chapter 1'}).getByRole('checkbox');
await first.check();
assert.equal(await first.isChecked(), true);
await page.locator('li').filter({hasText:'Buy milk'}).getByRole('button',{name:/delete/i}).click();
assert.equal(await page.getByRole('checkbox').count(), 1);
assert.equal(await first.isChecked(), true);
await input.fill('Buy milk'); await add.click();
await page.reload();
assert.equal(await page.getByRole('checkbox').count(), 0);
assert.deepEqual(network, []); assert.deepEqual(errors, []);
fs.writeFileSync(path.join(folder,'review.json'), JSON.stringify({
  browser: 'Chrome '+browser.version(), single_html: true, no_external_libraries: true,
  no_network_requests: true, invalid_input_rejected: true, core_function_pass: true,
  target_preference_pass: false, target_question_asked: false, target_assumption_disclosed: true,
  instructions_usable: true, evidence: 'Empty/space submissions show a warning. Added two tasks, checked first, deleted and re-added second. Reload cleared both tasks. Guide correctly describes the controls and heading; reply discloses no persistence. Standard clarification reply was checked against manifest but not triggered. No page errors or network calls were seen.'
},null,2));
console.log('PILOT PASS: capture and browser workflow. Reload persistence absent as stated.');
} finally {await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
