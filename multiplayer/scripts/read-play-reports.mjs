// Run from multiplayer with the private project's preview environment, see README.
import {get, list} from '@vercel/blob';
import {mkdir, writeFile} from 'node:fs/promises';
import {validateReport, WINDOW_FIELDS} from '../shared/play-report.js';

async function main() {
  const token = process.env.BLOB_READ_WRITE_TOKEN;
  if (!token) throw Error('Missing preview store');
  const limit = process.argv[2] === 'all' ? Infinity : Number(process.argv[2] || 12);
  if (!(limit > 0)) throw Error('Expected a positive count or all');
  const sessions = new Map();
  let cursor;
  do {
    const page = await list({token, prefix:'play/v1/', limit:1000, cursor});
    for (const file of page.blobs) {
      const parts = /^play\/v1\/([0-9a-f-]{36})\/(\d+)\.json$/.exec(file.pathname);
      if (!parts || !new URL(file.url).hostname.endsWith('.private.blob.vercel-storage.com')) continue;
      const [,id,frames] = parts;
      const old = sessions.get(id);
      if (!old || +frames > old.frames) sessions.set(id, {file, frames:+frames});
    }
    cursor = page.hasMore && page.cursor;
  } while (cursor);
  const selected = [...sessions.values()].sort((a,b) => b.file.uploadedAt - a.file.uploadedAt).slice(0,limit);
  const rows = [], reports = [];
  for (const {file} of selected) {
    const result = await get(file.pathname, {access:'private', useCache:false, token});
    if (result?.statusCode !== 200) throw Error('Checkpoint unavailable');
    const r = validateReport(await new Response(result.stream).json());
    const received = file.uploadedAt.toISOString();
    reports.push({received, ...r});
    rows.push({received, visit:r.id.slice(0,8), build:r.build, mode:r.mode, touch:r.touch,
      seconds:Math.round(r.all.ms/1000), fps:r.all.fps, turning:r.turning?.fps, steady:r.steady?.fps,
      turnWithin9Pct:r.turning?.frames && r.turning.within9 !== undefined
        ? Math.round(1000*r.turning.within9/r.turning.frames)/10 : undefined,
      over50:r.all.over50, worstMs:r.all.maxMs, checkpoint:r.reason});
  }
  console.log(new Date().toISOString(), sessions.size, 'visits retained, showing', rows.length);
  if (rows.length) console.table(rows);
  await mkdir('logs/play-reports', {recursive:true});
  await writeFile('logs/play-reports/latest.json', JSON.stringify({windowFields:WINDOW_FIELDS, reports}, null, 2));
}
main().catch(e => {
  console.error(new Date().toISOString(), 'Cannot read private play reports.', e.name, 'Check the linked project and preview environment.');
  process.exitCode = 1;
});
