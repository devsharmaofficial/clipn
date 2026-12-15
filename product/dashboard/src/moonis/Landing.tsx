"use client";

import React, { useEffect, useState } from "react";
const Link = ({href, children, ...props}: any) => <a href={href} {...props}>{children}</a>;
import { ArrowRight, ArrowDown } from "lucide-react";
const LunarisBrand = () => <img src="/logo-clipn.png" alt="Clipn" style={{width:84,height:84,objectFit:"contain"}} />;
import { HomeVideoBackground } from "./home-video-background";
import TicketStubFooter from "./ticket-stub-footer";
import "./home.css";
import "./typography.css";
import "./background.css";

const HEADING_LINES = [
  ["A", "video", "full", "of", "stories."],
  ["Find", "your", "moment."],
];

const SUBTITLE_LINES = [
  ["Your", "best", "moments", "deserve", "to", "be", "seen."],
  ["Turn", "long", "videos", "into", "clips", "worth", "sharing."],
];

export default function LandingPage() {
  const [isRevealed, setIsRevealed] = useState(false);

  useEffect(() => {
    let done = false;
    const reveal = () => {
      if (done) return;
      done = true;
      setIsRevealed(true);
    };

    const KEY = "moonis-welcome-seen-v2";
    let introAlreadySeen = false;
    try {
      introAlreadySeen = Boolean(
        localStorage.getItem(KEY) || sessionStorage.getItem(KEY)
      );
    } catch {
      introAlreadySeen = true;
    }

    if (introAlreadySeen) {
      // If intro has already been seen, trigger reveal right when opened
      const timer = setTimeout(reveal, 60);
      return () => clearTimeout(timer);
    }

    // Otherwise wait for the intro video to finish/skip
    window.addEventListener("moonis-intro-done", reveal, { once: true });
    const fallback = setTimeout(reveal, 1400);

    return () => {
      window.removeEventListener("moonis-intro-done", reveal);
      clearTimeout(fallback);
    };
  }, []);

  return (
    <div className="home-video-story lunaris-home">
      <HomeVideoBackground />
      <header className="lh-header">
        <Link href="/" aria-label="Clipn home">
          <LunarisBrand />
        </Link>
        <nav aria-label="Main navigation">
          <a href="#mission">The idea</a>
          <Link href="#app">
            Open studio <ArrowRight size={17} />
          </Link>
        </nav>
      </header>
      <main>
        <section className="lh-hero" aria-labelledby="home-heading">
          <div
            className={`lh-hero-copy ${
              isRevealed ? "lh-hero-copy--revealed" : "lh-hero-copy--pending"
            }`}
          >
            <h1 id="home-heading">
              {HEADING_LINES[0].map((word, i) => (
                <React.Fragment key={`h0-${i}`}>
                  <span
                    className="lh-blur-word"
                    style={
                      {
                        "--blur-delay": `${(i * 0.07).toFixed(3)}s`,
                      } as React.CSSProperties
                    }
                  >
                    {word}
                  </span>
                  {i < HEADING_LINES[0].length - 1 ? " " : ""}
                </React.Fragment>
              ))}
              <br />
              {HEADING_LINES[1].map((word, i) => {
                const globalIdx = HEADING_LINES[0].length + i;
                return (
                  <React.Fragment key={`h1-${i}`}>
                    <span
                      className="lh-blur-word"
                      style={
                        {
                          "--blur-delay": `${(globalIdx * 0.07).toFixed(3)}s`,
                        } as React.CSSProperties
                      }
                    >
                      {word}
                    </span>
                    {i < HEADING_LINES[1].length - 1 ? " " : ""}
                  </React.Fragment>
                );
              })}
            </h1>
            <p>
              {SUBTITLE_LINES[0].map((word, i) => (
                <React.Fragment key={`p0-${i}`}>
                  <span
                    className="lh-blur-word"
                    style={
                      {
                        "--blur-delay": `${(0.52 + i * 0.028).toFixed(3)}s`,
                      } as React.CSSProperties
                    }
                  >
                    {word}
                  </span>
                  {i < SUBTITLE_LINES[0].length - 1 ? " " : ""}
                </React.Fragment>
              ))}
              <br />
              {SUBTITLE_LINES[1].map((word, i) => {
                const globalIdx = SUBTITLE_LINES[0].length + i;
                return (
                  <React.Fragment key={`p1-${i}`}>
                    <span
                      className="lh-blur-word"
                      style={
                        {
                          "--blur-delay": `${(0.52 + globalIdx * 0.028).toFixed(3)}s`,
                        } as React.CSSProperties
                      }
                    >
                      {word}
                    </span>
                    {i < SUBTITLE_LINES[1].length - 1 ? " " : ""}
                  </React.Fragment>
                );
              })}
            </p>
            <Link
              className="lh-action lh-blur-action"
              style={{ "--blur-delay": "0.85s" } as React.CSSProperties}
              href="#app"
            >
              Make your clips <ArrowRight size={19} />
            </Link>
          </div>
          <div className="lh-hero-bottom">
            <span>Clipn · Video clipping studio</span>
            <a href="#mission">
              Discover the idea <ArrowDown size={16} />
            </a>
          </div>
        </section>
        <section id="mission" className="lh-story" aria-labelledby="story-heading">
          <div className="lh-story-intro">
            <h2 id="story-heading">
              One long video.
              <br />
              What stands out?
            </h2>
            <p>
              Every video holds moments worth sharing. Start with two simple questions.
            </p>
          </div>
          <div className="lh-questions">
            <article>
              <span>01 / Story</span>
              <h3>What catches attention?</h3>
              <p>
                Find a strong opening, a clear story, and a moment that stands on its own.
              </p>
            </article>
            <article>
              <span>02 / Connection</span>
              <h3>Will they keep watching?</h3>
              <p>
                Shape the framing and captions so your story is easy to follow.
              </p>
            </article>
          </div>
        </section>
        <section id="sites" className="lh-path" aria-labelledby="path-heading">
          <h2 id="path-heading">
            One video.
            <br />
            More to share.
          </h2>
          <ol>
            <li>
              <span>01</span>
              <div>
                <h3>Choose your video.</h3>
                <p>Paste a video link. Or upload a file.</p>
              </div>
            </li>
            <li>
              <span>02</span>
              <div>
                <h3>Find your moments.</h3>
                <p>Analyse the transcript and choose the stories worth sharing.</p>
              </div>
            </li>
            <li>
              <span>03</span>
              <div>
                <h3>Make it yours.</h3>
                <p>Adjust the frame, edit the captions, and download your clips.</p>
              </div>
            </li>
          </ol>
        </section>
        <TicketStubFooter
          brand="Clipn"
          wordmark="clipn"
          company="Clipn"
          year={2026}
          eyebrow={[]}
          headline={["Stories matter.", "Find your next clip."]}
          description="Find the story. Frame the moment. Turn your long videos into clips worth sharing."
          cta={{ label: "Make your clips", href: "#app" }}
          sections={[
            { label: "Home", href: "/" },
            { label: "Mission", href: "#mission" },
            { label: "Your workflow", href: "#sites" },
            { label: "Open studio", href: "#app" },
          ]}
          linkGroups={[
            {
              title: "Explore",
              links: [
                { label: "The mission", href: "#mission" },
                { label: "Your workflow", href: "#sites" },
              ],
            },
            {
              title: "Get started",
              links: [
                { label: "Make clips", href: "#app" },
                { label: "Your projects", href: "#app?tab=history" },
              ],
            },
          ]}
          count={0}
          rate={0}
          defaultActive={false}
          blurb="Clipn helps you turn long videos into short clips. Find engaging moments, refine the framing and captions, and export your story for your audience."
          legal={[{ label: "Your video. Your story." }]}
          background="#1c2b3c"
          ink="#f3e8cf"
          muted="#c0c7cd"
          accent="#e6dcc4"
          accentDeep="#d2c6aa"
          accentInk="#1c2738"
          fontSans="'Luna Text', sans-serif"
          fontSerif="'Luna Display', sans-serif"
          serifWeight={600}
        />
      </main>
    </div>
  );
}
