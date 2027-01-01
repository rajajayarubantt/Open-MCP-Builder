# UI redesign and feature plan

Status: Proposed — awaiting user confirmation before implementation.
Date: 2027-01-01

## Goal and design direction

Give OpenMCPBuild a coherent macOS-inspired interface across every page, form, dialog, empty state, and error state. Use a translucent sidebar, restrained blue accents, neutral layered surfaces, subtle borders and shadows, rounded controls, and a system font stack. Support light, dark, and system appearance, with system as the initial default. Preserve readable contrast when transparency is unsupported or reduced.

The application remains a web UI served by the existing Python package. No native desktop wrapper is required. Window-like styling will use functional web controls rather than decorative close/minimize buttons that suggest unsupported behavior.

## Findings from the source review

- Connector Studio is permanently styled as the active navigation item in layout.tsx.
- Sidebar links are plain anchors; page navigation reloads the document and resets local page state.
- The sidebar has no collapse control, mobile drawer, or persisted preference.
- The layout has no explicit viewport-height scroll structure or minimum-width handling for wide content.
- Dark mode is forced, and individual pages contain many hardcoded colors.
- Dashboard counters are literal zeroes, including an invocation metric with no implemented data source.
- Connector and server pages contain large duplicated forms and dialogs, browser alerts, and inconsistent loading/error feedback.
- Server polling depends on changing runtime state and repeatedly reloads the server list; Playground only fetches runtime availability initially.
- Connector creation is a long form. Existing source settings must remain intact while reorganizing it.

These findings come from source inspection. Exact visual overflow and the user's specific sidebar reproduction will be checked in a browser during implementation.

## Proposed scope

### 1. Shared application shell and sidebar repair

- Build a shared shell with a sidebar, compact toolbar, page title, breadcrumbs where useful, and a main content area.
- Derive navigation selection from the current route, including trailing slashes, refreshes, and browser back/forward.
- Use client-side navigation while retaining direct URL access through the packaged static server.
- Provide an expanded desktop sidebar, an optional icon-only rail with tooltips, and a mobile drawer.
- Persist the desktop collapse preference. Close the mobile drawer on navigation, Escape, and outside click; restore focus to its trigger.
- Keep sidebar and content scrolling predictable; prevent wide schemas, tables, and code blocks from stretching the whole application.
- Include navigation icons, a theme control, and an API connection indicator with a visible retry action.

### 2. Consistent visual system and shared controls

- Define shared tokens for surface colors, text, accents, borders, shadows, spacing, typography, and corner radii.
- Implement light/dark/system appearance with saved preference and minimal theme flashing during startup.
- Standardize buttons, inputs, selects, switches, segmented controls, tabs, badges, tooltips, tables, cards, and empty states.
- Replace browser alerts with nonblocking toast feedback and destructive-action confirmation dialogs.
- Provide accessible dialogs/sheets with focus management, keyboard dismissal, labels, and internal scrolling.
- Add loading placeholders, inline validation, pending-action states, and retryable errors.
- Use short transitions and respect reduced-motion preferences. Use the system font stack to avoid a build-time font download.

### 3. Dashboard with real data

- Show saved connectors, discovered tools, saved servers, and currently running servers using actual API data.
- Add a small summary endpoint for aggregated counts so the dashboard does not download full credential-bearing server records for counters.
- Show recently created connectors/servers with direct links and a compact runtime-status list.
- Add quick actions: create connector, manage servers, and open Playground.
- Include onboarding actions when no resources exist and explicit unavailable states when the API fails.
- Remove the placeholder invocation count until an actual invocation history is implemented.

### 4. Connector Studio redesign

- Organize the workflow into Source → Discover → Review tools → Save server, with back navigation preserving in-memory edits.
- Show source-specific inputs for all seven adapters, including existing inline configuration options where supported.
- Retain access to advanced configuration in grouped sections; describe policy settings accurately where enforcement is unfinished.
- Add tool search and filters by risk level/enabled state, selectable tools, and bulk enable/disable before saving.
- Open tool details in a consistent inspector with Overview, Schema, and Test sections.
- Improve the JSON test editor with validation, formatting, copy input/output, and clear response status and elapsed time.
- Offer local draft restoration for explicitly allowlisted non-sensitive fields. Exclude credentials, connection strings, arbitrary source configuration, and request payloads that may contain secrets.
- Warn before discarding unsaved changes; reuse the existing discovery and save APIs.

