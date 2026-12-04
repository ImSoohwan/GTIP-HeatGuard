import { lazy, Suspense, useEffect, useMemo, useRef, useState } from "react";
import { CheckmarkFilled, Logout, Notification, WarningAltFilled } from "@carbon/icons-react";
import {
  Button,
  ContentSwitcher,
  DataTable,
  Header,
  HeaderGlobalBar,
  HeaderGlobalAction,
  HeaderMenuButton,
  HeaderMenuItem,
  HeaderNavigation,
  HeaderName,
  InlineLoading,
  InlineNotification,
  unstable__IconIndicator as IconIndicator,
  SideNav,
  SideNavItems,
  SideNavLink,
  Switch,
  Table,
  TableBody,
  TableCell,
  TableContainer,
  TableHead,
  TableHeader,
  TableRow,
  Tag,
  Theme,
  Tile,
} from "@carbon/react";

import {
  acknowledgeEvent,
  type AlertEvent,
  type Device,
  type Delivery,
  type HeatScreening,
  type Monitoring,
  type PublicSettings,
  type Supervisor,
  retryEventDelivery,
} from "./api";
import { LivePreview } from "./live-preview";
import { MonitorEnvironment } from "./monitor-environment";

const DemoMonitor = lazy(() => import("./demo-monitor").then(({ DemoMonitor }) => ({
  default: DemoMonitor,
})));

export type DashboardData = {
  supervisor: Supervisor;
  monitoring: Monitoring;
  events: readonly AlertEvent[];
  devices: readonly Device[];
  settings: PublicSettings;
  delivery: Delivery;
  heat: HeatScreening;
};

type Page = "monitor" | "alerts" | "history" | "devices" | "settings";

const navigation: readonly { page: Page; label: string }[] = [
  { page: "monitor", label: "Monitor" },
  { page: "alerts", label: "Alerts" },
  { page: "history", label: "History" },
  { page: "devices", label: "Devices" },
  { page: "settings", label: "Settings" },
];

