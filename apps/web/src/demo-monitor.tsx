import { type ReactNode, useEffect, useId, useRef, useState } from "react";
import { CenterToFit, Pause, Play } from "@carbon/icons-react";
import {
  Button, ContentSwitcher, InlineLoading, InlineNotification, Select, SelectItem, Slider,
  Switch, Table, TableBody, TableCell, TableHead, TableHeader, TableRow,
} from "@carbon/react";
import {
  type DemoCamera,
  type DemoReplay,
  type DemoScene,
  type DemoTrack,
  type HeatScreening,
  getDemoReplay,
} from "./api";
import { RiskIndicator } from "./monitor-environment";

type ScreenedTrack = DemoTrack & { readonly risk: "high" | "caution" | "unknown" };

function tracksAt(camera: DemoCamera, time: number): DemoTrack[] {
  if (time > camera.duration) return [];
  const next = camera.frames.findIndex((frame) => frame.time > time);
  return camera.frames[next < 0 ? camera.frames.length - 1 : next - 1]?.tracks ?? [];
}

function riskFor(track: DemoTrack, replay: DemoReplay, wbgt: number | null): ScreenedTrack["risk"] {
  if (track.level === null || wbgt === null) return "unknown";
  const limit = Math.min(replay.action_limits_c[track.level], replay.action_limits_c[replay.workload_floor]);
  return wbgt >= limit ? "high" : "caution";
}

function initialPosition(scene: DemoScene, replay: DemoReplay, wbgt: number | null) {
  const candidates = scene.cameras[0].frames.filter((frame) => frame.time >= 1);
  const firstHigh = candidates.find((frame) => {
    const views = scene.cameras.map((camera) => tracksAt(camera, frame.time));
    return views.every((tracks) => tracks.some((track) =>
      scene.identity === "linked" || track.score !== null)) &&
      views.some((tracks) => tracks.some((track) => riskFor(track, replay, wbgt) === "high"));
  });
  return firstHigh?.time ?? candidates.find((frame) => frame.tracks.length)?.time ?? 0;
}

function trackLabel(id: string) {
  const cameraTrack = id.split(" / ")[1];
  return cameraTrack ? `Track ${cameraTrack}` : id;
}

function visibleTrackLabels(tracks: DemoTrack[], order: string[]) {
  const anchors: DemoTrack[] = [];
  for (const id of order) {
    const track = tracks.find((item) => item.id === id);
    if (track && !anchors.some(({ box }) =>
      Math.abs(track.box[0] - box[0]) < 0.22 && Math.abs(track.box[1] - box[1]) < 0.12)) {
      anchors.push(track);
    }
  }
  return new Set(anchors.map(({ id }) => id));
}

function timeLabel(seconds: number) {
  const minutes = Math.floor(seconds / 60);
  return `${minutes}:${String(Math.floor(seconds % 60)).padStart(2, "0")}`;
}

