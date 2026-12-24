import {put} from '@vercel/blob';
import {MAX_REPORT_BYTES, validateReport} from '../shared/play-report.js';

// The protected deployment is the access boundary. No public listing or reads.
// A fixed pathname per checkpoint makes retries idempotent. A late request can
// never replace a more recent checkpoint from the same world visit.
export function createReceiver(write = put) {
  return async (req, res) => {
    const finish = status => { res.statusCode = status; res.end(); };
    res.setHeader('Cache-Control', 'no-store');
    if (req.method !== 'POST') return finish(405);
    const h = req.headers;
    if (!h.host || h.origin !== 'https://' + h.host ||
        (h['sec-fetch-site'] && h['sec-fetch-site'] !== 'same-origin')) return finish(403);
    if (h['content-type']?.split(';')[0] !== 'application/json') return finish(415);
    const length = Number(h['content-length']);
    if (!Number.isSafeInteger(length) || length < 1 || length > MAX_REPORT_BYTES) return finish(413);
    let report;
    try {
      let body = req.body;
      if (body === undefined) {
        const chunks = [];
        let bytes = 0;
        for await (const chunk of req) {
          bytes += chunk.length;
          if (bytes > MAX_REPORT_BYTES) return finish(413);
          chunks.push(chunk);
        }
        body = Buffer.concat(chunks);
      }
      if (Buffer.isBuffer(body) || typeof body === 'string') body = JSON.parse(body.toString());
      report = validateReport(body);
    } catch { return finish(400); }
    const path = 'play/v1/' + report.id + '/' + report.all.frames + '.json';
    try {
      await write(path, JSON.stringify({...report, received:new Date().toISOString()}), {
        access:'private', addRandomSuffix:false, allowOverwrite:true, ttlDays:30,
        contentType:'application/json', cacheControlMaxAge:60
      });
      return finish(204);
    } catch (error) {
      // Never log request bodies, URLs, headers or credentials.
      console.error('performance_store_unavailable', error?.name === 'BlobAccessError' ? 'access' : 'write');
      return finish(503);
    }
  };
}
export default createReceiver();
