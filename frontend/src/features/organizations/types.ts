export type OrganizationStatus = 'active' | 'under_review' | 'inactive';

export type AliasType =
  | 'legal_name'
  | 'trading_name'
  | 'former_name'
  | 'translation'
  | 'abbreviation'
  | 'other';

export type SourceType = 'registry' | 'procurement' | 'gazette' | 'award' | 'manual' | 'other';

export type DocumentType =
  | 'registry_filing'
  | 'procurement_notice'
  | 'gazette_notice'
  | 'award_notice'
  | 'other';

export interface Organization {
  id: string;
  canonical_name: string;
  registration_identifier: string | null;
  identifier_type: string | null;
  country: string;
  sector: string | null;
  address: string | null;
  website: string | null;
  description: string | null;
  status: OrganizationStatus;
  alias_count: number;
  source_count: number;
  created_at: string;
  updated_at: string;
}

/** An organization row with optional search match details. */
export interface OrganizationResult extends Organization {
  matched_on?: 'name' | 'alias' | 'identifier' | 'country' | 'sector';
  matched_alias?: string | null;
}

export interface Page<T> {
  items: T[];
  page: number;
  page_size: number;
  total: number;
  pages: number;
  has_next: boolean;
  has_previous: boolean;
}

export interface OrganizationAlias {
  id: string;
  organization_id: string;
  alias: string;
  alias_type: AliasType;
  source_document_id: string | null;
  created_at: string;
  updated_at: string;
}

export interface OrganizationAliasList {
  items: OrganizationAlias[];
  total: number;
}

export interface SourceDocumentBrief {
  id: string;
  title: string;
  source_name: string;
  document_type: DocumentType;
  url: string | null;
  publication_date: string | null;
}

export interface SourceRecord {
  id: string;
  organization_id: string;
  source_document_id: string | null;
  source_name: string;
  source_type: SourceType;
  external_reference: string | null;
  source_url: string | null;
  retrieved_at: string | null;
  excerpt: string | null;
  source_document: SourceDocumentBrief | null;
  created_at: string;
  updated_at: string;
}
