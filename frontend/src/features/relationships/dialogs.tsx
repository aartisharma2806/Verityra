import * as Dialog from '@radix-ui/react-dialog';
import { CircleAlert, Info, X } from 'lucide-react';
import { useEffect, useState, type ReactNode } from 'react';

import { Button } from '../../components/ui/Button';
import { dialogContentClass, overlayClass } from '../../components/ui/overlays';
import { cn } from '../../lib/cn';
import {
  getOrganizationSourceRecords,
  listOrganizations,
} from '../organizations/api';
import { fieldClasses, isSafeHttpUrl, labelClasses } from '../organizations/labels';
import type { OrganizationResult, SourceRecord } from '../organizations/types';
import {
  addRelationshipEvidence,
  createRelationship,
  decideRelationship,
} from './api';
import {
  RELATIONSHIP_TYPE_LABELS,
  RELATIONSHIP_TYPE_VALUES,
  relationshipStatusLabel,
  relationshipTypeLabel,
} from './labels';
import type {
  EvidencePayload,
  RelationshipDetail,
  RelationshipReviewDecision,
  RelationshipType,
  RelationshipTypeInfo,
} from './types';

export interface EvidenceRecordOption {
  record: SourceRecord;
  organizationName: string;
}

function errorText(caught: unknown): string {
  if (caught instanceof Error) return caught.message;
  return 'The request did not complete.';
}

async function loadSourceRecords(
  organizations: { id: string; name: string }[],
  signal?: AbortSignal,
): Promise<EvidenceRecordOption[]> {
  const pages = await Promise.all(
    organizations.map((organization) =>
      getOrganizationSourceRecords(organization.id, { page_size: 100 }, signal).then((page) =>
        page.items.map((record) => ({ record, organizationName: organization.name })),
      ),
    ),
  );
  return pages.flat();
}

export function EvidenceInputs({
  records,
  recordId,
  claim,
  excerpt,
  url,
  disabled = false,
  loading = false,
  error = null,
  emptyMessage,
  onRetry,
  onRecordChange,
  onClaimChange,
  onExcerptChange,
  onUrlChange,
}: {
  records: EvidenceRecordOption[];
  recordId: string;
  claim: string;
  excerpt: string;
  url: string;
  disabled?: boolean;
  loading?: boolean;
  error?: string | null;
  emptyMessage?: string;
  onRetry?: () => void;
  onRecordChange: (recordId: string, record: SourceRecord | null) => void;
  onClaimChange: (value: string) => void;
  onExcerptChange: (value: string) => void;
  onUrlChange: (value: string) => void;
}) {
  const selected = records.find((option) => option.record.id === recordId) ?? null;
  const storedUrl = selected
    ? selected.record.source_url ?? selected.record.source_document?.url ?? null
    : null;

  return (
    <div className="space-y-3">
      <label className="block min-w-0">
        <span className={labelClasses}>Source record</span>
        {loading ? (
          <p className="rounded-control border border-line bg-canvas px-3 py-2 text-[12.5px] text-muted">
            Loading source records…
          </p>
        ) : error ? (
          <div className="flex flex-wrap items-center justify-between gap-2 rounded-control border border-discrepancy/40 bg-discrepancy-soft px-3 py-2 text-[12.5px] text-ink">
            <span className="min-w-0 break-words">{error}</span>
            {onRetry ? (
              <Button variant="secondary" size="sm" onClick={onRetry}>
                Try again
              </Button>
            ) : null}
          </div>
        ) : records.length === 0 ? (
          <p className="rounded-control border border-line bg-canvas px-3 py-2 text-[12.5px] text-muted">
            {emptyMessage ??
              'No source records are linked to these organizations. Add a source record first. Evidence cannot be entered without a stored source record.'}
          </p>
        ) : (
          <select
            value={recordId}
            onChange={(event) => {
              const nextId = event.target.value;
              const option = records.find((item) => item.record.id === nextId) ?? null;
              onRecordChange(nextId, option ? option.record : null);
            }}
            disabled={disabled}
            className={fieldClasses}
          >
            <option value="">Select a source record</option>
            {records.map((option) => (
              <option key={option.record.id} value={option.record.id}>
                {option.organizationName}: {option.record.source_name}
                {option.record.external_reference ? ` · ${option.record.external_reference}` : ''}
              </option>
            ))}
          </select>
        )}
      </label>

      {selected ? (
        <div className="rounded-control border border-line bg-canvas px-3 py-2.5 text-[11.5px] leading-4 text-muted">
          <p className="font-semibold text-ink">{selected.record.source_name}</p>
          {selected.record.external_reference ? (
            <p className="break-all font-mono text-[11px]">
              Reference {selected.record.external_reference}
            </p>
          ) : null}
          {selected.record.source_document?.title ? (
            <p className="mt-0.5 break-words">{selected.record.source_document.title}</p>
          ) : null}
          {selected.record.excerpt ? (
            <p className="mt-1.5 break-words text-ink">“{selected.record.excerpt}”</p>
          ) : (
            <p className="mt-1.5">No stored excerpt. Enter an excerpt below.</p>
          )}
          <p className="mt-1.5 break-all">
            {storedUrl ? `Stored source URL: ${storedUrl}` : 'No source URL stored'}
          </p>
        </div>
      ) : null}

      <label className="block min-w-0">
        <span className={labelClasses}>Claim supported by this evidence</span>
        <input
          type="text"
          value={claim}
          onChange={(event) => onClaimChange(event.target.value)}
          maxLength={500}
          disabled={disabled}
          placeholder="For example: Registry filing names the parent company."
          className={fieldClasses}
        />
      </label>

      <label className="block min-w-0">
        <span className={labelClasses}>Evidence excerpt</span>
        <textarea
          value={excerpt}
          onChange={(event) => onExcerptChange(event.target.value)}
          rows={3}
          maxLength={4000}
          disabled={disabled}
          placeholder="Leave empty to use the stored excerpt on the source record."
          className={cn(fieldClasses, 'h-auto resize-y py-2 leading-5')}
        />
      </label>

      <label className="block min-w-0">
        <span className={labelClasses}>Source URL (optional)</span>
        <input
          type="text"
          inputMode="url"
          value={url}
          onChange={(event) => onUrlChange(event.target.value)}
          maxLength={1000}
          disabled={disabled}
          placeholder="Leave empty to use the stored source URL."
          className={fieldClasses}
        />
        <span className="mt-1 block text-[11px] leading-4 text-muted">
          Use only a real http(s) URL from the source. Verityra never invents source URLs.
        </span>
      </label>
    </div>
  );
}

