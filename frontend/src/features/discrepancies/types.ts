export type DiscrepancyCategory =
  | 'organization_name_inconsistency'
  | 'organization_identifier_conflict'
  | 'organization_address_inconsistency'
  | 'organization_country_inconsistency'
  | 'organization_website_inconsistency'
  | 'procurement_field_change';

export type DiscrepancyStatus =
  | 'pending'
  | 'investigating'
  | 'confirmed'
  | 'rejected'
  | 'deferred'
  | 'resolved';

export type DiscrepancySeverity = 'low' | 'medium' | 'high';
export type DiscrepancyAction = 'investigate' | 'confirm' | 'reject' | 'defer' | 'resolve' | 'note';

export interface Page<T> {
  items: T[];
  page: number;
  page_size: number;
  total: number;
  pages: number;
  has_next: boolean;
  has_previous: boolean;
}

export interface DiscrepancyOrganizationRef {
  id: string;
  canonical_name: string;
  country: string;
  registration_identifier: string | null;
}

export interface DiscrepancyNoticeRef {
  id: string;
  title: string;
  reference_number: string | null;
}

export interface DiscrepancySummary {
  id: string;
  category: DiscrepancyCategory;
  entity_type: 'organization' | 'procurement_notice';
  organization: DiscrepancyOrganizationRef | null;
  notice: DiscrepancyNoticeRef | null;
  field_name: string;
  severity: DiscrepancySeverity;
  status: DiscrepancyStatus;
  summary: string;
  current_values: Record<string, string | null>;
  evidence_count: number;
  detection_count: number;
  first_detected_at: string;
  last_detected_at: string;
  superseded_by_id: string | null;
}

export interface DiscrepancyEvidenceRead {
  id: string;
  side: 'a' | 'b';
  source_record_id: string | null;
  notice_version_id: string | null;
  source_document_id: string | null;
  source_document_title: string | null;
  source_name: string;
  source_type: string | null;
  value_text: string;
  excerpt: string | null;
  source_url: string | null;
  source_identifier: string | null;
  retrieved_at: string | null;
  created_at: string;
}

export interface DiscrepancyReviewRead {
  id: string;
  reviewer_id: string;
  reviewer_name: string | null;
  decision: DiscrepancyAction;
  from_status: DiscrepancyStatus | null;
  to_status: DiscrepancyStatus;
  review_notes: string | null;
  created_at: string;
}

export interface DiscrepancyDetail extends DiscrepancySummary {
  detection_reason: string;
  rule_version: string;
  evidence: DiscrepancyEvidenceRead[];
  review_history: DiscrepancyReviewRead[];
  allowed_actions: DiscrepancyAction[];
  status_note: string;
  superseded_by: string | null;
}

export interface DiscrepancyListResponse extends Page<DiscrepancySummary> {}

export interface DiscrepancySummaryResponse {
  counts: {
    total: number;
    pending: number;
    investigating: number;
    confirmed: number;
    rejected: number;
    deferred: number;
    resolved: number;
  };
  by_category: Record<string, number>;
  by_severity: Record<string, number>;
  superseded: number;
  generated_at: string;
}

export interface DetectionResponse {
  scanned_organizations: number;
  scanned_notices: number;
  created: number;
  updated: number;
  superseded: number;
  unchanged: number;
  findings_by_category: Record<string, number>;
  generated_at: string;
  rules: string[];
  notes: string[];
}
