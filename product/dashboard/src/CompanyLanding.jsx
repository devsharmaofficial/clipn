import React, { useEffect, useState } from 'react';
import {
  ArrowUpRight,
  ArrowRight,
  Play,
  Scissors,
  Captions,
  ScanFace,
  CalendarDays,
  Sparkles,
  FolderOpen,
  Plus,
  Minus,
  Check,
  Loader2,
} from 'lucide-react';
import { getApiUrl } from './config';
import './company-landing.css';

const features = [
  [Scissors, 'Find the moments', 'Turn a long recording into focused clips with a clear beginning and ending.', 'dashboard'],
  [Captions, 'Make every word readable', 'Edit captions, choose a style, and keep the words in sync with your video.', 'dashboard'],
  [ScanFace, 'Frame for every feed', 'Choose vertical, square, or landscape. Keep the conversation in the frame.', 'dashboard'],
  [CalendarDays, 'Plan your publishing', 'Organize your clips and connect your social accounts in the workspace.', 'settings'],
  [Sparkles, 'Build your next video', 'Create AI shorts and work with the YouTube studio using your configured providers.', 'saasshorts'],
  [FolderOpen, 'Keep your work together', 'Return to your library to find, refine, and export your clips.', 'history'],
];

const FREE_ITEMS = [
  'Local video clipping and 9:16 vertical reframing',
  'Word-synced captions, hooks, and interactive clip editor',
  'Local project library and clip exports',
  'Run with local Gemma or your own compatible model key',
];

const ULTRA_ITEMS = [
  'Everything in Free studio',
  'Priority batch clipping and watermark-free exports',
  'Scheduled social publishing and YouTube channel autopilot',
  'AI Shorts and YouTube Studio title and thumbnail workflow',
  'Dodo Payments test-mode billing and customer portal',
];

