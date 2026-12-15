import React, { useState, useEffect, useMemo } from 'react';
import { Loader2, Download, Film, FolderOpen } from 'lucide-react';
import { apiFetch, apiJson } from '../lib/api';
import { track } from '../lib/analytics';

// The signed-in user's saved video library (stored in R2). Private, signed links.
// Videos are grouped by project (job); re-openable projects get a "reopen"
// action that restores the whole job for further editing in the Clip Generator.
export default function HistoryTab({ onReopenProject }) {
  const [videos, setVideos] = useState(null);
  const [projects, setProjects] = useState({});
  const [reopening, setReopening] = useState(null);
  const [reopenError, setReopenError] = useState('');
  const [error, setError] = useState('');
  const [deleting, setDeleting] = useState(null);
  const [localDrafts, setLocalDrafts] = useState(() => {
    try { return JSON.parse(localStorage.getItem('clipn_draft_jobs') || '{}'); }
    catch { return {}; }
  });

  useEffect(() => {
    apiJson('/api/history')
      .then((d) => setVideos(d.videos || []))
      .catch(() => setError('Could not load your library.'));
    apiJson('/api/projects')
      .then((d) => {
        const map = {};
        for (const p of d.projects || []) map[p.job_id] = p;
        setProjects(map);
      })
      .catch(() => {});
  }, []);

  // Group videos by job, preserving the newest-first order of /api/history.
  const groups = useMemo(() => {
    const byJob = new Map();
    for (const v of videos || []) {
      const key = v.job_id || v.id;
      if (!byJob.has(key)) byJob.set(key, []);
      byJob.get(key).push(v);
    }
    return [...byJob.entries()];
  }, [videos]);

  const handleReopen = async (jobId) => {
    if (!onReopenProject || reopening) return;
    setReopening(jobId);
    setReopenError('');
    try {
      await onReopenProject(jobId);
      setLocalDrafts((current) => {
        const next = { ...current };
        delete next[jobId];
        localStorage.setItem('clipn_draft_jobs', JSON.stringify(next));
        return next;
      });
      track('ProjectReopened');
    } catch (e) {
      setReopenError('Could not reopen this project. Please try again.');
      setReopening(null);
    }
  };

  const handleDelete = async (jobId, title) => {
    if (deleting || !window.confirm(`Delete project “${title || 'Project'}” and its clips?`)) return;
    setDeleting(jobId);
    try {
      const response = await apiFetch(`/api/projects/${encodeURIComponent(jobId)}`, { method: 'DELETE' });
      if (!response.ok) throw new Error('delete failed');
      setProjects((current) => {
        const next = { ...current };
        delete next[jobId];
        return next;
      });
      setVideos((current) => (current || []).filter((video) => video.job_id !== jobId));
      setLocalDrafts((current) => {
        const next = { ...current };
        delete next[jobId];
        localStorage.setItem('clipn_draft_jobs', JSON.stringify(next));
        return next;
      });
      track('ProjectDeleted');
    } catch {
      setError('Could not delete this project.');
    } finally {
      setDeleting(null);
    }
  };

  const fmtDate = (iso) => (iso ? new Date(iso).toLocaleDateString(undefined, { year: 'numeric', month: 'short', day: 'numeric' }) : '');

  if (videos === null && !error) {
    return <div className="flex justify-center py-20"><Loader2 className="animate-spin text-brass" /></div>;
  }

  return (
    <div className="h-full overflow-y-auto p-8 max-w-5xl mx-auto animate-fade">
      <p className="eyebrow mb-1.5">07 · HISTORY</p>
      <h1 className="font-display lowercase text-2xl text-ink mb-2">Your library</h1>
      <p className="text-muted text-sm mb-8 lowercase">
        Clips saved on this computer. They remain in local storage until you remove the project files. Reopen a project to keep editing its clips.
      </p>

      {error && <p className="text-danger text-sm">{error}</p>}
      {reopenError && <p className="text-danger text-sm mb-4">{reopenError}</p>}

      {videos && videos.length === 0 && Object.keys(projects).length === 0 && (
        <div className="text-center py-20 text-muted">
          <Film size={40} className="mx-auto mb-4 text-muted" />
          <p className="lowercase">No videos yet. Generate your first short from the Clip Generator.</p>
        </div>
      )}

      <div className="space-y-10">
        {[...new Set([...groups.map(([jobId]) => jobId), ...Object.keys(projects)])].map((jobId) => {
          const vids = groups.find(([key]) => key === jobId)?.[1] || [];
          const project = projects[jobId];
          return (
            <section key={jobId}>
              <div className="flex flex-wrap items-center justify-between gap-3 mb-4 pb-2 border-b border-rule">
                <div className="min-w-0">
                  <p className="text-sm text-ink font-medium truncate" title={project?.title || vids[0]?.title}>
                    {project?.title || vids[0]?.title || 'Project'}
                    {(project?.draft || localDrafts[jobId]) && <span className="ml-2 rounded-full bg-brass/10 px-2 py-0.5 text-[10px] text-brass uppercase tracking-wide">Draft</span>}
                  </p>
                  <p className="readout mt-0.5">
                    {fmtDate(vids[0]?.created_at)} · {vids.length} clip{vids.length === 1 ? '' : 's'}
                  </p>
                  {project?.source?.label && (
                    <p className="mt-1 text-xs text-muted truncate max-w-[36rem]" title={project.source.label}>
                      Source video: {project.source.label}
                    </p>
                  )}
                </div>
                <div className="flex items-center gap-2 shrink-0">
                  {project && onReopenProject && (
                    <button onClick={() => handleReopen(jobId)} disabled={!!reopening || !!deleting}
                      className="btn-ghost px-3 py-2 text-xs" title="Reopen project">
                      {reopening === jobId ? <><Loader2 size={14} className="animate-spin" /> reopening…</> : <><FolderOpen size={14} /> reopen project</>}
                    </button>
                  )}
                  <button onClick={() => handleDelete(jobId, project?.title || vids[0]?.title)} disabled={!!deleting || !!reopening}
                    className="btn-ghost px-3 py-2 text-xs text-danger hover:text-danger" title="Delete project">
                    {deleting === jobId ? <Loader2 size={14} className="animate-spin" /> : 'delete project'}
                  </button>
                </div>
              </div>
              {vids.length === 0 && <p className="text-sm text-muted">No clip files are available for this project.</p>}
              <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-4 gap-5">
                {vids.map((v) => (
                  <div key={v.id} className="card card-hover overflow-hidden group">
                    <div className="aspect-[9/16] bg-black">
                      <video src={v.view_url} controls preload="metadata" className="w-full h-full object-contain" />
                    </div>
                    <div className="p-3">
                      <p className="text-sm text-ink font-medium line-clamp-2 mb-1" title={v.title}>{v.title || 'Short'}</p>
                      <div className="flex items-center justify-between">
                        <span className="readout">{fmtDate(v.created_at)}</span>
                        <a href={v.download_url} className="text-micro font-mono uppercase text-brass hover:text-ink flex items-center gap-1 transition-colors" title="Download">
                          <Download size={14} /> Download
                        </a>
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            </section>
          );
        })}
      </div>
    </div>
  );
}
