export type ReportStatus = 'draft' | 'in_review' | 'final';
export type ReportItemType = 'organization' | 'procurement_notice' | 'evidence' | 'discrepancy';

export interface Page<T> {
  items: T[];
  page: number;
  page_size: number;
  total: number;
  pages: number;
  has_next: boolean;
  has_previous: boolean;
}

export interface ReportItem {
  id: string;
  item_type: ReportItemType;
  item_ref: string;
  item_id: string | null;
  label: string;
  note: string | null;
  snapshot: Record<string, unknown>;
  position: number;
  created_at: string;
}

export interface ReportFindingSource {
  label: string;
  source_name: string | null;
  source_url: string | null;
  source_document_title: string | null;
  retrieved_at: string | null;
  value: string | null;
}

export interface ReportSection {
  key: string;
  title: string;
  kind: string;
  items: Record<string, unknown>[];
  source_references: ReportFindingSource[];
  note: string;
}

export interface ReportSummary {
  id: string;
  title: string;
  description: string | null;
  status: ReportStatus;
  item_count: number;
  created_by_name: string | null;
  created_at: string;
  updated_at: string;
}

export interface ReportDetail extends ReportSummary {
  analyst_observations: string | null;
  findings: string | null;
  created_by_id: string | null;
  items: ReportItem[];
  sections: ReportSection[];
  limitations: string[];
  source_references: ReportFindingSource[];
}

export interface ReportExport {
  report_id: string;
  file_name: string;
  media_type: string;
  content: string;
  generated_at: string;
}

export interface ReportCreateRequest {
  title: string;
  description?: string | null;
  analyst_observations?: string | null;
  findings?: string | null;
  status?: ReportStatus;
  items?: { item_type: ReportItemType; item_ref: string; note?: string | null }[];
}
