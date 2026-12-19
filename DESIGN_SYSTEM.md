# Verityra Design System

Verityra uses a calm, trustworthy, royal-purple interface. Purple is the brand. Other colours carry meaning only. Every colour, radius and shadow comes from one file: `frontend/src/styles/tokens.css`.

## Colour tokens

Tokens are defined in Tailwind CSS 4 `@theme` and used through utilities such as `bg-brand`, `text-muted` or `border-line`. Do not write raw colour values in components.

### Brand and neutral tokens

| Token | Value | Use |
| --- | --- | --- |
| `brand` | `#38205F` | Primary actions, links, brand fills |
| `brand-deep` | `#291744` | Sidebar background, hover for primary actions |
| `brand-soft` | `#4B2D7F` | Text on light lavender fills |
| `brand-tint` | `#F1ECFA` | Quiet brand-tinted surfaces, selected rows |
| `accent` | `#8B65C9` | Accent fills, focus ring, chart primary |
| `accent-strong` | `#7650B5` | Accent text and icons on light surfaces |
| `accent-tint` | `#EDE5F8` | Icon containers and soft highlights |
| `canvas` | `#F7F5FC` | Main page background |
| `surface` | `#FFFFFF` | Cards, menus, top bar |
| `lavender` | `#DCD0F2` | Borders on emphasis surfaces, pale chart series |
| `violet-soft` | `#B99BDF` | Active icon, active marker, sidebar accents |
| `ink` | `#282136` | Primary text |
| `muted` | `#716A7D` | Secondary text and helper labels |
| `line` | `#E8E1F0` | Dividers, card borders, input borders |

### Semantic tokens

Use these only for their meaning. Never use them as decoration.

| Token | Value | Soft token | Meaning |
| --- | --- | --- | --- |
| `verified` | `#568B73` | `verified-soft` `#E9F1ED` | Verified or confirmed information |
| `pending` | `#D99A42` | `pending-soft` `#FAF0E1` | Pending, deferred or medium-severity items |
| `discrepancy` | `#C96875` | `discrepancy-soft` `#F8E9EB` | Conflict, error or high-severity items |

### Chart colours

Charts read token-derived values from `frontend/src/components/charts/chartTokens.ts`. They use the accent scale for neutral data and semantic colours only where the series implies that meaning (for example deferred or rejected decisions).

### Rules

- `tokens.css` is the only place with raw colour values.
- No blue, navy, teal or green primaries. Green is limited to the `verified` meaning.
- Gradients stay subtle: only the small area fill under the procurement trend line.
- No raw hex values in components. A grep for hex colours under `frontend/src` outside `tokens.css` returns no matches.

## Typography

| Role | Font | Notes |
| --- | --- | --- |
| Interface text | Manrope Variable (`--font-sans`) | Self-hosted via `@fontsource-variable/manrope` |
| Identifiers and codes | IBM Plex Mono (`--font-mono`) | Registration identifiers in search results |
| Headings | Manrope, semibold, tight tracking | Page title 26–28 px; card title 15 px |
| Body | Manrope, 13–14 px, `ink` | Secondary lines 12–13 px in `muted` |

Small labels use uppercase with letter spacing (for example section labels in the sidebar). Numbers in KPI cards and charts use `tabular-nums`.

## Shape and elevation

| Token | Value | Use |
| --- | --- | --- |
| `radius-control` | `10px` | Buttons, inputs, menu items, small tiles |
| `radius-card` | `16px` | Cards and panels |
| `radius-panel` | `20px` | Mobile drawer inner corner |
| `shadow-card` | soft purple-tinted drop shadow | Cards |
| `shadow-popover` | larger soft shadow | Menus, search dialog, mobile drawer |
| `shadow-sidebar` | right-side shading | Desktop sidebar edge |

## Layout

- Desktop sidebar: fixed, 264 px wide. Collapsed: 76 px wide with icon-only links and tooltips. Collapse choice is stored in `localStorage` under `verityra.demo.sidebar-collapsed`.
- Below `lg` (1024 px): the sidebar becomes a left drawer (288 px, max 86vw) opened from the top bar.
- Top bar: 64 px high, sticky, with breadcrumb, search button, notifications and profile menu.
- Main content: maximum width 1480 px, padding 16 px on small screens and 32 px on large screens.
- Grid: the Overview uses 2 columns for KPIs on small screens, 3 on `lg` and 5 on `xl`. Cards stack in one column below `xl` and use a 12-column grid on `xl`.
- Checked widths with no horizontal overflow: 1440, 1280, 1024, 768 and 390 px.

## Components

Located in `frontend/src/components`:

