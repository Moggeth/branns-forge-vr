// Add the private performance receiver to a prebuilt Vercel stage.
// This is separate from Vite's public assets and is never shipped to the client.
import {mkdir, writeFile} from 'node:fs/promises';
import {resolve} from 'node:path';
import {build} from 'vite';

if (!process.argv[2]) throw Error('Pass the path to a prebuilt stage');
const outDir = resolve(process.argv[2], '.vercel/output/functions/api/play-performance.func');
await mkdir(outDir, {recursive:true});
await build({
  configFile:false, publicDir:false, ssr:{noExternal:true},
  build:{
    outDir, emptyOutDir:false, target:'node22', ssr:'server/play-reports.mjs',
    rollupOptions:{output:{entryFileNames:'index.mjs', format:'es'}}
  }
});
await writeFile(resolve(outDir,'.vc-config.json'), JSON.stringify({
  handler:'index.mjs', runtime:'nodejs22.x', launcherType:'Nodejs', shouldAddHelpers:false
}));
