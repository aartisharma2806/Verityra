export type EvidenceType =
  | 'source_record'
  | 'source_document'
  | 'organization_alias'
  | 'relationship_evidence'
  | 'notice_version'
  | 'notice_event'
  | 'discrepancy';

export interface Page<T> {
  items: T[];
  page: number;
  page_size: number;
  total: number;
  pages: number;
  has_next: boolean;
  has_previous: boolean;
}

export interface EvidenceOrganizationRef {
  id: string;
  canonical_name: string;
  country: string;
}

export interface EvidenceNoticeRef {
  id: string;
  title: string;
  reference_number: string | null;
}

export interface EvidenceSourceRef {
  source_document_id: string | null;
  source_document_title: string | null;
  source_name: string;
  source_type: string;
  source_url: string | null;
  external_reference: string | null;
  retrieved_at: string | null;
  publication_date: string | null;
}

export interface EvidenceItem {
  id: string;
  evidence_type: EvidenceType;
  title: string;
  excerpt: string | null;
  description: string | null;
  source: EvidenceSourceRef;
  organization: EvidenceOrganizationRef | null;
  notice: EvidenceNoticeRef | null;
  occurred_at: string | null;
  created_at: string | null;
  has_discrepancy: boolean;
  discrepancy_count: number;
  provenance_note: string | null;
  missing_information: string[];
}

export interface EvidenceDetail extends EvidenceItem {
  related_evidence: EvidenceItem[];
  related_discrepancies: { id: string; category: string; status: string; summary: string; field_name: string }[];
  version_history: { id: string; source_name: string; retrieved_at: string; change_summary: string | null; content_hash: string }[];
  original_content: string | null;
  content_available: boolean;
  content_unavailable_reason: string | null;
}

export interface EvidenceSummary {
  total_evidence: number;
  source_documents: number;
  organization_linked: number;
  notice_linked: number;
  discrepancy_linked: number;
  recently_added: number;
  recent_window_days: number;
  counts_by_type: {
    source_records: number;
    source_documents: number;
    organization_aliases: number;
    relationship_evidence: number;
    notice_versions: number;
    notice_events: number;
    discrepancies: number;
  };
  generated_at: string;
  notes: string[];
}