function useRoute(): { page: Page; detailId: string | undefined } {
  const parse = () => {
    const parts = window.location.hash.replace(/^#\/?/, "").split("/").filter(Boolean);
    const requested = parts[0] as Page | undefined;
    const page = navigation.some((item) => item.page === requested) ? requested! : "monitor";
    return { page, detailId: (page === "alerts" || page === "devices") ? parts[1] : undefined };
  };
  const [route, setRoute] = useState(parse);
  useEffect(() => {
    const update = () => setRoute(parse());
    window.addEventListener("hashchange", update);
    return () => window.removeEventListener("hashchange", update);
  }, []);
  return route;
}

function statusTag(status: Monitoring["status"] | Device["status"]) {
  if (status === "live") return <Tag type="green"><CheckmarkFilled aria-hidden size={16} />Normal · Live</Tag>;
  if (status === "offline" || status === "stale" || status === "stopped" || status === "connecting") return <Tag type="gray"><WarningAltFilled aria-hidden size={16} />Warning · {status}</Tag>;
  return <Tag type="gray"><WarningAltFilled aria-hidden size={16} />Warning · Data unavailable</Tag>;
}

function eventLabel(event: AlertEvent) {
  if (event.event_type === "fall") return "Fall detected";
  return event.source_id === "demo-heat" || event.source_id.startsWith("simulation-")
    ? "Simulated heat risk" : "Heat risk";
}

function EventTable({
  events,
  showActions = false,
  onAcknowledge,
}: {
  readonly events: readonly AlertEvent[];
  readonly showActions?: boolean;
  readonly onAcknowledge?: (event: AlertEvent, trigger: HTMLButtonElement) => void;
}) {
  const rows = events.map((event) => ({
    id: event.event_id,
    observed: new Date(event.observed_at).toLocaleString(),
    severity: event.state === "active" ? "Critical" : "Review",
    event: eventLabel(event),
    source: event.source_id,
    state: event.state.replace("_", " "),
  }));
  const headers = [
    { key: "observed", header: "Observed" },
    { key: "severity", header: "Severity" },
    { key: "event", header: "Event" },
    { key: "source", header: "Device" },
    { key: "state", header: "Acknowledgement" },
  ];

  if (events.length === 0) return <p className="empty-state">No local alerts recorded.</p>;

  return (
    <DataTable rows={rows} headers={headers} isSortable>
      {({ rows: tableRows, headers: tableHeaders, getHeaderProps, getRowProps, getTableProps }) => (
        <TableContainer>
          <Table {...getTableProps()}>
            <TableHead>
              <TableRow>
                {tableHeaders.map((header) => {
                  const headerProps = getHeaderProps({ header });
                  return (
                    <TableHeader
                      {...headerProps}
                      isSortable={headerProps.isSortable ?? false}
                      key={header.key}
                    >
                      {header.header}
                    </TableHeader>
                  );
                })}
                {showActions ? <TableHeader>Action</TableHeader> : null}
              </TableRow>
            </TableHead>
            <TableBody>
              {tableRows.map((row) => {
                const event = events.find((item) => item.event_id === row.id)!;
                return (
                  <TableRow {...getRowProps({ row })} key={row.id}>
                    {row.cells.map((cell) => (
                      <TableCell key={cell.id}>
                        {cell.info.header === "severity" ? (
                          <Tag type={cell.value === "Critical" ? "red" : "gray"}><WarningAltFilled aria-hidden size={16} />{cell.value}</Tag>
                        ) : cell.info.header === "state" ? (
                          <Tag type={cell.value === "active" ? "red" : "gray"}>{cell.value === "active" ? <WarningAltFilled aria-hidden size={16} /> : <CheckmarkFilled aria-hidden size={16} />}{cell.value}</Tag>
                        ) : cell.value}
                      </TableCell>
                    ))}
                    {showActions ? (
                      <TableCell>
                        <div className="row-actions">
                          <a href={`#/alerts/${event.event_id}`}>View details</a>
                          {event.state === "active" ? (
                            <Button kind="danger--tertiary" size="sm" onClick={(click) => onAcknowledge?.(event, click.currentTarget)}>Acknowledge</Button>
                          ) : null}
                        </div>
                      </TableCell>
                    ) : null}
                  </TableRow>
                );
              })}
            </TableBody>
          </Table>
        </TableContainer>
      )}
    </DataTable>
  );
}

function AcknowledgeDialog({
  event,
  pending,
  error,
  onConfirm,
  onClose,
}: {
  readonly event: AlertEvent;
  readonly pending: boolean;
  readonly error: string;
  readonly onConfirm: () => void;
  readonly onClose: () => void;
}) {
  const cancelRef = useRef<HTMLButtonElement>(null);
  const dialogRef = useRef<HTMLElement>(null);
  useEffect(() => cancelRef.current?.focus(), []);
  useEffect(() => {
    if (pending) dialogRef.current?.focus();
  }, [pending]);
  const handleKeyDown = (event: React.KeyboardEvent<HTMLElement>) => {
    if (event.key === "Escape" && !pending) onClose();
    if (event.key !== "Tab") return;
    const focusable = Array.from(dialogRef.current?.querySelectorAll<HTMLElement>("button:not(:disabled)") ?? []);
    if (focusable.length === 0) {
      event.preventDefault();
      dialogRef.current?.focus();
      return;
    }
    const first = focusable[0]!;
    const last = focusable.at(-1)!;
    if (event.shiftKey && document.activeElement === first) {
      event.preventDefault();
      last.focus();
    } else if (!event.shiftKey && document.activeElement === last) {
      event.preventDefault();
      first.focus();
    }
  };
  return (
    <div className="dialog-backdrop">
      <section
        aria-describedby="acknowledge-description"
        aria-labelledby="acknowledge-title"
        aria-modal="true"
        className="acknowledge-dialog"
        onKeyDown={handleKeyDown}
        ref={dialogRef}
        role="alertdialog"
        tabIndex={-1}
      >
        <h2 id="acknowledge-title">Confirm acknowledgement</h2>
        <p id="acknowledge-description">
          {eventLabel(event) === "Simulated heat risk"
            ? "Confirm that you reviewed this simulated alert."
            : "Confirm that a physical check has started."} Your acknowledgement is recorded on the alert.
        </p>
        {error ? <InlineNotification kind="error" title="Acknowledgement failed" subtitle={error} lowContrast hideCloseButton /> : null}
        <div className="dialog-actions">
          <Button kind="secondary" ref={cancelRef} onClick={onClose} disabled={pending}>Cancel</Button>
          <Button kind="primary" onClick={onConfirm} disabled={pending}>
            {pending ? "Acknowledging…" : "Confirm acknowledgement"}
          </Button>
        </div>
      </section>
    </div>
  );
}

function MonitorPage({ data, onRequestAcknowledge }: {
  readonly data: DashboardData;
  readonly onRequestAcknowledge: (event: AlertEvent, trigger: HTMLButtonElement) => void;
}) {
  const active = data.events
    .filter((event) => event.state === "active")
    .sort((a, b) => Number(b.event_type === "fall") - Number(a.event_type === "fall") ||
      Date.parse(b.observed_at) - Date.parse(a.observed_at));
  const replayAvailable = data.heat.assessment_source === "simulation";
  const liveAvailable = data.monitoring.status === "live";
  const [cameraMode, setCameraMode] = useState<"live" | "playback">("live");
  const showPlayback = replayAvailable && (!liveAvailable || cameraMode === "playback");
  const cameraSource = replayAvailable && liveAvailable ? (
    <ContentSwitcher size="sm" className="camera-source-switch" aria-label="Camera source"
      selectedIndex={showPlayback ? 1 : 0}
      onChange={({ index }) => setCameraMode(index === 1 ? "playback" : "live")}>
      <Switch name="live" text="Live" />
      <Switch name="playback" text="Playback" />
    </ContentSwitcher>
  ) : null;
  const detection = data.devices.some((device) =>
    device.device_id === data.monitoring.camera && device.status === "live") ? "on" : "error";

  return (
    <div className="monitor-shell">
      <header className="monitor-page-heading">
        <h1>Site monitoring</h1>
        <p>Site <strong>{data.settings.site_id}</strong></p>
      </header>
      <div className="monitor-main">
        <section className="monitor-rail-section monitor-alerts" aria-labelledby="monitor-alert-heading">
          <header className="monitor-section-heading">
            <h2 id="monitor-alert-heading">{active.length ? "Active alerts" : "No active alerts"}</h2>
            <a href="#/alerts" aria-label="View all alerts">View all</a>
          </header>
          {active.length ? (
            <ul className="monitor-alert-list">
              {active.slice(0, 3).map((event) => (
                <li key={event.event_id}>
                  <a className="monitor-alert-link" href={`#/alerts/${event.event_id}`}>
                    <IconIndicator kind="failed" label={eventLabel(event)} />
                  </a>
                  <time dateTime={event.observed_at}>
                    {new Date(event.observed_at).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })}
                  </time>
                  <Button kind="ghost" size="sm" onClick={(click) => onRequestAcknowledge(event, click.currentTarget)}
                    aria-label={`Acknowledge ${eventLabel(event).toLowerCase()}`}>
                    Acknowledge
                  </Button>
                </li>
              ))}
            </ul>
          ) : null}
        </section>
        <div className="monitor-video">
          {showPlayback ? (
            <Suspense fallback={<div className="demo-monitor"><InlineLoading description="Loading camera feeds" /></div>}>
              <DemoMonitor heat={data.heat} sourceControl={cameraSource} />
            </Suspense>
          ) : (
            <LivePreview status={data.monitoring.status} camera={data.monitoring.camera}
              detection={detection} sourceControl={cameraSource} />
          )}
        </div>
        <div className="monitor-environment"><MonitorEnvironment heat={data.heat} /></div>
      </div>
    </div>
  );
}

