import { build } from 'esbuild'; import fs from 'fs'; import path from 'path'; import zlib from 'zlib';
const here = import.meta.dirname, out = path.resolve(here, process.argv[2] || '../../scene.js'), tmp = out + '.tmp';
// comments and indentation inside shader strings are only for people
const glsl = { name: 'glsl', setup(b) { b.onLoad({ filter: /src[\\/](shaders|water|moving|volumes|spread)\.js$/ }, async a => ({ loader: 'js', contents: fs.readFileSync(a.path, 'utf8').replace(/^\s*\/\/.*$/gm, '').replace(/ \/\/ .*$/gm, '').replace(/^\s+/gm, '') })); } };
const T = path.join(here, 'node_modules/three/src');
const chunks = ['colorspace_pars_fragment', 'tonemapping_pars_fragment'];
const stubs = {
  'renderers/shaders/ShaderChunk.js': chunks.map((c, i) => `import c${i} from '${path.join(T, 'renderers/shaders/ShaderChunk', c + '.glsl.js').replace(/\\/g, '/')}';`).join('') + `export const ShaderChunk = {${chunks.map((c, i) => `${c}: c${i}`).join(',')}};`,
  'renderers/webxr/WebXRManager.js': `import { EventDispatcher } from '${T.replace(/\\/g, '/')}/core/EventDispatcher.js'; export class WebXRManager extends EventDispatcher { constructor() { super(); this.enabled = this.isPresenting = this.cameraAutoUpdate = false; } setAnimationLoop() {} dispose() {} getCamera() {} updateCamera() {} getDepthSensingMesh() {} hasDepthSensing() { return false; } getEnvironmentBlendMode() {} }`,
  'extras/PMREMGenerator.js': 'export class PMREMGenerator { dispose() {} }',
};
const slim = { name: 'slim', setup(b) {
  b.onResolve({ filter: /^three$/ }, () => ({ path: path.join(T, 'Three.js'), sideEffects: false }));
  b.onLoad({ filter: /three[\\/]src[\\/].*\.js$/ }, a => { const k = path.relative(T, a.path).replace(/\\/g, '/'); if (!(k in stubs)) return; return { contents: stubs[k], loader: 'js' }; });
} };
const res = await build({ metafile: true, entryPoints: [here + '/src/index.js'], bundle: true, minify: true, format: 'iife', target: ['es2021'], legalComments: 'none', outfile: tmp, plugins: [glsl, slim], banner: { js: '/* CS2 Guide scene. Source: pipeline/scene. Includes three.js and meshoptimizer (MIT). */' }, logLevel: 'warning' });
fs.renameSync(tmp, out); const b = fs.readFileSync(out); console.log(out, (b.length / 1024).toFixed(0) + ' KB,', (zlib.gzipSync(b).length / 1024).toFixed(0) + ' KB gzipped');
if (process.argv.includes('--sizes')) { const o = Object.values(res.metafile.outputs)[0].inputs; for (const [k, v] of Object.entries(o).sort((a, b) => b[1].bytesInOutput - a[1].bytesInOutput).slice(0, 40)) console.log((v.bytesInOutput / 1024).toFixed(1).padStart(7), k); }
