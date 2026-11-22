import { useEffect, useState } from 'react';
import { CheckCircle2, Cpu, KeyRound, RefreshCw, Save } from 'lucide-react';
import { getApiUrl } from '../config';
import { useAuth } from '../contexts/AuthContext';

const initial = { mode: 'local', base_url: 'http://host.docker.internal:11434/v1', model: 'gemma3:4b' };

export default function ModelSettings() {
  const { refreshProductModel } = useAuth();
  const [value, setValue] = useState(initial);
  const [secret, setSecret] = useState('');
  const [saved, setSaved] = useState(false);
  const [notice, setNotice] = useState('');
  const [busy, setBusy] = useState(false);

  const load = async () => {
    const response = await fetch(getApiUrl('/api/product/model'));
    if (!response.ok) throw new Error('Could not load model settings.');
    setValue(await response.json());
  };
  useEffect(() => { load().catch((error) => setNotice(error.message)); }, []);

  const save = async () => {
    setBusy(true); setNotice(''); setSaved(false);
    try {
      const response = await fetch(getApiUrl('/api/product/model'), {
        method: 'PUT', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ ...value, api_key: secret || ((value.mode === 'gemini' || value.mode === 'byok') && value.has_api_key ? undefined : null) }),
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || 'Could not save model settings.');
      setValue(data); setSecret(''); setSaved(true);
      setNotice(data.scope === 'new_jobs' ? 'Saved. New jobs will use this provider.' : 'Saved.');
      await refreshProductModel();
    } catch (error) { setNotice(error.message); }
    finally { setBusy(false); }
  };

  const check = async () => {
    setBusy(true); setNotice('Checking model list…');
    try {
      const response = await fetch(getApiUrl('/api/product/model/check'), { method: 'POST' });
      const data = await response.json();
      setNotice(data.message || 'Model check finished.');
      await refreshProductModel();
    } catch { setNotice('Could not reach the model settings service.'); }
    finally { setBusy(false); }
  };

  return <section className="card p-5 sm:p-6 mb-6">
    <div className="flex items-start gap-3 mb-5">
      <div className="w-9 h-9 rounded-input bg-paper3 flex items-center justify-center"><Cpu size={17} className="text-brass" /></div>
      <div><h2 className="text-base font-medium text-ink">Choose your clip model</h2>
        <p className="text-xs text-muted mt-1">Local Gemma is free after download. Gemini and compatible BYOK providers use your API key and may charge per request.</p></div>
    </div>
    <div className="grid sm:grid-cols-2 gap-3 mb-4">
      <label className={`rounded-input border p-3 cursor-pointer ${value.mode === 'local' ? 'border-brass bg-paper3' : 'border-rule'}`}>
        <input type="radio" name="model-mode" className="mr-2 accent-orange-400" checked={value.mode === 'local'} onChange={() => setValue({ ...value, mode: 'local', base_url: initial.base_url, model: 'gemma3:4b' })} />
        <strong className="text-sm text-ink">Local Gemma</strong><span className="block text-xs text-muted mt-1 ml-6">No per-request API bill. Requires a local model server.</span>
      </label>
      <label className={`rounded-input border p-3 cursor-pointer ${value.mode === 'gemini' ? 'border-brass bg-paper3' : 'border-rule'}`}>
        <input type="radio" name="model-mode" className="mr-2 accent-orange-400" checked={value.mode === 'gemini'} onChange={() => setValue({ ...value, mode: 'gemini', base_url: 'https://generativelanguage.googleapis.com/v1beta/openai', model: 'gemini-3.1-flash-lite' })} />
        <strong className="text-sm text-ink">Gemini API</strong><span className="block text-xs text-muted mt-1 ml-6">Use your AI Studio key for clip detection, including silent-video analysis.</span>
      </label>
      <label className={`rounded-input border p-3 cursor-pointer ${value.mode === 'byok' ? 'border-brass bg-paper3' : 'border-rule'}`}>
        <input type="radio" name="model-mode" className="mr-2 accent-orange-400" checked={value.mode === 'byok'} onChange={() => setValue({ ...value, mode: 'byok', base_url: '', model: '' })} />
        <strong className="text-sm text-ink">Bring your own provider</strong><span className="block text-xs text-muted mt-1 ml-6">Compatible HTTPS endpoint. Provider usage is billed separately.</span>
      </label>
    </div>
    {value.mode === 'local' ? <div className="grid sm:grid-cols-2 gap-3">
      <label className="text-xs text-muted">Local OpenAI-compatible endpoint<input className="input-field mt-1" value={value.base_url} onChange={(event) => setValue({ ...value, base_url: event.target.value })} /></label>
      <label className="text-xs text-muted">Model name<input className="input-field mt-1" value={value.model} onChange={(event) => setValue({ ...value, model: event.target.value })} /></label>
    </div> : value.mode === 'gemini' ? <div className="grid sm:grid-cols-2 gap-3">
      <label className="text-xs text-muted">Gemini model<input className="input-field mt-1" value={value.model} onChange={(event) => setValue({ ...value, model: event.target.value })} placeholder="gemini-3.1-flash-lite" /></label>
      <label className="text-xs text-muted sm:col-span-2"><span className="inline-flex items-center gap-1"><KeyRound size={12} /> Gemini AI Studio API key {value.has_api_key && '(saved; leave blank to keep)'}</span><input type="password" className="input-field mt-1" autoComplete="new-password" value={secret} onChange={(event) => setSecret(event.target.value)} /></label>
    </div> : <div className="grid sm:grid-cols-2 gap-3">
      <label className="text-xs text-muted">Provider HTTPS endpoint<input className="input-field mt-1" value={value.base_url} onChange={(event) => setValue({ ...value, base_url: event.target.value })} placeholder="https://api.provider.example/v1" /></label>
      <label className="text-xs text-muted">Model name<input className="input-field mt-1" value={value.model} onChange={(event) => setValue({ ...value, model: event.target.value })} placeholder="provider-model" /></label>
      <label className="text-xs text-muted sm:col-span-2"><span className="inline-flex items-center gap-1"><KeyRound size={12} /> Provider API key {value.has_api_key && '(saved; leave blank to keep)'}</span><input type="password" className="input-field mt-1" autoComplete="new-password" value={secret} onChange={(event) => setSecret(event.target.value)} /></label>
    </div>}
    <div className="flex items-center gap-2 mt-4">
      <button className="btn-primary py-2 px-4 text-sm" onClick={save} disabled={busy}><Save size={14} /> Save model</button>
      <button className="btn-quiet py-2 px-3 text-sm" onClick={check} disabled={busy}><RefreshCw size={14} /> Check model</button>
      {saved && <CheckCircle2 size={16} className="text-ok" />}
      {notice && <span role="status" className="text-xs text-muted">{notice}</span>}
    </div>
    <p className="mt-3 text-[11px] text-muted">Provider key is stored by the local backend, not in browser storage. It applies to new jobs.</p>
  </section>;
}