function AlertsPage({ events, eventId, onRequestAcknowledge, onRetryDelivery }: { readonly events: readonly AlertEvent[]; readonly eventId: string | undefined; readonly onRequestAcknowledge: (event: AlertEvent, trigger: HTMLButtonElement) => void; readonly onRetryDelivery: (event: AlertEvent) => void }) {
  const selected = eventId ? events.find((event) => event.event_id === eventId) : undefined;
  if (eventId) {
    return (
      <>
        <a className="back-link" href="#/alerts">← Alert center</a>
        <h1>Alert detail</h1>
        {selected ? (
          <Tile className="detail-panel">
            <Tag type={selected.state === "active" ? "red" : "gray"}>{selected.state === "active" ? <WarningAltFilled aria-hidden size={16} /> : <CheckmarkFilled aria-hidden size={16} />}{selected.state === "active" ? "Critical · Immediate review required" : selected.state.replace("_", " ")}</Tag>
            <h2>{eventLabel(selected)}</h2>
            <dl className="detail-list">
              <div><dt>Event ID</dt><dd>{selected.event_id}</dd></div>
              <div><dt>Device</dt><dd>{selected.source_id}</dd></div>
              <div><dt>Observed</dt><dd><time dateTime={selected.observed_at}>{new Date(selected.observed_at).toLocaleString()}</time></dd></div>
              <div><dt>Acknowledgement</dt><dd>{selected.acknowledged_by ? `${selected.acknowledged_by} at ${new Date(selected.acknowledged_at!).toLocaleString()}` : "Not acknowledged"}</dd></div>
              <div><dt>Snapshot</dt><dd>{selected.snapshot_available ? <a href={`/api/events/${selected.event_id}/snapshot`} target="_blank" rel="noreferrer">View stored event snapshot</a> : "Not available for this event"}</dd></div>
              <div><dt>Model</dt><dd>{selected.model_version ?? "Not recorded"}</dd></div>
              <div><dt>Confirmation latency</dt><dd>{selected.confirmation_latency_seconds === null ? "Not recorded" : `${selected.confirmation_latency_seconds.toFixed(2)} seconds`}</dd></div>
              <div><dt>Delivery</dt><dd>{selected.delivery.state.replace("_", " ")} · {selected.delivery.attempt_count} attempts</dd></div>
            </dl>
            {selected.state === "active" ? <Button kind="danger" onClick={(click) => onRequestAcknowledge(selected, click.currentTarget)}>Acknowledge after physical check</Button> : null}
            {selected.delivery.state === "action_required" ? <Button kind="secondary" onClick={() => onRetryDelivery(selected)}>Retry notification delivery</Button> : null}
          </Tile>
        ) : <InlineNotification kind="warning" title="Alert not found" subtitle="Return to the alert center and select an available event." />}
      </>
    );
  }
  return <><h1>Alerts</h1><EventTable events={events} showActions onAcknowledge={onRequestAcknowledge} /></>;
}

