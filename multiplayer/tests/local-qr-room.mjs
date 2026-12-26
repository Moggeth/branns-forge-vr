// From multiplayer: NODE_PATH=<directory containing miniflare 4.20260730.0>
// PW_CHROME=<Chromium path> node tests/local-qr-room.mjs
// Uses only loopback services. Requires the QR test's Playwright and Python OpenCV.
import {createRequire} from 'node:module';
import {cpSync,mkdtempSync,readFileSync,writeFileSync,rmSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {createServer} from 'vite';
const {Miniflare}=createRequire(import.meta.url)('miniflare');
const origin='http://127.0.0.1:5194';
const dir=mkdtempSync(join(tmpdir(),'forge-room-'));
let worker,server;
try {
  for (const file of ['cloud/worker.js','cloud/directory.js','cloud/ice-servers.js',
    'cloud/room-directory.js','peer/room-capacity.js','shared/multiplayer-limits.js']) {
    cpSync(file,join(dir,file));
  }
  // Keep room routing and relay logic intact. Omit public discovery servers.
  const ice=join(dir,'cloud/ice-servers.js');
  const source=readFileSync(ice,'utf8').replace(/^export const STUN = .*$/m,'export const STUN = [];');
  if(!source.includes('export const STUN = [];')) throw Error('Check the ICE fixture before running');
  writeFileSync(ice,source);
  worker=new Miniflare({
    host:'127.0.0.1',port:8793,modules:true,modulesRoot:dir,scriptPath:join(dir,'cloud/worker.js'),
    modulesRules:[{type:'ESModule',include:['**/*.js']}],
    compatibilityDate:'2026-08-06',bindings:{ALLOWED_ORIGINS:origin},
    durableObjects:{ROOMS:{className:'ForgeRoom',useSQLite:true},DIRECTORY:{className:'ForgeDirectory',useSQLite:true}},
  });
  await worker.ready;
  process.env.VITE_PEER_WS_URL='ws://127.0.0.1:8793/peer/cloud';
  process.env.ACCEPT_BASE=origin;
  server=await createServer({server:{host:'127.0.0.1',port:5194,strictPort:true,watch:null,hmr:false}});
  await server.listen();
  await import('./browser-room-qr.mjs');
} finally {
  await server?.close();
  await worker?.dispose();
  rmSync(dir,{recursive:true,force:true});
}
