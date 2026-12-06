// A renderer tried for the stills and kept for comparison: three.js with three-gpu-pathtracer's WebGPU path tracer, in headless Chromium.
//
//   node tools/render_three.mjs BUILD [--shots top,three-quarter,back] [--spp N] [--scale S] [--out DIR] [--denoise yes]
//
// --denoise yes runs Open Image Denoise (oidn-webgpu with oidn-weights' rt_hdr_alb_nrm, also in work/render-node) over
// the machine's pass, as Blender's Cycles does by default.
// It bundles tools/render_three_page.js with esbuild (three, three-mesh-bvh and three-gpu-pathtracer from
// work/render-node/node_modules, `npm install three three-gpu-pathtracer three-mesh-bvh playwright esbuild` there),
// serves it with the build's GLB and work/assembly/studio.hdr on localhost, and drives it with Playwright: for each shot,
// the machine alone (the table a matte, so it lights the machine but isn't seen), then the table lit with the machine
// and without it, at half size, which tools/composite.py turns into the shadow under the toned machine. The camera is
// work/assembly/BUILD/cameras.json's. WebGPU runs on the Mac's GPU (Metal) in headless Chromium; Playwright's own
// download of Chromium is used. Each still is OUT/three-<shot>.png (RGBA).
import fs from 'node:fs';
import http from 'node:http';
import os from 'node:os';
import path from 'node:path';
import { spawnSync } from 'node:child_process';
import { fileURLToPath, pathToFileURL } from 'node:url';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const WWW = path.dirname(HERE);
const WORK = path.join(WWW, 'work');
const NM = path.join(WORK, 'render-node', 'node_modules');
const LOOK = JSON.parse(fs.readFileSync(path.join(HERE, 'look.json')));

function args() {
	const a = process.argv.slice(2);
	const o = { build: a[0] && !a[0].startsWith('--') ? a.shift() : 'ACE', shots: 'top,three-quarter,back', spp: 256, scale: 1, out: null,
		frameBudget: 4000000, bounces: 16, denoise: 'no' };
	for (let i = 0; i < a.length; i += 2) o[a[i].replace(/^--/, '')] = a[i + 1];
	o.spp = +o.spp; o.scale = +o.scale; o.frameBudget = +o.frameBudget; o.bounces = +o.bounces;
	o.out = o.out || path.join(WORK, 'renders', o.build);
	return o;
}

async function bundle() {
	const esbuild = (await import(pathToFileURL(path.join(NM, 'esbuild', 'lib', 'main.js')))).default;
	const out = path.join(WORK, 'render-node', 'page.js');
	// one three.js: GLTFLoader's 'three' is three's WebGPU build, as the path tracer's 'three/webgpu' is
	const one = { name: 'one-three', setup(b) {
		b.onResolve({ filter: /^three$/ }, () => ({ path: path.join(NM, 'three', 'build', 'three.webgpu.js') }));
	} };
	await esbuild.build({ entryPoints: [path.join(HERE, 'render_three_page.js')], bundle: true, format: 'esm',
		outfile: out, nodePaths: [NM], plugins: [one], logLevel: 'warning', target: 'es2022' });
	return out;
}

function serve(page, build, inbox) {
	const files = {
		'/': ['text/html', Buffer.from('<!doctype html><html><body style="margin:0"><script type="module" src="/page.js"></script></body></html>')],
	};
	const srv = http.createServer((q, r) => {
		if (q.method === 'POST' && q.url.startsWith('/out/')) {
			const chunks = [];
			q.on('data', (c) => chunks.push(c));
			q.on('end', () => { fs.writeFileSync(path.join(inbox, decodeURIComponent(q.url.slice(5)) + '.f32'), Buffer.concat(chunks)); r.end('ok'); });
			return;
		}
		let file;
		if (files[q.url]) { r.setHeader('Content-Type', files[q.url][0]); r.end(files[q.url][1]); return; }
		if (q.url === '/page.js') file = page;
		else if (q.url === '/model.glb') file = path.join(WORK, 'assembly', build, `${build}.glb`);
		else if (q.url === '/studio.hdr') file = path.join(WORK, 'assembly', 'studio.hdr');
		else if (q.url === '/weights.tza') file = path.join(NM, 'oidn-weights', 'rt_hdr_alb_nrm.tza');
		if (!file) { r.statusCode = 404; r.end(); return; }
		r.setHeader('Content-Type', file.endsWith('.js') ? 'text/javascript' : 'application/octet-stream');
		fs.createReadStream(file).pipe(r);
	});
	return new Promise((res) => srv.listen(0, '127.0.0.1', () => res(srv)));
}

