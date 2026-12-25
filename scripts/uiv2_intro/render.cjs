// Renders the frames of the UI v2 opening film (uiv2/media/intro-wide.mp4 and intro-tall.mp4).
//   node scripts/uiv2_intro/render.cjs <Yaban source folder> <wide|tall> <output folder> [from] [to]
// The figures, movements, parachute and tools come from the game's own source, which is not part of this repository;
// its node_modules (or the folder above it) must hold three, esbuild and playwright-core. The picture is drawn by the
// processor, so several ranges can run side by side. Then, for each shape:
//   ffmpeg -framerate 30 -i wide-%04d.png -vf format=yuv420p -c:v libx264 -preset veryslow -crf 30 -movflags +faststart -an intro-wide.mp4
const fs = require('fs'), os = require('os'), path = require('path');
const [game, kind, out, from = 0, to = 216] = process.argv.slice(2);
const need = name => require(require.resolve(name, { paths: [game, path.dirname(game)] }));
const FPS = 30, tall = kind === 'tall', [w, h] = tall ? [720, 1520] : [1280, 720];

// Work on a copy: the tribe has no parachute pose in the game, so it gets the traveller's.
const work = fs.mkdtempSync(path.join(os.tmpdir(), 'uiv2-intro-'));
for (const f of fs.readdirSync(game)) if (f.endsWith('.js')) fs.copyFileSync(path.join(game, f), path.join(work, f));
fs.copyFileSync(path.join(__dirname, 'scene.js'), path.join(work, 'scene.js'));
const poses = path.join(work, 'people-pose.js'), mark = ' asili(a,P){', source = fs.readFileSync(poses, 'utf8').replace(/\r\n/g, '\n');
if (source.split(mark).length !== 2) throw new Error('people-pose.js has changed: no place for the parachute pose');
fs.writeFileSync(poses, source.replace(mark, ` parasut(a,P){
  const t=a.clock||0,b=a.bank||0,f=a.flare||0
  set(P,PEL,0,.86,0);set(P,PR,.05+.16*f,0,b*.1);set(P,CR,.04,0,-b*.12);set(P,HR,-.1,.25*Math.sin(t*.9),0)
  for(const i of [0,1]){const e=i?1:-1,s=Math.sin(t*1.35+i*1.4);set(P,HL+3*i,e*.22,1.84-.6*f,-.04-.08*f);set(P,EL+3*i,e,-.35,.55);foot(P,FL+5*i,e*(.12+.02*s),.13+.03*s,-.05-.07*s-.05*i,-.35+.5*f+.1*s,-e*.15);set(P,KL+3*i,e*.2,.2,-1)}
 },
` + mark));

(async () => {
  const js = need('esbuild').buildSync({ absWorkingDir: work, entryPoints: ['./scene.js'], bundle: true, write: false,
    nodePaths: [path.join(game, 'node_modules'), path.join(path.dirname(game), 'node_modules')] }).outputFiles[0].text;
  const browser = await need('playwright-core').chromium.launch({ channel: 'chrome', args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
  try {
    const page = await browser.newPage({ viewport: { width: w, height: h } });
    page.on('pageerror', e => { console.error(e.message); process.exitCode = 1; });
    await page.setContent('<body style="margin:0;overflow:hidden"></body>');
    await page.addScriptTag({ content: js });
    await page.evaluate(o => { window.film = makeScene(o); }, { w, h, tall });
    fs.mkdirSync(out, { recursive: true });
    for (let i = +from; i < +to; i++) {
      const url = await page.evaluate(t => { film.frame(t); return document.querySelector('canvas').toDataURL('image/png'); }, i / FPS);
      fs.writeFileSync(path.join(out, `${kind}-${String(i).padStart(4, '0')}.png`), Buffer.from(url.split(',')[1], 'base64'));
    }
  } finally {
    await browser.close();
    fs.rmSync(work, { recursive: true, force: true });
  }
})();
