export type RelationshipType =
  | 'parent_organization'
  | 'subsidiary'
  | 'ownership'
  | 'director_leadership'
  | 'shared_address'
  | 'procurement_supplier'
  | 'other';

export type RelationshipStatus = 'proposed' | 'verified' | 'rejected';

export type RelationshipReviewDecision = 'submit_for_review' | 'verify' | 'reject';

export interface RelationshipTypeInfo {
  value: RelationshipType;
  label: string;
  directed: boolean;
  description: string;
  caution: string | null;
}

export interface RelationshipOrganizationRef {
  id: string;
  canonical_name: string;
  country: string;
  sector: string | null;
  status: 'active' | 'under_review' | 'inactive';
  registration_identifier: string | null;
}

export interface RelationshipEvidence {
  id: string;
  relationship_id: string;
  source_record_id: string;
  source_document_id: string | null;
  source_document_title: string | null;
  source_name: string;
  source_type: string;
  external_reference: string | null;
  evidence_excerpt: string;
  source_url: string | null;
  retrieved_at: string | null;
  claim_supported: string;
  created_at: string;
}

export interface RelationshipReview {
  id: string;
  relationship_id: string;
  reviewer_id: string;
  reviewer_name: string | null;
  decision: RelationshipReviewDecision;
  review_notes: string | null;
  created_at: string;
}

export interface RelationshipSummary {
  id: string;
  source_organization: RelationshipOrganizationRef;
  target_organization: RelationshipOrganizationRef;
  relationship_type: RelationshipType;
  directed: boolean;
  description: string;
  status: RelationshipStatus;
  evidence_count: number;
  created_at: string;
  updated_at: string;
}

export interface RelationshipDetail extends RelationshipSummary {
  evidence: RelationshipEvidence[];
  review_history: RelationshipReview[];
  allowed_actions: RelationshipReviewDecision[];
  type_caution: string | null;
}

export interface RelationshipStats {
  total: number;
  proposed: number;
  verified: number;
  rejected: number;
  evidence_total: number;
}

export interface GraphNode {
  id: string;
  canonical_name: string;
  country: string;
  sector: string | null;
  status: 'active' | 'under_review' | 'inactive';
  registration_identifier: string | null;
  address: string | null;
}

export interface GraphEdge {
  id: string;
  source_organization_id: string;
  target_organization_id: string;
  relationship_type: RelationshipType;
  directed: boolean;
  status: RelationshipStatus;
  description: string;
  evidence_count: number;
  created_at: string;
  updated_at: string;
}

export interface GraphResponse {
  nodes: GraphNode[];
  edges: GraphEdge[];
  node_count: number;
  edge_count: number;
  focus_organization_id: string | null;
  depth: number;
  status_filter: RelationshipStatus | null;
  type_filter: RelationshipType | null;
}

export interface EvidencePayload {
  source_record_id: string;
  claim_supported: string;
  evidence_excerpt?: string;
  source_url?: string;
}

export interface RelationshipCreatePayload {
  source_organization_id: string;
  target_organization_id: string;
  relationship_type: RelationshipType;
  description: string;
  evidence: EvidencePayload[];
}