function Playback({ scene, replay, heat }: {
  readonly scene: DemoScene;
  readonly replay: DemoReplay;
  readonly heat: HeatScreening;
}) {
  const wbgt = heat.environment === scene.environment ? heat.estimated_wbgt_c : null;
  const duration = Math.min(...scene.cameras.map((camera) => camera.duration));
  const [time, setTime] = useState(() => Math.min(duration, initialPosition(scene, replay, wbgt)));
  const [highOnly, setHighOnly] = useState(false);
  const [playing, setPlaying] = useState(false);
  const [selected, setSelected] = useState<string>();
  const [unavailable, setUnavailable] = useState<string[]>([]);
  const [playbackError, setPlaybackError] = useState(false);
  const cameraDescriptionId = useId();
  const videos = useRef<Record<string, HTMLVideoElement | null>>({});
  const playbackTime = useRef(time);

  const visible = scene.cameras.map((camera) => ({
    camera,
    tracks: unavailable.includes(camera.id) ? [] : tracksAt(camera, time),
  }));
  const groups = new Map<string, { track: ScreenedTrack; cameras: string[] }>();
  for (const { camera, tracks } of visible) {
    for (const track of tracks) {
      const item = { ...track, risk: riskFor(track, replay, wbgt) };
      const group = groups.get(track.id);
      if (group) {
        group.cameras.push(camera.label);
        if ((item.score ?? -1) > (group.track.score ?? -1)) group.track = item;
      } else {
        groups.set(track.id, { track: item, cameras: [camera.label] });
      }
    }
  }
  const roster = [...groups.values()].sort(({ track: a }, { track: b }) =>
    Number(b.risk === "high") - Number(a.risk === "high") || (b.score ?? -1) - (a.score ?? -1));
  const highCount = roster.filter(({ track }) => track.risk === "high").length;
  const listedPeople = highOnly ? roster.filter(({ track }) => track.risk === "high") : roster;
  const labelOrder = roster.filter(({ track }) => track.risk === "high" && track.id !== selected)
    .map(({ track }) => track.id);
  if (selected) labelOrder.unshift(selected);

  function seek(position: number) {
    playbackTime.current = position;
    setTime(position);
    Object.values(videos.current).forEach((video) => {
      if (video && video.readyState > 0) video.currentTime = position;
    });
  }

  async function togglePlayback() {
    if (playing) {
      setPlaying(false);
      return;
    }
    if (playbackTime.current >= duration - 0.1) seek(0);
    const master = videos.current[scene.cameras[0].id];
    try {
      if (!master || master.error) return;
      setPlaybackError(false);
      await Promise.all(Object.values(videos.current).map((video) => video?.play()));
      setPlaying(true);
    } catch {
      Object.values(videos.current).forEach((video) => video?.pause());
      setPlaying(false);
      setPlaybackError(true);
    }
  }

  useEffect(() => {
    const active = Object.values(videos.current).filter(
      (video): video is HTMLVideoElement => video !== null,
    );
    const master = videos.current[scene.cameras[0].id];
    if (!master || !playing) {
      active.forEach((video) => video.pause());
      return;
    }
    let request: number;
    const tick = () => {
      const now = Math.min(master.currentTime, duration);
      playbackTime.current = now;
      setTime(Math.floor(now * 12) / 12);
      if (master.ended || now >= duration - 0.02) {
        setTime(now);
        setPlaying(false);
        return;
      }
      active.forEach((video) => {
        if (video !== master && video.readyState > 0 && Math.abs(video.currentTime - now) > 0.1) {
          video.currentTime = now;
        }
      });
      request = requestAnimationFrame(tick);
    };
    request = requestAnimationFrame(tick);
    return () => {
      cancelAnimationFrame(request);
      active.forEach((video) => video.pause());
    };
  }, [duration, playing, scene]);

  return (
    <>
      <div className="demo-views" data-view-count={scene.cameras.length}>
        {visible.map(({ camera, tracks }) => {
          const labels = visibleTrackLabels(tracks, labelOrder);
          return (
            <figure className="demo-view" key={camera.id}>
              <figcaption>
                <span>{camera.label}</span>
                <span className="camera-track-count">{tracks.length} {tracks.length === 1 ? "track" : "tracks"}</span>
              </figcaption>
              <div className="camera-stage">
                <div className="demo-camera-frame" style={{
                  aspectRatio: `${camera.width} / ${camera.height}`,
                  width: `min(100%, ${camera.width / camera.height * 100}cqh)`,
                }}>
                  <video ref={(video) => { videos.current[camera.id] = video; }}
                    src={`/api/demo/replay/${camera.id}.mp4`}
                    muted playsInline preload="auto" aria-label={camera.label}
                    onLoadedMetadata={(event) => { event.currentTarget.currentTime = playbackTime.current; }}
                    onError={() => {
                      setPlaying(false);
                      setUnavailable((values) => [...values, camera.id]);
                    }} />
                  {tracks.map((track) => {
                    const [left, top, right, bottom] = track.box;
                    const risk = groups.get(track.id)?.track.risk ?? "unknown";
                    const focused = track.id === selected;
                    return (
                      <div key={track.id} className="demo-track-box" data-risk={risk}
                        data-selected={focused} data-reference={track.reference_box} aria-hidden="true"
                        style={{ left: `${left * 100}%`, top: `${top * 100}%`,
                          width: `${(right - left) * 100}%`, height: `${(bottom - top) * 100}%` }}>
                        {labels.has(track.id) ? <span>{trackLabel(track.id)}</span> : null}
                      </div>
                    );
                  })}
                </div>
                {unavailable.includes(camera.id) ? <p className="preview-overlay">Video unavailable</p> : null}
              </div>
            </figure>
          );
        })}
      </div>
      <div className="demo-playback">
        <Button size="md" kind="ghost" onClick={() => void togglePlayback()} renderIcon={playing ? Pause : Play}
          disabled={unavailable.length > 0}>
          {playing ? "Pause" : "Play"}
        </Button>
        <Slider id="playback-position" labelText="Playback position" hideLabel hideTextInput
          min={0} max={duration} step={0.1} value={time} formatLabel={timeLabel}
          disabled={unavailable.length > 0}
          onChange={({ value }) => {
            if (Math.abs(value - time) > 0.055) seek(value);
          }} />
        <output>{timeLabel(time)} / {timeLabel(duration)}</output>
      </div>
      {playbackError ? <InlineNotification kind="error" title="Playback could not start"
        subtitle="Try playing the camera views again." hideCloseButton /> : null}
      {scene.identity !== "single" ? (
        <p className="demo-provenance">
          {scene.identity === "linked"
            ? "Shared person ID · Dashed boxes mark reference annotations."
            : "Separate recordings · Track IDs belong to each camera."}
        </p>
      ) : null}
      <section className="demo-roster" aria-labelledby="people-heading">
        <header className="monitor-section-heading demo-roster-heading">
          <div>
            <h2 id="people-heading">People in view</h2>
            <p>{roster.length} {roster.length === 1 ? "person" : "people"} · {highCount} high risk</p>
          </div>
          <ContentSwitcher size="sm" aria-label="Filter people by heat risk" selectedIndex={highOnly ? 1 : 0}
            onChange={({ index }) => setHighOnly(index === 1)}>
            <Switch name="all" text="All" />
            <Switch name="high" text="High risk" />
          </ContentSwitcher>
        </header>
        {listedPeople.length === 0 ? (
          <p className="monitor-empty">{highOnly ? "No high-risk people in view." : "No people tracked at this position."}</p>
        ) : (
          <Table size="md" aria-label="People in view">
            <TableHead>
              <TableRow>
                <TableHeader scope="col">Person</TableHeader>
                <TableHeader scope="col">Workload</TableHeader>
                <TableHeader scope="col">Heat risk</TableHeader>
              </TableRow>
            </TableHead>
            <TableBody>
              {listedPeople.map(({ track, cameras }) => {
                const label = trackLabel(track.id);
                const descriptionId = `${cameraDescriptionId}-${encodeURIComponent(track.id)}`;
                return (
                  <TableRow key={track.id} data-selected={selected === track.id}>
                    <TableCell>
                      <Button type="button" kind="ghost" size="sm" className="demo-person"
                        aria-pressed={selected === track.id} aria-label={`Locate ${label}`} aria-describedby={descriptionId}
                        onClick={() => setSelected((current) => current === track.id ? undefined : track.id)}>
                        <span className="demo-person-title">{label}<CenterToFit aria-hidden="true" /></span>
                        <small id={descriptionId}>{cameras.join(" · ")}</small>
                      </Button>
                    </TableCell>
                    <TableCell>
                      {track.level ? (
                        <><span className="workload-level">{track.level.replaceAll("_", " ")}</span>
                          {track.score !== null ? <small>{track.score.toFixed(3)} motion score</small> : null}</>
                      ) : "Unscored"}
                    </TableCell>
                    <TableCell><RiskIndicator risk={track.risk} /></TableCell>
                  </TableRow>
                );
              })}
            </TableBody>
          </Table>
        )}
      </section>
    </>
  );
}

