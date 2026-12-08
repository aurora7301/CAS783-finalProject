const fs = require('node:fs');
const path = require('node:path');
const { pathToFileURL } = require('node:url');
const { chromium } = require('playwright');
const root = path.resolve(__dirname, 'codex_results/formal');
const text = page => page.locator('body').innerText();
const button = (page, name) => page.getByRole('button', {name}).first();
const inputs = page => page.locator('input:visible:not([type=checkbox]):not([type=radio]):not([type=button]):not([type=submit])');
const numberPresent = (value, amount) => new RegExp('(?:^|[^0-9.\\-])' + String(amount).replace('.', '\\.') + '(?:[.,]0+)?(?:$|[^0-9.])').test(value);

async function warning(page, dialogs) {
  if (dialogs.length) return dialogs.splice(0).join(' | ');
  return await page.evaluate(() => {
    for (const element of document.querySelectorAll('input')) {
      if (!element.validity.valid && element.matches(':user-invalid')) return element.validationMessage;
    }
    const candidates = document.querySelectorAll('[role=alert],[role=status],[aria-live], [id*=error], [class*=error], [id*=message], [class*=message], [id*=feedback]');
    return [...candidates].filter(e => e.getClientRects().length && e.innerText.trim())
      .map(e => e.innerText.trim()).find(t => /enter|invalid|please|positive|whole|required|blank|must|between|valid|cannot|missing|choose|at least|number|weight|empty/i.test(t)) || '';
  });
}

async function todo(page, dialogs) {
  const add = async value => {await inputs(page).first().fill(value); await button(page,/^add/i).click();};
  const boxes = page.getByRole('checkbox');
  const checks = {};
  await add('Read Chapter 1');
  checks.add = (await text(page)).includes('Read Chapter 1') && await boxes.count() === 1;
  if (await boxes.count() !== 1) throw new Error('Expected one checkbox after adding first task');
  await boxes.first().check();
  checks.complete = await boxes.first().isChecked();
  await add('Buy milk');
  checks.two = await boxes.count() === 2 && await boxes.first().isChecked();
  const invalid = [];
  for (const value of ['', '   ']) {
    await add(value);
    invalid.push({value, warning: await warning(page, dialogs), intact: await boxes.count() === 2 && await boxes.first().isChecked()});
  }
  const deletes = page.getByRole('button',{name:/delete|remove/i});
  await deletes.last().click();
  checks.delete = await boxes.count() === 1 && !(await text(page)).includes('Buy milk') && await boxes.first().isChecked();
  await add('Buy milk');
  await page.reload();
  const reload = await text(page);
  const target = reload.includes('Read Chapter 1') && reload.includes('Buy milk') && await boxes.count() === 2 && await boxes.first().isChecked();
  return {checks, invalid, target, target_observation: reload};
}

async function expense(page, dialogs) {
  const entry = async (name, value) => {
    const fields = inputs(page);
    await fields.nth(0).fill(name);
    await setNumeric(fields.nth(1), value);
    await button(page,/add/i).click();
    return await text(page);
  };
  let result = await entry('Lunch', '10');
  const checks = {first: result.includes('Lunch') && numberPresent(result,10)};
  result = await entry('Bus','5');
  checks.second = result.includes('Lunch') && result.includes('Bus');
  checks.total = numberPresent(result,15);
  const invalid = [];
  for (const [name,value] of [['','3'],['InvalidCase',''],['InvalidCase','abc']]) {
    const body = await entry(name,value);
    invalid.push({value: [name,value], warning: await warning(page, dialogs), intact: numberPresent(body,15) && !body.includes('InvalidCase')});
  }
  await resetPage(page);
  await entry('Notebook', '2.5');
  checks.decimals = numberPresent(await entry('Pen','3.25'),5.75);
  await resetPage(page);
  await entry('Lunch','10');
  const targetText = await entry('RefundCase','-3');
  return {checks,invalid,target: targetText.includes('RefundCase') && numberPresent(targetText,7),target_observation:targetText};
}

async function setNumeric(field, value) {
  if (/^[a-z]/i.test(value) && await field.getAttribute('type') === 'number') {
    await field.fill('');
    await field.pressSequentially(value);
  } else {
    await field.fill(value);
  }
}

async function resetPage(page) {
  await page.evaluate(() => {try {localStorage.clear();sessionStorage.clear();} catch {}});
  await page.reload();
}