function DialogShell({
  open,
  onOpenChange,
  title,
  description,
  children,
  wide = false,
  busy = false,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  title: string;
  description: string;
  children: ReactNode;
  wide?: boolean;
  busy?: boolean;
}) {
  return (
    <Dialog.Root open={open} onOpenChange={(next) => (!busy ? onOpenChange(next) : undefined)}>
      <Dialog.Portal>
        <Dialog.Overlay className={overlayClass} />
        <Dialog.Content
          className={cn(
            dialogContentClass,
            'left-1/2 top-1/2 max-h-[calc(100vh-2rem)] w-[calc(100vw-2rem)] -translate-x-1/2 -translate-y-1/2 overflow-y-auto p-5 scrollbar-subtle',
            wide ? 'max-w-2xl' : 'max-w-md',
          )}
        >
          <div className="flex items-start justify-between gap-3">
            <div className="min-w-0">
              <p className="text-[11px] font-semibold uppercase tracking-[0.1em] text-muted">
                Relationship Graph
              </p>
              <Dialog.Title className="mt-1 text-[17px] font-semibold leading-6 tracking-[-0.015em] text-ink">
                {title}
              </Dialog.Title>
            </div>
            <Dialog.Close asChild>
              <button
                type="button"
                aria-label="Close dialog"
                disabled={busy}
                className="-mr-1 -mt-1 flex h-8 w-8 shrink-0 items-center justify-center rounded-control text-muted transition-colors hover:bg-brand-tint hover:text-brand focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent disabled:opacity-50"
              >
                <X className="h-4 w-4" aria-hidden="true" />
              </button>
            </Dialog.Close>
          </div>
          <Dialog.Description className="mt-2 text-[13px] leading-5 text-muted">
            {description}
          </Dialog.Description>
          {children}
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}

export function AddRelationshipDialog({
  open,
  onOpenChange,
  types,
  onCreated,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  types: RelationshipTypeInfo[];
  onCreated: (relationship: RelationshipDetail) => void;
}) {
  const [organizations, setOrganizations] = useState<OrganizationResult[] | null>(null);
  const [loadingOrgs, setLoadingOrgs] = useState(false);
  const [orgError, setOrgError] = useState<string | null>(null);
  const [orgReloadKey, setOrgReloadKey] = useState(0);
  const [sourceId, setSourceId] = useState('');
  const [targetId, setTargetId] = useState('');
  const [type, setType] = useState<'' | RelationshipType>('');
  const [description, setDescription] = useState('');
  const [records, setRecords] = useState<EvidenceRecordOption[]>([]);
  const [loadingRecords, setLoadingRecords] = useState(false);
  const [recordsError, setRecordsError] = useState<string | null>(null);
  const [recordReloadKey, setRecordReloadKey] = useState(0);
  const [recordId, setRecordId] = useState('');
  const [claim, setClaim] = useState('');
  const [excerpt, setExcerpt] = useState('');
  const [url, setUrl] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const typeOptions: RelationshipTypeInfo[] =
    types.length > 0
      ? types
      : RELATIONSHIP_TYPE_VALUES.map((value) => ({
          value,
          label: RELATIONSHIP_TYPE_LABELS[value],
          directed: value !== 'shared_address',
          description: '',
          caution: null,
        }));
  const selectedType = typeOptions.find((item) => item.value === type) ?? null;
  const sourceOrg = organizations?.find((item) => item.id === sourceId) ?? null;
  const targetOrg = organizations?.find((item) => item.id === targetId) ?? null;
  const sameOrg = Boolean(sourceId && targetId && sourceId === targetId);

  useEffect(() => {
    if (!open) return;
    setSourceId('');
    setTargetId('');
    setType('');
    setDescription('');
    setRecords([]);
    setRecordId('');
    setClaim('');
    setExcerpt('');
    setUrl('');
    setError(null);
    setOrgError(null);
    setRecordsError(null);
    const controller = new AbortController();
    setLoadingOrgs(true);
    listOrganizations({ page_size: 100, sort: 'name', order: 'asc' }, controller.signal)
      .then((page) => setOrganizations(page.items))
      .catch((caught: unknown) => {
        if (controller.signal.aborted) return;
        if (caught instanceof DOMException && caught.name === 'AbortError') return;
        setOrganizations(null);
        setOrgError(errorText(caught));
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoadingOrgs(false);
      });
    return () => controller.abort();
  }, [open, orgReloadKey]);

  useEffect(() => {
    if (!open) return;
    if (!sourceId || !targetId || sourceId === targetId || !sourceOrg || !targetOrg) {
      setRecords([]);
      setRecordId('');
      return;
    }
    const controller = new AbortController();
    setLoadingRecords(true);
    setRecordsError(null);
    setRecords([]);
    setRecordId('');
    setExcerpt('');
    setUrl('');
    loadSourceRecords(
      [
        { id: sourceOrg.id, name: sourceOrg.canonical_name },
        { id: targetOrg.id, name: targetOrg.canonical_name },
      ],
      controller.signal,
    )
      .then((options) => setRecords(options))
      .catch((caught: unknown) => {
        if (controller.signal.aborted) return;
        if (caught instanceof DOMException && caught.name === 'AbortError') return;
        setRecordsError(errorText(caught));
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoadingRecords(false);
      });
    return () => controller.abort();
  }, [open, sourceId, targetId, sourceOrg, targetOrg, recordReloadKey]);

  async function handleSubmit() {
    if (!sourceId || !targetId) {
      setError('Select both a source organization and a target organization.');
      return;
    }
    if (sameOrg) {
      setError('The source and target organizations must be different.');
      return;
    }
    if (!type) {
      setError('Select a relationship type.');
      return;
    }
    if (!description.trim()) {
      setError('Enter a short description of the documented link.');
      return;
    }
    if (!recordId) {
      setError('Select a source record for the required initial evidence.');
      return;
    }
    if (!claim.trim()) {
      setError('Describe the claim that the evidence supports.');
      return;
    }
    const evidence: EvidencePayload = {
      source_record_id: recordId,
      claim_supported: claim.trim(),
    };
    if (excerpt.trim()) evidence.evidence_excerpt = excerpt.trim();
    if (url.trim()) evidence.source_url = url.trim();

    setBusy(true);
    setError(null);
    try {
      const created = await createRelationship({
        source_organization_id: sourceId,
        target_organization_id: targetId,
        relationship_type: type,
        description: description.trim(),
        evidence: [evidence],
      });
      onOpenChange(false);
      onCreated(created);
    } catch (caught) {
      setError(errorText(caught));
    } finally {
      setBusy(false);
    }
  }

  return (
    <DialogShell
      open={open}
      onOpenChange={onOpenChange}
      title="Add proposed relationship"
      description="A new relationship starts as proposed, never verified. At least one stored source record is required as evidence, and evidence is traceable to that record."
      wide
      busy={busy}
    >
      <div className="mt-4 space-y-3">
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
          <label className="block min-w-0">
            <span className={labelClasses}>Source organization</span>
            <select
              value={sourceId}
              onChange={(event) => setSourceId(event.target.value)}
              disabled={busy || loadingOrgs}
              className={fieldClasses}
            >
              <option value="">{loadingOrgs ? 'Loading organizations…' : 'Select source organization'}</option>
              {(organizations ?? []).map((organization) => (
                <option key={organization.id} value={organization.id}>
                  {organization.canonical_name} · {organization.country}
                </option>
              ))}
            </select>
          </label>
          <label className="block min-w-0">
            <span className={labelClasses}>Target organization</span>
            <select
              value={targetId}
              onChange={(event) => setTargetId(event.target.value)}
              disabled={busy || loadingOrgs}
              className={fieldClasses}
            >
              <option value="">{loadingOrgs ? 'Loading organizations…' : 'Select target organization'}</option>
              {(organizations ?? []).map((organization) => (
                <option key={organization.id} value={organization.id}>
                  {organization.canonical_name} · {organization.country}
                </option>
              ))}
            </select>
          </label>
        </div>

        {orgError ? (
          <div className="flex flex-wrap items-center justify-between gap-2 rounded-control border border-discrepancy/40 bg-discrepancy-soft px-3 py-2 text-[12.5px] text-ink">
            <span className="min-w-0 break-words">{orgError}</span>
            <Button variant="secondary" size="sm" onClick={() => setOrgReloadKey((key) => key + 1)}>
              Try again
            </Button>
          </div>
        ) : null}

        {sameOrg ? (
          <p className="rounded-control border border-discrepancy/40 bg-discrepancy-soft px-3 py-2 text-[12.5px] text-ink">
            Source and target must be two different organizations. Self-links are not allowed.
          </p>
        ) : null}

        <label className="block min-w-0">
          <span className={labelClasses}>Relationship type</span>
          <select
            value={type}
            onChange={(event) => setType(event.target.value as '' | RelationshipType)}
            disabled={busy}
            className={fieldClasses}
          >
            <option value="">Select a relationship type</option>
            {typeOptions.map((item) => (
              <option key={item.value} value={item.value}>
                {item.label}
              </option>
            ))}
          </select>
        </label>

        {selectedType ? (
          <div className="flex items-start gap-2.5 rounded-control border border-line bg-brand-tint/50 px-3 py-2.5 text-[12px] leading-5 text-ink">
            <Info className="mt-0.5 h-3.5 w-3.5 shrink-0 text-accent-strong" aria-hidden="true" />
            <div className="min-w-0">
              <p>{selectedType.description}</p>
              {selectedType.caution ? <p className="mt-1 text-muted">{selectedType.caution}</p> : null}
            </div>
          </div>
        ) : null}

        <label className="block min-w-0">
          <span className={labelClasses}>Description</span>
          <textarea
            value={description}
            onChange={(event) => setDescription(event.target.value)}
            rows={2}
            maxLength={2000}
            disabled={busy}
            placeholder="Describe the documented link and its scope."
            className={cn(fieldClasses, 'h-auto resize-y py-2 leading-5')}
          />
        </label>

        <div className="rounded-card border border-line bg-canvas/60 p-3.5">
          <p className="text-[11px] font-semibold uppercase tracking-[0.08em] text-muted">
            Initial evidence (required)
          </p>
          <p className="mt-1 text-[12px] leading-5 text-muted">
            {sourceId && targetId && !sameOrg
              ? 'Choose a source record linked to the source or target organization.'
              : 'Select both organizations to load their source records.'}
          </p>
          <div className="mt-3">
            <EvidenceInputs
              records={records}
              recordId={recordId}
              claim={claim}
              excerpt={excerpt}
              url={url}
              disabled={busy || loadingRecords || !sourceId || !targetId || sameOrg}
              loading={loadingRecords}
              error={recordsError}
              emptyMessage={
                sourceId && targetId && !sameOrg
                  ? undefined
                  : 'Source records will load after you choose both organizations.'
              }
              onRetry={() => setRecordReloadKey((key) => key + 1)}
              onRecordChange={(nextId, record) => {
                setRecordId(nextId);
                setExcerpt(record?.excerpt ?? '');
                setUrl('');
              }}
              onClaimChange={setClaim}
              onExcerptChange={setExcerpt}
              onUrlChange={setUrl}
            />
          </div>
        </div>

        {error ? (
          <p
            role="alert"
            className="flex items-start gap-2 rounded-control border border-discrepancy/40 bg-discrepancy-soft px-3 py-2 text-[12.5px] leading-5 text-ink"
          >
            <CircleAlert className="mt-0.5 h-3.5 w-3.5 shrink-0 text-discrepancy" aria-hidden="true" />
            <span className="min-w-0 break-words">{error}</span>
          </p>
        ) : null}
      </div>

      <div className="mt-5 flex flex-col-reverse gap-2 sm:flex-row sm:justify-end">
        <Dialog.Close asChild>
          <Button variant="secondary" size="md" disabled={busy}>
            Cancel
          </Button>
        </Dialog.Close>
        <Button size="md" onClick={handleSubmit} disabled={busy || loadingOrgs}>
          {busy ? 'Creating…' : 'Create proposed relationship'}
        </Button>
      </div>
    </DialogShell>
  );
}

export function AddEvidenceDialog({
  open,
  onOpenChange,
  relationship,
  onAdded,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  relationship: RelationshipDetail | null;
  onAdded: () => void;
}) {
  const [records, setRecords] = useState<EvidenceRecordOption[]>([]);
  const [loadingRecords, setLoadingRecords] = useState(false);
  const [recordsError, setRecordsError] = useState<string | null>(null);
  const [recordReloadKey, setRecordReloadKey] = useState(0);
  const [recordId, setRecordId] = useState('');
  const [claim, setClaim] = useState('');
  const [excerpt, setExcerpt] = useState('');
  const [url, setUrl] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!open || !relationship) return;
    setRecordId('');
    setClaim('');
    setExcerpt('');
    setUrl('');
    setError(null);
    setRecordsError(null);
    setRecords([]);
    const controller = new AbortController();
    setLoadingRecords(true);
    loadSourceRecords(
      [
        { id: relationship.source_organization.id, name: relationship.source_organization.canonical_name },
        { id: relationship.target_organization.id, name: relationship.target_organization.canonical_name },
      ],
      controller.signal,
    )
      .then((options) => setRecords(options))
      .catch((caught: unknown) => {
        if (controller.signal.aborted) return;
        if (caught instanceof DOMException && caught.name === 'AbortError') return;
        setRecordsError(errorText(caught));
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoadingRecords(false);
      });
    return () => controller.abort();
  }, [open, relationship, recordReloadKey]);

  if (!relationship) return null;

  async function handleSubmit() {
    if (!recordId) {
      setError('Select a source record for this evidence.');
      return;
    }
    if (!claim.trim()) {
      setError('Describe the claim that the evidence supports.');
      return;
    }
    if (!relationship) return;
    const payload: EvidencePayload = {
      source_record_id: recordId,
      claim_supported: claim.trim(),
    };
    if (excerpt.trim()) payload.evidence_excerpt = excerpt.trim();
    if (url.trim()) payload.source_url = url.trim();
    setBusy(true);
    setError(null);
    try {
      await addRelationshipEvidence(relationship.id, payload);
      onOpenChange(false);
      onAdded();
    } catch (caught) {
      setError(errorText(caught));
    } finally {
      setBusy(false);
    }
  }

  return (
    <DialogShell
      open={open}
      onOpenChange={onOpenChange}
      title="Add relationship evidence"
      description="Attach another source-backed record to this proposed relationship. A source record can be attached only once to the same relationship."
      wide
      busy={busy}
    >
      <div className="mt-4 space-y-3">
        <div className="rounded-control border border-line bg-canvas px-3 py-2.5">
          <p className="text-[12.5px] font-semibold leading-5 text-ink">
            {relationshipTypeLabel(relationship.relationship_type)} · {relationshipStatusLabel(relationship.status)}
          </p>
          <p className="mt-0.5 break-words text-[12px] leading-5 text-muted">
            {relationship.source_organization.canonical_name} →{' '}
            {relationship.target_organization.canonical_name}
          </p>
        </div>

        <EvidenceInputs
          records={records}
          recordId={recordId}
          claim={claim}
          excerpt={excerpt}
          url={url}
          disabled={busy || loadingRecords}
          loading={loadingRecords}
          error={recordsError}
          onRetry={() => setRecordReloadKey((key) => key + 1)}
          onRecordChange={(nextId, record) => {
            setRecordId(nextId);
            setExcerpt(record?.excerpt ?? '');
            setUrl('');
          }}
          onClaimChange={setClaim}
          onExcerptChange={setExcerpt}
          onUrlChange={setUrl}
        />

        {error ? (
          <p
            role="alert"
            className="flex items-start gap-2 rounded-control border border-discrepancy/40 bg-discrepancy-soft px-3 py-2 text-[12.5px] leading-5 text-ink"
          >
            <CircleAlert className="mt-0.5 h-3.5 w-3.5 shrink-0 text-discrepancy" aria-hidden="true" />
            <span className="min-w-0 break-words">{error}</span>
          </p>
        ) : null}
      </div>

      <div className="mt-5 flex flex-col-reverse gap-2 sm:flex-row sm:justify-end">
        <Dialog.Close asChild>
          <Button variant="secondary" size="md" disabled={busy}>
            Cancel
          </Button>
        </Dialog.Close>
        <Button size="md" onClick={handleSubmit} disabled={busy || loadingRecords}>
          {busy ? 'Adding evidence…' : 'Add evidence'}
        </Button>
      </div>
    </DialogShell>
  );
}

