import { useEffect, useState } from 'react';
import { ExternalLink, RefreshCw, Share2 } from 'lucide-react';
import { getApiUrl } from '../config';

export default function SocialSettings() {
  const [busy, setBusy] = useState(false);
  const [postizKey, setPostizKey] = useState('');
  const [postizSaved, setPostizSaved] = useState(false);
  const [postizIntegrations, setPostizIntegrations] = useState([]);
  const [postizMessage, setPostizMessage] = useState('');
  useEffect(() => {
    fetch(getApiUrl('/api/product/postiz')).then((response) => response.json()).then((data) => setPostizSaved(!!data.has_api_key)).catch(() => {});
  }, []);
  const savePostiz = async () => {
    setBusy(true); setPostizMessage('');
    try {
      const response = await fetch(getApiUrl('/api/product/postiz'), { method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ api_key: postizKey || null }) });
      const body = await response.json();
      if (!response.ok) throw new Error(body.detail || 'Could not save the publishing connection.');
      setPostizKey(''); setPostizSaved(true); setPostizMessage('Publishing connection saved on this computer.');
    } catch (error) { setPostizMessage(error.message); }
    finally { setBusy(false); }
  };
  const loadPostizChannels = async () => {
    setBusy(true); setPostizMessage('');
    try {
      const [checkResponse, listResponse] = await Promise.all([
        fetch(getApiUrl('/api/product/postiz/check')),
        fetch(getApiUrl('/api/product/postiz/integrations')),
      ]);
      const check = await checkResponse.json(); const list = await listResponse.json();
      if (!checkResponse.ok) throw new Error(check.detail || 'Publishing connection failed.');
      if (!listResponse.ok) throw new Error(list.detail || 'Could not load connected channels.');
      setPostizIntegrations(list.integrations || []);
      setPostizMessage(`Connected${check.organization ? ` to ${check.organization}` : ''}. ${list.integrations?.length || 0} channel(s) found.`);
    } catch (error) { setPostizMessage(error.message); }
    finally { setBusy(false); }
  };
  return <section className="card p-5 sm:p-6 mt-6">
    <div className="flex items-start gap-3 mb-4"><div className="w-9 h-9 rounded-input bg-paper3 flex items-center justify-center"><Share2 size={17} className="text-brass" /></div>
      <div><h2 className="text-base font-medium text-ink">Social publishing</h2><p className="text-xs text-muted mt-1">Connect your social accounts and manage publishing from Clipn.</p></div></div>
    <div className="rounded-input border border-rule p-4 mb-5">
      <p className="text-sm text-ink mb-1">Clipn social scheduler</p>
      <p className="text-xs text-muted leading-relaxed mb-3">Open Clipn’s social scheduler, connect your channels, and manage your publishing calendar. Some platforms require your own developer app credentials and approval.</p>
      <a href="http://localhost:4007/auth" target="_blank" rel="noreferrer" className="btn-primary inline-flex py-2 px-4 text-sm">Connect social channels <ExternalLink size={14} /></a>
      <p className="text-[11px] text-muted mt-3">The scheduler keeps its own database and media library. Social networks may still charge fees or require app approval.</p>
    </div>
    <a href="http://localhost:4007/settings" target="_blank" rel="noreferrer" className="btn-quiet inline-flex mb-4">Publishing settings</a>
    <div className="rounded-input border border-rule p-4 mb-5">
      <p className="text-sm text-ink mb-1">Connect the scheduler to Clipn</p>
      <p className="text-xs text-muted leading-relaxed mb-3">Create an API key under Settings → Developers, then save it here to check the connection and view connected channels.</p>
      <label className="block text-xs text-muted">Publishing API key {postizSaved && '(saved privately; leave blank to keep)'}<input type="password" autoComplete="new-password" className="input-field mt-1" value={postizKey} onChange={(event) => setPostizKey(event.target.value)} /></label>
      <div className="flex flex-wrap items-center gap-2 mt-3"><button className="btn-quiet py-2 px-3 text-sm" onClick={savePostiz} disabled={busy || (!postizKey && !postizSaved)}>Save key</button><button className="btn-quiet py-2 px-3 text-sm" onClick={loadPostizChannels} disabled={busy || !postizSaved}><RefreshCw size={14} /> Check channels</button>{postizMessage && <span role="status" className="text-xs text-muted">{postizMessage}</span>}</div>
      {!!postizIntegrations.length && <ul className="mt-3 grid sm:grid-cols-2 gap-2 text-xs text-muted">{postizIntegrations.map((item) => <li key={item.id}>{item.name} · {item.platform}{item.disabled ? ' · disabled' : ''}</li>)}</ul>}
    </div>
  </section>;
}
