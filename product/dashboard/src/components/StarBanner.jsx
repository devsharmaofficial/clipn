import { Github } from 'lucide-react';

export const REPO_URL = 'https://github.com/mutonby/openshorts';

// Keep source attribution visible without implying this product owns the
// upstream repository or asking users to endorse a different project.
export default function StarBanner({ message = 'Built on open source' }) {
  return (
    <a
      href={REPO_URL}
      target="_blank"
      rel="noopener noreferrer"
      className="flex items-center gap-2 px-3 py-2 rounded-input bg-paper3 border border-rule text-sm text-muted hover:text-ink transition-colors"
    >
      <Github size={14} className="shrink-0" />
      <span>{message} <span className="text-brass">View OpenShorts source (MIT)</span></span>
    </a>
  );
}
