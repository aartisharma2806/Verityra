import {
  Building2,
  Clock3,
  FileSearch,
  FileText,
  GitCompareArrows,
  LayoutDashboard,
  Network,
  Search,
  Settings,
  ShieldAlert,
  type LucideIcon,
} from 'lucide-react';

export interface NavItem {
  label: string;
  href: string;
  icon: LucideIcon;
  description: string;
}

export interface NavSection {
  label: string;
  items: NavItem[];
}

export const NAV_SECTIONS: NavSection[] = [
  {
    label: 'Intelligence',
    items: [
      {
        label: 'Intelligence Overview',
        href: '/overview',
        icon: LayoutDashboard,
        description: 'Analytical dashboard for organizations, review work and evidence.',
      },
      {
        label: 'Organization Search',
        href: '/organizations/search',
        icon: Search,
        description: 'Search by name, alias or registration identifier with filters and sorting.',
      },
      {
        label: 'Organization Profiles',
        href: '/organizations',
        icon: Building2,
        description: 'Canonical profiles with aliases, source records, notices and evidence.',
      },
      {
        label: 'Entity Match Review',
        href: '/entity-review',
        icon: GitCompareArrows,
        description: 'Explainable candidate matches with reviewer decisions and history.',
      },
      {
        label: 'Relationship Graph',
        href: '/relationships',
        icon: Network,
        description: 'Documented organization links with evidence for every edge.',
      },
    ],
  },
  {
    label: 'Monitoring',
    items: [
      {
        label: 'Procurement Notices',
        href: '/procurement/notices',
        icon: FileText,
        description: 'Public notices with issuing authority, deadlines, status and sources.',
      },
      {
        label: 'Notice Timeline',
        href: '/procurement/timeline',
        icon: Clock3,
        description: 'Notice lifecycle from publication to award, with missing stages shown.',
      },
      {
        label: 'Evidence Explorer',
        href: '/evidence',
        icon: FileSearch,
        description: 'Source documents, excerpts, retrieval times and linked claims.',
      },
    ],
  },
  {
    label: 'Review and output',
    items: [
      {
        label: 'Discrepancy Management',
        href: '/discrepancies',
        icon: ShieldAlert,
        description: 'Conflicting field values across sources, with review decisions.',
      },
      {
        label: 'Research Reports',
        href: '/reports',
        icon: FileText,
        description: 'Traceable reports with source URLs and review status.',
      },
    ],
  },
  {
    label: 'Workspace',
    items: [
      {
        label: 'Settings',
        href: '/settings',
        icon: Settings,
        description: 'Members, roles, workspace settings, data sources and audit logs.',
      },
    ],
  },
];

export const NAV_ITEMS: NavItem[] = NAV_SECTIONS.flatMap((section) => section.items);

export interface ModuleSpec {
  title: string;
  milestone: string;
  summary: string;
  capabilities: string[];
}

export const MODULE_SPECS: Record<string, ModuleSpec> = {
  '/relationships': {
    title: 'Relationship Graph',
    milestone: 'Milestone 5',
    summary:
      'An interactive graph of documented organization relationships. Confirmed and proposed links will be clearly separated, and every edge will show its evidence.',
    capabilities: [
      'Zoom, pan, search and filter by relationship type',
      'Confirmed links as solid edges, proposed links as dashed edges',
      'Evidence panel for every selected relationship',
      'No link from name similarity without documented evidence',
    ],
  },
  '/procurement/notices': {
    title: 'Procurement Notices',
    milestone: 'Milestone 6',
    summary:
      'A monitored list of public procurement notices with issuing authority, deadlines, status, linked organizations, source URL and last-checked time.',
    capabilities: [
      'Search and filter notices by status, date and organization',
      'Linked issuer and supplier organizations',
      'Source URL and last-checked timestamp on every notice',
      'Manual checks and scheduled monitoring for permitted sources',
    ],
  },
  '/procurement/timeline': {
    title: 'Notice Timeline',
    milestone: 'Milestone 6',
    summary:
      'The procurement lifecycle shown only from recorded events: publication, updates, award information and supplier records. Missing stages will be labelled clearly.',
    capabilities: [
      'Stage-by-stage timeline built from source events',
      'Clear “no record found” markers for missing stages',
      'Links to the evidence behind each event',
      'No assumed lifecycle steps',
    ],
  },
  '/evidence': {
    title: 'Evidence Explorer',
    milestone: 'Milestone 3',
    summary:
      'The evidence library for Verityra. It will keep source name, URL, document title, publication date, retrieval time, excerpt and linked claims together.',
    capabilities: [
      'Browse source documents and source records',
      'Preserve retrieval history and checksums',
      'Open the excerpt behind each factual field',
      'No source URL or excerpt is created without a real source',
    ],
  },
  '/discrepancies': {
    title: 'Discrepancy Management',
    milestone: 'Milestone 7',
    summary:
      'A review queue for conflicting values across sources. Each case will show the field, both values, both sources, the detection reason and the reviewer decision.',
    capabilities: [
      'Compare Source A and Source B values side by side',
      'See the rule that raised each inconsistency',
      'Resolve, dismiss or keep cases open with a rationale',
      'A discrepancy is an inconsistency, not proof of wrongdoing',
    ],
  },
  '/reports': {
    title: 'Research Reports',
    milestone: 'Milestone 8',
    summary:
      'Traceable organization reports that separate verified findings, candidate matches and unresolved issues. Every finding will keep its source URL and retrieval time.',
    capabilities: [
      'Build a report from organization findings, relationships and notices',
      'Label verified, candidate and unresolved items',
      'Export to PDF or CSV with source references',
      'Keep a snapshot of the evidence used',
    ],
  },
  '/settings': {
    title: 'Settings',
    milestone: 'Milestone 9',
    summary:
      'Workspace administration for members and roles, workspace details, permitted data sources and the activity audit log.',
    capabilities: [
      'Invite members and assign analyst, reviewer or admin roles',
      'Configure permitted sources and import rules',
      'Review the append-only audit log',
      'Backend-enforced permissions on every action',
    ],
  },
};

export function isNavItemActive(pathname: string, href: string): boolean {
  if (href === '/organizations') {
    return (
      pathname === '/organizations' ||
      (pathname.startsWith('/organizations/') && !pathname.startsWith('/organizations/search'))
    );
  }
  return pathname === href || pathname.startsWith(`${href}/`);
}

export function getActiveNavItem(pathname: string): NavItem | undefined {
  return NAV_ITEMS.find((item) => isNavItemActive(pathname, item.href));
}
