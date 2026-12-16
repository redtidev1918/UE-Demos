import movies from './movies.json';



export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    const path = decodeURIComponent(url.pathname);
    const movie = movies[path];
    if (!movie || !['GET', 'HEAD'].includes(request.method)) return env.ASSETS.fetch(request);
    const etag = '"' + movie.sha256 + '"';
    const headers = new Headers({
      'Accept-Ranges': 'bytes', 'Content-Type': 'video/mp4',
      'Cache-Control': 'public, max-age=0, must-revalidate', 'ETag': etag,
      'Access-Control-Allow-Origin': '*',
      'Access-Control-Expose-Headers': 'Content-Range, Accept-Ranges, ETag'
    });
    const {size, chunkSize} = movie;
    const range = request.headers.get('Range');
    const condition = request.headers.get('If-Range');
    const match = request.method === 'GET' && (!condition || condition === etag) &&
      /^bytes=(\d*)-(\d*)$/i.exec(range || '');
    if (request.method === 'HEAD') {
      headers.set('Content-Length', size);
      return new Response(null, {headers});
    }
    const partial = match && (match[1] || match[2]);
    const start = !partial ? 0 : match[1] ? Number(match[1]) : Math.max(0, size - Number(match[2]));
    const end = partial && match[1] && match[2] ? Math.min(size - 1, Number(match[2])) : size - 1;
    if (start > end || start >= size) {
      headers.set('Content-Range', 'bytes */' + size);
      return new Response(null, {status: 416, headers});
    }
    if (partial) headers.set('Content-Range', 'bytes ' + start + '-' + end + '/' + size);
    const rangeStream = new FixedLengthStream(end - start + 1);
    const writer = rangeStream.writable.getWriter();
    // Await each write before reading further. Client disconnect rejects the
    // write and closes the reader before any subsequent block can be fetched.
    async function send() {
      for (let i = Math.floor(start / chunkSize); i <= Math.floor(end / chunkSize); i++) {
        const file = new URL('/mp4-parts/' + movie.sha256 + '/' + i + '.bin', url);
        const res = await env.ASSETS.fetch(new Request(file));
        if (!res.ok) throw new Error('Missing MP4 block');
        const reader = res.body.getReader();
        let offset = i * chunkSize;
        const until = Math.min(offset + chunkSize, end + 1);
        try {
          while (offset < until) {
            const {value, done} = await reader.read();
            if (done) throw new Error('Short MP4 block');
            const left = Math.max(0, start - offset);
            const right = Math.min(value.length, until - offset);
            if (right > left) await writer.write(value.subarray(left, right));
            offset += value.length;
          }
        } finally {
          await reader.cancel();
        }
      }
      await writer.close();
    }
    send().catch(error => writer.abort(error)).catch(() => {});
    return new Response(rangeStream.readable, {status: partial ? 206 : 200, headers});
  }
};
