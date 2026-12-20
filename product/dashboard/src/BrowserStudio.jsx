import React, { useEffect, useRef, useState } from 'react';
import './company-landing.css';
import './browser-studio.css';
import { captionRenderer } from './browserCaptions';
import { defaults, library } from './clipStore';

export function BrowserSettings() {
  const [prefs,setPrefs] = useState(defaults);
  const [notice,setNotice] = useState('');
  function change(fields) {
    setPrefs({...prefs,...fields});
    setNotice('');
  }
  return <section className="h-full overflow-y-auto p-6 max-w-2xl mx-auto">
    <h1 className="font-display text-2xl mb-6">Settings</h1>
    <div className="card p-6 space-y-5">
      <h2 className="eyebrow">Clip generator</h2>
      <label className="block">Default format<select className="input-field" value={prefs.format} onChange={e=>change({format:e.target.value})}>
        <option value="vertical">Vertical · 9:16</option><option value="horizontal">Landscape · 16:9</option><option value="square">Square · 1:1</option>
      </select></label>
      <label className="block">Framing<select className="input-field" value={prefs.fit} onChange={e=>change({fit:e.target.value})}>
        <option value="contain">Keep full frame</option><option value="cover">Center crop</option>
      </select></label>
      <label className="block"><input type="checkbox" checked={!!prefs.save} onChange={e=>change({save:e.target.checked})}/> Save new exports to Library on this device</label>
      <p className="text-sm text-muted">Anyone using this browser profile can view saved clips. Clearing site data removes them. Download a copy to keep.</p>
      <button className="btn-primary" onClick={()=>{
        try {localStorage.setItem('clipn.editor.v1',JSON.stringify(prefs));setNotice('Saved for new edits in this browser.');}
        catch {setNotice('Browser storage is blocked. Changes were not saved.');}
      }}>Save settings</button>
      <p role="status">{notice}</p>
      <p>Model connections need the processing server. This site cannot save or check provider keys.</p>
    </div>
  </section>;
}

export function BrowserLibrary() {
  const [items,setItems]=useState(null);
  const [error,setError]=useState('');
  useEffect(()=>{
    library('list').then(rows=>setItems(rows.sort((a,b)=>b.created-a.created)))
      .catch(()=>setError('Cannot open browser storage. Check your site permissions.'));
  },[]);
  return <section className="cut-panel">
    <h1 className="font-display text-2xl">Library · This browser</h1>
    {error && <p role="alert">{error}</p>}
    {!error && !items && <p>Opening library…</p>}
    {items?.length===0 && <p>No saved clips yet. Use Save to library after exporting, or turn on automatic saving in Settings.</p>}
    {items?.map(clip=><Result key={clip.id} clip={clip} stored remove={async()=>{
      if (!window.confirm('Delete this saved export from this browser?')) return;
      try {await library('remove',clip.id);setItems(prev=>prev.filter(item=>item.id!==clip.id));}
      catch {setError('Could not remove the saved clip.');}
    }}/>)}
  </section>;
}

const sizes = {Original: null, Vertical: [720,1280], Square: [720,720], Landscape: [1280,720]};

function useMediaUrl(blob) {
  const [url, setUrl] = useState('');
  useEffect(() => {
    if (!blob) return;
    const next = URL.createObjectURL(blob);
    setUrl(next);
    return () => URL.revokeObjectURL(next);
  }, [blob]);
  return blob ? url : '';
}

