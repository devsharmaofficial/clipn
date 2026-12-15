import { Send } from 'lucide-react';

// Postiz remains the complete publishing product. Clipn owns the shell and
// navigation; this route hosts the entire Postiz application in one workspace.
export default function ProductSchedule() {
  return <div className="h-full flex flex-col bg-paper overflow-hidden">
    <header className="shrink-0 px-4 sm:px-6 py-3 border-b border-rule flex items-center justify-between gap-4 bg-paper">
      <div className="flex items-center gap-3"><span className="h-9 w-9 rounded-xl bg-brass/15 text-brass grid place-items-center"><Send size={17} /></span><div><p className="eyebrow">CLIPN POSTS</p><h1 className="font-display text-lg text-ink">Clipn Posts</h1></div></div>
      <span className="eyebrow hidden sm:block">FULL PUBLISHING WORKSPACE</span>
    </header>
    <iframe title="Clipn Posts publishing workspace" src="http://localhost:4007/" className="w-full flex-1 border-0 bg-[#171717]" allow="clipboard-read; clipboard-write; camera; microphone" />
  </div>;
}
