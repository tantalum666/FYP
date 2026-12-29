import { useEffect, useState } from "react";
import type { DateTime } from "luxon";
import type { Language, Occurrence, Translate } from "../types";
import { ConversationWorkspace } from "../workspace/ConversationWorkspace";
import { useWorkspace } from "../workspace/WorkspaceContext";
import { useSceneActivity } from "./useSceneActivity";
import { AliceScene } from "./AliceScene";
import { HomeConditions } from "./HomeConditions";
import { AliceAgenda } from "./AliceAgenda";

export function AliceHome({
  visible = true,
  conversationRequest = 0,
  surface,
  t,
  language,
  now,
  zone,
  events,
  connection,
  obscured,
  onPlan,
  onMore,
  onReconnect,
  onTasks,
  onEvent,
  onConversationState,
  task,
  onClearTask,
  onOpenTask,
  onOpenMemory,
  onOpenCalendar,
  focusNoticeId,
  onFocusNoticeConsumed,
  onReviewSurface,
}: {
  visible?: boolean;
  conversationRequest?: number;
  surface: "web" | "device";
  t: Translate;
  language: Language;
  now: DateTime;
  zone: string;
  events: Occurrence[] | null;
  connection: "online" | "offline" | "connecting";
  obscured: boolean;
  onPlan: () => void;
  onMore: () => void;
  onReconnect?: () => void;
  onTasks: () => void;
  onEvent: (event: Occurrence) => void;
  onConversationState: (value: { dirty: boolean; busy: boolean }) => void;
  task?: { id: string; title: string };
  onClearTask: () => void;
  onOpenTask?: (taskId: string) => void;
  onOpenMemory?: (memoryId: string) => void;
  onOpenCalendar?: (ref: string, dateHint?: string) => void;
  focusNoticeId?: string;
  onFocusNoticeConsumed?: () => void;
  onReviewSurface?: (page: "today" | "tasks") => void;
}) {
  const scene = useSceneActivity();
  const [localWaiting,setLocalWaiting]=useState(false);
  const { data } = useWorkspace();
  const [expanded, setExpanded] = useState(
    () => new URLSearchParams(location.search).get("conversation") === "open",
  );
  useEffect(() => {
    if (conversationRequest) setExpanded(true);
  }, [conversationRequest]);
  useEffect(() => {
    const wake = (event: MessageEvent) => {
      if (
        event.origin === location.origin &&
        event.data?.type === "alice-open-conversation"
      )
        setExpanded(true);
    };
    navigator.serviceWorker?.addEventListener("message", wake);
    return () => navigator.serviceWorker?.removeEventListener("message", wake);
  }, []);
  return (
    <section
      className={`alice-home alice-home-${surface} ${expanded ? "conversation-expanded" : ""}`}
      hidden={!visible}
      aria-label={t("Alice home", "Alice 首页")}
    >
      <AliceScene
        t={t}
        active={visible && scene.visible && !scene.blocked && !obscured}
        motion={scene.motion}
        voiceState={data?.voice.state ?? "idle"}
        listening={localWaiting}
        obscured={obscured}
        classroom={data?.classroom_commerce === true}
        connection={connection}
        onPlan={onPlan}
        onMore={onMore}
        onReconnect={onReconnect}
      />
      <HomeConditions
        now={now}
        zone={zone}
        language={language}
        t={t}
        visible={visible && !obscured && scene.visible}
      />
      <AliceAgenda
        t={t}
        language={language}
        now={now}
        zone={zone}
        events={events}
        obscured={obscured || expanded}
        onCalendar={onPlan}
        onEvent={onEvent}
        onTasks={onTasks}
        onOpenTask={onOpenTask}
      />
      <div className="alice-home-conversation" inert={obscured}>
        <ConversationWorkspace
          onWakeListeningChange={setLocalWaiting}
          visible
          t={t}
          immersive
          compactHome={surface === "web"}
          expanded={expanded}
          onExpandedChange={setExpanded}
          suspended={!visible || obscured || (surface !== "web" && !scene.visible)}
          taskId={task?.id}
          taskTitle={task?.title}
          onClearTask={onClearTask}
          onOpenTask={onOpenTask}
          onOpenMemory={onOpenMemory}
          onOpenCalendar={onOpenCalendar}
          focusNoticeId={focusNoticeId}
          onFocusNoticeConsumed={onFocusNoticeConsumed}
          onStateChange={onConversationState}
          onReviewSurface={onReviewSurface}
        />
      </div>
    </section>
  );
}
