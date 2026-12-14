// Captura del tablero tal como lo veria otro PC de la red (Chrome del equipo de pruebas).
const { chromium } = require('playwright-core');
const fs = require('fs');
(async () => {
  const [url, salida] = process.argv.slice(2);
  const b = await chromium.launch({ executablePath: process.env.CHROME || 'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe', headless: true });
  const p = await b.newPage({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: 2 });
  await p.goto(url, { timeout: 120000 });
  await p.waitForTimeout(25000);
  await p.screenshot({ path: salida + '/tablero.png' });
  fs.writeFileSync(salida + '/tablero_texto.txt', await p.locator('body').innerText());
  await p.getByText('Pipeline de datos').first().click().catch(() => {});
  await p.waitForTimeout(15000);
  await p.screenshot({ path: salida + '/pipeline.png' });
  await b.close();
})().catch(e => { console.error(e); process.exit(1); });
