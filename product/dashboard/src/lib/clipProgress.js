// How far a running job is, read from its own log: the pipeline says how many
// clips it found, then names each one as it finishes. Both lines read the same
// in the curated cloud log and in the raw self-hosted one.
const FOUND = /Found (\d+) (?:viral )?clips/;
const READY = /Clip (\d+) ready/i;
const SAVED = /Clip saved to/i;
const PROCESSING = /Processing Clip (\d+)/;

// What each plan gets out of one video (the server enforces it; this is copy).
// The free plan: its best clips, fewer while the free queue is busy.
export const FREE_CLIPS_PER_VIDEO = 2;
export const FREE_CLIPS_QUIET = 4;
export const MAX_CLIPS_PER_VIDEO = 15;

// {total, ready}; total is 0 until the job has picked its clips.
export function clipProgress(logs) {
  let total = 0;
  const ready = new Set();
  let current = 0;
  for (const line of logs || []) {
    const text = String(line);
    const found = FOUND.exec(text);
    if (found) {
      total = Number(found[1]);
      continue;
    }
    const done = READY.exec(text);
    if (done) ready.add(done[1]);
    const processing = PROCESSING.exec(text);
    if (processing) current = Math.max(current, Number(processing[1]));
    // Self-hosted jobs announce the completed file as "Clip saved to ...
    // clip_N.mp4" without repeating N. At that point the active clip is the
    // one that just finished, so count it as ready for the live progress UI.
    if (SAVED.test(text) && current > 0) ready.add(String(current));
  }
  return { total, ready: total ? Math.min(ready.size, total) : 0, current: total ? Math.min(current, total) : 0 };
}