function chromiumPath(pw) {
	// Playwright's own Chromium; if this Playwright's build isn't downloaded, the newest one that is
	try { if (fs.existsSync(pw.chromium.executablePath())) return undefined; } catch { /* none */ }
	const cache = path.join(os.homedir(), 'Library', 'Caches', 'ms-playwright');
	const dirs = fs.readdirSync(cache).filter((d) => /^chromium-\d+$/.test(d)).sort((a, b) => +b.split('-')[1] - +a.split('-')[1]);
	for (const d of dirs) {
		const p = path.join(cache, d, 'chrome-mac-arm64', 'Google Chrome for Testing.app', 'Contents', 'MacOS', 'Google Chrome for Testing');
		if (fs.existsSync(p)) return p;
	}
	throw new Error('No Chromium for Playwright: npx playwright install chromium, in work/render-node');
}

async function main() {
	const o = args();
	fs.mkdirSync(o.out, { recursive: true });
	const cams = JSON.parse(fs.readFileSync(path.join(WORK, 'assembly', o.build, 'cameras.json')));
	const page = await bundle();
	const inbox = fs.mkdtempSync(path.join(os.tmpdir(), 'three-'));
	const srv = await serve(page, o.build, inbox);
	const base = `http://127.0.0.1:${srv.address().port}`;
	const pw = await import(pathToFileURL(path.join(NM, 'playwright', 'index.mjs')));
	const browser = await pw.chromium.launch({ headless: true, executablePath: chromiumPath(pw),
		args: ['--enable-unsafe-webgpu', '--enable-gpu', '--ignore-gpu-blocklist', '--use-angle=metal'] });
	const times = {};
	try {
		for (const shot of o.shots.split(',')) {
			const s = cams.shots[shot];
			const W = Math.round(s.size[0] * o.scale), H = Math.round(s.size[1] * o.scale);
			const w = Math.max(1, W >> 1), h = Math.max(1, H >> 1);
			const ctx = await browser.newPage();
			ctx.on('console', (m) => { if (m.text().startsWith('[page]') || m.type() === 'error') console.log(`  ${m.text()}`); });
			ctx.on('pageerror', (e) => console.log(`  page error: ${e.message}`));
			await ctx.goto(base + '/');
			await ctx.waitForFunction(() => window.pageReady === true, null, { timeout: 60000 });
			const t = Date.now();
			const job = { glb: base + '/model.glb', hdr: base + '/studio.hdr', weights: base + '/weights.tza', post: base + '/out', table: cams.table, shot: s,
				bounces: o.bounces, frameBudget: o.frameBudget, passes: [
					{ name: 'machine', what: 'machine', size: [W, H], spp: o.spp, denoise: o.denoise === 'yes' },
					{ name: 'with table', what: 'with table', size: [w, h], spp: Math.max(64, o.spp >> 1) },
					{ name: 'table', what: 'table', size: [w, h], spp: 64 }] };
			const pt = await ctx.evaluate((j) => window.renderJob(j), job);
			await ctx.close();
			const png = path.join(o.out, `three-${shot}.png`);
			const r = spawnSync(path.join(WORK, 'render-venv', 'bin', 'python'), [path.join(HERE, 'composite.py'),
				path.join(inbox, 'machine.f32'), W, H, path.join(inbox, 'with table.f32'), w, h, path.join(inbox, 'table.f32'), png].map(String),
				{ encoding: 'utf8' });
			if (r.status) throw new Error(r.stderr);
			times[shot] = { total: (Date.now() - t) / 1000, passes: pt };
			console.log(`${shot}: ${png} in ${times[shot].total.toFixed(1)} s, ${o.spp} spp`);
		}
	} finally {
		await browser.close();
		srv.close();
	}
	fs.writeFileSync(path.join(o.out, 'three-times.json'), JSON.stringify({ renderer: 'three', spp: o.spp, denoise: o.denoise, seconds: times }, null, 1));
}

main().catch((e) => { console.error(e); process.exit(1); });
