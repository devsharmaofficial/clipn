import { useCallback, useEffect, useRef, useState } from 'react';
import {
  AlertCircle,
  ArrowRight,
  Check,
  CheckCircle2,
  ChevronDown,
  CreditCard,
  ExternalLink,
  Loader2,
  RefreshCw,
  ShieldCheck,
  Sparkles,
  Webhook,
  XCircle,
} from 'lucide-react';
import { getApiUrl } from '../config';
import DodoSettingsCard from './DodoSettingsCard';

const ZERO_DECIMAL_CURRENCIES = new Set([
  'BIF', 'CLP', 'DJF', 'GNF', 'JPY', 'KMF', 'KRW', 'MGA',
  'PYG', 'RWF', 'UGX', 'VND', 'VUV', 'XAF', 'XOF', 'XPF',
]);
const THREE_DECIMAL_CURRENCIES = new Set(['BHD', 'IQD', 'JOD', 'KWD', 'LYD', 'OMR', 'TND']);

function formatMinorMoney(amount, currency) {
  if (amount == null || !Number.isFinite(Number(amount))) return '';
  const code = (currency || 'USD').toUpperCase();
  const decimals = ZERO_DECIMAL_CURRENCIES.has(code) ? 0 : THREE_DECIMAL_CURRENCIES.has(code) ? 3 : 2;
  const major = Number(amount) / (10 ** decimals);
  try {
    return new Intl.NumberFormat('en-US', {
      style: 'currency',
      currency: code,
      minimumFractionDigits: decimals,
      maximumFractionDigits: decimals,
    }).format(major);
  } catch (_) {
    return `${major.toFixed(decimals)} ${code}`;
  }
}

function formatWhen(value) {
  if (!value) return '—';
  const d = typeof value === 'number' ? new Date(value * 1000) : new Date(value);
  if (Number.isNaN(d.getTime())) return String(value);
  return d.toLocaleString();
}

function statusBadgeClass(status) {
  const s = (status || '').toLowerCase();
  if (s === 'succeeded' || s === 'active' || s === 'trialing') return 'badge-ok';
  if (s === 'failed' || s === 'cancelled' || s === 'expired') return 'badge-danger';
  return 'badge-warn';
}

const ULTRA_PERKS = [
  'Priority batch clipping and watermark-free exports',
  'Scheduled social publishing and YouTube autopilot',
  'AI Shorts and YouTube Studio workflow',
  'Dodo Payments test-mode billing & customer portal',
];

