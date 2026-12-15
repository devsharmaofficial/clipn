import React, { forwardRef, useEffect, useImperativeHandle, useMemo, useRef } from 'react';
import { AbsoluteFill, Html5Video } from 'remotion';
import { Player } from '@remotion/player';
import { Captions } from '@subtle/Captions';
import { loadFonts } from '@subtle/engine';

const styleFiles = import.meta.glob('../../../subtle/styles/*.json', { eager: true, import: 'default' });
const STYLE_PRESETS = Object.fromEntries(Object.entries(styleFiles).map(([file, style]) => [file.split('/').pop().replace('.json', ''), style]));
const ACCENT_PATHS = {
    stack: ['activeColor'], bottom: ['activeColor'], impact: ['activeColor'], highlighter: ['activeColor'],
    editorial: ['emphasis.color'], cards: ['recipe.emphasis.color'], glass: ['emphasis.color'], title: ['emphasis.color'],
    whisper: ['emphasis.color'], ticket: ['emphasis.color'], quiet: ['recipe.emphasis.color'],
    punch: ['recipe.active.color', 'recipe.emphasis.color'], newsroom: ['color'], duo: ['color'],
    terminal: ['color', 'activeColor', 'emphasis.fill'], sticker: ['container.fill', 'emphasis.fill'],
    block: ['container.fill'], chip: ['emphasis.fill'], serif: ['emphasis.gradTop', 'emphasis.gradBottom'],
    singalong: ['activeColor'],
};

const isObject = (value) => value && typeof value === 'object' && !Array.isArray(value);
function merge(base, over) {
    if (!isObject(base) || !isObject(over)) return over;
    const out = { ...base };
    for (const [key, value] of Object.entries(over)) out[key] = isObject(value) && isObject(out[key]) ? merge(out[key], value) : value;
    return out;
}
function replaceAccent(value, accent) {
    if (Array.isArray(value)) return value.map((item) => replaceAccent(item, accent));
    if (!isObject(value)) return value;
    if (value.auto === 'accent') return accent;
    return Object.fromEntries(Object.entries(value).map(([key, item]) => [key, replaceAccent(item, accent)]));
}
function setPath(target, path, value) {
    const keys = path.split('.');
    let current = target;
    for (const key of keys.slice(0, -1)) current = current?.[key];
    if (current && Object.prototype.hasOwnProperty.call(current, keys[keys.length - 1])) current[keys[keys.length - 1]] = value;
}

function makePages(words, style) {
    const cfg = style.page || {};
    const pages = [];
    let current = [];
    let chars = 0;
    const maxWords = Math.max(1, Number(cfg.maxWords) || 4);
    const maxChars = Math.max(1, Number(cfg.maxCharsPerLine) || 24);
    const push = () => {
        if (!current.length) return;
        const startMs = current[0].startMs;
        const last = current[current.length - 1];
        pages.push({ startMs, endMs: Math.max(last.endMs, current[1]?.startMs || last.endMs), words: current });
        current = [];
        chars = 0;
    };
    for (const word of words) {
        const nextChars = chars + (current.length ? 1 : 0) + word.text.length;
        if (current.length && (current.length >= maxWords || nextChars > maxChars)) push();
        current.push({ text: word.text, startMs: word.startMs, endMs: word.endMs, line: 0, ...(word.emphasis ? { emphasis: true } : {}) });
        chars += (current.length > 1 ? 1 : 0) + word.text.length;
    }
    push();
    // Match Subtle's hold behavior: a page remains visible until its next page starts.
    for (let i = 0; i < pages.length - 1; i++) pages[i].endMs = Math.max(pages[i].endMs, pages[i + 1].startMs);
    return pages;
}

function CaptionComposition({ videoUrl, captions, style, muted }) {
    return <AbsoluteFill style={{ background: '#000' }}>
        <Html5Video src={videoUrl} muted={muted} playsInline style={{ width: '100%', height: '100%', objectFit: 'contain' }} />
        <Captions captions={captions} style={style} layer="all" />
    </AbsoluteFill>;
}

