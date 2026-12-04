// The page tools/render_three.mjs drives in headless Chromium: three.js's WebGPU renderer with three-gpu-pathtracer's
// WebGPU path tracer, on a build's GLB as GLTFLoader reads it (the engine a model on the site would use). It renders
// the passes it's given and posts each one's accumulated linear RGBA, 32-bit floats, back to the driver; the driver
// puts the still together (tools/composite.py).
import * as THREE from 'three/webgpu';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { HDRLoader } from 'three/examples/jsm/loaders/HDRLoader.js';
import { WebGPUPathTracer, OIDNDenoiser, TRANSMISSIVE_BACKGROUND_TRANSPARENT } from 'three-gpu-pathtracer/webgpu';
import { initUNetFromURL } from 'oidn-webgpu';

function camera(s) {
	const [W, H] = s.size;
	let cam;
	if (s.camera === 'perspective') {
		cam = new THREE.PerspectiveCamera(s.fov, W / H, 0.01, 100);
	} else {
		const [hw, hh] = s.half;
		cam = new THREE.OrthographicCamera(-hw, hw, hh, -hh, 0.01, 100);
	}
	cam.position.fromArray(s.position);
	cam.up.fromArray(s.up);
	cam.lookAt(new THREE.Vector3().fromArray(s.target));
	cam.updateMatrixWorld();
	return cam;
}

function settle(pt) {
	// render samples until every pixel has maxSamples
	return new Promise((resolve) => {
		let done = false;
		pt.addEventListener('complete', () => { done = true; });
		const step = () => {
			if (done) { resolve(); return; }
			pt.renderSample();
			requestAnimationFrame(step);
		};
		step();
	});
}

window.renderJob = async (job) => {
	const log = (m) => console.log(`[page] ${m}`);
	const renderer = new THREE.WebGPURenderer({ antialias: false, alpha: true });
	await renderer.init();
	renderer.setPixelRatio(1);
	renderer.setClearColor(0x000000, 0);
	document.body.appendChild(renderer.domElement);

	let t = performance.now();
	const gltf = await new GLTFLoader().loadAsync(job.glb);
	const env = await new HDRLoader().loadAsync(job.hdr);
	env.mapping = THREE.EquirectangularReflectionMapping;
	log(`loaded in ${((performance.now() - t) / 1000).toFixed(1)} s`);

	const scene = new THREE.Scene();
	scene.environment = env;
	scene.background = null;
	scene.add(gltf.scene);
	const table = new THREE.Mesh(new THREE.PlaneGeometry(8, 8),
		new THREE.MeshStandardMaterial({ color: new THREE.Color(0.8, 0.8, 0.8), roughness: 1, metalness: 0 }));
	table.rotation.x = -Math.PI / 2;
	table.position.set(0.18, job.table, 0.14);
	scene.add(table);

	const pt = new WebGPUPathTracer(renderer);
	pt.maxBounces = job.bounces;
	pt.frameBudget = job.frameBudget;
	pt.transmissiveBackground = TRANSMISSIVE_BACKGROUND_TRANSPARENT;

	const times = {};
	for (const pass of job.passes) {
		const [W, H] = pass.size;
		renderer.setSize(W, H, false);
		gltf.scene.visible = pass.what !== 'table';
		table.visible = pass.what !== 'machine-only';
		table.material.matte = pass.what === 'machine';     // the table there for the light, unseen
		table.material.needsUpdate = true;
		const cam = camera(job.shot);
		t = performance.now();
		await pt.setScene(scene, cam);
		const built = (performance.now() - t) / 1000;
		// Open Image Denoise (oidn-webgpu, its guided HDR weights) on the machine's pass when asked
		pt.setDenoiser(pass.denoise ? new OIDNDenoiser({ initUNetFromURL, auxWeightsUrl: job.weights }) : null);
		pt.maxSamples = pass.spp;
		pt.reset();
		t = performance.now();
		await settle(pt);
		const rendered = (performance.now() - t) / 1000;
		// the averaged samples, or with a denoiser the image as it's presented (the denoised colour), which blends and
		// so needs half floats
		const rt = new THREE.RenderTarget(W, H, { type: pass.denoise ? THREE.HalfFloatType : THREE.FloatType });
		pt.renderTo(rt, { output: pass.denoise ? 'beauty' : 'accumulated' });
		let px = await renderer.readRenderTargetPixelsAsync(rt, 0, 0, W, H);
		if (pass.denoise) px = Float32Array.from(px, (h) => THREE.DataUtils.fromHalfFloat(h));
		await fetch(`${job.post}/${pass.name}`, { method: 'POST', body: px.buffer });
		rt.dispose();
		times[pass.name] = { build: +built.toFixed(1), render: +rendered.toFixed(1), spp: pass.spp, size: [W, H] };
		log(`${pass.name}: built in ${built.toFixed(1)} s, ${pass.spp} spp in ${rendered.toFixed(1)} s`);
	}
	return times;
};
window.pageReady = true;