function HistoryPage({ events }: { readonly events: readonly AlertEvent[] }) {
  return <><h1>History</h1><EventTable events={events} /></>;
}

function DevicesPage({ devices, deviceId, delivery }: { readonly devices: readonly Device[]; readonly deviceId: string | undefined; readonly delivery: Delivery }) {
  const selected = deviceId ? devices.find((device) => device.device_id === deviceId) : undefined;
  if (deviceId) {
    return <><a className="back-link" href="#/devices">← Devices</a><h1>Device detail</h1>{selected ? <Tile className="detail-panel"><h2>{selected.device_id}</h2>{statusTag(selected.status)}<dl className="detail-list"><div><dt>Type</dt><dd>{selected.kind}</dd></div><div><dt>Frame age</dt><dd>{selected.frame_age_seconds === null ? "Unavailable" : `${selected.frame_age_seconds.toFixed(1)} seconds`}</dd></div><div><dt>Reconnect attempts</dt><dd>{selected.reconnect_attempts}</dd></div><div><dt>Model</dt><dd>{selected.model_version ?? "Unavailable"}</dd></div><div><dt>Delivery</dt><dd>{delivery.state.replace("_", " ")}</dd></div></dl></Tile> : <InlineNotification kind="warning" title="Device not found" subtitle="Return to the device list." />}</>;
  }
  return <><h1>Devices</h1><div className="card-grid">{devices.map((device) => <Tile key={device.device_id}><h2>{device.device_id}</h2>{statusTag(device.status)}<p><a href={`#/devices/${device.device_id}`}>View device details</a></p></Tile>)}</div></>;
}

function SettingsPage({ settings }: { readonly settings: PublicSettings }) {
  return <><h1>Settings</h1><Tile><dl className="detail-list"><div><dt>Site</dt><dd>{settings.site_id}</dd></div><div><dt>Camera</dt><dd>{settings.camera_path}</dd></div><div><dt>Snapshot retention</dt><dd>{settings.snapshot_retention_days} days</dd></div><div><dt>Heat screening</dt><dd>{settings.heat_screening.replaceAll("_", " ")}</dd></div><div><dt>Environment</dt><dd>{settings.site_environment}</dd></div><div><dt>Weather fallback</dt><dd>{settings.weather_fallback_enabled ? (settings.weather_location_configured ? "Enabled" : "Coordinates required") : "Disabled"}</dd></div><div><dt>Workload</dt><dd>{settings.heat_workload.replaceAll("_", " ")}</dd></div><div><dt>Acclimatization</dt><dd>{settings.heat_acclimatization}</dd></div><div><dt>Clothing</dt><dd>{settings.heat_clothing.replaceAll("_", " ")}</dd></div><div><dt>Notification delivery</dt><dd>{settings.notification_delivery}</dd></div></dl></Tile></>;
}