export function DemoMonitor({ heat, sourceControl }: {
  readonly heat: HeatScreening;
  readonly sourceControl: ReactNode;
}) {
  const [replay, setReplay] = useState<DemoReplay>();
  const [sceneId, setSceneId] = useState<string>();
  const [error, setError] = useState(false);

  useEffect(() => {
    const request = new AbortController();
    getDemoReplay(request.signal).then(setReplay).catch(() => {
      if (!request.signal.aborted) setError(true);
    });
    return () => request.abort();
  }, []);

  const scene = replay?.scenes.find((item) => item.id === sceneId) ?? replay?.scenes[0];
  return (
    <section className="demo-monitor" aria-labelledby="camera-feeds-heading">
      <header className="monitor-section-heading demo-monitor-heading">
        <div className="camera-heading">
          <h2 id="camera-feeds-heading">Camera feeds</h2>
          {sourceControl ?? <span>Playback</span>}
        </div>
        {scene && replay && replay.scenes.length > 1 ? (
          <Select id="demo-scene" labelText="Camera view" inline size="sm" value={scene.id}
            onChange={(event) => setSceneId(event.target.value)}>
            {replay.scenes.map((item) => <SelectItem key={item.id} value={item.id} text={item.label} />)}
          </Select>
        ) : null}
      </header>
      {error ? <InlineNotification kind="error" title="Recorded feeds unavailable"
        subtitle="Reload the page to reconnect to the playback service." hideCloseButton /> :
        scene && replay ? <Playback key={scene.id} scene={scene} replay={replay} heat={heat} /> :
          <InlineLoading description="Loading recorded feeds" />}
    </section>
  );
}
