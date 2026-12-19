export type ReviewStatus = 'pending' | 'accepted' | 'rejected' | 'deferred';
export type ReviewDecision = 'accept' | 'reject' | 'defer';
export type SignalStatus = 'agree' | 'similar' | 'partial' | 'different' | 'disagree' | 'conflict' | 'missing';

export interface CandidateOrganizationBrief {
  id: string;
  canonical_name: string;
  normalized_name: string;
  registration_identifier: string | null;
  country: string;
  sector: string | null;
  address: string | null;
  status: 'active' | 'under_review' | 'inactive';
}

export interface MatchSignal {
  key: string;
  label: string;
  weight: number;
  status: SignalStatus;
  value: number | null;
  contribution: number;
  detail: string;
  conflict: boolean;
}

export interface ConflictItem {
  key: string;
  label: string;
  detail: string;
}

export interface CandidateSummary {
  id: string;
  organization_a: CandidateOrganizationBrief;
  organization_b: CandidateOrganizationBrief;
  match_score: number;
  review_status: ReviewStatus;
  identifier_conflict: boolean;
  top_signals: MatchSignal[];
  match_explanation: string;
  created_at: string;
  updated_at: string;
}

export interface CandidateAlias {
  id: string;
  alias: string;
  alias_type: string;
}

export interface CandidateOrganization {
  id: string;
  canonical_name: string;
  normalized_name: string;
  normalized_aliases: string[];
  aliases: CandidateAlias[];
  registration_identifier: string | null;
  identifier_type: string | null;
  country: string;
  sector: string | null;
  address: string | null;
  website: string | null;
  description: string | null;
  status: 'active' | 'under_review' | 'inactive';
  created_at: string;
  updated_at: string;
}

export interface ReviewHistoryItem {
  id: string;
  candidate_id: string;
  reviewer_id: string;
  reviewer_name: string | null;
  decision: ReviewDecision;
  review_notes: string | null;
  created_at: string;
}

export interface NameComparison {
  score: number;
  string_similarity: number;
  token_similarity: number;
  source_a: 'name' | 'alias';
  value_a: string;
  normalized_a: string;
  source_b: 'name' | 'alias';
  value_b: string;
  normalized_b: string;
  shared_tokens: string[];
  only_a_tokens: string[];
  only_b_tokens: string[];
}

export interface CandidateDetail {
  id: string;
  organization_a: CandidateOrganization;
  organization_b: CandidateOrganization;
  match_score: number;
  review_status: ReviewStatus;
  match_explanation: string;
  identifier_conflict: boolean;
  signals: MatchSignal[];
  conflicts: ConflictItem[];
  missing: string[];
  generated_by: string[];
  blocking_reasons: string[];
  name_comparison: NameComparison;
  weights: Record<string, number>;
  identifier_conflict_penalty: number;
  method: string;
  score_scale: string;
  allowed_actions: ReviewDecision[];
  review_history: ReviewHistoryItem[];
  created_at: string;
  updated_at: string;
}

export interface CandidateStats {
  total: number;
  pending: number;
  accepted: number;
  rejected: number;
  deferred: number;
}

export interface CandidateGenerateResult {
  organizations_scanned: number;
  blocks_considered: number;
  blocks_skipped: number;
  pairs_evaluated: number;
  pairs_below_threshold: number;
  candidates_created: number;
  candidates_skipped_existing: number;
  threshold: number;
  weights: Record<string, number>;
}
