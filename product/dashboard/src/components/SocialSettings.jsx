import { useEffect, useState } from 'react';
import { CheckCircle2, ExternalLink, RefreshCw, Share2 } from 'lucide-react';
import { getApiUrl } from '../config';

export default function SocialSettings() {
  const [profile, setProfile] = useState('');
  const [key, setKey] = useState('');
  const [savedKey, setSavedKey] = useState(false);
  const [profiles, setProfiles] = useState([]);
  const [message, setMessage] = useState('');
  const [busy, setBusy] = useState(false);
  const [postizKey, setPostizKey] = useState('');
  const [postizSaved, setPostizSaved] = useState(false);
  const [postizIntegrations, setPostizIntegrations] = useState([]);
  const [postizMessage, setPostizMessage] = useState('');
  useEffect(() => {
    fetch(getApiUrl('/api/product/social')).then((response) => response.json()).then((data) => {
      setProfile(data.profile || ''); setSavedKey(!!data.has_api_key);
    }).catch(() => {});
    fetch(getApiUrl('/api/product/postiz')).then((response) => response.json()).then((data) => setPostizSaved(!!data.has_api_key)).catch(() => {});
  }, []);
  const savePostiz = async () => {
    setBusy(true); setPostizMessage('');
    try {
      const response = await fetch(getApiUrl('/api/product/postiz'), { method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ api_key: postizKey || null }) });
      const body = await response.json();
      if (!response.ok) throw new Error(body.detail || 'Could not save the Postiz key.');
      setPostizKey(''); setPostizSaved(true); setPostizMessage('Postiz key saved on this computer.');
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
      if (!checkResponse.ok) throw new Error(check.detail || 'Postiz connection failed.');
      if (!listResponse.ok) throw new Error(list.detail || 'Could not load Postiz channels.');
      setPostizIntegrations(list.integrations || []);
      setPostizMessage(`Connected${check.organization ? ` to ${check.organization}` : ''}. ${list.integrations?.length || 0} channel(s) found.`);
    } catch (error) { setPostizMessage(error.message); }
    finally { setBusy(false); }
  };
  const save = async () => {
    setBusy(true); setMessage('');
    try {
      const response = await fetch(getApiUrl('/api/product/social'), { method: 'PUT', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ api_key: key || null, profile }) });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || 'Could not save posting credentials.');
      setProfile(data.profile || ''); setKey(''); setSavedKey(true); setMessage(data.configured ? 'Posting profile saved locally.' : 'API key saved. Load profiles and choose one to finish setup.');
    } catch (error) { setMessage(error.message); }
    finally { setBusy(false); }
  };
  const loadProfiles = async () => {
    setBusy(true); setMessage('');
    try {
      const response = await fetch(getApiUrl('/api/product/social/profiles'));
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || 'Could not load connected profiles.');
      setProfiles(data.profiles || []);
      if (!profile && data.profiles?.length) setProfile(data.profiles[0].username);
      setMessage(data.profiles?.length ? 'Choose a profile, then save.' : 'No profiles found. Connect a social account in Upload-Post first.');
    } catch (error) { setMessage(error.message); }
    finally { setBusy(false); }
  };
  return <section className="card p-5 sm:p-6 mt-6">
    <div className="flex items-start gap-3 mb-4"><div className="w-9 h-9 rounded-input bg-paper3 flex items-center justify-center"><Share2 size={17} className="text-brass" /></div>
      <div><h2 className="text-base font-medium text-ink">Social publishing</h2><p className="text-xs text-muted mt-1">Postiz is included as a separate self-hosted scheduler. Connect accounts and manage its calendar there.</p></div></div>
    <div className="rounded-input border border-rule p-4 mb-5">
      <p className="text-sm text-ink mb-1">Postiz social scheduler</p>
      <p className="text-xs text-muted leading-relaxed mb-3">Start the ClipFoundry Compose stack, open Postiz, create your local account, and connect social channels. Some platforms require your own developer app credentials and approval.</p>
      <a href="http://localhost:4007" target="_blank" rel="noreferrer" className="btn-primary inline-flex py-2 px-4 text-sm">Open Postiz <ExternalLink size={14} /></a>
      <p className="text-[11px] text-muted mt-3">Postiz is AGPL-3.0 and keeps its own database and media library. Social networks may still charge fees or require app approval.</p>
    </div>
    <div className="rounded-input border border-rule p-4 mb-5">
      <p className="text-sm text-ink mb-1">Connect Postiz to ClipFoundry</p>
      <p className="text-xs text-muted leading-relaxed mb-3">In Postiz, create an API key under Settings → Developers. Save it here to check the connection and view connected channels.</p>
      <label className="block text-xs text-muted">Postiz API key {postizSaved && '(saved privately; leave blank to keep)'}<input type="password" autoComplete="new-password" className="input-field mt-1" value={postizKey} onChange={(event) => setPostizKey(event.target.value)} /></label>
      <div className="flex flex-wrap items-center gap-2 mt-3"><button className="btn-quiet py-2 px-3 text-sm" onClick={savePostiz} disabled={busy || (!postizKey && !postizSaved)}>Save key</button><button className="btn-quiet py-2 px-3 text-sm" onClick={loadPostizChannels} disabled={busy || !postizSaved}><RefreshCw size={14} /> Check channels</button>{postizMessage && <span role="status" className="text-xs text-muted">{postizMessage}</span>}</div>
      {!!postizIntegrations.length && <ul className="mt-3 grid sm:grid-cols-2 gap-2 text-xs text-muted">{postizIntegrations.map((item) => <li key={item.id}>{item.name} · {item.platform}{item.disabled ? ' · disabled' : ''}</li>)}</ul>}
    </div>
    <p className="text-xs text-muted mb-3">Optional Upload-Post connection remains available for the existing ClipFoundry post-now and analytics routes.</p>
    <p className="text-xs text-muted leading-relaxed mb-4">In Upload-Post, connect your social accounts to a profile, then create an API key. Load profiles here and choose where clips should publish.</p>
    <div className="flex flex-wrap gap-3 text-xs mb-4"><a href="https://app.upload-post.com/manage-users" target="_blank" rel="noreferrer" className="text-brass hover:underline inline-flex items-center gap-1">Manage profiles <ExternalLink size={12} /></a><a href="https://app.upload-post.com/api-keys" target="_blank" rel="noreferrer" className="text-brass hover:underline inline-flex items-center gap-1">API keys <ExternalLink size={12} /></a></div>
    <div className="grid sm:grid-cols-2 gap-3">
      <label className="text-xs text-muted sm:col-span-2">Upload-Post API key {savedKey && '(saved privately; leave blank to keep)'}<input type="password" autoComplete="new-password" className="input-field mt-1" value={key} onChange={(event) => setKey(event.target.value)} /></label>
      <label className="text-xs text-muted">Publishing profile<select className="input-field mt-1" value={profile} onChange={(event) => setProfile(event.target.value)} disabled={!profiles.length}>
        <option value="">{profiles.length ? 'Choose a profile' : (savedKey ? 'Load profiles first' : 'Save your API key first')}</option>
        {profiles.map((item) => <option key={item.username} value={item.username}>{item.display_name ? `${item.display_name} · ` : ''}{item.username} — {(item.connected_platforms || []).join(', ') || 'no connected accounts'}{item.reauth_required ? ' · reconnect needed' : ''}</option>)}
      </select></label>
      <button className="btn-quiet py-2 px-3 text-sm self-end" onClick={loadProfiles} disabled={busy || (!savedKey && !key)}><RefreshCw size={14} /> Load profiles</button>
    </div>
    <div className="flex items-center gap-2 mt-4"><button className="btn-quiet py-2 px-4 text-sm" onClick={save} disabled={busy || (!key && !savedKey)}>Save posting setup</button>{savedKey && profile && <CheckCircle2 size={15} className="text-ok" />}{message && <span role="status" className="text-xs text-muted">{message}</span>}</div>
    <p className="text-[11px] text-muted mt-3">The local backend stores the API key privately and sends it to Upload-Post only for profile lookup or when a scheduled post is due.</p>
  </section>;
}
