// Captura del tablero tal como lo veria otro PC de la red (Chrome del equipo de pruebas).
const { chromium } = require('playwright-core');
const fs = require('fs');
(async () => {
  const [url, salida] = process.argv.slice(2);
  const b = await chromium.launch({ executablePath: process.env.CHROME || 'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe', headless: true });
  const p = await b.newPage({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: 2 });
  await p.goto(url, { timeout: 120000 });
  // la página debe mostrar el tablero, no solo responder: si en 90 s no aparece, la prueba falla
  let texto = '';
  for (let i = 0; i < 45 && !texto.includes('Tablero'); i++) { await p.waitForTimeout(2000); texto = await p.locator('body').innerText(); }
  if (!texto.includes('Tablero')) { await p.screenshot({ path: salida + '/tablero_en_blanco.png' }); console.error('El tablero no cargó en 90 s'); process.exit(1); }
  await p.waitForTimeout(10000);
  await p.screenshot({ path: salida + '/tablero.png' });
  fs.writeFileSync(salida + '/tablero_texto.txt', await p.locator('body').innerText());
  await p.getByText('Pipeline de datos').first().click().catch(() => {});
  await p.waitForTimeout(15000);
  await p.screenshot({ path: salida + '/pipeline.png' });
  await b.close();
})().catch(e => { console.error(e); process.exit(1); });
