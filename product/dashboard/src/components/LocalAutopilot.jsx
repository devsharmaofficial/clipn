import { useCallback, useEffect, useState } from 'react';
import { Activity, AlertCircle, CheckCircle2, Loader2, Play, RefreshCw, Rocket } from 'lucide-react';
import { getApiUrl } from '../config';

const platforms = ['youtube', 'instagram', 'tiktok', 'facebook', 'linkedin', 'threads', 'bluesky', 'pinterest', 'x'];

export default function LocalAutopilot({ onOpenProject }) {
  const [settings, setSettings] = useState({ enabled: false, channel_id: '', rights_ack: false });
  const [videos, setVideos] = useState([]);
  const [busy, setBusy] = useState(false);
  const [running, setRunning] = useState('');
  const [message, setMessage] = useState('');
  const [error, setError] = useState('');

  const load = useCallback(async () => {
    try {
      const [configResponse, videosResponse] = await Promise.all([
        fetch(getApiUrl('/api/product/autopilot')),
        fetch(getApiUrl('/api/product/autopilot/videos')),
      ]);
      const config = await configResponse.json();
      const list = await videosResponse.json();
      if (!configResponse.ok) throw new Error(config.detail || 'Could not load monitor settings.');
      if (!videosResponse.ok) throw new Error(list.detail || 'Could not load channel videos.');
      const localZone = Intl.DateTimeFormat().resolvedOptions().timeZone || 'UTC';
      if (!config.settings.checked && config.settings.publish_timezone === 'UTC') config.settings.publish_timezone = localZone;
      setSettings(config.settings); setVideos(list.videos || []); setError(config.settings.last_error || '');
    } catch (e) { setError(e.message); }
  }, []);
  useEffect(() => { load(); }, [load]);

  const save = async (next) => {
    setBusy(true); setMessage(''); setError('');
    try {
      const payload = Object.fromEntries(['enabled', 'channel_id', 'rights_ack', 'autopublish', 'publish_platforms', 'publish_timezone', 'publish_hour'].map((key) => [key, next[key]]));
      const response = await fetch(getApiUrl('/api/product/autopilot'), { method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(payload) });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || 'Could not save settings.');
      setSettings(data.settings); setError(data.settings.last_error || '');
      setMessage(data.settings.enabled ? 'Monitor enabled.' : 'Monitor paused.');
      await load();
    } catch (e) { setError(e.message); }
    finally { setBusy(false); }
  };

  const refresh = async () => {
    setBusy(true); setMessage(''); setError('');
    try {
      const response = await fetch(getApiUrl('/api/product/autopilot/sync'), { method: 'POST' });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || 'Could not check this feed.');
      setSettings(data.settings); setVideos(data.videos || []); setError(data.settings.last_error || ''); setMessage('Channel feed refreshed.');
    } catch (e) { setError(e.message); }
    finally { setBusy(false); }
  };

  const run = async (videoId) => {
    setRunning(videoId); setMessage('');
    try {
      const response = await fetch(getApiUrl('/api/product/autopilot/run'), { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ video_id: videoId }) });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || 'Could not start clipping.');
      setMessage(data.status === 'queued' ? 'Clip job added to the local queue.' : `Job status: ${data.status}`); await load();
    } catch (e) { setError(e.message); }
    finally { setRunning(''); }
  };

  const draft = (patch) => setSettings((value) => ({ ...value, ...patch }));
  return <div className="max-w-5xl mx-auto p-4 sm:p-8 overflow-y-auto h-full">
    <header className="mb-6"><p className="eyebrow mb-1.5">AUTOMATION</p><h1 className="font-display text-2xl text-ink">Channel monitor</h1>
      <p className="text-sm text-muted mt-2">Watch a public YouTube channel feed and clip new uploads on this computer.</p></header>
    <section className="card p-5 sm:p-6 mb-6">
      <label className="block text-xs text-muted">YouTube channel ID
        <input className="input-field mt-1" value={settings.channel_id || ''} onChange={(event) => draft({ channel_id: event.target.value.trim() })} placeholder="UC followed by 22 characters" autoComplete="off" />
      </label>
      <p className="text-xs text-muted mt-2">Find the ID in your channel’s About section or channel URL. This local monitor reads the public uploads feed; it does not need your Google password.</p>
      <label className="flex gap-2 items-start text-xs text-muted mt-4 max-w-3xl"><input className="mt-0.5 accent-sky-400" type="checkbox" checked={!!settings.rights_ack} onChange={(event) => draft({ rights_ack: event.target.checked })} />I own the channel’s videos or have permission to process them.</label>
      <label className="flex gap-2 items-center text-sm text-ink mt-5"><input type="checkbox" className="accent-sky-400" checked={!!settings.enabled} onChange={(event) => draft({ enabled: event.target.checked, autopublish: event.target.checked ? settings.autopublish : false })} />Automatically clip future uploads</label>
      {settings.enabled && <p className="text-xs text-muted ml-6 mt-1">Checks every 5 minutes. Enabling it records the current feed as a starting point; only later uploads are automatically queued. This never publishes clips.</p>}
      <label className="flex gap-2 items-start text-sm text-ink mt-4"><input type="checkbox" className="mt-0.5 accent-sky-400" checked={!!settings.autopublish} disabled={!settings.enabled} onChange={(event) => draft({ autopublish: event.target.checked })} />Automatically publish new clips through Upload-Post</label>
      {settings.enabled && !settings.social_configured && <p className="text-xs text-muted ml-6 mt-1">Add an Upload-Post API key and profile in Settings to enable auto-publishing.</p>}
      {settings.autopublish && <div className="ml-6 mt-3 space-y-3">
        <p className="text-xs text-muted">After a new video finishes clipping, schedule one clip per day starting at the next selected hour. You can cancel queued posts in Schedule. This uses your connected profile and may incur separate provider fees.</p>
        <div className="flex flex-wrap gap-2">{platforms.map((name) => <label key={name} className="text-xs border border-rule rounded-full px-3 py-2 capitalize"><input type="checkbox" className="mr-2 accent-sky-400" checked={(settings.publish_platforms || []).includes(name)} onChange={() => draft({ publish_platforms: (settings.publish_platforms || []).includes(name) ? settings.publish_platforms.filter((item) => item !== name) : [...(settings.publish_platforms || []), name] })} />{name}</label>)}</div>
        <div className="grid sm:grid-cols-2 gap-3"><label className="text-xs text-muted">Time zone<input className="input-field mt-1" value={settings.publish_timezone || 'UTC'} onChange={(event) => draft({ publish_timezone: event.target.value })} placeholder="Asia/Kolkata" /></label>
          <label className="text-xs text-muted">Daily publish hour<input className="input-field mt-1" type="time" value={`${String(settings.publish_hour ?? 10).padStart(2, '0')}:00`} onChange={(event) => draft({ publish_hour: Number(event.target.value.split(':')[0]) })} /></label></div>
      </div>}
      <div className="flex flex-wrap items-center gap-2 mt-5"><button className="btn-primary py-2 px-4 text-sm" disabled={busy} onClick={() => save(settings)}>Save monitor settings</button>
        <button className="btn-quiet py-2 px-3 text-sm" disabled={busy || !settings.channel_id} onClick={refresh}><RefreshCw size={14} /> Check feed now</button>
        {settings.checked && <span className="text-xs text-muted">Last checked {new Date(settings.checked * 1000).toLocaleString()}</span>}
      </div>
      {(error || message) && <p role="status" className={`text-xs mt-3 ${error ? 'text-warn' : 'text-muted'}`}>{error || message}</p>}
    </section>
    <section className="card p-5 sm:p-6"><div className="flex justify-between items-center gap-3 mb-4"><h2 className="text-base font-medium text-ink">Recent uploads</h2><span className="readout">{videos.length} videos</span></div>
      {!settings.channel_id ? <p className="text-sm text-muted">Add a channel ID to view recent uploads.</p> : videos.length === 0 ? <p className="text-sm text-muted">No feed entries loaded yet. Choose Check feed now.</p> : <div className="divide-y divide-rule">{videos.map((video) => <article key={video.video_id} className="py-3 flex flex-wrap items-center justify-between gap-3">
        <div className="min-w-0"><a href={video.url} target="_blank" rel="noreferrer" className="text-sm text-ink hover:underline">{video.title}</a>
          <p className="text-xs text-muted mt-1">{video.published ? new Date(video.published).toLocaleString() : ''} · {video.status}{video.error ? ` · ${video.error}` : ''}</p></div>
        <div className="flex items-center gap-2">{video.job_id && video.status === 'completed' && onOpenProject && <button className="btn-quiet py-1.5 px-3 text-xs" onClick={() => onOpenProject(video.job_id)}>Open clips</button>}
          {['available', 'failed'].includes(video.status) && <button className="btn-quiet py-1.5 px-3 text-xs" disabled={!!running || !settings.rights_ack} onClick={() => run(video.video_id)}>{running === video.video_id ? <Loader2 size={13} className="animate-spin" /> : <Play size={13} />} Clip now</button>}
          {video.status === 'completed' && <CheckCircle2 size={15} className="text-ok" />}
          {['queued', 'processing', 'submitting'].includes(video.status) && <span className="badge-brass inline-flex gap-1 items-center"><Activity size={12} /> {video.status}</span>}
        </div>
      </article>)}</div>}
      <p className="text-[11px] text-muted mt-4 flex gap-1.5"><AlertCircle size={13} className="shrink-0" />Automatic monitoring may download and process videos on this computer. Publishing happens only when you separately enable auto-publish or add a post in Schedule.</p>
    </section>
  </div>;
}