export default function DodoBilling({ initialReturn = null, onClearReturn, onStatusChange, onOpenSettings }) {
  const [status, setStatus] = useState(null);
  const [ultraPlan, setUltraPlan] = useState(null);
  const [loading, setLoading] = useState(true);
  const [syncing, setSyncing] = useState(false);
  const [buyingUltra, setBuyingUltra] = useState(false);
  const [banner, setBanner] = useState(null); // { tone: 'ok' | 'warn' | 'danger', text }
  const [portalBusy, setPortalBusy] = useState(false);
  const [cancelConfirm, setCancelConfirm] = useState(false);
  const [cancelBusy, setCancelBusy] = useState(false);
  const [showDeveloper, setShowDeveloper] = useState(false);
  const returnSyncedRef = useRef(false);

  const loadAll = useCallback(async () => {
    try {
      const [statusRes, ultraRes] = await Promise.all([
        fetch(getApiUrl('/api/product/payments/dodo/status')),
        fetch(getApiUrl('/api/product/payments/dodo/ultra-plan')),
      ]);
      const statusData = await statusRes.json();
      const ultraData = await ultraRes.json().catch(() => null);
      if (!statusRes.ok) throw new Error(statusData.detail || 'Could not load Ultra billing status.');
      setStatus(statusData);
      if (ultraRes.ok && ultraData) setUltraPlan(ultraData);
      onStatusChange?.(statusData);
    } catch (e) {
      setBanner({ tone: 'danger', text: e.message });
    } finally {
      setLoading(false);
    }
  }, [onStatusChange]);

  useEffect(() => { loadAll(); }, [loadAll]);

  const syncWithDodo = useCallback(async (extra = {}) => {
    setSyncing(true);
    try {
      const response = await fetch(getApiUrl('/api/product/payments/dodo/sync'), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          session_id: extra.session_id || null,
          payment_id: extra.payment_id || null,
          subscription_id: extra.subscription_id || null,
          include_lists: true,
        }),
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || 'Could not sync with Dodo test API.');
      setStatus(data);
      onStatusChange?.(data);
      return data;
    } finally {
      setSyncing(false);
    }
  }, [onStatusChange]);

  // Verify redirect return parameters server-side against test.dodopayments.com.
  useEffect(() => {
    if (!initialReturn || returnSyncedRef.current || loading) return;
    returnSyncedRef.current = true;
    (async () => {
      try {
        const synced = await syncWithDodo({
          session_id: initialReturn.sessionId,
          payment_id: initialReturn.paymentId,
          subscription_id: initialReturn.subscriptionId,
        });
        const matchedPayment = initialReturn.paymentId
          ? (synced.payments || []).find((p) => p.payment_id === initialReturn.paymentId)
          : (synced.payments || [])[0];
        const matchedSub = initialReturn.subscriptionId
          ? (synced.subscriptions || []).find((s) => s.subscription_id === initialReturn.subscriptionId)
          : synced.active_subscription;
        if (matchedPayment?.status === 'succeeded' || matchedSub?.status === 'active') {
          setBanner({
            tone: 'ok',
            text: `Clipn Ultra activated in Dodo test mode (${matchedSub ? `subscription ${matchedSub.status}` : `payment ${matchedPayment.status}`}).`,
          });
        } else if (matchedPayment?.status === 'failed' || initialReturn.returnStatus === 'failed') {
          setBanner({
            tone: 'danger',
            text: matchedPayment?.error_message || 'Test payment did not succeed.',
          });
        } else {
          setBanner({
            tone: 'warn',
            text: `Returned from Dodo test checkout (status: ${matchedPayment?.status || matchedSub?.status || initialReturn.returnStatus || 'pending'}).`,
          });
        }
      } catch (e) {
        setBanner({ tone: 'warn', text: e.message || 'Could not verify return status with Dodo test API.' });
      } finally {
        onClearReturn?.();
      }
    })();
  }, [initialReturn, loading, syncWithDodo, onClearReturn]);

  const buyUltra = async () => {
    if (buyingUltra) return;
    setBuyingUltra(true);
    setBanner(null);
    try {
      const response = await fetch(getApiUrl('/api/product/payments/dodo/ultra-checkout'), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ source: 'app_ultra_tab' }),
      });
      const data = await response.json().catch(() => ({}));
      if (!response.ok || !data.checkout_url) {
        throw new Error(data.detail || 'Could not create Dodo Payments test checkout session.');
      }
      try {
        sessionStorage.setItem('clipn_dodo_pending_session', data.session_id);
        localStorage.setItem('clipn_dodo_pending_session', data.session_id);
      } catch (_) { /* ignore storage errors */ }
      window.location.href = data.checkout_url;
    } catch (e) {
      setBanner({ tone: 'danger', text: e.message });
      setBuyingUltra(false);
    }
  };

  const openCustomerPortal = async () => {
    setPortalBusy(true);
    setBanner(null);
    try {
      const response = await fetch(getApiUrl('/api/product/payments/dodo/portal'), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ customer_id: status?.customer_id || null }),
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || 'Could not create Dodo test portal session.');
      window.location.href = data.portal_url;
    } catch (e) {
      setBanner({ tone: 'danger', text: e.message });
      setPortalBusy(false);
    }
  };

  const cancelSubscription = async (subscriptionId, atPeriodEnd) => {
    setCancelBusy(true);
    setBanner(null);
    try {
      const response = await fetch(getApiUrl(`/api/product/payments/dodo/subscriptions/${subscriptionId}/cancel`), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ cancel_at_next_billing_date: atPeriodEnd }),
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || 'Could not cancel Ultra subscription.');
      setStatus(data);
      onStatusChange?.(data);
      setCancelConfirm(false);
      setBanner({
        tone: 'ok',
        text: atPeriodEnd
          ? 'Ultra subscription scheduled to cancel at next billing date.'
          : 'Ultra subscription cancelled immediately.',
      });
    } catch (e) {
      setBanner({ tone: 'danger', text: e.message });
    } finally {
      setCancelBusy(false);
    }
  };

  if (loading) {
    return (
      <div className="h-full grid place-items-center p-8">
        <Loader2 className="animate-spin text-brass" size={24} />
      </div>
    );
  }

  const latestSub = status?.latest_subscription || null;
  const isUltraActive = !!status?.has_active_subscription;
  const canCancelSub = latestSub
    && ['active', 'trialing', 'on_hold', 'paused', 'past_due'].includes(latestSub.status)
    && !latestSub.cancel_at_next_billing_date;
  const priceCents = ultraPlan?.price_cents ?? 1900;
  const currency = ultraPlan?.currency ?? 'USD';

  return (
    <div className="h-full overflow-y-auto custom-scrollbar p-4 sm:p-8">
      <div className="max-w-4xl mx-auto space-y-6 animate-fade">
        <header className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <p className="eyebrow mb-1.5">09 · CLIPN ULTRA</p>
            <div className="flex flex-wrap items-center gap-3">
              <span className="h-10 w-10 rounded-xl bg-brass/15 text-brass grid place-items-center shrink-0">
                <Sparkles size={19} />
              </span>
              <h1 className="font-display lowercase text-2xl text-ink">Ultra Plan</h1>
              <span className="badge-warn">Dodo test mode</span>
            </div>
            <p className="text-sm text-muted mt-2 max-w-2xl">
              Upgrade to Clipn Ultra via Dodo Payments test gateway (<span className="font-mono">test.dodopayments.com</span>). No real cards or charges are processed.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            {status?.configured && (
              <button
                type="button"
                onClick={() => syncWithDodo().catch((e) => setBanner({ tone: 'danger', text: e.message }))}
                disabled={syncing}
                className="btn-quiet py-2 px-3 text-xs"
              >
                {syncing ? <Loader2 size={14} className="animate-spin" /> : <RefreshCw size={14} />}
                Refresh status
              </button>
            )}
          </div>
        </header>

        {banner && (
          <div
            role="status"
            className={`rounded-card border px-4 py-3 text-sm flex items-start gap-2.5 ${
              banner.tone === 'ok'
                ? 'border-ok/40 bg-ok/5 text-ink'
                : banner.tone === 'danger'
                  ? 'border-danger/40 bg-danger/5 text-ink'
                  : 'border-warn/40 bg-warn/5 text-ink'
            }`}
          >
            {banner.tone === 'ok' ? (
              <CheckCircle2 size={16} className="text-ok shrink-0 mt-0.5" />
            ) : banner.tone === 'danger' ? (
              <XCircle size={16} className="text-danger shrink-0 mt-0.5" />
            ) : (
              <AlertCircle size={16} className="text-warn shrink-0 mt-0.5" />
            )}
            <span className="flex-1">{banner.text}</span>
          </div>
        )}

        {!status?.configured && (
          <div className="rounded-card border border-warn/40 bg-warn/5 p-4 text-sm flex flex-wrap items-center justify-between gap-3">
            <div className="text-ink2">
              <strong className="text-ink">Dodo Test API key not set yet.</strong> Add <span className="font-mono text-xs">DODO_PAYMENTS_API_KEY</span> to <span className="font-mono text-xs">.env</span> (or save it in Settings) to enable redirects to Dodo’s test payment gateway.
            </div>
            {onOpenSettings && (
              <button type="button" onClick={onOpenSettings} className="btn-quiet py-1.5 px-3 text-xs shrink-0">
                Open Settings
              </button>
            )}
          </div>
        )}

        {isUltraActive && latestSub ? (
          <section className="card p-6 border-brass space-y-5">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <div className="flex flex-wrap items-center gap-2 mb-1">
                  <h2 className="font-display text-xl text-ink lowercase">{latestSub.product_name || 'Clipn Ultra'}</h2>
                  <span className="badge-ok">Ultra active</span>
                  {latestSub.cancel_at_next_billing_date && (
                    <span className="badge-warn">cancels at next billing date</span>
                  )}
                </div>
                <p className="text-xs text-muted">
                  Verified with Dodo Payments test mode · {formatMinorMoney(latestSub.recurring_pre_tax_amount ?? priceCents, latestSub.currency || currency)} / {(latestSub.interval || 'month').toLowerCase()}
                </p>
              </div>
              <div className="flex flex-wrap gap-2">
                {status?.customer_id && (
                  <button
                    type="button"
                    onClick={openCustomerPortal}
                    disabled={portalBusy}
                    className="btn-ghost py-2 px-4 text-xs"
                  >
                    {portalBusy ? <Loader2 size={14} className="animate-spin" /> : <ExternalLink size={14} />}
                    Manage billing
                  </button>
                )}
                {canCancelSub && !cancelConfirm && (
                  <button
                    type="button"
                    onClick={() => setCancelConfirm(true)}
                    className="btn-danger py-2 px-4 text-xs"
                  >
                    Cancel Ultra
                  </button>
                )}
              </div>
            </div>

            <div className="grid sm:grid-cols-3 gap-3 text-xs">
              <div className="rounded-input border border-rule p-3">
                <div className="readout mb-1">Subscription ID</div>
                <div className="font-mono text-ink truncate">{latestSub.subscription_id}</div>
              </div>
              <div className="rounded-input border border-rule p-3">
                <div className="readout mb-1">Status</div>
                <div className="text-ink capitalize">{latestSub.status}</div>
              </div>
              <div className="rounded-input border border-rule p-3">
                <div className="readout mb-1">Next billing</div>
                <div className="text-ink">{formatWhen(latestSub.next_billing_date)}</div>
              </div>
            </div>

            {cancelConfirm && (
              <div className="rounded-input border border-danger/30 bg-danger/5 p-3.5 flex flex-wrap items-center justify-between gap-3 text-xs">
                <span className="text-ink">Cancel your Ultra test subscription?</span>
                <div className="flex flex-wrap gap-2">
                  <button
                    type="button"
                    disabled={cancelBusy}
                    onClick={() => cancelSubscription(latestSub.subscription_id, true)}
                    className="btn-quiet py-1.5 px-3 text-xs"
                  >
                    At period end
                  </button>
                  <button
                    type="button"
                    disabled={cancelBusy}
                    onClick={() => cancelSubscription(latestSub.subscription_id, false)}
                    className="btn-danger py-1.5 px-3 text-xs"
                  >
                    Cancel immediately
                  </button>
                  <button
                    type="button"
                    disabled={cancelBusy}
                    onClick={() => setCancelConfirm(false)}
                    className="btn-ghost py-1.5 px-3 text-xs"
                  >
                    Keep Ultra
                  </button>
                </div>
              </div>
            )}
          </section>
        ) : (
          <div className="grid md:grid-cols-2 gap-5">
            <section className="card p-6 flex flex-col">
              <div className="flex items-center justify-between gap-2 mb-2">
                <h2 className="font-display text-xl text-ink lowercase">Free</h2>
                <span className="readout">Current workspace</span>
              </div>
              <div className="flex items-baseline gap-1.5 mb-3">
                <span className="font-display text-3xl text-ink">$0</span>
                <span className="readout">/month</span>
              </div>
              <p className="text-xs text-muted mb-5">Run locally with your own Gemma model or compatible API key.</p>
              <ul className="space-y-2 text-sm text-ink2 flex-1 mb-6">
                <li className="flex items-start gap-2"><Check size={15} className="text-ok shrink-0 mt-0.5" /> <span>Local clipping &amp; vertical reframing</span></li>
                <li className="flex items-start gap-2"><Check size={15} className="text-ok shrink-0 mt-0.5" /> <span>Captions, hooks &amp; clip editor</span></li>
                <li className="flex items-start gap-2"><Check size={15} className="text-ok shrink-0 mt-0.5" /> <span>Local project library</span></li>
              </ul>
              <span className="btn-quiet w-full py-2.5 text-xs justify-center cursor-default">Included locally</span>
            </section>

            <section className="card p-6 border-brass flex flex-col">
              <div className="flex items-center justify-between gap-2 mb-2">
                <h2 className="font-display text-xl text-ink lowercase">Ultra</h2>
                <span className="badge-brass">Test gateway</span>
              </div>
              <div className="flex items-baseline gap-1.5 mb-3">
                <span className="font-display text-3xl text-ink">{formatMinorMoney(priceCents, currency)}</span>
                <span className="readout">/month</span>
              </div>
              <p className="text-xs text-muted mb-5">Full Clipn Ultra subscription processed through Dodo Payments test checkout.</p>
              <ul className="space-y-2 text-sm text-ink2 flex-1 mb-6">
                {ULTRA_PERKS.map((perk) => (
                  <li key={perk} className="flex items-start gap-2">
                    <Check size={15} className="text-ok shrink-0 mt-0.5" />
                    <span>{perk}</span>
                  </li>
                ))}
              </ul>
              <button
                type="button"
                disabled={buyingUltra}
                onClick={buyUltra}
                className="btn-primary w-full py-2.5 px-4 text-sm"
              >
                {buyingUltra ? (
                  <>
                    <Loader2 size={15} className="animate-spin" />
                    Redirecting to Dodo…
                  </>
                ) : (
                  <>
                    <CreditCard size={15} />
                    Buy Ultra · {formatMinorMoney(priceCents, currency)}/mo
                    <ArrowRight size={15} />
                  </>
                )}
              </button>
            </section>
          </div>
        )}

        {/* Recent Payments */}
        <section className="card p-5 sm:p-6">
          <h2 className="text-base font-medium text-ink mb-3 flex items-center gap-2">
            <ShieldCheck size={16} className="text-brass" /> Payment history (test mode)
          </h2>
          {!(status?.payments || []).length ? (
            <p className="text-xs text-muted">No test payments recorded yet.</p>
          ) : (
            <ul className="divide-y divide-rule">
              {status.payments.map((p) => (
                <li key={p.payment_id} className="py-3 space-y-1 text-xs">
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-mono text-ink truncate">{p.payment_id}</span>
                    <span className={statusBadgeClass(p.status)}>{p.status}</span>
                  </div>
                  <div className="flex flex-wrap items-center justify-between gap-2 text-muted">
                    <span>
                      {p.total_amount != null ? formatMinorMoney(p.total_amount, p.currency) : '—'}
                      {p.customer_email ? ` · ${p.customer_email}` : ''}
                    </span>
                    <div className="flex items-center gap-2">
                      <span>{formatWhen(p.updated_at)}</span>
                      {p.invoice_url && (
                        <a href={p.invoice_url} target="_blank" rel="noopener noreferrer" className="text-brass hover:underline inline-flex items-center gap-1">
                          Invoice <ExternalLink size={11} />
                        </a>
                      )}
                    </div>
                  </div>
                  {p.error_message && <p className="text-danger">{p.error_message}</p>}
                </li>
              ))}
            </ul>
          )}
        </section>

        {/* Collapsible Developer Sandbox Controls */}
        <section className="card overflow-hidden">
          <button
            type="button"
            onClick={() => setShowDeveloper((v) => !v)}
            aria-expanded={showDeveloper}
            className="w-full px-5 py-3.5 flex items-center justify-between gap-3 text-left text-xs text-muted hover:text-ink transition-colors"
          >
            <span className="flex items-center gap-2">
              <Webhook size={14} className="text-brass" />
              Developer test-mode configuration &amp; verified webhook logs
            </span>
            <ChevronDown size={15} className={`transition-transform ${showDeveloper ? 'rotate-180' : ''}`} />
          </button>
          {showDeveloper && (
            <div className="px-5 pb-5 space-y-5 border-t border-rule pt-4">
              <DodoSettingsCard compact onSaved={loadAll} />
              <div>
                <h3 className="text-sm font-medium text-ink mb-2">Verified webhook deliveries</h3>
                {!(status?.webhook_events || []).length ? (
                  <p className="text-xs text-muted">No verified webhook deliveries recorded yet.</p>
                ) : (
                  <ul className="divide-y divide-rule">
                    {status.webhook_events.map((ev) => (
                      <li key={ev.webhook_id} className="py-2 text-xs flex items-center justify-between gap-2">
                        <span className="text-ink">{ev.event_type}</span>
                        <span className="font-mono text-muted truncate">{ev.webhook_id}</span>
                        <span className="badge-ok">verified</span>
                      </li>
                    ))}
                  </ul>
                )}
              </div>
            </div>
          )}
        </section>
      </div>
    </div>
  );
}