export function Editor({file, onBusy, options}) {
  const player = useRef(null);
  const job = useRef(null);
  const cancelled = useRef(false);
  const [duration, setDuration] = useState(0);
  const [start, setStart] = useState(String(options.sourceStart || 0));
  const [end, setEnd] = useState('');
  const [shape, setShape] = useState(({vertical:'Vertical',horizontal:'Landscape',square:'Square'})[options.outputFormat] || 'Original');
  const [fit, setFit] = useState(()=>defaults().fit);
  const [progress, setProgress] = useState(null);
  const [error, setError] = useState('');
  const [clips, setClips] = useState([]);
  const source = useMediaUrl(file);
  const [transcript,setTranscript] = useState(options.transcriptText || '');
  const busy = progress !== null;
  const count = Number(options.targetClips || 1);
  const length = (end-start)/count;
  const valid = start !== '' && end !== '' && +start >= 0 && +start < +end && +end <= duration &&
    length >= Number(options.clipMinSeconds || 0.1) && length <= Number(options.clipMaxSeconds || 180);
  async function exportClip() {
    if (!valid || busy) return;
    setError('');
    cancelled.current = false;
    setProgress(0);
    onBusy(true);
    player.current.pause();
    try {
      for (let i=0;i<count && !cancelled.current;i++) {
        await render(+start+i*length, i===count-1 ? +end : +start+(i+1)*length,i);
      }
    } catch (e) {
      if (!cancelled.current) setError(e.message || 'Export failed. Try a shorter selection.');
    } finally {
      setProgress(null);
      onBusy(false);
    }
  }
  async function render(start,end,index) {
    let input;
    try {
      const m = await import('mediabunny');
      input = new m.Input({source:new m.BlobSource(file), formats:m.ALL_FORMATS});
      const track = await input.getPrimaryVideoTrack();
      if (!track || !await track.canDecode()) throw Error('Try an H.264 MP4 in a recent Chrome or Edge browser.');
      const size = sizes[shape];
      const [width,height] = size || [track.displayWidth,track.displayHeight];
      const mp4 = await m.getFirstEncodableVideoCodec(['avc'], {width,height}) &&
        (!await input.getPrimaryAudioTrack() || await m.getFirstEncodableAudioCodec(['aac']));
      const format = mp4 ? new m.Mp4OutputFormat({fastStart:'in-memory'}) : new m.WebMOutputFormat();
      const output = new m.Output({format, target:new m.BufferTarget()});
      const conversion = await m.Conversion.init({
        input, output, trim:{start:+start,end:+end},
        video:{...(size ? {width,height,fit} : {}), forceTranscode:true, codec:mp4?'avc':'vp9',
          process:captionRenderer(transcript,+start,+end,width,height)},
        audio:{codec:mp4?'aac':'opus'},
      });
      if (!conversion.isValid || conversion.discardedTracks.some(d => ['audio','video'].includes(d.track.type))) {
        throw Error('Cannot preserve video and audio in this browser. Try another file or browser.');
      }
      if (cancelled.current) return;
      job.current = conversion;
      conversion.onProgress = p => setProgress(Math.round((index+p)*100/count));
      await conversion.execute();
      if (cancelled.current) return;
      const blob = new Blob([output.target.buffer], {type:format.mimeType});
      const name = file.name.replace(/\.[^.]+$/, '') + '-' + +start.toFixed(3) + '-' + +end.toFixed(3) + '-' + shape + (mp4?'.mp4':'.webm');
      const clip={blob,name,id:crypto.randomUUID(),created:Date.now()};
      if (defaults().save) {
        try {await library('save',clip);clip.saved=true;}
        catch {setError('Library storage unavailable. Download your export before leaving.');}
      }
      setClips(prev => [...prev,clip]);
    } finally {
      input?.dispose();
      job.current = null;
    }
  }
  return <section className="cut-panel">
    <h2>{file.name}</h2>
    <video ref={player} controls playsInline src={source || undefined}
      onError={() => setError('Cannot play this file. Choose a supported video.')}
      onLoadedMetadata={e => {
        const seconds = e.currentTarget.duration;
        if (!Number.isFinite(seconds)) return setError('Unknown duration. Try an MP4.');
        setDuration(seconds);
        const target = Number(options.clipMaxSeconds || Math.max(60,Number(options.clipMinSeconds)));
        setEnd(String(Math.min(seconds, options.sourceEnd || (options.sourceStart || 0)+count*target)));
      }} />
    <fieldset disabled={busy || !duration}>
      {[[start,setStart,'Start'],[end,setEnd,'End']].map(([value,set,label]) =>
        <div key={label}><label>{label} (seconds)
          <input type="number" min="0" max={duration} step="any" value={value} onChange={e=>set(e.target.value)} />
        </label><button onClick={()=>set(String(Math.min(duration, +player.current.currentTime.toFixed(3))))}>Use playhead</button></div>)}
      <label>Frame<select value={shape} onChange={e=>setShape(e.target.value)}>
        {Object.keys(sizes).map(k=><option key={k}>{k}</option>)}
      </select></label>
      {sizes[shape] && <label>Fit<select value={fit} onChange={e=>setFit(e.target.value)}>
        <option value="contain">Keep full frame</option><option value="cover">Center crop</option>
      </select></label>}
    </fieldset>
    <details open={Boolean(options.transcriptText)}>
      <summary>Captions</summary>
      <label>Burn captions into the export using original video timestamps
        <textarea className="input-field w-full" rows={5} disabled={busy} value={transcript}
          placeholder="Paste SRT, VTT or [00:12.500] your words" onChange={event=>setTranscript(event.target.value)} />
      </label>
    </details>
    <p>{count} × {Math.max(0,length).toFixed(2)} seconds. Save or download clips before leaving.</p>
    {duration > 0 && !valid && <p role="alert">Select a range within the video giving each clip {options.clipMinSeconds || 0.1} to {options.clipMaxSeconds || 180} seconds.</p>}
    <button className="co-button" disabled={!valid || busy || clips.length+count > 6} onClick={exportClip}>
      {busy ? 'Exporting ' + progress + '%' : count===1?'Export clip':'Export '+count+' clips'}
    </button>
    {busy && <button onClick={()=>{
      cancelled.current = true;
      job.current?.cancel().catch(()=>setError('Could not stop the encoder. Please wait for it to finish.'));
    }}>Cancel</button>}
    {error && <p role="alert">{error}</p>}
    {clips.length+count > 6 && <p>Save your clips and remove enough from the editor to keep the next batch within six clips.</p>}
    {clips.map(clip=><Result key={clip.id} clip={clip} remove={()=>setClips(prev=>prev.filter(c=>c!==clip))} />)}
  </section>;
}

function Result({clip,remove,stored=false}) {
  const [saved,setSaved]=useState(clip.saved);
  const [error,setError]=useState('');
  const url = useMediaUrl(clip.blob);
  return <article><video controls playsInline src={url || undefined} />
    {url && <a href={url} download={clip.name}>Download {clip.name}</a>}
    {!stored && <button disabled={saved} onClick={async()=>{
      try {await library('save',clip);setSaved(true);setError('');}
      catch {setError('Not saved. Check available storage or download the clip.');}
    }}>{saved?'Saved in library':'Save to library'}</button>}
    <button onClick={remove}>{stored?'Delete from library':'Remove from editor'}</button>
    {error && <p role="alert">{error}</p>}</article>;
}