const ACTION_COPY: Record<
  RelationshipReviewDecision,
  { title: string; description: string; confirm: string; success: string }
> = {
  submit_for_review: {
    title: 'Submit relationship for review?',
    description:
      'Records a review action from the demo reviewer. The relationship stays proposed until a reviewer verifies or rejects it.',
    confirm: 'Submit for review',
    success: 'Relationship submitted for review by the demo reviewer. It is still proposed.',
  },
  verify: {
    title: 'Verify this relationship?',
    description:
      'Marks the relationship verified. It needs at least one stored evidence row. A verified decision cannot be changed.',
    confirm: 'Confirm verification',
    success: 'Relationship verified by the demo reviewer. The graph now shows it as verified.',
  },
  reject: {
    title: 'Reject this relationship?',
    description:
      'Marks the relationship rejected. The record, its evidence and its review history stay available. A rejected decision cannot be changed.',
    confirm: 'Confirm rejection',
    success: 'Relationship rejected by the demo reviewer. Evidence and review history are kept.',
  },
};

export function RelationshipActionDialog({
  open,
  onOpenChange,
  action,
  relationship,
  onDone,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  action: RelationshipReviewDecision | null;
  relationship: RelationshipDetail | null;
  onDone: (message: string) => void;
}) {
  const [notes, setNotes] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (open) {
      setNotes('');
      setError(null);
    }
  }, [open, action]);

  if (!relationship || !action) return null;
  const copy = ACTION_COPY[action];
  const apiAction = action === 'submit_for_review' ? 'submit' : action;
  const isReject = action === 'reject';

  async function handleConfirm() {
    if (!relationship || !action) return;
    setBusy(true);
    setError(null);
    try {
      await decideRelationship(relationship.id, apiAction, notes);
      onOpenChange(false);
      onDone(copy.success);
    } catch (caught) {
      setError(errorText(caught));
    } finally {
      setBusy(false);
    }
  }

  return (
    <Dialog.Root open={open} onOpenChange={(next) => (!busy ? onOpenChange(next) : undefined)}>
      <Dialog.Portal>
        <Dialog.Overlay className={overlayClass} />
        <Dialog.Content
          className={cn(
            dialogContentClass,
            'left-1/2 top-1/2 max-h-[calc(100vh-2rem)] w-[calc(100vw-2rem)] max-w-md -translate-x-1/2 -translate-y-1/2 overflow-y-auto p-5 scrollbar-subtle',
          )}
        >
          <div className="flex items-start justify-between gap-3">
            <div className="min-w-0">
              <p className="text-[11px] font-semibold uppercase tracking-[0.1em] text-muted">
                Relationship Graph
              </p>
              <Dialog.Title className="mt-1 text-[17px] font-semibold leading-6 tracking-[-0.015em] text-ink">
                {copy.title}
              </Dialog.Title>
            </div>
            <Dialog.Close asChild>
              <button
                type="button"
                aria-label="Close dialog"
                disabled={busy}
                className="-mr-1 -mt-1 flex h-8 w-8 shrink-0 items-center justify-center rounded-control text-muted transition-colors hover:bg-brand-tint hover:text-brand focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent disabled:opacity-50"
              >
                <X className="h-4 w-4" aria-hidden="true" />
              </button>
            </Dialog.Close>
          </div>

          <Dialog.Description className="mt-2 text-[13px] leading-5 text-muted">
            {copy.description}
          </Dialog.Description>

          <div className="mt-4 rounded-control border border-line bg-canvas px-3 py-2.5">
            <p className="text-[11px] font-semibold uppercase tracking-[0.08em] text-muted">
              {relationshipTypeLabel(relationship.relationship_type)}
            </p>
            <p className="mt-0.5 break-words text-[12.5px] font-semibold leading-5 text-ink">
              {relationship.source_organization.canonical_name}
            </p>
            <p className="text-[11px] font-semibold uppercase tracking-[0.1em] text-muted">
              {relationship.directed ? 'to' : 'and'}
            </p>
            <p className="break-words text-[12.5px] font-semibold leading-5 text-ink">
              {relationship.target_organization.canonical_name}
            </p>
            <p className="mt-1.5 text-[11.5px] text-muted">
              {relationship.evidence_count} stored {relationship.evidence_count === 1 ? 'evidence row' : 'evidence rows'}
            </p>
          </div>

          {action === 'verify' && relationship.evidence_count === 0 ? (
            <p className="mt-3 rounded-control border border-discrepancy/40 bg-discrepancy-soft px-3 py-2 text-[12.5px] leading-5 text-ink">
              This relationship has no stored evidence and cannot be verified.
            </p>
          ) : null}

          <label className="mt-4 block">
            <span className="mb-1 block text-[11px] font-semibold uppercase tracking-[0.08em] text-muted">
              Review notes (optional)
            </span>
            <textarea
              value={notes}
              onChange={(event) => setNotes(event.target.value)}
              rows={3}
              maxLength={2000}
              disabled={busy}
              placeholder="Record the reason for this action and the evidence checked."
              className={cn(fieldClasses, 'h-auto resize-y py-2 leading-5')}
            />
            <span className="mt-1 block text-right text-[11px] text-muted">{notes.length} / 2000</span>
          </label>

          {error ? (
            <p
              role="alert"
              className="mt-3 flex items-start gap-2 rounded-control border border-discrepancy/40 bg-discrepancy-soft px-3 py-2 text-[12.5px] leading-5 text-ink"
            >
              <CircleAlert className="mt-0.5 h-3.5 w-3.5 shrink-0 text-discrepancy" aria-hidden="true" />
              <span className="min-w-0 break-words">{error}</span>
            </p>
          ) : null}

          <p className="mt-3 text-[11px] leading-4 text-muted">
            Authentication is not built yet. Actions are recorded under the seeded reviewer account
            (Idris Bello).
          </p>

          <div className="mt-4 flex flex-col-reverse gap-2 sm:flex-row sm:justify-end">
            <Dialog.Close asChild>
              <Button variant="secondary" size="md" disabled={busy}>
                Cancel
              </Button>
            </Dialog.Close>
            <Button
              size="md"
              onClick={handleConfirm}
              disabled={busy || (action === 'verify' && relationship.evidence_count === 0)}
              className={cn(
                isReject &&
                  'border border-discrepancy/50 bg-discrepancy-soft text-ink hover:bg-discrepancy-soft/80',
              )}
            >
              {busy ? 'Saving…' : copy.confirm}
            </Button>
          </div>
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}

export function isSafeRelationshipUrl(value: string | null | undefined): value is string {
  return isSafeHttpUrl(value);
}
