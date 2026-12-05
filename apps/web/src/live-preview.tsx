import { VideoOff } from "@carbon/icons-react";
import { unstable__IconIndicator as IconIndicator, InlineLoading } from "@carbon/react";
import { type ReactNode, useEffect, useRef, useState } from "react";

import type { Monitoring } from "./api";
import { loadMediaMtxReader, type MediaMtxReader } from "./mediamtx-reader";

type PreviewState = "connecting" | "playing" | "reconnecting" | "unavailable";

const retryDelays = [1_000, 2_000, 4_000, 8_000] as const;

function previewStateLabel(state: PreviewState): string {
  switch (state) {
    case "connecting":
      return "Connecting to near-live preview…";
    case "playing":
      return "Near-live WebRTC preview connected.";
    case "reconnecting":
      return "Preview interrupted. Reconnecting automatically…";
    case "unavailable":
      return "No video from this camera.";
  }
}

export function LivePreview({
  status,
  camera,
  detection,
  sourceControl,
}: {
  readonly status: Monitoring["status"];
  readonly camera: string;
  readonly detection: "on" | "error";
  readonly sourceControl: ReactNode;
}) {
  const videoRef = useRef<HTMLVideoElement>(null);
  const [previewState, setPreviewState] = useState<PreviewState>(
    status === "live" ? "connecting" : "unavailable",
  );

  useEffect(() => {
    const video = videoRef.current;
    if (video === null) return;

    let disposed = false;
    let reader: MediaMtxReader | undefined;
    let retryTimer: number | undefined;
    let retryAttempt = 0;

    const clearMedia = () => {
      const stream = video.srcObject;
      video.srcObject = null;
      if (stream instanceof MediaStream) {
        for (const track of stream.getTracks()) track.stop();
      }
    };

    const scheduleReconnect = () => {
      if (disposed || status !== "live") return;
      reader?.close();
      reader = undefined;
      clearMedia();
      setPreviewState("reconnecting");
      const delay = retryDelays[Math.min(retryAttempt, retryDelays.length - 1)];
      retryAttempt += 1;
      retryTimer = window.setTimeout(connect, delay);
    };

    const connect = () => {
      if (disposed || status !== "live") return;
      setPreviewState(retryAttempt === 0 ? "connecting" : "reconnecting");
      void loadMediaMtxReader()
        .then((Reader) => {
          if (disposed) return;
          let currentReader: MediaMtxReader;
          currentReader = new Reader({
            url: new URL("/api/preview/whep", window.location.origin).toString(),
            onError: () => {
              if (reader === currentReader) scheduleReconnect();
            },
            onTrack: (event) => {
              if (disposed || reader !== currentReader || event.track.kind !== "video") return;
              const stream = event.streams[0] ?? new MediaStream([event.track]);
              video.srcObject = stream;
              retryAttempt = 0;
              setPreviewState("playing");
              void video.play().catch(() => undefined);
            },
          });
          reader = currentReader;
        })
        .catch(() => scheduleReconnect());
    };

    if (status === "live") {
      connect();
    } else {
      setPreviewState("unavailable");
      clearMedia();
    }

    return () => {
      disposed = true;
      reader?.close();
      if (retryTimer !== undefined) window.clearTimeout(retryTimer);
      clearMedia();
    };
  }, [camera, status]);

  return (
    <section aria-label={`Near-live preview from ${camera}`} className="stream-frame">
      <header className="monitor-section-heading">
        <div className="camera-heading"><h2>Camera feeds</h2>{sourceControl ?? <span>Live</span>}</div>
        <IconIndicator kind={previewState === "playing" ? "normal" : "unknown"}
          label={previewState === "playing" ? "Connected" : previewState === "unavailable" ? "Unavailable" : "Connecting"} />
      </header>
      <div className="live-camera-caption">
        <span>{camera}</span>
        {status === "live" ? (
          <IconIndicator kind={detection === "on" ? "normal" : "unknown"}
            label={detection === "on" ? "Detection active" : "Detection unavailable"} />
        ) : null}
      </div>
      <div className="video-shell">
        <video
          aria-label={`Near-live preview from ${camera}`}
          autoPlay
          controls={previewState === "playing"}
          muted
          playsInline
          ref={videoRef}
        />
        {previewState === "unavailable" ? (
          <div className="live-preview-state" role="status">
            <VideoOff aria-hidden size={32} />
            <p>{previewStateLabel(previewState)}</p>
          </div>
        ) : previewState === "playing" ? null : (
          <div className="live-preview-state"><InlineLoading description={previewStateLabel(previewState)} /></div>
        )}
        {previewState === "playing" ? <p role="status" className="sr-only">{previewStateLabel(previewState)}</p> : null}
      </div>
    </section>
  );
}
