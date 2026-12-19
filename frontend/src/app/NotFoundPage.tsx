import { ArrowLeft, SearchX } from 'lucide-react';
import { Link } from 'react-router-dom';

import { Card, CardContent } from '../components/ui/Card';

export function NotFoundPage() {
  return (
    <div className="animate-fade-up flex min-h-[60vh] items-center justify-center">
      <Card className="w-full max-w-lg">
        <CardContent className="flex flex-col items-center py-10 text-center">
          <span className="flex h-12 w-12 items-center justify-center rounded-card bg-accent-tint text-accent-strong">
            <SearchX className="h-5 w-5" aria-hidden="true" />
          </span>
          <p className="mt-4 text-[11px] font-semibold uppercase tracking-[0.1em] text-muted">
            404 · Page not found
          </p>
          <h1 className="mt-1.5 text-xl font-semibold tracking-[-0.02em] text-ink">
            We cannot find this page
          </h1>
          <p className="mt-2 max-w-sm text-[13px] leading-5 text-muted">
            The address may be wrong, or the record may not exist in this demo workspace.
          </p>
          <Link
            to="/overview"
            className="mt-5 inline-flex h-9 items-center justify-center gap-2 rounded-control bg-brand px-3.5 text-[13px] font-semibold text-white transition-colors hover:bg-brand-deep focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent"
          >
            <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
            Back to Overview
          </Link>
        </CardContent>
      </Card>
    </div>
  );
}