export default function CompanyLanding({ onLaunchApp }) {
  const [url, setUrl] = useState('');
  const [faq, setFaq] = useState(null);
  const [ultraPlan, setUltraPlan] = useState(null);
  const [buyingUltra, setBuyingUltra] = useState(false);
  const [buyError, setBuyError] = useState('');

  useEffect(() => {
    let cancelled = false;
    fetch(getApiUrl('/api/product/payments/dodo/ultra-plan'))
      .then((res) => (res.ok ? res.json() : null))
      .then((data) => {
        if (!cancelled && data) setUltraPlan(data);
      })
      .catch(() => { /* optional status fetch */ });
    return () => { cancelled = true; };
  }, []);

  function launch(e) {
    e?.preventDefault();
    if (url.trim()) {
      try {
        localStorage.setItem('os_pending_url', url.trim());
      } catch (_) { /* ignore storage errors */ }
    }
    onLaunchApp();
  }

  async function buyUltra() {
    if (buyingUltra) return;
    setBuyingUltra(true);
    setBuyError('');
    try {
      const response = await fetch(getApiUrl('/api/product/payments/dodo/ultra-checkout'), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ source: 'website_pricing' }),
      });
      const data = await response.json().catch(() => ({}));
      if (!response.ok || !data.checkout_url) {
        throw new Error(data.detail || 'Could not start Dodo Payments test checkout.');
      }
      try {
        sessionStorage.setItem('clipn_dodo_pending_session', data.session_id);
        localStorage.setItem('clipn_dodo_pending_session', data.session_id);
      } catch (_) { /* ignore storage errors */ }
      window.location.href = data.checkout_url;
    } catch (err) {
      setBuyError(err.message || 'Could not redirect to Dodo Payments test gateway.');
      setBuyingUltra(false);
    }
  }

  const priceDollars = ultraPlan?.price_cents ? Math.round(ultraPlan.price_cents / 100) : 19;

  return (
    <div className="company-site">
      <header className="co-nav co-wrap">
        <a className="co-brand" href="/" aria-label="Clipn home">
          <img src="/logo-clipn.png" alt="Clipn" />
          clipn<span> / video studio</span>
        </a>
        <nav aria-label="Main navigation">
          <a href="#features">The toolkit</a>
          <a href="#workflow">How it works</a>
          <a href="#pricing">Pricing</a>
          <a href="#questions">Questions</a>
        </nav>
        <button className="co-button co-small" onClick={launch}>
          Open studio <ArrowUpRight size={17} />
        </button>
      </header>

      <main>
        <section className="co-hero co-wrap">
          <div className="co-hero-copy">
            <div className="co-kicker"><span /> Made for the moments worth sharing</div>
            <h1>Long videos.<br />Short clips.<br /><em>Your story.</em></h1>
            <p>A video clipping studio for creators. Find the highlights, refine the captions, and make every recording ready for its next audience.</p>
            <form onSubmit={launch}>
              <label htmlFor="co-url">Start with a video link</label>
              <div className="co-input">
                <input
                  id="co-url"
                  type="url"
                  placeholder="Paste your video URL"
                  value={url}
                  onChange={(e) => setUrl(e.target.value)}
                />
                <button className="co-button" type="submit">
                  Make clips <ArrowRight size={18} />
                </button>
              </div>
            </form>
            <button className="co-text-button" onClick={launch}>
              Or upload a video <ArrowUpRight size={15} />
            </button>
          </div>
          <div className="co-film">
            <video className="co-demo-video" controls muted playsInline preload="metadata" poster="/screens/app-editor.webp">
              <source src="/clipping-tool-motion-graphic.mp4" type="video/mp4" />
              Your browser does not support the product demo video.
            </video>
          </div>
        </section>

        <div className="co-format-bar">
          <div className="co-wrap">
            <span>ONE WORKSPACE. EVERY FORMAT.</span>
            <span>YouTube Shorts</span>
            <span>Instagram Reels</span>
            <span>TikTok</span>
            <span>Podcasts &amp; interviews</span>
          </div>
        </div>

        <section className="co-results co-wrap" aria-labelledby="co-results-title">
          <div className="co-section-heading">
            <div>
              <span className="co-kicker">A recording becomes a series</span>
              <h2 id="co-results-title">See the cuts<br />before you commit.</h2>
            </div>
            <p>Clipn finds candidate moments. You choose which ones deserve an audience, then adjust the words and framing before export.</p>
          </div>
          <div className="co-results-stage">
            <div className="co-results-source">
              <span>Original recording</span>
              <img src="/screens/ep-source.webp" alt="Source interview video" loading="lazy" />
            </div>
            <div className="co-results-clips">
              {[1, 3, 5].map((number) => (
                <div key={number} className="co-results-clip">
                  <span>Clip {String(number).padStart(2, '0')}</span>
                  <img src={`/screens/ep-clip-${number}.webp`} alt={`Clipn vertical clip example ${number}`} loading="lazy" />
                </div>
              ))}
            </div>
          </div>
          <button className="co-button co-results-action" onClick={launch}>Make clips from your video <ArrowRight size={18} /></button>
        </section>

        <section id="workflow" className="co-workflow co-wrap">
          <div className="co-section-heading">
            <div>
              <span className="co-kicker">01 / The workflow</span>
              <h2>Your recording.<br />Ready for more.</h2>
            </div>
            <p>Go from source footage to a collection of clips you can edit, export, and share.</p>
          </div>
          <div className="co-steps">
            {[
              ['01', 'Bring your video', 'Paste a link or upload a recording from your computer.'],
              ['02', 'Choose your moments', 'Review the selected highlights and shape each clip around your story.'],
              ['03', 'Make the final cut', 'Adjust framing and captions, then export in your preferred format.'],
            ].map(([n, t, d]) => (
              <article key={n}>
                <span>{n}</span>
                <h3>{t}</h3>
                <p>{d}</p>
              </article>
            ))}
          </div>
        </section>

        <section id="features" className="co-toolkit">
          <div className="co-wrap">
            <div className="co-section-heading">
              <div>
                <span className="co-kicker">02 / The toolkit</span>
                <h2>From first cut<br />to final caption.</h2>
              </div>
              <p>The creative controls you need, together in one studio.</p>
            </div>
            <div className="co-feature-grid">
              {features.map(([_Icon, title, copy, tab]) => (
                <a key={title} href={`#app?tab=${tab}`}>
                  <div className="co-feature-top">
                    <_Icon size={24} />
                    <ArrowUpRight size={20} />
                  </div>
                  <h3>{title}</h3>
                  <p>{copy}</p>
                </a>
              ))}
            </div>
          </div>
        </section>

        <section id="pricing" className="co-pricing co-wrap">
          <div className="co-section-heading">
            <div>
              <span className="co-kicker">03 / Pricing</span>
              <h2>Start free.<br />Go Ultra anytime.</h2>
            </div>
            <p>Clip locally on your own computer for free, or upgrade to Ultra via Dodo Payments test checkout.</p>
          </div>

          <div className="co-pricing-grid">
            <article className="co-plan-card">
              <div className="co-plan-top">
                <span className="co-plan-kicker">Local workspace</span>
              </div>
              <h3>Free</h3>
              <div className="co-plan-price">
                <strong>$0</strong>
                <span>/ month</span>
              </div>
              <p className="co-plan-desc">Start clipping long videos locally with your own model or API key.</p>
              <ul className="co-plan-list">
                {FREE_ITEMS.map((item) => (
                  <li key={item}>
                    <Check size={16} />
                    <span>{item}</span>
                  </li>
                ))}
              </ul>
              <button type="button" className="co-button-outline" onClick={launch}>
                Start free <ArrowRight size={16} />
              </button>
            </article>

            <article className="co-plan-card co-plan-ultra">
              <div className="co-plan-top">
                <span className="co-plan-kicker">Recommended · Clipn Ultra</span>
                <span className={`co-plan-badge ${ultraPlan?.has_active_ultra ? 'co-plan-badge-active' : ''}`}>
                  {ultraPlan?.has_active_ultra ? 'Ultra active · Test' : 'Dodo Test Mode'}
                </span>
              </div>
              <h3>Ultra</h3>
              <div className="co-plan-price">
                <strong>${priceDollars}</strong>
                <span>/ month</span>
              </div>
              <p className="co-plan-desc">
                Complete Clipn workflow with Dodo Payments sandbox checkout and subscription management.
              </p>
              <ul className="co-plan-list">
                {ULTRA_ITEMS.map((item) => (
                  <li key={item}>
                    <Check size={16} />
                    <span>{item}</span>
                  </li>
                ))}
              </ul>
              <button
                type="button"
                className="co-button"
                disabled={buyingUltra}
                onClick={buyUltra}
              >
                {buyingUltra ? (
                  <>
                    <Loader2 size={16} className="animate-spin" />
                    Redirecting to Dodo…
                  </>
                ) : (
                  <>
                    Buy Ultra <ArrowRight size={16} />
                  </>
                )}
              </button>
              {ultraPlan?.has_active_ultra && (
                <div className="co-plan-note">
                  <span>Active Ultra test subscription verified.</span>
                  <a href="#app?tab=billing">Manage plan →</a>
                </div>
              )}
              {buyError && (
                <p className="co-plan-error" role="status">
                  {buyError}{' '}
                  <a href="#app?tab=settings">Open Settings</a>
                </p>
              )}
            </article>
          </div>
        </section>

        <section id="questions" className="co-faq co-wrap">
          <div>
            <span className="co-kicker">04 / Good to know</span>
            <h2>A few details<br />before you start.</h2>
          </div>
          <div>
            {[
              [
                'What can I make with Clipn?',
                'Create clips from long videos, adjust captions and framing, and export vertical, square, or landscape video. The workspace also includes scheduling, autopilot, AI shorts, a library, and YouTube tools.',
              ],
              [
                'How does Ultra checkout work?',
                'Clicking Buy Ultra creates a Dodo Payments test checkout session and redirects you to Dodo’s hosted test payment gateway. No real cards or charges are processed.',
              ],
              [
                'Can I use my own AI provider?',
                'Yes. Configure a local model or a compatible provider in Settings. Some creation and publishing features require their own provider credentials.',
              ],
              [
                'Can I edit the clips before exporting?',
                'Yes. Review the selected moments and use the editing and reframing controls before downloading your clips.',
              ],
            ].map(([q, a], i) => (
              <article key={q}>
                <button
                  aria-expanded={faq === i}
                  aria-controls={`co-answer-${i}`}
                  onClick={() => setFaq(faq === i ? null : i)}
                >
                  {q}
                  {faq === i ? <Minus size={18} /> : <Plus size={18} />}
                </button>
                <p id={`co-answer-${i}`} hidden={faq !== i}>{a}</p>
              </article>
            ))}
          </div>
        </section>
      </main>

      <footer className="co-footer">
        <div className="co-wrap">
          <div className="co-close">
            <h2>Give your next video<br />a second audience.</h2>
            <button className="co-button" onClick={launch}>
              Open studio <ArrowUpRight size={20} />
            </button>
          </div>
          <div className="co-footer-links">
            <a className="co-brand" href="/">clipn</a>
            <span>Your video. Your creative control.</span>
            <a href="#features">Toolkit</a>
            <a href="#pricing">Pricing</a>
            <a href="#app?tab=billing">Ultra Plan</a>
            <a href="#app?tab=settings">Settings</a>
            <a href="#app?tab=history">Library</a>
          </div>
          <p className="co-credit">
            Demo footage: <a href="https://www.youtube.com/watch?v=-KbQj_vboOU">Turn the Tables with Dan and Shoshana Jordan</a>, Heritage of Faith, CC BY. Example clips produced by OpenShorts.
          </p>
        </div>
      </footer>
    </div>
  );
}
