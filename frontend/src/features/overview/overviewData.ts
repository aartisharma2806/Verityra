import { CHART_COLORS } from '../../components/charts/chartTokens';

export type KpiId = 'organizations' | 'review' | 'relationships' | 'notices' | 'discrepancies';

export interface KpiDatum {
  id: KpiId;
  label: string;
  value: number;
  hint: string;
}

export interface ResolutionDatum {
  month: string;
  accepted: number;
  deferred: number;
  rejected: number;
}

export interface ReviewBand {
  label: string;
  value: number;
  color: string;
}

export interface NoticeTrendDatum {
  month: string;
  newNotices: number;
  awards: number;
}

export interface EvidenceUpdate {
  id: string;
  source: string;
  title: string;
  organization: string;
  time: string;
  tag: 'new' | 'updated' | 'linked';
}

export interface ResearchActivityItem {
  id: string;
  actor: string;
  action: string;
  target: string;
  time: string;
}

export interface DiscrepancySummary {
  id: string;
  field: string;
  organization: string;
  valueA: string;
  valueB: string;
  severity: 'high' | 'medium' | 'low';
}

export interface OverviewData {
  kpis: KpiDatum[];
  resolutionActivity: ResolutionDatum[];
  reviewQueue: {
    total: number;
    bands: ReviewBand[];
  };
  noticeTrends: NoticeTrendDatum[];
  evidenceUpdates: EvidenceUpdate[];
  researchActivity: ResearchActivityItem[];
  discrepancies: DiscrepancySummary[];
}

/**
 * Milestone 1 demo dataset. Every value on the Overview page is sample data.
 * It is not derived from live sources and must stay labelled as demo data.
 */
export const DEMO_OVERVIEW: OverviewData = {
  kpis: [
    {
      id: 'organizations',
      label: 'Total organizations',
      value: 248,
      hint: '+12 this quarter · 4 registries',
    },
    {
      id: 'review',
      label: 'Records awaiting review',
      value: 17,
      hint: '5 high confidence · 12 other',
    },
    {
      id: 'relationships',
      label: 'Verified relationships',
      value: 63,
      hint: '+7 confirmed this month',
    },
    {
      id: 'notices',
      label: 'Active procurement notices',
      value: 34,
      hint: '12 close within 14 days',
    },
    {
      id: 'discrepancies',
      label: 'Open discrepancies',
      value: 9,
      hint: '3 high severity · oldest 6 days',
    },
  ],
  resolutionActivity: [
    { month: 'Jul', accepted: 5, deferred: 3, rejected: 2 },
    { month: 'Aug', accepted: 7, deferred: 2, rejected: 2 },
    { month: 'Sep', accepted: 9, deferred: 4, rejected: 3 },
    { month: 'Oct', accepted: 8, deferred: 3, rejected: 2 },
    { month: 'Nov', accepted: 11, deferred: 5, rejected: 4 },
    { month: 'Dec', accepted: 6, deferred: 2, rejected: 1 },
  ],
  reviewQueue: {
    total: 17,
    bands: [
      { label: 'High confidence', value: 5, color: CHART_COLORS.accent },
      { label: 'Medium confidence', value: 8, color: CHART_COLORS.violetSoft },
      { label: 'Low confidence', value: 4, color: CHART_COLORS.lavender },
    ],
  },
  noticeTrends: [
    { month: 'Jul', newNotices: 14, awards: 4 },
    { month: 'Aug', newNotices: 18, awards: 6 },
    { month: 'Sep', newNotices: 16, awards: 5 },
    { month: 'Oct', newNotices: 22, awards: 7 },
    { month: 'Nov', newNotices: 19, awards: 6 },
    { month: 'Dec', newNotices: 12, awards: 3 },
  ],
  evidenceUpdates: [
    {
      id: 'ev-1',
      source: 'Companies Registry extract',
      title: 'Registry filing 2026 — Aurelia Civic Systems',
      organization: 'Aurelia Civic Systems',
      time: '18 min ago',
      tag: 'new',
    },
    {
      id: 'ev-2',
      source: 'Procurement notices portal',
      title: 'Tender 2026-114: Bridge inspection services',
      organization: 'Dunmore Transit Engineering',
      time: '46 min ago',
      tag: 'linked',
    },
    {
      id: 'ev-3',
      source: 'Official gazette',
      title: 'Notice of change of registered office',
      organization: 'Briarwood Public Works Ltd',
      time: '1 hr ago',
      tag: 'updated',
    },
    {
      id: 'ev-4',
      source: 'Procurement awards register',
      title: 'Award notice 2026-087: Facilities management',
      organization: 'Glenrose Facilities Group',
      time: '2 hr ago',
      tag: 'new',
    },
    {
      id: 'ev-5',
      source: 'Companies Registry extract',
      title: 'Confirmation statement — Calder & Finch Analytics',
      organization: 'Calder & Finch Analytics',
      time: '3 hr ago',
      tag: 'updated',
    },
  ],
  researchActivity: [
    {
      id: 'act-1',
      actor: 'Maya Chen',
      action: 'added evidence to a proposed relationship between',
      target: 'Dunmore Transit Engineering and Fenwick Harbour Logistics',
      time: '12 min ago',
    },
    {
      id: 'act-2',
      actor: 'Idris Bello',
      action: 'created a research report for',
      target: 'Dunmore Transit Engineering',
      time: '42 min ago',
    },
    {
      id: 'act-3',
      actor: 'Sofia Marín',
      action: 'accepted an entity match between',
      target: 'Aurelia Civic Systems and Aurelia Civic Systems B.V.',
      time: '1 hr ago',
    },
    {
      id: 'act-4',
      actor: 'Maya Chen',
      action: 'opened a discrepancy review for',
      target: 'a registration identifier on Aurelia Civic Systems',
      time: '2 hr ago',
    },
    {
      id: 'act-5',
      actor: 'Idris Bello',
      action: 'imported 24 source records from',
      target: 'Companies Registry extract',
      time: '3 hr ago',
    },
  ],
  discrepancies: [
    {
      id: 'disc-1',
      field: 'Registration identifier',
      organization: 'Aurelia Civic Systems',
      valueA: 'NL-KVK-88412031',
      valueB: '88412031',
      severity: 'high',
    },
    {
      id: 'disc-2',
      field: 'Registered address',
      organization: 'Briarwood Public Works Ltd',
      valueA: '14 Fenwick Row, Leeds',
      valueB: '14 Fenwick Row, Unit 2, Leeds',
      severity: 'medium',
    },
    {
      id: 'disc-3',
      field: 'Incorporation date',
      organization: 'Dunmore Transit Engineering',
      valueA: '12 Mar 2009',
      valueB: '14 Mar 2009',
      severity: 'medium',
    },
  ],
};
