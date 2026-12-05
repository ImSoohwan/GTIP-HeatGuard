import { Accordion, AccordionItem, unstable__IconIndicator as IconIndicator } from "@carbon/react";

import type { HeatScreening } from "./api";

const sources: Record<HeatScreening["assessment_source"], string> = {
  calibrated_measurement: "Colocated measurement",
  local_estimate: "Local sensor estimate",
  mixed_weather_estimate: "Local sensor and weather",
  weather_estimate: "Outdoor weather estimate",
  indoor_weather_proxy: "Outdoor weather proxy",
  demo: "Preset scenario",
  simulation: "Simulated sensors",
  unavailable: "Source unavailable",
};

const metrics = [
  { key: "temperature_c", label: "Air temperature", unit: "°C", precision: 1 },
  { key: "relative_humidity_percent", label: "Humidity", unit: "%", precision: 0 },
  { key: "wind_speed_m_s", label: "Wind speed", unit: "m/s", precision: 1 },
  { key: "infrared_surface_c", label: "IR surface", unit: "°C", precision: 1 },
  { key: "infrared_delta_c", label: "IR above ambient", unit: "°C", precision: 1 },
] as const;

const warnings: Record<string, string> = {
  camera_workload_unavailable_or_stale: "Camera workload unavailable. The configured workload is in use.",
  env_sensor_unavailable_or_stale: "Local environment sensor data is missing or stale.",
  env_sensor_outside_model_envelope: "Local readings are outside the WBGT model range.",
  measured_wbgt_unavailable_or_stale: "Colocated WBGT readings are missing or stale.",
  outdoor_weather_proxy_not_indoor_measurement: "Outdoor weather is being used as an indoor proxy.",
  simulated_values_not_for_safety_decisions: "Synthetic readings are for scenario review only.",
  site_coordinates_required: "Site coordinates are required for outdoor weather.",
  weather_fallback_disabled: "Weather fallback is disabled.",
};

function clock(iso: string) {
  return new Date(iso).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" });
}

export function RiskIndicator({ risk }: { readonly risk: HeatScreening["risk"] }) {
  if (risk === "high") return <IconIndicator kind="failed" label="High risk" />;
  if (risk === "caution") return <IconIndicator kind="caution-minor" label="Caution" />;
  return <IconIndicator kind="unknown" label="Unknown" />;
}

export function MonitorEnvironment({ heat }: { readonly heat: HeatScreening }) {
  const readings = metrics.flatMap((metric) => {
    const value = heat.metrics[metric.key];
    return value ? [{ ...metric, value }] : [];
  });
  const context = `${heat.environment === "indoor" ? "Indoor" : "Outdoor"} · ${sources[heat.assessment_source]}`;
  return (
    <section className="monitor-rail-section" aria-labelledby="environment-heading">
      <header className="monitor-section-heading">
        <h2 id="environment-heading">Environment</h2>
      </header>
      <div className="environment-body">
        <div className="environment-wbgt">
          <div>
            <p className="monitor-label">Site WBGT</p>
            <p className="environment-value">
              {heat.estimated_wbgt_c === null ? "—" : <>{heat.estimated_wbgt_c.toFixed(1)} <span>°C</span></>}
            </p>
          </div>
          <RiskIndicator risk={heat.risk} />
        </div>
        <p className="environment-context">{context}</p>
        {heat.risk_overridden ? <p className="environment-notice">WBGT and risk use preset values.</p> : null}
        {heat.assessment_source === "indoor_weather_proxy" ? (
          <p className="environment-notice">{warnings.outdoor_weather_proxy_not_indoor_measurement}</p>
        ) : null}
        {heat.status === "unknown" ? (
          <p className="environment-notice">WBGT is unavailable for this site.</p>
        ) : null}
        <dl className="environment-readings">
          {readings.map(({ key, label, precision, unit, value }) => (
            <div key={key}>
              <dt>{label}</dt>
              <dd>{value.value.toFixed(precision)} <span>{unit}</span></dd>
            </div>
          ))}
        </dl>
      </div>
      <Accordion size="sm" align="start" className="environment-details">
        <AccordionItem title="Sources and thresholds">
          <dl className="environment-provenance">
            <div><dt>Evaluated</dt><dd><time dateTime={heat.evaluated_at}>{clock(heat.evaluated_at)}</time></dd></div>
            {heat.action_limit_c !== null ? <div><dt>Site action limit</dt><dd>{heat.action_limit_c.toFixed(1)} °C</dd></div> : null}
            {heat.workload ? (
              <div>
                <dt>Site workload</dt>
                <dd>
                  {heat.workload.effective.replaceAll("_", " ")} · {heat.workload.source}
                  {heat.workload.score !== null ? ` (${heat.workload.score.toFixed(3)})` : ""}
                </dd>
              </div>
            ) : null}
            {readings.map(({ key, label, value }) => (
              <div key={key}>
                <dt>{label}</dt>
                <dd>
                  {value.source.startsWith("open-meteo") ? "Outdoor weather" : value.source.replaceAll("-", " ")}
                  {" · "}<time dateTime={value.observed_at}>{clock(value.observed_at)}</time>
                  {" · "}{value.contributes_to_wbgt ? "WBGT input" : "Reference only"}
                </dd>
              </div>
            ))}
          </dl>
          {heat.assessment_source === "local_estimate" ? <p>Estimated wet-bulb. Globe temperature uses air temperature under shaded conditions.</p> : null}
          {heat.warnings.length ? <ul>{heat.warnings.map((item) => <li key={item}>{warnings[item] ?? item.replaceAll("_", " ")}</li>)}</ul> : null}
          {!heat.simulated ? <p>{heat.controls.replaceAll("_", " ")}</p> : null}
        </AccordionItem>
      </Accordion>
    </section>
  );
}
