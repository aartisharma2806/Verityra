import { FileWarning, Link2 } from 'lucide-react';
import { Link } from 'react-router-dom';

import { Badge } from '../../components/ui/Badge';
import { formatIsoDate, formatIsoDateTime } from '../../lib/format';
import { evidenceTypeLabel, evidenceTypeTone } from './labels';
import type { EvidenceItem } from './types';

interface EvidenceCardProps {
  item: EvidenceItem;
  showExcerpt?: boolean;
}

export function SourceMetadata({ item }: { item: EvidenceItem }) {
  const { source } = item;
  return (
    <dl className="mt-2 grid grid-cols-1 gap-x-4 gap-y-1.5 text-[11.5px] sm:grid-cols-2">
      <div>
        <dt className="text-muted">Source</dt>
        <dd className="break-words text-ink">{source.source_name}</dd>
      </div>
      <div>
        <dt className="text-muted">Source document</dt>
        <dd className="break-words text-ink">{source.source_document_title ?? 'No document linked'}</dd>
      </div>
      <div>
        <dt className="text-muted">Source URL</dt>
        <dd className="break-all text-ink">
          {source.source_url ? (
            <a
              href={source.source_url}
              target="_blank"
              rel="noreferrer"
              className="inline-flex items-center gap-1 text-accent-strong hover:text-brand"
            >
              <Link2 className="h-3 w-3" aria-hidden="true" /> Open stored URL
            </a>
          ) : (
            'Not stored'
          )}
        </dd>
      </div>
      <div>
        <dt className="text-muted">Retrieved</dt>
        <dd className="text-ink">{formatIsoDateTime(source.retrieved_at)}</dd>
      </div>
    </dl>
  );
}

export function EvidenceCard({ item, showExcerpt = true }: EvidenceCardProps) {
  return (
    <li className="min-w-0 py-4">
      <div className="flex flex-col gap-2 sm:flex-row sm:items-start sm:justify-between">
        <div className="min-w-0">
          <div className="flex flex-wrap items-center gap-1.5">
            <Badge tone={evidenceTypeTone(item.evidence_type)}>{evidenceTypeLabel(item.evidence_type)}</Badge>
            {item.has_discrepancy ? (
              <Badge tone="discrepancy">
                <FileWarning className="h-3 w-3" aria-hidden="true" />
                {item.discrepancy_count > 1 ? `${item.discrepancy_count} findings` : 'Related finding'}
              </Badge>
            ) : null}
          </div>
          <Link
            to={`/evidence/${encodeURIComponent(item.id)}`}
            className="mt-1.5 block break-words text-[13.5px] font-semibold text-accent-strong hover:text-brand"
          >
            {item.title}
          </Link>
          <p className="text-[11.5px] text-muted">
            {item.organization ? item.organization.canonical_name : 'No organization linked'}
            {item.notice ? ` · ${item.notice.title}` : ''}
          </p>
        </div>
        <p className="shrink-0 text-[11px] text-muted">Recorded {formatIsoDate(item.occurred_at ?? item.created_at)}</p>
      </div>

      {showExcerpt && item.excerpt ? (
        <p className="mt-2 line-clamp-3 break-words text-[12.5px] leading-5 text-ink">{item.excerpt}</p>
      ) : null}
      {showExcerpt && !item.excerpt ? (
        <p className="mt-2 text-[11.5px] italic text-muted">No stored excerpt. Only metadata is available.</p>
      ) : null}

      {showExcerpt ? <SourceMetadata item={item} /> : null}
    </li>
  );
}
