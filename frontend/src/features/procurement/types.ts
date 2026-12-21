export type NoticeStatus = 'open' | 'closed' | 'cancelled' | 'awarded';

export type ProcurementSourceType = 'manual' | 'csv' | 'portal' | 'dataset' | 'other';

export type NoticeRole = 'issuer' | 'supplier';

export type MatchStatus = 'proposed' | 'confirmed' | 'rejected';

export type MatchDecision = 'confirm' | 'reject';

export type ImportJobStatus = 'completed' | 'completed_with_errors' | 'failed';

export type ImportMode = 'manual' | 'csv';

export type ImportSeverity = 'error' | 'warning' | 'info';

export interface Page<T> {
  items: T[];
  page: number;
  page_size: number;
  total: number;
  pages: number;
  has_next: boolean;
  has_previous: boolean;
}

export interface NoticeOrganizationRef {
  id: string;
  canonical_name: string;
  country: string;
  sector: string | null;
  status: string;
  registration_identifier: string | null;
}

export interface NoticeOrganizationLink {
  id: string;
  organization_id: string;
  organization: NoticeOrganizationRef;
  role: NoticeRole;
  recorded_name: string;
  match_status: MatchStatus;
  match_score: number | null;
  match_explanation: string | null;
  match_signals: Record<string, unknown> | null;
  match_method: string;
  source_record_id: string | null;
  reviewed_at: string | null;
  created_at: string;
  updated_at: string;
  allowed_review_actions: MatchDecision[];
}

export interface NoticeSummary {
  id: string;
  title: string;
  reference_number: string | null;
  issuing_organization_name: string | null;
  issuer_organization: NoticeOrganizationRef | null;
  supplier_count: number;
  category: string | null;
  estimated_value: number | null;
  currency: string | null;
  publication_date: string | null;
  submission_deadline: string | null;
  notice_status: NoticeStatus | null;
  location: string | null;
  source_name: string;
  source_type: ProcurementSourceType;
  source_identifier: string | null;
  source_url: string | null;
  first_seen_at: string;
  last_seen_at: string;
  last_changed_at: string | null;
  pending_match_count: number;
  created_at: string;
  updated_at: string;
}

export interface FieldProvenance {
  field: string;
  value: string | null;
  source_name: string | null;
  source_identifier: string | null;
  source_url: string | null;
  retrieved_at: string | null;
  version_id: string | null;
  import_job_id: string | null;
  changed_at: string | null;
}

export interface NoticeDetail extends NoticeSummary {
  description: string | null;
  source_document_id: string | null;
  source_document_title: string | null;
  dedupe_key: string;
  field_provenance: FieldProvenance[];
  organization_links: NoticeOrganizationLink[];
  version_count: number;
  latest_version_retrieved_at: string | null;
  created_event_at: string | null;
  allowed_actions: string[];
}

export interface NoticeVersion {
  id: string;
  notice_id: string;
  import_job_id: string | null;
  source_name: string;
  source_identifier: string | null;
  source_url: string | null;
  retrieved_at: string;
  content_hash: string;
  snapshot: Record<string, unknown>;
  raw_payload: Record<string, unknown> | null;
  change_summary: string | null;
  created_at: string;
}

export interface NoticeEvent {
  id: string;
  notice_id: string;
  notice_title: string | null;
  version_id: string | null;
  event_type: string;
  field_name: string | null;
  old_value: string | null;
  new_value: string | null;
  message: string;
  created_at: string;
}

export interface ImportIssue {
  row_number: number | null;
  severity: ImportSeverity;
  field: string | null;
  message: string;
  raw_value: string | null;
}

export interface CsvPreviewRow {
  row_number: number;
  title: string | null;
  reference_number: string | null;
  source_identifier: string | null;
  issuing_organization_name: string | null;
  category: string | null;
  estimated_value: number | null;
  currency: string | null;
  publication_date: string | null;
  submission_deadline: string | null;
  notice_status: NoticeStatus | null;
  location: string | null;
  source_url: string | null;
  action: string;
  existing_notice_id: string | null;
  issues: ImportIssue[];
}

export interface CsvPreviewResponse {
  source_name: string;
  file_name: string | null;
  total_rows: number;
  columns: string[];
  missing_required_columns: string[];
  valid_rows: number;
  error_rows: number;
  warning_count: number;
  new_notices: number;
  existing_notices: number;
  duplicate_rows_in_file: number;
  rows: CsvPreviewRow[];
  issues: ImportIssue[];
  truncated: boolean;
}

export interface ImportJob {
  id: string;
  source_name: string;
  source_type: ProcurementSourceType;
  mode: ImportMode;
  status: ImportJobStatus;
  file_name: string | null;
  total_rows: number;
  created_count: number;
  updated_count: number;
  unchanged_count: number;
  error_count: number;
  warning_count: number;
  summary: string | null;
  details: Record<string, unknown> | null;
  completed_at: string | null;
  created_at: string;
}

export interface ImportJobDetail extends ImportJob {
  errors: ImportIssue[];
}

export interface ImportResult {
  job: ImportJob;
  created_notices: number;
  updated_notices: number;
  unchanged_notices: number;
  error_rows: number;
  warning_count: number;
  notices: string[];
}

export interface SourceCapability {
  key: string;
  name: string;
  source_type: ProcurementSourceType;
  status: string;
  description: string;
  live_sync: boolean;
  notes: string[];
}

export interface SourceCapabilityList {
  items: SourceCapability[];
  monitoring_note: string;
}

export interface MonitoringSummary {
  total_notices: number;
  open_notices: number;
  closed_notices: number;
  awarded_notices: number;
  cancelled_notices: number;
  status_unknown: number;
  new_notices: number;
  updated_notices: number;
  closing_soon: number;
  recently_closed: number;
  pending_matches: number;
  notices_missing_source_url: number;
  new_window_days: number;
  closing_soon_window_days: number;
  recently_closed_window_days: number;
  generated_at: string;
}

export interface NoticeMatchReview {
  id: string;
  link_id: string;
  reviewer_id: string;
  reviewer_name: string | null;
  decision: MatchDecision;
  review_notes: string | null;
  created_at: string;
}

export interface NoticeCreate {
  title: string;
  reference_number?: string | null;
  source_identifier?: string | null;
  issuing_organization_name?: string | null;
  issuing_organization_id?: string | null;
  supplier_names?: string[];
  category?: string | null;
  description?: string | null;
  estimated_value?: number | null;
  currency?: string | null;
  publication_date?: string | null;
  submission_deadline?: string | null;
  notice_status?: NoticeStatus | null;
  location?: string | null;
  source_name?: string;
  source_type?: ProcurementSourceType;
  source_url?: string | null;
}

export interface CsvPreviewRequest {
  csv_text: string;
  source_name: string;
  source_type?: ProcurementSourceType;
  file_name?: string | null;
}

export interface NoticeVersionListResponse {
  items: NoticeVersion[];
  total: number;
}

export interface MatchReviewResponse {
  link: NoticeOrganizationLink;
  review: NoticeMatchReview;
}