### 5. MCP Servers redesign

- Provide searchable/filterable server rows with source type, tool count, runtime state, and clearly grouped actions.
- Use a list/detail layout on wide screens and a dedicated detail view or sheet on smaller screens.
- Separate details into Overview, Tools, Authentication, and Advanced configuration.
- Add consistent Start/Stop, Test, Export, Copy endpoint, and Open Playground actions.
- Replace state-dependent polling with a shared runtime-status hook that refreshes on a controlled interval, avoids overlapping requests, and pauses when the page is hidden.
- Keep Starting, Running, Stopping, Stopped, and Failed states distinct; preserve meaningful startup errors.
- Add local favorites for frequently used servers. Do not store credentials in browser preferences.

### 6. Playground redesign

- Use a chat workspace with a stable composer, clear server selection, and fresh runtime availability.
- Add readable message formatting, safe code rendering, copy message, new chat, and transcript download.
- Keep conversation state separate per selected server during the browser session; clearing or switching a conversation must be explicit.
- Provide an empty-state prompt explaining how to start a server and choose it.
- Display pending/error states and allow retrying a failed send without silently duplicating chat history.
- Keep transcripts in memory by default; export only through a deliberate user action.
- Do not invent token streaming or tool-call traces: those require a separate backend response contract and are outside this UI milestone.

### 7. Global productivity features

- Command palette with Cmd+K on macOS and Ctrl+K on Windows/Linux for navigation, finding loaded resources, and opening creation flows.
- Keyboard-accessible search and shortcuts with a discoverable help entry.
- Appearance preferences and sidebar preference persist locally; favorites use stable resource IDs.
- Shared notifications and connection status give consistent feedback across all pages.

## Implementation sequence

| Stage | Deliverable | Depends on |
|---|---|---|
| 1 | Shell, route-aware sidebar, scrolling, responsive navigation | Existing routes |
| 2 | Themes, shared controls, dialogs, notifications | Shell |
| 3 | Real dashboard and summary API | Shared controls |
| 4 | Connector workflow, tool inspector, test experience | Shared controls |
| 5 | Server management and reliable status polling | Shared controls |
| 6 | Playground improvements, command palette, preferences | Stable page workflows |
| 7 | Browser acceptance, regression checks, static build and wheel verification | All stages |

Refactor repeated forms into shared components while preserving existing values and API contracts. Keep Next.js static export, relative production API URLs, and the development proxy. Reuse the installed UI/icon libraries before adding dependencies. No database schema change is expected for this scope; dashboard aggregation is the principal planned backend addition.

## Acceptance criteria

- The sidebar highlights exactly the current page after navigation, direct loading, refresh, and back/forward.
- Sidebar collapse persists; the mobile drawer works with mouse, touch, and keyboard.
- All pages and dialogs work at representative widths of 390, 768, 1280, and 1440 pixels and at 200% zoom. Code/table overflow stays within its own region.
- Light and dark appearances cover all controls and states, including modals, tool testing, chat, errors, and empty pages.
- Keyboard focus remains visible, dialog focus is contained/restored correctly, icon-only controls have accessible names, and motion reduction is honored.
- Dashboard numbers match persisted resources and live runtime state. API failures never look like genuine zero counts.
- Discovery, tool editing/testing, server create/update/delete, runtime start/stop, ZIP export, and Playground remain usable.
- Search, filters, favorites, drafts, command palette, and copy/export actions behave as described above.
- Browser refresh and direct route access work in the packaged application, not just the Next.js dev server.
- TypeScript/production build and relevant regression tests pass. Add targeted navigation and workflow tests rather than testing purely cosmetic details.
- Rebuild packaged assets and verify the installed wheel serves the redesigned UI and still passes the runtime smoke test.

## Boundaries and approval

This milestone covers the entire existing UI plus the features listed above. Standalone export execution parity, protocol execution gaps, production authentication/policy enforcement, schema migrations, analytics history, and AI streaming remain separate backend work. Their configuration should not be presented as fully operational in the redesigned UI.

Recommended defaults: macOS-inspired restrained styling, system appearance, expanded desktop sidebar, local preferences/favorites, non-sensitive drafts, and in-memory chats.

Approval requested for this scope and sequence. If the reported side-menu issue refers to another behavior beyond incorrect highlighting/layout/navigation, include its reproduction with the approval so it becomes an explicit acceptance case. No implementation has begun under this plan.
