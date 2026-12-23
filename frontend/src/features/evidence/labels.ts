import type { BadgeTone } from '../../components/ui/Badge';
import type { EvidenceType } from './types';

export const EVIDENCE_TYPE_LABELS: Record<EvidenceType, string> = {
  source_record: 'Source record',
  source_document: 'Source document',
  organization_alias: 'Alias or identifier',
  relationship_evidence: 'Relationship evidence',
  notice_version: 'Notice version',
  notice_event: 'Notice event',
  discrepancy: 'Discrepancy finding',
};

export const EVIDENCE_TYPE_TONES: Record<EvidenceType, BadgeTone> = {
  source_record: 'accent',
  source_document: 'neutral',
  organization_alias: 'lavender',
  relationship_evidence: 'neutral',
  notice_version: 'accent',
  notice_event: 'outline',
  discrepancy: 'discrepancy',
};

export const SOURCE_TYPE_OPTIONS = [
  { value: '', label: 'All source types' },
  { value: 'registry', label: 'Registry' },
  { value: 'procurement', label: 'Procurement' },
  { value: 'gazette', label: 'Gazette' },
  { value: 'award', label: 'Award' },
  { value: 'manual', label: 'Manual entry' },
  { value: 'other', label: 'Other' },
];

export function evidenceTypeLabel(value: string): string {
  return EVIDENCE_TYPE_LABELS[value as EvidenceType] ?? value.replace(/_/g, ' ');
}

export function evidenceTypeTone(value: string): BadgeTone {
  return EVIDENCE_TYPE_TONES[value as EvidenceType] ?? 'outline';
}
