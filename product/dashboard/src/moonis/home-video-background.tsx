"use client";

import { useEffect, useRef } from "react";

/** Continuous looping background video for the homepage. */
export function HomeVideoBackground() {
  const ref = useRef<HTMLVideoElement>(null);

  useEffect(() => {
    const video = ref.current;
    if (!video) return;

    // Strict attributes required for mobile and desktop autoplay
    video.defaultMuted = true;
    video.muted = true;
    video.playsInline = true;
    video.setAttribute("playsinline", "true");
    video.setAttribute("webkit-playsinline", "true");

    const playVideo = () => {
      if (!video) return;
      if (video.paused) {
        const promise = video.play();
        if (promise !== undefined) {
          promise.catch(() => {
            // Autoplay delayed or waiting for gesture
          });
        }
      }
    };

    // Attempt playback immediately
    playVideo();

    // Listen for custom event when splash intro completes
    const onIntroDone = () => {
      playVideo();
    };
    window.addEventListener("moonis-intro-done", onIntroDone);

    // Any user interaction (scroll, click, tap) guarantees immediate playback
    const onUserInteract = () => {
      playVideo();
    };
    window.addEventListener("pointerdown", onUserInteract, { passive: true });
    window.addEventListener("touchstart", onUserInteract, { passive: true });
    window.addEventListener("scroll", onUserInteract, { passive: true });
    window.addEventListener("focus", onUserInteract);

    const onVisibilityChange = () => {
      if (!document.hidden) playVideo();
    };
    document.addEventListener("visibilitychange", onVisibilityChange);

    return () => {
      window.removeEventListener("moonis-intro-done", onIntroDone);
      window.removeEventListener("pointerdown", onUserInteract);
      window.removeEventListener("touchstart", onUserInteract);
      window.removeEventListener("scroll", onUserInteract);
      window.removeEventListener("focus", onUserInteract);
      document.removeEventListener("visibilitychange", onVisibilityChange);
    };
  }, []);

  return (
    <div className="home-video-background" aria-hidden="true">
      <video
        ref={ref}
        poster="/video/homepage-hero-poster.jpg"
        autoPlay
        muted
        loop
        playsInline
        preload="auto"
        onCanPlay={e => {
          if (e.currentTarget.paused) {
            e.currentTarget.play().catch(() => {});
          }
        }}
        onLoadedData={e => {
          if (e.currentTarget.paused) {
            e.currentTarget.play().catch(() => {});
          }
        }}
      >
        <source src="/video/homepage-hero.mp4" type="video/mp4" />
        <source src="/video/homepage-hero-1080p.mp4" type="video/mp4" />
      </video>
      <div className="home-video-shade" />
    </div>
  );
}
