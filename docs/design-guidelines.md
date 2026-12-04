# Dashboard Design Guidelines

## Direction

Use IBM Carbon Design System v11 as the component and token source. The visual
language is compact industrial operations software: neutral surfaces, structured
grids, tabular values, and semantic status signals. Do not invent a parallel
design system or use decorative gradients, glass effects, or emoji icons.

## App Structure

- Use the Carbon header for product name, route navigation, alerts, and sign-out. The small-screen navigation uses SideNav.
- Show the unacknowledged alert count in the header only when it is nonzero.
- Put the read-only site name beside the Monitor heading. Preserve deep links for event and device details.

## Monitor Page

1. Give the camera workspace the largest visible area. Use one header pattern for live and recorded feeds and label the source near the title.
2. Put the active alert queue beside the camera workspace on larger screens and ahead of it on small screens. Keep the list short, with access to the full Alerts page.
3. Give all camera views equivalent frames. Mark high-risk and selected tracks on the footage, and place the per-person Carbon table near the camera controls.
4. Present site WBGT first in the Environment panel, with a labelled risk state and source. Group other readings below and keep supporting provenance, controls and thresholds available on demand.
5. Label weather proxies, synthetic readings and unavailable WBGT explicitly. Keep per-person warnings separate from the site-level screening state.

## Alert Workflow

- Each alert row shows severity text and icon in addition to Tag color.
- Detail uses a right-side panel or dedicated route: event timeline, stored snapshot,
  evidence, delivery attempts, acknowledgement, and resolution controls.
- Acknowledge requires an explicit supervisor action and records actor/time.
- Critical alerts remain visible until acknowledged. Notification delivery does not mean acknowledgement.
- Provide a persistent notification center so critical events remain reviewable after transient feedback.

## Semantic States

| State | Carbon treatment | Required text |
| --- | --- | --- |
| Normal | Green tag or status icon | Normal |
| Caution | Yellow tag | Caution |
| High risk | Orange warning treatment | High risk |
| Critical fall/heat risk | Red tag plus warning icon | Immediate review required |
| Unknown/stale/offline | Gray tag plus warning icon | Data unavailable or stale |

Use red only for active critical conditions and destructive operations. Do not rely on color alone.

## Data And Density

- Use Carbon `Tile` for status groups, `Tag` for compact status, and `DataTable` for events/history.
- Alert tables expose status, severity, time, device, event, acknowledgement, and row actions. Use an inline acknowledge action for one event and a batch-action bar for selected events.
- Use tabular numerals for temperatures, WBGT, elapsed time, and event IDs.
- Tables are keyboard sortable and expose current sort state. Include empty, loading, and failure states.
- Charts require units, text summaries, a visible legend, and a table alternative.

## Responsive Rules

- Desktop (>=1056px): camera workspace with an operational rail. The header exposes the main routes.
- Tablet (672-1055px): the rail stacks with the camera workspace. SideNav holds the main routes.
- Mobile (<672px): active alerts precede the camera workspace. Multi-camera views stack at equal width.
- At narrow widths, prioritize essential alert columns and use row expansion or event detail for supporting information rather than a cramped table.
- Do not make acknowledgement, retry, or settings hover-only. Interactive targets are at least 44 px.

## Accessibility

- Use Carbon component accessibility semantics without suppressing focus rings.
- Heading order: one `h1`, then section `h2` elements.
- All state changes use an appropriate `aria-live` region.
- Use `alertdialog` when acknowledgement is required, `alert` for critical changes, and `status` or `log` for noncritical updates.
- Include a skip link, logical landmarks/tab order, visible focus, and accessible table sorting.
- Snapshots have meaningful alternative text describing event, camera, and timestamp.
- Respect `prefers-reduced-motion`; no autoplaying attention animation beyond essential status updates.
- Meet WCAG AA contrast. Pair status color with a label and icon.

## References

- Carbon UI Shell: Header and SideNav.
- Carbon DataTable, Tag, InlineNotification, ToastNotification, and Tile.
- Carbon uses IBM Plex Sans and its own tokens; do not import competing fonts.