const SubtleLivePreview = forwardRef(function SubtleLivePreview({ videoUrl, words, durationSec, width = 720, height = 1280, fps = 30, styleName, accent, y, scale = 100, caseMode, shadow = true, highlights = true, muted = true, onTimeUpdate, onSeeked, onPlay, onPause }, forwardedRef) {
    const playerRef = useRef(null);
    const preset = STYLE_PRESETS[styleName] || STYLE_PRESETS.glide;
    const style = useMemo(() => {
        let next = replaceAccent(preset, accent || '#FFE500');
        if (accent) for (const path of ACCENT_PATHS[styleName] || []) setPath(next, path, accent);
        const over = {};
        if (y != null) over.position = { y: Number(y) };
        if (scale != null && Number(scale) !== 100) over.size = Math.round((Number(preset.size) || 4) * Number(scale)) / 100;
        if (['upper', 'lower', 'sentence'].includes(caseMode)) over.case = caseMode;
        if (shadow === false) { over.shadow = null; over.legibility = { mode: 'none' }; }
        return merge(next, over);
    }, [preset, accent, y, scale, caseMode, shadow]);
    const captions = useMemo(() => ({
        version: 1,
        video: { width, height, fps, durationMs: Math.max(1000, Math.round(durationSec * 1000)) },
        style: styleName,
        pages: makePages(highlights ? words : words.map(({ emphasis, ...word }) => word), style),
    }), [words, style, styleName, width, height, fps, durationSec, highlights]);
    const totalFrames = Math.max(1, Math.ceil(captions.video.durationMs * fps / 1000));
    const inputProps = useMemo(() => ({ videoUrl, captions, style, muted }), [videoUrl, captions, style, muted]);
    const mediaProxy = useMemo(() => ({
        get currentTime() { return (playerRef.current?.getCurrentFrame?.() || 0) / fps; },
        set currentTime(seconds) { playerRef.current?.seekTo?.(Math.round(Number(seconds) * fps)); },
        get duration() { return durationSec; },
        get paused() { return !playerRef.current?.isPlaying?.(); },
        get ended() { return (playerRef.current?.getCurrentFrame?.() || 0) >= totalFrames - 1; },
        play() { playerRef.current?.play?.(); return Promise.resolve(); },
        pause() { playerRef.current?.pause?.(); },
        load() {},
    }), [durationSec, fps, totalFrames]);
    useImperativeHandle(forwardedRef, () => mediaProxy, [mediaProxy]);
    useEffect(() => {
        const player = playerRef.current;
        if (!player) return undefined;
        const time = (event) => onTimeUpdate?.({ target: mediaProxy, currentTarget: mediaProxy, time: event.detail?.frame / fps });
        const seeked = (event) => onSeeked?.({ target: mediaProxy, currentTarget: mediaProxy, time: event.detail?.frame / fps });
        const play = () => onPlay?.({ target: mediaProxy, currentTarget: mediaProxy });
        const pause = () => onPause?.({ target: mediaProxy, currentTarget: mediaProxy });
        player.addEventListener('timeupdate', time);
        player.addEventListener('seeked', seeked);
        player.addEventListener('play', play);
        player.addEventListener('pause', pause);
        return () => {
            player.removeEventListener('timeupdate', time);
            player.removeEventListener('seeked', seeked);
            player.removeEventListener('play', play);
            player.removeEventListener('pause', pause);
        };
    }, [fps, mediaProxy, onTimeUpdate, onSeeked, onPlay, onPause]);
    // Subtle's upstream renderer loads these fonts through Remotion's staticFile().
    if (typeof window !== 'undefined') window.remotion_staticBase = '/subtle-fonts';
    // warm the exact selected font before mounting to avoid a fallback frame when styles change
    useEffect(() => { loadFonts(style).catch(() => {}); }, [style]);
    return <Player
        ref={playerRef}
        component={CaptionComposition}
        inputProps={inputProps}
        durationInFrames={totalFrames}
        fps={fps}
        compositionWidth={width}
        compositionHeight={height}
        style={{ width: '100%', height: '100%' }}
        controls
        autoPlay
        loop
        clickToPlay
        moveToBeginningWhenEnded
    />;
});

export default SubtleLivePreview;