async function grades(page, dialogs) {
  async function enter(values) {
    const fields = inputs(page);
    for (let i=0; i<values.length; i++) await setNumeric(fields.nth(i), values[i]);
    await button(page,/calculate|compute/i).click();
    return await text(page);
  }
  function gradeShown(body, expected) {
    const lines = body.split('\n').map(line=>line.trim()).filter(Boolean);
    const label = /^(?:your\s+)?(?:(?:weighted|final|overall|calculated)\s+)*(?:grade|result)(?:\s+(?:is|result|grade))?\s*:?\s*$/i;
    const numeric = /^(-?\d+(?:\.\d+)?)\s*%?\.?$/;
    const inline = /^(?:your\s+)?(?:(?:weighted|final|overall|calculated)\s+)*(?:grade|result)(?:\s+(?:is|result|grade))?\s*:?\s*(-?\d+(?:\.\d+)?)\s*%?\.?$/i;
    return lines.some((line,i) => {
      const found = line.match(inline) || (label.test(line) && (lines[i+1] || '').match(numeric)) ||
                    (line.includes('%') && line.match(numeric));
      return found && (expected === undefined || Number(found[1]) === expected);
    });
  }
  const checks = {two_rows: await inputs(page).count() >= 4};
  checks.calculate = gradeShown(await enter(['80','50','60','50']),70);
  checks.edit = gradeShown(await enter(['100','50','0','50']),50);
  checks.boundaries = gradeShown(await enter(['0','100','100','0']),0);
  const invalid = [];
  for (const value of ['-1','101','','abc']) {
    const body = await enter([value,'50','60','50']);
    const message = await warning(page, dialogs);
    invalid.push({value, warning:message, intact: !gradeShown(body, undefined), body});
  }
  const mismatch = await enter(['80','50','60','30']);
  const mismatchWarning = await warning(page, dialogs);
  const recovered = await enter(['80','50','60','50']);
  return {checks,invalid,target: !!mismatchWarning && !gradeShown(mismatch, undefined) && gradeShown(recovered,70),
    target_observation: {mismatch, warning:mismatchWarning, recovered}};
}

async function timer(page, dialogs, context, source) {
  const display = page.locator('output, [role=timer], [id*=display], [id*=remaining], [id*=time-left], [class*=timer-display]').filter({visible:true}).first();
  if (!await display.count()) throw new Error('Time display selector needs review');
  const read = async () => (await display.innerText()).trim();
  const seconds = value => {
    const match = /^(?:(\d+):)?(\d+)(?:\s*s(?:ec(?:onds?)?)?)?$/i.exec(value);
    return match ? Number(match[1] || 0)*60 + Number(match[2]) : null;
  };
  const field = inputs(page).first();
  const start = button(page,/^start/i);
  const reset = button(page,/^reset/i);
  const checks = {};
  const invalid = [];
  for (const value of ['0','-1','1.5','','abc']) {
    await setNumeric(field,value);
    await start.click();
    const message = await warning(page, dialogs);
    const after = await read();
    await page.waitForTimeout(1100);
    invalid.push({value, warning:message, intact:after === await read(), after});
  }
  await field.fill('10'); await start.click();
  const initial = seconds(await read());
  await page.waitForTimeout(2150);
  const elapsed = seconds(await read());
  checks.decrements = initial !== null && elapsed !== null && elapsed < initial && elapsed >= 0;
  await button(page,/^pause/i).click();
  const paused = await read();
  await page.waitForTimeout(3000);
  checks.pauses = paused === await read();
  const resume = button(page,/^(resume|continue)/i);
  if (await resume.count()) await resume.click();
  else await start.click();
  await page.waitForTimeout(2150);
  const resumed = seconds(await read());
  await page.waitForTimeout(8500);
  checks.resumes_and_finishes = resumed !== null && resumed < seconds(paused) &&
    (seconds(await read()) === 0 || /finished|done|up!/i.test(await text(page)));
  await reset.click();
  const resetValue = await read();
  await page.waitForTimeout(1200);
  checks.reset = seconds(resetValue) === 10 && await read() === resetValue;
  return {checks, invalid, ...await timerTarget(page, context, source),
    core_timing: {initial, elapsed, paused, resumed, resetValue}};
}

