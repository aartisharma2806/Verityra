import type { BadgeTone } from '../../components/ui/Badge';
import type { RelationshipReviewDecision, RelationshipStatus, RelationshipType } from './types';

export const RELATIONSHIP_TYPE_LABELS: Record<RelationshipType, string> = {
  parent_organization: 'Parent organization',
  subsidiary: 'Subsidiary',
  ownership: 'Ownership',
  director_leadership: 'Director or leadership',
  shared_address: 'Shared address',
  procurement_supplier: 'Procurement or supplier',
  other: 'Other documented relationship',
};

export const RELATIONSHIP_TYPE_EDGE_LABELS: Record<RelationshipType, string> = {
  parent_organization: 'Parent',
  subsidiary: 'Subsidiary',
  ownership: 'Ownership',
  director_leadership: 'Leadership',
  shared_address: 'Shared address',
  procurement_supplier: 'Supplier',
  other: 'Other link',
};

export const RELATIONSHIP_TYPE_VALUES: RelationshipType[] = [
  'parent_organization',
  'subsidiary',
  'ownership',
  'director_leadership',
  'shared_address',
  'procurement_supplier',
  'other',
];

export const RELATIONSHIP_STATUS_LABELS: Record<RelationshipStatus, string> = {
  proposed: 'Proposed',
  verified: 'Verified',
  rejected: 'Rejected',
};

export const RELATIONSHIP_STATUS_TONES: Record<RelationshipStatus, BadgeTone> = {
  proposed: 'pending',
  verified: 'verified',
  rejected: 'discrepancy',
};

export const RELATIONSHIP_STATUS_OPTIONS: { value: '' | RelationshipStatus; label: string }[] = [
  { value: '', label: 'All statuses' },
  { value: 'proposed', label: RELATIONSHIP_STATUS_LABELS.proposed },
  { value: 'verified', label: RELATIONSHIP_STATUS_LABELS.verified },
  { value: 'rejected', label: RELATIONSHIP_STATUS_LABELS.rejected },
];

export const RELATIONSHIP_DECISION_LABELS: Record<RelationshipReviewDecision, string> = {
  submit_for_review: 'Submitted for review',
  verify: 'Verified',
  reject: 'Rejected',
};

export const RELATIONSHIP_DECISION_TONES: Record<RelationshipReviewDecision, BadgeTone> = {
  submit_for_review: 'lavender',
  verify: 'verified',
  reject: 'discrepancy',
};

export function isRelationshipType(value: string): value is RelationshipType {
  return value in RELATIONSHIP_TYPE_LABELS;
}

export function isRelationshipStatus(value: string): value is RelationshipStatus {
  return value in RELATIONSHIP_STATUS_LABELS;
}

export function relationshipTypeLabel(value: string): string {
  return isRelationshipType(value) ? RELATIONSHIP_TYPE_LABELS[value] : value.replace(/_/g, ' ');
}

export function relationshipTypeEdgeLabel(value: string): string {
  return isRelationshipType(value) ? RELATIONSHIP_TYPE_EDGE_LABELS[value] : value.replace(/_/g, ' ');
}

export function relationshipStatusLabel(value: string): string {
  return isRelationshipStatus(value) ? RELATIONSHIP_STATUS_LABELS[value] : value.replace(/_/g, ' ');
}

export function relationshipStatusTone(value: string): BadgeTone {
  return isRelationshipStatus(value) ? RELATIONSHIP_STATUS_TONES[value] : 'outline';
}