export function SupervisorDashboard({ data, onDataChange, onLogout }: { readonly data: DashboardData; readonly onDataChange: (data: DashboardData) => void; readonly onLogout: () => Promise<void> }) {
  const route = useRoute();
  const [menuOpen, setMenuOpen] = useState(false);
  const [dialog, setDialog] = useState<{ event: AlertEvent; trigger: HTMLButtonElement }>();
  const [ackPending, setAckPending] = useState(false);
  const [ackError, setAckError] = useState("");
  const activeCount = useMemo(() => data.events.filter((event) => event.state === "active").length, [data.events]);

  const requestAcknowledge = (event: AlertEvent, trigger: HTMLButtonElement) => {
    setAckError("");
    setDialog({ event, trigger });
  };
  const closeDialog = () => {
    const trigger = dialog?.trigger;
    setDialog(undefined);
    window.setTimeout(() => trigger?.focus(), 0);
  };
  const confirmAcknowledge = async () => {
    if (!dialog) return;
    setAckPending(true);
    setAckError("");
    try {
      const updated = await acknowledgeEvent(dialog.event.event_id);
      onDataChange({ ...data, events: data.events.map((event) => event.event_id === updated.event_id ? updated : event) });
      closeDialog();
    } catch {
      setAckError("The event remains active. Check the local API and retry.");
    } finally {
      setAckPending(false);
    }
  };
  const retryDelivery = async (event: AlertEvent) => {
    try {
      const delivery = await retryEventDelivery(event.event_id);
      onDataChange({ ...data, delivery, events: data.events.map((item) => item.event_id === event.event_id ? { ...item, delivery } : item) });
    } catch {
      onDataChange(data);
    }
  };

  return (
    <>
      <a className="skip-link" href="#main-content" onClick={(event) => {
        event.preventDefault();
        document.getElementById("main-content")?.focus();
      }}>Skip to main content</a>
      <Theme theme="g100">
        <Header aria-label="WBGT Safety Monitoring">
          <HeaderMenuButton aria-label={menuOpen ? "Close navigation" : "Open navigation"}
            aria-expanded={menuOpen} aria-controls="mobile-navigation" isActive={menuOpen}
            onClick={() => setMenuOpen((open) => !open)} />
          <HeaderName href="#/monitor" prefix="WBGT">Safety Monitoring</HeaderName>
          <HeaderNavigation aria-label="Main navigation">
            {navigation.map((item) => (
              <HeaderMenuItem key={item.page} href={`#/${item.page}`}
                isCurrentPage={route.page === item.page}>{item.label}</HeaderMenuItem>
            ))}
          </HeaderNavigation>
          <HeaderGlobalBar>
            <HeaderGlobalAction aria-label={`Alerts, ${activeCount} unacknowledged`} className="header-bell"
              tooltipAlignment="end" onClick={() => { window.location.hash = "/alerts"; }}>
              <Notification aria-hidden size={22} />
              {activeCount > 0 ? <span className="alert-count" aria-hidden="true">{activeCount}</span> : null}
            </HeaderGlobalAction>
            <HeaderGlobalAction aria-label={`Sign out ${data.supervisor.username}`}
              tooltipAlignment="end" onClick={() => void onLogout()}>
              <Logout aria-hidden size={20} />
            </HeaderGlobalAction>
          </HeaderGlobalBar>
          <SideNav id="mobile-navigation" aria-label="Mobile navigation" expanded={menuOpen}
            isPersistent={false} isChildOfHeader onOverlayClick={() => setMenuOpen(false)}
            onKeyDown={(event) => {
              if (event.key === "Escape") setMenuOpen(false);
            }}>
            {menuOpen ? (
              <SideNavItems>
                {navigation.map((item) => (
                  <SideNavLink key={item.page} href={`#/${item.page}`}
                    isActive={route.page === item.page}
                    onClick={() => setMenuOpen(false)}>{item.label}</SideNavLink>
                ))}
              </SideNavItems>
            ) : null}
          </SideNav>
        </Header>
      </Theme>
      <main className="dashboard" id="main-content" tabIndex={-1}>
        <div aria-live="polite" className="sr-only">{activeCount} unacknowledged alerts</div>
        {route.page === "monitor" ? <MonitorPage data={data} onRequestAcknowledge={requestAcknowledge} /> : null}
        {route.page === "alerts" ? <AlertsPage events={data.events} eventId={route.detailId} onRequestAcknowledge={requestAcknowledge} onRetryDelivery={(event) => void retryDelivery(event)} /> : null}
        {route.page === "history" ? <HistoryPage events={data.events} /> : null}
        {route.page === "devices" ? <DevicesPage devices={data.devices} deviceId={route.detailId} delivery={data.delivery} /> : null}
        {route.page === "settings" ? <SettingsPage settings={data.settings} /> : null}
      </main>
      {dialog ? <AcknowledgeDialog event={dialog.event} pending={ackPending} error={ackError} onConfirm={() => void confirmAcknowledge()} onClose={closeDialog} /> : null}
    </>
  );
}

export function DashboardRefreshing() {
  return <div className="refresh-status" role="status"><InlineLoading description="Refreshing local state" /></div>;
}
