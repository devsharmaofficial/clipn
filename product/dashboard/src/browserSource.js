export const directMode = import.meta.env.PROD && !import.meta.env.VITE_API_URL &&
    (import.meta.env.VITE_BROWSER_ONLY === 'true' || location.hostname.endsWith('.vercel.app'));

export async function readSource(data, signal) {
  if (data.type === 'file') return data.payload;
  const link = new URL(data.payload.trim());
  if (link.protocol !== 'https:' || link.username || link.password) throw Error('Use a direct HTTPS video link.');
  const message = 'This source needs the hosted importer. Upload the original video or paste a direct MP4 or WebM link that allows browser access.';
  let response;
  try {
    response = await fetch(link, {credentials:'omit', referrerPolicy:'no-referrer', signal});
  } catch { throw Error(message); }
  if (!response.ok || !response.headers.get('content-type')?.startsWith('video/')) throw Error(message);
  const limit = 512 * 1024 * 1024;
  const reader = response.body.getReader();
  const chunks = [];
  let size = 0;
  while (true) {
    const {done,value} = await reader.read();
    if (done) break;
    size += value.length;
    if (size > limit) {
      await reader.cancel();
      throw Error('Links support up to 512 MB. Choose the file from your device instead.');
    }
    chunks.push(value);
  }
  return new File(chunks,link.pathname.split('/').pop() || 'video',{type:response.headers.get('content-type')});
}
