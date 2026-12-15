import { useCallback, useEffect, useState } from 'react';
import { CheckCircle2, Copy, CreditCard, ExternalLink, Plus, RefreshCw, Save, ShieldCheck, Trash2 } from 'lucide-react';
import { API_BASE_URL, getApiUrl } from '../config';

const EMPTY_PRODUCT = { product_id: '', name: '', kind: 'subscription', price_label: '', description: '' };

export default function DodoSettingsCard({ onSaved, onOpenBilling, compact = false }) {
  const [config, setConfig] = useState({
    configured: false,
    has_api_key: false,
    key_looks_test: false,
    has_webhook_secret: false,
    return_url: 'http://localhost:5176/?dodo_return=1',
    default_customer_email: '',
    default_customer_name: '',
    custom_products: [],
    webhook_path: '/api/product/payments/dodo/webhook',
  });
  const [apiKey, setApiKey] = useState('');
  const [webhookSecret, setWebhookSecret] = useState('');
  const [clearApiKey, setClearApiKey] = useState(false);
  const [clearWebhookSecret, setClearWebhookSecret] = useState(false);
  const [draftProduct, setDraftProduct] = useState(EMPTY_PRODUCT);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState('');
  const [error, setError] = useState('');
  const [copiedWebhook, setCopiedWebhook] = useState(false);

  const load = useCallback(async () => {
    try {
      const response = await fetch(getApiUrl('/api/product/payments/dodo/config'));
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || 'Could not load Dodo Payments test settings.');
      setConfig(data);
    } catch (e) {
      setError(e.message);
    }
  }, []);

  useEffect(() => { load(); }, [load]);

  const save = async () => {
    setBusy(true);
    setMessage('');
    setError('');
    try {
      if (apiKey.trim().toLowerCase().startsWith('dodo_live_')) {
        throw new Error('Live Dodo API keys are blocked. Enter a Test Mode key (dodo_test_...) only.');
      }
      const payload = {
        environment: 'test_mode',
        api_key: clearApiKey ? '' : (apiKey.trim() ? apiKey.trim() : null),
        webhook_secret: clearWebhookSecret ? '' : (webhookSecret.trim() ? webhookSecret.trim() : null),
        return_url: config.return_url || '',
        default_customer_email: config.default_customer_email || '',
        default_customer_name: config.default_customer_name || '',
        custom_products: config.custom_products || [],
      };
      const response = await fetch(getApiUrl('/api/product/payments/dodo/config'), {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload),
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || 'Could not save Dodo test settings.');
      setConfig(data);
      setApiKey('');
      setWebhookSecret('');
      setClearApiKey(false);
      setClearWebhookSecret(false);
      setMessage('Dodo Payments test configuration saved privately on this backend.');
      onSaved?.(data);
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  };

  const checkConnection = async () => {
    setBusy(true);
    setMessage('Testing connection to test.dodopayments.com…');
    setError('');
    try {
      const response = await fetch(getApiUrl('/api/product/payments/dodo/check'), { method: 'POST' });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || 'Could not verify Dodo Payments test API.');
      if (!data.ok) {
        setMessage('');
        setError(data.message || 'Test API check did not succeed.');
      } else {
        setMessage(data.message || 'Connected to Dodo Payments Test API.');
      }
    } catch (e) {
      setMessage('');
      setError(e.message);
    } finally {
      setBusy(false);
    }
  };

  const addCustomProduct = () => {
    setError('');
    const productId = draftProduct.product_id.trim();
    const name = draftProduct.name.trim();
    if (!/^[A-Za-z0-9_-]{3,128}$/.test(productId)) {
      setError('Enter a valid Dodo test product ID (e.g. pdt_...).');
      return;
    }
    if (!name) {
      setError('Enter a display name for the test product.');
      return;
    }
    const existing = config.custom_products || [];
    if (existing.some((p) => p.product_id === productId)) {
      setError('That product ID is already pinned.');
      return;
    }
    setConfig((prev) => ({
      ...prev,
      custom_products: [
        ...existing,
        {
          product_id: productId,
          name,
          kind: draftProduct.kind === 'one_time' ? 'one_time' : 'subscription',
          price_label: draftProduct.price_label.trim(),
          description: draftProduct.description.trim(),
        },
      ],
    }));
    setDraftProduct(EMPTY_PRODUCT);
  };

  const removeCustomProduct = (productId) => {
    setConfig((prev) => ({
      ...prev,
      custom_products: (prev.custom_products || []).filter((p) => p.product_id !== productId),
    }));
  };

  const webhookBase = API_BASE_URL || (typeof window !== 'undefined' ? window.location.origin : 'http://localhost:8001');
  const webhookUrl = `${webhookBase.replace(/\/$/, '')}${config.webhook_path || '/api/product/payments/dodo/webhook'}`;

  const copyWebhook = async () => {
    try {
      await navigator.clipboard.writeText(webhookUrl);
      setCopiedWebhook(true);
      setTimeout(() => setCopiedWebhook(false), 1800);
    } catch (_) { /* ignore clipboard failure */ }
  };

  return (
    <section className={`card p-5 sm:p-6 ${compact ? '' : 'mt-6'}`}>
      <div className="flex flex-wrap items-start justify-between gap-3 mb-4">
        <div className="flex items-start gap-3">
          <div className="w-9 h-9 rounded-input bg-paper3 flex items-center justify-center shrink-0">
            <CreditCard size={17} className="text-brass" />
          </div>
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <h2 className="text-base font-medium text-ink">Dodo Payments</h2>
              <span className="badge-warn">Test mode only</span>
            </div>
            <p className="text-xs text-muted mt-1">
              Locked strictly to <span className="font-mono">test.dodopayments.com</span>. Live keys and live charges are disabled.
            </p>
          </div>
        </div>
        {onOpenBilling && (
          <button onClick={onOpenBilling} className="btn-quiet py-1.5 px-3 text-xs">
            Open billing tab
          </button>
        )}
      </div>

      <div className="grid sm:grid-cols-2 gap-3">
        <div className="sm:col-span-2">
          <label className="block text-xs text-muted">
            Dodo Test API Key {config.has_api_key && !clearApiKey && '(saved privately; leave blank to keep)'}
            <input
              type="password"
              autoComplete="new-password"
              className="input-field mt-1"
              placeholder="dodo_test_..."
              value={apiKey}
              disabled={clearApiKey}
              onChange={(e) => setApiKey(e.target.value)}
            />
          </label>
          {config.has_api_key && (
            <label className="inline-flex items-center gap-1.5 mt-1.5 text-[11px] text-muted cursor-pointer">
              <input
                type="checkbox"
                checked={clearApiKey}
                onChange={(e) => { setClearApiKey(e.target.checked); if (e.target.checked) setApiKey(''); }}
              />
              Clear saved test API key on save
            </label>
          )}
        </div>

        <div className="sm:col-span-2">
          <label className="block text-xs text-muted">
            Webhook Signing Secret {config.has_webhook_secret && !clearWebhookSecret && '(saved privately; leave blank to keep)'}
            <input
              type="password"
              autoComplete="new-password"
              className="input-field mt-1"
              placeholder="whsec_..."
              value={webhookSecret}
              disabled={clearWebhookSecret}
              onChange={(e) => setWebhookSecret(e.target.value)}
            />
          </label>
          {config.has_webhook_secret && (
            <label className="inline-flex items-center gap-1.5 mt-1.5 text-[11px] text-muted cursor-pointer">
              <input
                type="checkbox"
                checked={clearWebhookSecret}
                onChange={(e) => { setClearWebhookSecret(e.target.checked); if (e.target.checked) setWebhookSecret(''); }}
              />
              Clear saved webhook secret on save
            </label>
          )}
        </div>

        <label className="text-xs text-muted">
          Default test customer email (optional)
          <input
            type="email"
            className="input-field mt-1"
            placeholder="creator@example.com"
            value={config.default_customer_email || ''}
            onChange={(e) => setConfig((prev) => ({ ...prev, default_customer_email: e.target.value }))}
          />
        </label>

        <label className="text-xs text-muted">
          Default test customer name (optional)
          <input
            type="text"
            className="input-field mt-1"
            placeholder="Test Creator"
            value={config.default_customer_name || ''}
            onChange={(e) => setConfig((prev) => ({ ...prev, default_customer_name: e.target.value }))}
          />
        </label>

        <label className="text-xs text-muted sm:col-span-2">
          Checkout return URL
          <input
            type="url"
            className="input-field mt-1"
            placeholder="http://localhost:5176/?dodo_return=1"
            value={config.return_url || ''}
            onChange={(e) => setConfig((prev) => ({ ...prev, return_url: e.target.value }))}
          />
        </label>
      </div>

      <div className="mt-4 rounded-input border border-rule p-3.5">
        <div className="flex items-center justify-between gap-2 mb-2">
          <span className="text-xs font-medium text-ink">Pinned test products (optional)</span>
          <span className="readout">Merged with live Dodo test products</span>
        </div>
        {(config.custom_products || []).length > 0 && (
          <ul className="divide-y divide-rule mb-3">
            {config.custom_products.map((p) => (
              <li key={p.product_id} className="py-2 flex items-center justify-between gap-2 text-xs">
                <div className="min-w-0">
                  <span className="text-ink font-medium">{p.name}</span>{' '}
                  <span className="font-mono text-muted">({p.product_id})</span>{' '}
                  <span className="readout">· {p.kind === 'one_time' ? 'one-time' : 'subscription'}{p.price_label ? ` · ${p.price_label}` : ''}</span>
                </div>
                <button
                  type="button"
                  onClick={() => removeCustomProduct(p.product_id)}
                  className="text-muted hover:text-danger p-1 shrink-0"
                  aria-label={`Remove ${p.name}`}
                >
                  <Trash2 size={14} />
                </button>
              </li>
            ))}
          </ul>
        )}
        <div className="grid sm:grid-cols-4 gap-2">
          <input
            type="text"
            className="input-field text-xs py-2"
            placeholder="pdt_..."
            value={draftProduct.product_id}
            onChange={(e) => setDraftProduct((d) => ({ ...d, product_id: e.target.value }))}
          />
          <input
            type="text"
            className="input-field text-xs py-2"
            placeholder="Plan name"
            value={draftProduct.name}
            onChange={(e) => setDraftProduct((d) => ({ ...d, name: e.target.value }))}
          />
          <select
            className="input-field text-xs py-2"
            value={draftProduct.kind}
            onChange={(e) => setDraftProduct((d) => ({ ...d, kind: e.target.value }))}
          >
            <option value="subscription">Subscription</option>
            <option value="one_time">One-time</option>
          </select>
          <button type="button" onClick={addCustomProduct} className="btn-quiet py-2 px-3 text-xs">
            <Plus size={14} /> Add product
          </button>
        </div>
      </div>

      <div className="mt-4 rounded-input border border-rule bg-paper/40 p-3 flex flex-wrap items-center justify-between gap-2">
        <div className="min-w-0">
          <div className="text-xs text-ink flex items-center gap-1.5">
            <ShieldCheck size={14} className="text-brass shrink-0" />
            <span>Webhook endpoint (Standard Webhooks verified)</span>
          </div>
          <div className="font-mono text-[11px] text-muted truncate mt-0.5">{webhookUrl}</div>
        </div>
        <button type="button" onClick={copyWebhook} className="btn-quiet py-1.5 px-3 text-xs shrink-0">
          {copiedWebhook ? <><CheckCircle2 size={13} className="text-ok" /> Copied</> : <><Copy size={13} /> Copy URL</>}
        </button>
      </div>

      <div className="flex flex-wrap items-center gap-2 mt-4">
        <button type="button" className="btn-primary py-2 px-4 text-sm" onClick={save} disabled={busy}>
          <Save size={14} /> Save test settings
        </button>
        <button type="button" className="btn-quiet py-2 px-3 text-sm" onClick={checkConnection} disabled={busy}>
          <RefreshCw size={14} /> Check test connection
        </button>
        <a
          href="https://test.dodopayments.com"
          target="_blank"
          rel="noopener noreferrer"
          className="text-xs text-muted hover:text-ink inline-flex items-center gap-1 ml-auto"
        >
          Dodo Test Dashboard <ExternalLink size={12} />
        </a>
      </div>

      {(error || message) && (
        <p role="status" className={`text-xs mt-3 ${error ? 'text-danger' : 'text-muted'}`}>
          {error || message}
        </p>
      )}
    </section>
  );
}