- **Layout:** `AppShell`, `Sidebar` (`SidebarContent`), `MobileSidebar`, `Topbar`, `SearchDialog`, `NotificationMenu`, `ProfileMenu`.
- **UI primitives:** `Button`, `Badge`, `Card`, `Avatar`, `Tooltip`, shared overlay classes, `States` (`Skeleton`, `EmptyState`, `ErrorState`).
- **Charts:** `EntityResolutionChart` (stacked bars), `ProcurementTrendChart` (area plus line), `ReviewQueueChart` (donut), `ChartLegend`, `chartTokens`.
- **Brand:** `BrandMark`.

Feature cards for the Overview live in `frontend/src/features/overview`. The Organization Search and Organization Profile pages, their API client, hooks, pagination and state components live in `frontend/src/features/organizations`. The Entity Match Review page, its confirmation dialog, API client, labels and types live in `frontend/src/features/entity-review`; it reuses `Badge`, `Button`, `Card`, `States`, `Pagination`, overlay classes and the shared `apiRequest` helper.

The Relationship Graph page, SVG canvas, organization and evidence panels, dialogs, API client, labels and types live in `frontend/src/features/relationships`. It reuses the same primitives and adds a token-styled graph:

- **Nodes:** white circles with lavender borders and brand-tinted icon wells; selected nodes get an accent-tint halo and accent-strong border. Name labels sit in soft white pills below the nodes, in `ink` or `brand` when selected.
- **Edges:** colour and dash pattern both carry meaning. Verified edges are solid `verified` green; proposed edges are dashed `pending` amber; rejected edges are dotted `discrepancy` rose. Directed edges use arrow markers in the status colour. Shared addresses are undirected and have no arrow. Selected edges are thicker and show a pill with their type label; other edges dim when a node or edge is selected. Edge-type pills appear on hover or selection so the default view stays uncluttered.
- **Canvas:** light dotted grid on the `canvas` token; compact icon-button overlay for zoom in, zoom out and fit, with token focus styles. No decorative gradients or canvas glow.
- **Panels:** white cards matching the organization and review panels: organization details (with Expand connections) and relationship evidence (with status badge, caution callout, evidence rows, review actions and history).
- **Semantic colours:** proposed uses `pending`, verified uses `verified`, rejected uses `discrepancy`; the brand palette stays primary. No blue is introduced.
- **Legend:** a compact line-and-dot legend plus explanatory notes state what each style means and warn that shared addresses and procurement links do not prove ownership or control.
- **Layout:** the graph and evidence panel sit side by side on wide screens and stack below 1024 px; the canvas height adapts, and the fit calculation keeps all nodes and labels inside the SVG at 1440, 1280, 1024, 768 and 390 px.

### Component states

- Every page shows a loading, empty or error state where data can be absent. The Overview has a skeleton, an empty state and an error state with retry. Organization Search and Organization Profile have skeletons, empty states, an error state with retry, and (for the profile) a not-found view. Entity Match Review has skeletons, empty states for no candidates and no filter matches, an error state with retry, success and info banners, a conflict banner for conflicting identifiers, and a confirmation dialog for each reviewer decision. Semantic colour use: `verified` for accepting and agreement, `pending` for pending review, `discrepancy` for conflicts and rejection, `lavender` for deferred items; the brand palette stays the primary colour.
- Every visible control does something or is clearly marked unavailable (for example "Sign out — In M2" is disabled).
- Interactive elements have visible focus styles via `:focus-visible` with the accent colour.

## Motion

- Motion is short and subtle: a 320 ms fade-up for cards, 140–160 ms fades for menus and dialogs.
- Charts do not animate on load, so values are readable at once and in screenshots.
- All motion is disabled under `prefers-reduced-motion: reduce`.

## Accessibility

- "Skip to main content" link is the first focusable item.
- Active navigation items carry `aria-current="page"` from one helper (`isNavItemActive`).
- The search dialog is a combobox with listbox options, arrow-key navigation and an active-descendant.
- Icon-only buttons have `aria-label`.
- Decorative icons are hidden from assistive technology.
- Status messages use `role="note"` (demo banner) and `role="alert"` (error state). Dynamic page banners in the Relationship Graph use `role="status"`.
- Relationship Graph nodes and edges are SVG groups with `role="button"`, descriptive `aria-label` (names, type, status, evidence count), `aria-pressed` for selection, visible focus styles and Enter/Space activation for nodes. Zoom buttons and panel close buttons have `aria-label`. The legend explains line styles in text as well as colour.
- Reduced motion: the force simulation runs instantly in ticks when `prefers-reduced-motion: reduce` is set.
- Text contrast uses `ink` or `muted` on light surfaces, or white / lavender tints on the deep purple sidebar.