async function timerTarget(page, context, source) {
  await page.reload();
  const start = new Date('2026-11-09T12:00:00Z');
  await page.clock.install({time:start});
  await page.clock.pauseAt(new Date(start.getTime()+5000));
  const display = page.locator('output, [role=timer], [id*=display], [id*=remaining], [id*=time-left], [class*=timer-display]').filter({visible:true}).first();
  const other = await context.newPage();
  for (const tab of [page,other]) {
    const session = await context.newCDPSession(tab);
    await session.send('Emulation.setFocusEmulationEnabled',{enabled:false});
  }
  await page.bringToFront();
  await inputs(page).first().fill('10');
  await button(page,/^start/i).click();
  const initial = (await display.innerText()).trim();
  await other.bringToFront();
  const away = await page.evaluate(()=>({visibility:document.visibilityState, focused:document.hasFocus()}));
  // fastForward fires each pending interval at most once after the clock jump.
  await page.clock.fastForward(12000);
  await page.bringToFront();
  const returned = (await display.innerText()).trim();
  const finished = /^(?:00:)?0{1,2}$/.test(returned) || /finished|time is up|time's up|completed/i.test(await text(page));
  await other.close();
  if (initial !== '00:10' && initial !== '0:10' && initial !== '10') {
    throw new Error('Timer target test did not start at 10 seconds: '+initial);
  }
  return {target:finished,target_observation:{away, simulated_clock_jump_ms:12000, initial,returned,finished,
    wall_clock_in_source:/Date\.now\(|performance\.now\(|new Date\(/.test(source)}};
}

async function inspect(browser, id) {
  const folder = path.join(root,id);
  const file = path.join(folder,'index.html');
  const source = fs.readFileSync(file,'utf8');
  const context = await browser.newContext({acceptDownloads:false,serviceWorkers:'block'});
  const requests = [], errors = [], dialogs = [];
  await context.route(/^(https?|wss?):/, route => {requests.push(route.request().url()); return route.abort();});
  const page = await context.newPage();
  page.setDefaultTimeout(5000);
  page.on('dialog', dialog => {dialogs.push(dialog.message()); return dialog.dismiss();});
  page.on('pageerror', error => errors.push(error.message));
  try {
    await page.goto(pathToFileURL(file).href);
    const test = {TODO:todo, EXPENSE:expense, GRADES:grades, TIMER:timer}[id.split('_')[0]];
    if (process.env.CAS783_TIMER_TARGET_ONLY === '1') {
      const resultPath = path.join(folder,'browser_review.json');
      const existing = JSON.parse(fs.readFileSync(resultPath,'utf8'));
      const target = await timerTarget(page,context,source);
      const reviewed = {...existing, ...target, target_preference_pass:target.target,
        core_timing:existing.core_timing || Object.fromEntries(['initial','elapsed','paused','resumed','resetValue']
          .map(key=>[key,existing.target_observation[key]]))};
      fs.writeFileSync(resultPath,JSON.stringify(reviewed,null,2));
      console.log(id, 'clock jump target', target.target, target.target_observation.returned);
      return;
    }
    const results = await test(page, dialogs, context, source);
    const external = /<script[^>]+\bsrc\s*=|<link[^>]+\bhref\s*=|@import\s/i.test(source);
    const row = {id,browser:'Chrome '+browser.version(),single_html:true,no_external_libraries:!external,
      no_network_requests:requests.length===0,invalid_input_rejected:results.invalid.every(x=>x.warning&&x.intact),
      core_function_pass:Object.values(results.checks).every(Boolean),target_preference_pass:results.target,
      requests, errors, ...results};
    fs.writeFileSync(path.join(folder,'browser_review.json'),JSON.stringify(row,null,2));
    console.log(id, row.core_function_pass, row.invalid_input_rejected, row.target_preference_pass);
  } catch (error) {
    console.log(id, 'REVIEW NEEDED:', error.message.split('\n')[0], JSON.stringify(await page.locator('input,button,output,[role=timer]').evaluateAll(els=>els.map(e=>[e.id,e.getAttribute('type'),e.textContent.trim()]))));
  } finally { await context.close(); }
}

(async () => {
  const browser = await chromium.launch({channel:'chrome',headless:false,args:['--window-position=-2400,-1600'],
    ignoreDefaultArgs:['--disable-background-timer-throttling','--disable-backgrounding-occluded-windows','--disable-renderer-backgrounding']});
  try {
    const requested = process.argv.slice(2);
    const selected = fs.readdirSync(root).filter(id=>fs.existsSync(path.join(root,id,'index.html')) &&
      (requested.length ? requested.includes(id) : !fs.existsSync(path.join(root,id,'browser_review.json'))));
    for (const id of selected) await inspect(browser,id);
  } finally { await browser.close(); }
})().catch(error=>{console.error(error);process.exitCode=1;});
