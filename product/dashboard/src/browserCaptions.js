function seconds(value) {
  if (!/^(?:\d+:)?[0-5]?\d:[0-5]\d(?:[.,]\d{1,3})?$/.test(value)) {
    throw Error('Check the transcript timestamps. Use 00:12.500 or 00:00:12,500.');
  }
  return value.replace(',', '.').split(':').reduce((sum,n)=>sum*60+Number(n),0);
}

export function parseCaptions(text) {
  const lines = text.replace(/\r\n?/g,'\n').trim().split('\n');
  const cues = [];
  for (let i=0; i<lines.length; i++) {
    const line = lines[i].trim();
    if (!line || /^WEBVTT\b/.test(line)) continue;
    const single = line.match(/^\[([^\]]+)\]\s*(.+)$/);
    if (single) {
      cues.push({start:seconds(single[1]),text:single[2]});
      continue;
    }
    if (!line.includes('-->') && lines[i+1]?.includes('-->')) continue;
    const span = line.match(/^(\S+)\s*-->\s*(\S+)/);
    if (!span) throw Error('Use SRT, WebVTT or [00:12.500] followed by text.');
    const words = [];
    while (lines[i+1]?.trim() && !lines[i+1].includes('-->')) words.push(lines[++i].trim());
    cues.push({start:seconds(span[1]),end:seconds(span[2]),text:words.join(' ').replace(/<[^>]*>/g,'')});
  }
  cues.sort((a,b)=>a.start-b.start);
  cues.forEach((cue,i)=>{
    cue.end ??= cues[i+1]?.start ?? cue.start+4;
    if (!cue.text.trim() || cue.end<=cue.start) throw Error('Each caption needs text and a positive duration.');
  });
  return cues;
}

export function captionRenderer(text,start,end,width,height) {
  if (!text.trim()) return undefined;
  const cues = parseCaptions(text).filter(c=>c.start<end && c.end>start);
  if (!cues.length) throw Error('No captions in this selection. Adjust the times or clear the transcript.');
  const canvas = document.createElement('canvas');
  canvas.width=width;
  canvas.height=height;
  const ctx=canvas.getContext('2d');
  const size=Math.round(Math.min(width,height)*0.053);
  const gap=size*1.35;
  ctx.textAlign='center';
  ctx.textBaseline='middle';
  ctx.font='bold '+size+'px sans-serif';
  let first=0;
  return sample=>{
    const time=start+sample.timestamp;
    while (first<cues.length && cues[first].end<=time) first++;
    if (!cues[first] || cues[first].start>time) return sample;
    sample.drawWithFit(ctx,{fit:'contain'});
    const rows=[];
    for (let i=first;i<cues.length && cues[i].start<=time;i++) {
      if (cues[i].end<=time) continue;
      let row='';
      for (const word of cues[i].text.split(/\s+/)) {
        const next=row ? row+' '+word : word;
        if (row && ctx.measureText(next).width>width*0.86) {
          rows.push(row);
          row=word;
        } else row=next;
      }
      rows.push(row);
    }
    rows.forEach((row,i)=>{
      const w=Math.min(width*0.86,ctx.measureText(row).width)+size;
      const y=height*0.85-(rows.length-1-i)*gap;
      ctx.fillStyle='rgba(0,0,0,0.8)';
      ctx.fillRect((width-w)/2,y-gap/2,w,gap);
      ctx.fillStyle='#fff';
      ctx.fillText(row,width/2,y,width*0.86);
    });
    return canvas;
  };
}
