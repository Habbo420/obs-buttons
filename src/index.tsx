import { ButtonItem, Field, PanelSection, PanelSectionRow, staticClasses } from "@decky/ui";
import { callable, definePlugin } from "@decky/api";
import { useCallback, useEffect, useState } from "react";
import { FaVideo } from "react-icons/fa";

type Status =
  | { ok: false; error: string }
  | {
      ok: true;
      recording: boolean;
      paused: boolean;
      record_ms: number;
      streaming: boolean;
      reconnecting: boolean;
      stream_ms: number;
    };

type Action = "StartRecord" | "StopRecord" | "StartStream" | "StopStream";

const getStatus = callable<[], Status>("get_status");
const sendAction = callable<[action: Action], { ok: boolean; error?: string }>("send_action");

function formatTime(ms: number): string {
  const total = Math.floor(ms / 1000);
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${pad(Math.floor(total / 3600))}:${pad(Math.floor(total / 60) % 60)}:${pad(total % 60)}`;
}

function Content() {
  const [status, setStatus] = useState<Status>();
  const [busy, setBusy] = useState(false);
  const [actionError, setActionError] = useState<string>();

  const refresh = useCallback(async () => {
    setStatus(await getStatus());
  }, []);

  // Ask OBS for its status once a second while this panel is open.
  useEffect(() => {
    let timer: number | undefined;
    let closed = false;
    const loop = async () => {
      await refresh().catch(console.error);
      if (!closed) timer = window.setTimeout(loop, 1000);
    };
    loop();
    return () => {
      closed = true;
      window.clearTimeout(timer);
    };
  }, [refresh]);

  const run = async (action: Action) => {
    setBusy(true);
    setActionError(undefined);
    try {
      const result = await sendAction(action);
      if (!result.ok) setActionError(result.error);
      // OBS needs a moment before its status reflects the change.
      await new Promise((resolve) => window.setTimeout(resolve, 700));
      await refresh();
    } finally {
      setBusy(false);
    }
  };

  if (!status) {
    return (
      <PanelSection>
        <PanelSectionRow>
          <Field label="Looking for OBS..." />
        </PanelSectionRow>
      </PanelSection>
    );
  }

  if (!status.ok) {
    return (
      <PanelSection>
        <PanelSectionRow>
          <Field label="Not connected" description={status.error} />
        </PanelSectionRow>
      </PanelSection>
    );
  }

  const recordText = !status.recording
    ? "Not recording"
    : `${status.paused ? "Paused" : "● REC"} ${formatTime(status.record_ms)}`;
  const streamText = !status.streaming
    ? "Not streaming"
    : `${status.reconnecting ? "Reconnecting" : "● LIVE"} ${formatTime(status.stream_ms)}`;

  return (
    <>
      {actionError && (
        <PanelSection>
          <PanelSectionRow>
            <Field label="That did not work" description={actionError} />
          </PanelSectionRow>
        </PanelSection>
      )}
      <PanelSection title="Recording">
        <PanelSectionRow>
          <Field label={recordText} />
        </PanelSectionRow>
        <PanelSectionRow>
          <ButtonItem
            layout="below"
            disabled={busy}
            onClick={() => run(status.recording ? "StopRecord" : "StartRecord")}
          >
            {status.recording ? "Stop Recording" : "Start Recording"}
          </ButtonItem>
        </PanelSectionRow>
      </PanelSection>
      <PanelSection title="Stream">
        <PanelSectionRow>
          <Field label={streamText} />
        </PanelSectionRow>
        <PanelSectionRow>
          <ButtonItem
            layout="below"
            disabled={busy}
            onClick={() => run(status.streaming ? "StopStream" : "StartStream")}
          >
            {status.streaming ? "Stop Stream" : "Start Stream"}
          </ButtonItem>
        </PanelSectionRow>
      </PanelSection>
    </>
  );
}

export default definePlugin(() => ({
  name: "OBS Buttons",
  titleView: <div className={staticClasses.Title}>OBS Buttons</div>,
  content: <Content />,
  icon: <FaVideo />,
}));
