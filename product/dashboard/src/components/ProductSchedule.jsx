import { useEffect, useState } from 'react';
import { AlertCircle, CalendarClock, ExternalLink, Trash2 } from 'lucide-react';
import { getApiUrl } from '../config';

const platforms = ['youtube', 'instagram', 'tiktok', 'facebook', 'linkedin', 'threads', 'bluesky', 'pinterest', 'x'];

export default function ProductSchedule({ jobId, clips = [] }) {
  const [state, setState] = useState({ schedules: [], configured: false, providers: {}, direct_connectors_available: false });
  const [clip, setClip] = useState(0);
  const [date, setDate] = useState('');
  const [selected, setSelected] = useState(['youtube']);
  const [provider, setProvider] = useState('postiz');
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState('');
  const refresh = async () => {
    const response = await fetch(getApiUrl('/api/product/schedules'));
    if (response.ok) setState(await response.json());
  };
  useEffect(() => { refresh().catch(() => {}); }, []);
  const toggle = (name) => setSelected((items) => items.includes(name) ? items.filter((item) => item !== name) : [...items, name]);
  const schedule = async () => {
    setBusy(true); setMessage('');
    try {
      if (!jobId || !date || !selected.length) throw new Error('Choose a finished project, future time and platform.');
      const title = clips[clip]?.video_title_for_youtube_short || `Clip ${clip + 1}`;
      const response = await fetch(getApiUrl('/api/product/schedules'), { method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ job_id: jobId, clip_index: clip, title, platforms: selected,
          scheduled_at: new Date(date).toISOString(), provider, client_request_id: crypto.randomUUID() }) });
      const body = await response.json();
      if (!response.ok) throw new Error(body.detail || 'Could not schedule this post.');
      setMessage('Added to your local schedule.'); await refresh();
    } catch (error) { setMessage(error.message); }
    finally { setBusy(false); }
  };
  const cancel = async (id) => {
    const response = await fetch(getApiUrl(`/api/product/schedules/${id}`), { method: 'DELETE' });
    const body = await response.json().catch(() => ({}));
    setMessage(response.ok ? 'Scheduled post cancelled.' : (body.detail || 'Could not cancel post.'));
    await refresh();
  };
  return <div className="max-w-5xl mx-auto p-4 sm:p-8 overflow-y-auto h-full">
    <header className="mb-6"><p className="eyebrow mb-1.5">PUBLISHING</p><h1 className="font-display lowercase text-2xl text-ink">Schedule posts</h1>
      <p className="text-sm text-muted mt-2">Use Postiz for the full social publishing calendar, or use the local Upload-Post queue below.</p>
      <a href="http://localhost:4007" target="_blank" rel="noreferrer" className="btn-primary inline-flex mt-4 py-2 px-4 text-sm">Open Postiz calendar <ExternalLink size={14} /></a>
    </header>
    <section className="card p-5 sm:p-6 mb-6">
      {!state.configured && <div className="rounded-input border border-rule p-3 mb-4 text-sm text-muted flex gap-2"><AlertCircle size={17} className="text-warn shrink-0" />
        Save a Postiz API key in Settings and connect at least one social channel before scheduling.</div>}
      {!jobId || !clips.length ? <p className="text-sm text-muted">Create clips first, then return here to schedule one.</p> : <div className="grid md:grid-cols-2 gap-4">
        <label className="text-xs text-muted">Clip<select className="input-field mt-1" value={clip} onChange={(event) => setClip(Number(event.target.value))}>{clips.map((item, index) => <option key={index} value={index}>{item.video_title_for_youtube_short || `Clip ${index + 1}`}</option>)}</select></label>
        <label className="text-xs text-muted">Publish at<input className="input-field mt-1" type="datetime-local" value={date} onChange={(event) => setDate(event.target.value)} /></label>
        <label className="text-xs text-muted">Publishing provider<select className="input-field mt-1" value={provider} onChange={(event) => setProvider(event.target.value)}><option value="postiz">Postiz (self-hosted)</option><option value="upload-post">Upload-Post (legacy)</option></select></label>
        <fieldset className="md:col-span-2"><legend className="text-xs text-muted mb-2">Platforms</legend><div className="flex flex-wrap gap-2">{platforms.map((name) => <label key={name} className="text-xs border border-rule rounded-full px-3 py-2 capitalize"><input className="mr-2 accent-orange-400" type="checkbox" checked={selected.includes(name)} onChange={() => toggle(name)} />{name}</label>)}</div></fieldset>
        <button className="btn-primary py-2 px-4 text-sm md:col-span-2 justify-self-start" disabled={busy || !state.providers?.[provider]} onClick={schedule}><CalendarClock size={15} /> Add to schedule</button>
      </div>}
      {message && <p role="status" className="text-xs text-muted mt-3">{message}</p>}
    </section>
    <section className="card p-5 sm:p-6"><h2 className="text-base font-medium text-ink mb-4">Upcoming and recent</h2>
      {!state.schedules.length ? <p className="text-sm text-muted">No posts scheduled on this machine yet.</p> : <div className="divide-y divide-rule">{state.schedules.map((item) => <div key={item.id} className="py-3 flex flex-wrap gap-3 items-center justify-between">
        <div><p className="text-sm text-ink">{item.title}</p><p className="text-xs text-muted mt-1">{new Date(item.scheduled_at).toLocaleString()} · {item.platforms.join(', ')} · {item.status}</p>{item.message && <p className="text-xs text-warn mt-1">{item.message}</p>}</div>
        {item.status === 'queued' && <button className="btn-quiet p-2 text-xs" onClick={() => cancel(item.id)}><Trash2 size={14} /> Cancel</button>}
      </div>)}</div>}
    </section>
  </div>;
}
