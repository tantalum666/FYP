import { LiveFlightCheckout, startsFlightCheckout } from "./LiveFlightCheckout";
import { useLiveFlightReview } from "./useLiveFlightReview";
import { SharedSignOut } from "./SharedAccess";
import { DayFocus } from "./DayFocus";
import { ScheduleChoices } from "./ScheduleChoices";
import { Modal } from "../components/Dialogs";
import { FlightChoices, OrderCard, OtherOrders } from "./CommerceConversation";
import { needsDecision, needsOwnerReview, orderKey, orderStatus, typedReviewRef, type CalendarFlightChoice, type CommerceReview } from "./commercePresentation";
import { useCommerceReviews, type CommerceRef } from "./commerceReviews";
import type { CatalogueQuery } from "./CatalogueFilter";
import { BasketQuantityEditor, type BasketChange } from "./BasketQuantityEditor";
import { SiteOffers } from "./SiteOffers";
import { RealShopResults, type RealShopQuery } from "./RealShopResults";
import { PurchaseHistory, type PurchaseFilter, type PurchaseFocus } from "./PurchaseHistory";
import { opensPurchaseHistory, browsesTestShop, repeatsShop } from "./purchaseLanguage";
import { quietChatIntent } from "./quietChat";
import { ComposerFiles } from "./ComposerFiles";
import { AliceCheckIn } from "./AliceCheckIn";
import { HomeCaption } from "./HomeCaption";
import { HotelSandboxCheckout } from "./HotelSandboxCheckout";
import { useHomeTranscript, withSavedTurns } from "./useHomeTranscript";
import { forgetCatalogue, rememberCatalogue, restoreCatalogue } from "./catalogueResume";
import { PriceWatches, type PriceAlertDraft } from "./PriceWatches";
import { EarlierTrip, TripPlan, type TripControl } from "./TripPlan";
import { PersonalPlanCard } from "./PersonalPlanCard";
import type { PlanControl } from "./personalPlan";
import { InitiativeMessage, type InitiativeFinding } from "./InitiativeMessages";
import { InitiativeHistory } from "./InitiativeHistory";
import { MailReplyReminders } from "./MailReplyReminder";
import { companionState, reportInteraction, showDelivery } from "../companion/interaction";
import { replyDelivery, SpokenDelivery } from "../companion/delivery";
import { ComposerMenu } from "./ComposerMenu";
import { useChatFiles } from "./useChatFiles";
import { CHAT_FILE_ACCEPT, type ChatFileReference } from "./chatFiles";
import "./composer-files.css";
import { AssistantRefreshStatus } from "./AssistantRefreshStatus";
import { useAssistantFootprint } from "../companion/useAssistantFootprint";
import { ConversationScroll } from "./ConversationScroll";
import { proposalDecisionNotice } from "./proposalDecision";
import { personalContextVisible } from "./personal/types";
import type { ReactNode } from "react";
import {
  lazy,
  Suspense,
  useCallback,
  useEffect,
  useLayoutEffect,
  useMemo,
  useRef,
  useState,
} from "react";
import {
  ImagePlus,
  MonitorUp,
  Mic,
  MicOff,
  Send,
  Plus,
  MoreHorizontal,
  ArrowLeft,
  Square,
  FolderCheck,
  HelpCircle,
  Box,
  Camera,
} from "lucide-react";
import {
  ApiError,
  errorText,
  pendingWrite,
  request,
  retryPending,
  write,
  writeStream,
} from "../api";
import { type ToolProgress } from "../replyStream";
import type { Translate } from "../types";
import { useWorkspace } from "./WorkspaceContext";
import { ResponseFence } from "./personal/responseFence";
import type { GoogleStatus } from "./GoogleImportReview";
import { VoiceAudio, type VoiceEvent } from "./audio";
import { usePreparedVoice } from "./media/usePreparedVoice";
import { handoverTicket } from "./voice-ticket";
import { TurnWorkDetails, type TurnWork } from "./TurnWork";
import { useDraftGuard } from "../components/DraftGuard";
import { apiOrigin, isNative } from "../native";
import { ProposalActionCard } from "./ProposalActionCard";
import type {
  Proposal,
  ProposalDecisionOptions,
  ProposalDecisionReply,
  Reply,
} from "./assistantTypes";
import { JobActionCard } from "./JobActionCard";
import { requestJobAction } from "./jobRequests";
import type { JobAction } from "./jobRequests";
import {
  isApplicationAction,
  isDesktopAction,
  isFolderAction,
  jobStateLabel,
} from "./jobTypes";
import type { ComputerJob } from "./jobTypes";
import { PermissionControl } from "./PermissionsPanel";
import { ReplyOwedAsk } from "./replyOwedAsk";
import "./assistant-minimal.css";
import {
  appendLiveTranscript,
  appendOrderUpdates,
  asksApprovalStatus,
  focusedOrderTurn,
  conversationWithFindings,
  latestAssistantReply,
  placeCardAtReply,
  spokenReplyAnchor,
  showOrderOnHome,
  type ConversationTurn,
} from "./conversationTranscript";
import { MediaDevicePanel } from "./media/MediaDevicePanel";
const DeskVisionPanel = lazy(() => import("./media/DeskVisionPanel"));
import type { TakeWakeInput } from "./media/wakeInput";
import { useAliceWake } from "./wake/useAliceWake";

export function AssistantPanel({
  t,
  taskId,
  taskTitle,
  immersive = false,
  compactHome = false,
  workspace = false,
  onStateChange,
  onWakeListeningChange,
  expanded = false,
  onExpandedChange,
  suspended = false,
  homeHint,
  onClearTask,
  onOpenTask,
  onOpenMemory,
  onOpenCalendar,
  focusNoticeId,
  onFocusNoticeConsumed,
  onReviewSurface,
}: {
  t: Translate;
  taskId?: string;
  taskTitle?: string;
  immersive?: boolean;
  compactHome?: boolean;
  workspace?: boolean;
  onStateChange?: (state: { dirty: boolean; busy: boolean }) => void;
  expanded?: boolean;
  onExpandedChange?: (expanded: boolean) => void;
  suspended?: boolean;
  homeHint?: ReactNode;
  onWakeListeningChange?: (listening:boolean)=>void;
  onClearTask?: () => void;
  onOpenTask?: (taskId: string) => void;
  onOpenMemory?: (memoryId: string) => void;
  onOpenCalendar?: (ref: string, dateHint?: string) => void;
  focusNoticeId?: string;
  onFocusNoticeConsumed?: () => void;
  onReviewSurface?: (page: "today" | "tasks") => void;
}) {
  const { data, refresh, offline, stale, reconnecting } = useWorkspace();
  const ownerView = data?.principal.kind === "owner";
  const routineAccess = useRef(new ResponseFence()).current;
  routineAccess.update(
    data?.principal.id ?? "",
    !suspended && personalContextVisible(ownerView, data?.personal_context_visible, offline, stale),
  );
  const [expandedFindings, setExpandedFindings] = useState<string[]>([]);
  const [cueFindingId, setCueFindingId] = useState<string>();
  useEffect(() => {
    const clear = () => { setExpandedFindings([]); setCueFindingId(undefined); };
    window.addEventListener("desk:session", clear);
    window.addEventListener("desk:personal-context", clear);
    return () => { window.removeEventListener("desk:session",clear); window.removeEventListener("desk:personal-context",clear); };
  }, []);
  function showFindingSources(id:string, open:boolean) {
    setExpandedFindings(old => {
      if (old.includes(id) === open) return old;
      return open ? [...old.slice(-15), id] : old.filter(key => key !== id);
    });
  }
  const [turns, setTurns] = useState<ConversationTurn[]>([]);
  const refreshScope =
    data?.principal.kind === "owner" && data.personal_context_visible &&
    data.google?.connected && !offline && !stale
      ? data.google.review_version
      : null;
  const refreshFence = useRef(new ResponseFence()).current;
  refreshFence.update(refreshScope ?? "", !!refreshScope);
  useEffect(() => {
    const invalidate = () => {
      refreshFence.update("", false);
      setTurns((old) => old.filter((turn) => turn.googleRefreshEpoch === undefined));
    };
    const events = ["desk:session", "desk:personal-context", "desk:auth-required", "offline"];
    events.forEach((name) => window.addEventListener(name, invalidate));
    return () => {
      refreshFence.update("", false);
      events.forEach((name) => window.removeEventListener(name, invalidate));
    };
  }, [refreshFence]);
  const [view, setView] = useState<
    "chat" | "help" | "followups" | "purchases" | "price-watches"
  >("chat");
  const [historyFilter, setHistoryFilter] = useState<PurchaseFilter>("all");
  const purchaseFocus=useRef<PurchaseFocus|null>(null);
  useEffect(()=>{
    const clear=()=>{purchaseFocus.current=null;};
    const session=(event:Event)=>{if((event as CustomEvent).detail?.reason!=="connected") clear();};
    if(data && (!ownerView || data.personal_context_visible===false))clear();
    window.addEventListener("desk:auth-required",clear);window.addEventListener("desk:personal-context",clear);
    window.addEventListener("desk:session",session);
    return ()=>{window.removeEventListener("desk:auth-required",clear);window.removeEventListener("desk:personal-context",clear);
      window.removeEventListener("desk:session",session);};
  },[ownerView,data?.personal_context_visible,!!data]);
  const [watchSource,setWatchSource]=useState<string>();
  const [watchDraft,setWatchDraft]=useState<PriceAlertDraft>();
  function openPriceWatches(id?:string,draft?:typeof watchDraft){
    setWatchDraft(draft);
    setWatchSource(id);setMenu(false);setView("price-watches");onExpandedChange?.(true);
  }
  const [voiceSlow, setVoiceSlow] = useState(false);
  const [voiceActivity, setVoiceActivity] = useState<VoiceEvent["activity"]>();
  const [menu, setMenu] = useState(false);
  useEffect(()=>{
    if (!focusNoticeId?.startsWith("price-watch-") || !ownerView || !data?.personal_context_visible || suspended) return;
    openPriceWatches(focusNoticeId.slice("price-watch-".length));
    onFocusNoticeConsumed?.();
  },[focusNoticeId,ownerView,data?.personal_context_visible,suspended,onFocusNoticeConsumed]);
  const [attachments, setAttachments] = useState(false);
  const closeAttachments = useCallback(() => setAttachments(false), []);
  const attachmentButton = useRef<HTMLButtonElement>(null);
  const fileInput = useRef<HTMLInputElement>(null);
  const chatFiles = useChatFiles();
  const commerce = useCommerceReviews();
  const typedCommerceReview = useRef<CommerceRef | undefined>(undefined);
  const [basketEdit, setBasketEdit] = useState<{ref: CommerceRef; chat: string; task?: string} | null>(null);
  useEffect(() => { setBasketEdit(null); }, [taskId, data?.principal.id, data?.personal_context_visible]);
  const fileContext = useRef(false);
  const filesEnabled =
    !!data?.text_ai.attachments?.enabled &&
    data?.principal.kind === "owner" &&
    !!data.personal_context_visible;
  const [fileDrag, setFileDrag] = useState(false);
  const [mediaOpen, setMediaOpen] = useState<"devices" | "vision" | null>(null);
  const [jobs, setJobs] = useState<ComputerJob[]>([]);
  const [jobsError, setJobsError] = useState<unknown>(null);
  const [jobActionError, setJobActionError] = useState<unknown>(null);
  const [jobActionNotice, setJobActionNotice] = useState("");
  const [jobsReadAt, setJobsReadAt] = useState(0);
  const seenJobs = useRef<Set<string> | null>(null);
  const [attentionJobs, setAttentionJobs] = useState<string[]>([]);
  const [jobBusy, setJobBusy] = useState<string | null>(null);
  const [jobCancelling, setJobCancelling] = useState<string | null>(null);
  const jobScope = useRef(taskId);
  jobScope.current = taskId;
  const jobAttention = jobs.filter(
    (job) => job.state === "review" || job.state === "unknown" || job.state === "owner_takeover",
  ).length;
  const menuButton = useRef<HTMLButtonElement>(null),
    menuPanel = useRef<HTMLDivElement>(null);
  const owner = useRef(false);
  owner.current = data?.principal.kind === "owner";
  const allowOrderUpdates = !!data?.personal_context_visible &&
    !data.calendar_extras.quiet_now &&
    data.calendar_extras.preferences.proactivity !== "off";
  const activityView = useRef({
    view,
    allowOrderUpdates,
    privateVisible: !!data?.personal_context_visible,
  });
  activityView.current = {
    view,
    allowOrderUpdates,
    privateVisible: !!data?.personal_context_visible,
  };
  useEffect(() => {
    if (!menu) return;
    menuPanel.current?.querySelector<HTMLElement>("button,a")?.focus();
    const close = (event: PointerEvent) => {
      if (
        !menuPanel.current?.contains(event.target as Node) &&
        !menuButton.current?.contains(event.target as Node)
      )
        setMenu(false);
    };
    document.addEventListener("pointerdown", close);
    return () => document.removeEventListener("pointerdown", close);
  }, [menu]);
  const panelFootprint = useAssistantFootprint(immersive);
  const followLatest = useRef(true);
  const composer = useRef<HTMLTextAreaElement>(null);

  const [text, setText] = useState(""),
    [busy, setBusy] = useState(false),
    [error, setError] = useState<unknown>(null);
  const [outgoingText, setOutgoingText] = useState<string | null>(null);
  const [readError, setReadError] = useState<unknown>(null);
  const pending = pendingWrite();
  const pendingAction =
    pending &&
    (pending.path.startsWith("/computer/") ||
      /^\/assistant\/proposals\/[a-f0-9]{32}\/decisions$/.test(pending.path))
      ? pending
      : null;
  const pendingMessage = pendingWrite()?.path === "/assistant/messages/stream";
  const [reply, setReply] = useState<Reply | null>(null),
    [liveMessage, setLiveMessage] = useState(""),
    [progress, setProgress] = useState<ToolProgress[]>([]),
    [proposalRead, setProposalRead] = useState({ rows: [] as Proposal[], epoch: -1 }),
    [notice, setNotice] = useState("");
  const showRoutineReviews = !readError && routineAccess.accepts(proposalRead.epoch);
  const proposals = useMemo(
    () => showRoutineReviews ? proposalRead.rows : proposalRead.rows.filter(p => p.kind !== "routine_skip"),
    [proposalRead, showRoutineReviews],
  );
  const [voiceState, setVoiceState] = useState("idle"),
    [transcript, setTranscript] = useState("");
  const interactionSource = useRef(Symbol("conversation"));
  useEffect(() => {
    const source = interactionSource.current;
    reportInteraction(
      source,
      suspended
        ? null
        : companionState(
            voiceState === "idle" && busy ? "thinking" : voiceState,
          ),
    );
    return () => reportInteraction(source, null);
  }, [voiceState, busy, suspended]);
  useLayoutEffect(() => {
    const field = composer.current;
    if (!field) return;
    field.style.height = "44px";
    field.style.height = `${Math.max(44, Math.min(120, field.scrollHeight))}px`;
  }, [text, view, voiceState]);
  const [sharing, setSharing] = useState(false),
    [visionBusy, setVisionBusy] = useState(false),
    [imageCount, setImageCount] = useState(0);
  const imageInput = useRef<HTMLInputElement | null>(null);
  const audio = useRef<VoiceAudio | null>(null),
    alive = useRef(true);
  const conversationId = useRef<string | undefined>(undefined);
  const home = useHomeTranscript(!!(ownerView && data?.personal_context_visible &&
    data.home_history?.enabled && !taskId && !reconnecting), data?.home_history?.generation, conversationId);
  const priorHomeGeneration = useRef(data?.home_history?.generation);
  useEffect(() => {
    const generation = data?.home_history?.generation;
    if (!taskId && generation !== undefined && priorHomeGeneration.current !== undefined &&
        priorHomeGeneration.current !== generation) {
      conversationId.current = undefined;
      typedCommerceReview.current = undefined;
      setTurns([]);
      setOutgoingText(null);
    }
    priorHomeGeneration.current = generation;
  }, [data?.home_history?.generation, taskId]);
  const liveFlight = useLiveFlightReview(conversationId, taskId, data ? ownerView : undefined,
    !!data?.personal_context_visible, !suspended && !reconnecting,
    home.saved.slice().reverse().find(turn => turn.flightReview));
  const {current: ownerFlight, receive: receiveFlight, update: updateFlight} = liveFlight;
  useEffect(() => {
    const controller = new AbortController();
    const clear = () => { controller.abort(); forgetCatalogue(); };
    const session = (event: Event) => { if ((event as CustomEvent).detail?.reason !== "connected") clear(); };
    window.addEventListener("desk:session", session);
    window.addEventListener("desk:auth-required", clear);
    if (data && (!ownerView || data.personal_context_visible === false)) clear();
    else if (ownerView && data?.personal_context_visible && !suspended && !reconnecting) {
      void restoreCatalogue(taskId,controller.signal).then(turn => {
        if (!turn || controller.signal.aborted || (conversationId.current && conversationId.current !== turn.commerceChat)) return;
        conversationId.current = turn.commerceChat;
        setTurns(old => {
          if (old.some(item=>item.catalogHandle?.token===turn.catalogHandle.token)) return old;
          const index=old.findIndex(item=>item.id===turn.id || (item.at && item.at>turn.at));
          if(index<0)return [...old,turn];
          return [...old.slice(0,index),turn,...old.slice(index+(old[index].id===turn.id?1:0))];
        });
      });
    }
    return () => {
      controller.abort();
      window.removeEventListener("desk:session",session);
      window.removeEventListener("desk:auth-required",clear);
    };
  },[ownerView, data?.personal_context_visible, !!data, taskId, suspended, reconnecting]);
  async function selectOriginal(source: {proposal_id?: string; job_id?: string}) {
    if (await liveFlight.select(source, {id:`flight-review:${crypto.randomUUID()}`,at:new Date().toISOString()})) {
      setView("chat");
      if (immersive && !suspended) onExpandedChange?.(true);
    }
  }

  const contextTouched = useRef(0);
  const priorInstance = useRef(data?.chat_instance);
  useEffect(() => {
    const instance = data?.chat_instance;
    if (!instance) return;
    const changed = priorInstance.current && priorInstance.current !== instance;
    priorInstance.current = instance;
    if (!changed) return;
    // Drop volatile handles before the next turn. Leave pending operations
    // alone. Persistent reviews and receipts use their own read-only recovery.
    conversationId.current = undefined;
    contextTouched.current = 0;
    typedCommerceReview.current = undefined;
    forgetCatalogue();
    if (fileContext.current) {
      fileContext.current = false;
      setNotice(t("Alice reconnected. Attach earlier files again to discuss them.",
        "Alice 已重新连接。要继续讨论之前的附件，请重新添加。"));
    }
  }, [data?.chat_instance, t]);
  const voiceRevision = useRef<string | undefined>(undefined);
  const pendingSubmission = useRef<string | null>(null);
  const submissionGeneration = useRef(0);
  const pendingHttp = useRef<{
    body: object;
    generation: number;
    refreshEpoch: number;
    message: string;
    display?: string;
    draft?: string;
    fileKeys: string[];
    files: ChatFileReference[];
  } | null>(null);
  const modeSwitching = useRef(false);
  const [microphone, setMicrophone] = useState(false);
  useEffect(() => {
    onStateChange?.({
      dirty: !!text.trim() || chatFiles.files.length > 0,
      busy,
    });
  }, [text, busy, chatFiles.files.length, onStateChange]);
  useEffect(() => {
    if (suspended) setMediaOpen(null);
  }, [suspended]);
  useEffect(() => {
    const stopBackgroundVision = () => {
      if (!document.hidden) return;
      setMediaOpen(null);
      audio.current?.stopVision();
    };
    document.addEventListener("visibilitychange", stopBackgroundVision);
    return () => document.removeEventListener("visibilitychange", stopBackgroundVision);
  }, []);
  const speechText = useRef({ user: "", assistant: "" });
  const activityReading = useRef(false);
  const reading = useRef(false);
  const proposalRevision = useRef(0);
  const loadActivity = useCallback(async () => {
    if (
      !owner.current ||
      !activityView.current.privateVisible ||
      activityReading.current
    )
      return;
    const scope = taskId;
    activityReading.current = true;
    try {
      const activity = await request<{ jobs: ComputerJob[] }>(
        `/computer/jobs${scope ? `?task_id=${encodeURIComponent(scope)}` : ""}`,
      );
      if (alive.current && jobScope.current === scope) {
        const prior = seenJobs.current;
        const incoming = activity.jobs
          .filter(
            (job) =>
              !["succeeded", "failed", "cancelled", "expired"].includes(
                job.state,
              ) ||
              (prior && !prior.has(job.id)),
          )
          .map((job) => job.id);
        seenJobs.current = new Set(activity.jobs.map((job) => job.id));
        setAttentionJobs((old) =>
          [...new Set([...old, ...incoming])].slice(-20),
        );
        setJobs(activity.jobs);
        setJobsReadAt(Date.now());
        setJobsError(null);
      }
    } catch (reason) {
      if (alive.current && jobScope.current === scope) setJobsError(reason);
    } finally {
      activityReading.current = false;
    }
  }, [taskId]);
  useEffect(() => {
    setJobs([]);
    seenJobs.current = null;
    setAttentionJobs([]);
    setJobsReadAt(0);
    void loadActivity();
  }, [loadActivity]);
  useEffect(() => {
    window.addEventListener("desk:jobs", loadActivity);
    return () => window.removeEventListener("desk:jobs", loadActivity);
  }, [loadActivity]);
  async function actOnJob(job: ComputerJob, action: JobAction) {
    if (action === "cancel" ? jobCancelling : jobBusy) return;
    if (action === "cancel") setJobCancelling(job.id);
    else setJobBusy(job.id);
    setJobActionError(null);
    setJobActionNotice("");
    try {
      await requestJobAction(job, action);
      if (action === "verify" && isApplicationAction(job.action)) {
        setJobActionNotice(
          t(
            "The file was reopened and matches the verified operation.",
            "文件已重新打开核对，与已核验操作一致。",
          ),
        );
      }
      await loadActivity();
      void refresh();
    } catch (reason) {
      setJobActionError(reason);
      void loadActivity();
    } finally {
      if (action === "cancel") setJobCancelling(null);
      else setJobBusy(null);
    }
  }
  const turnText = (turn: { body: string; jobId?: string }) => {
    if (!immersive || expanded || !turn.jobId) return turn.body;
    const job = jobs.find((item) => item.id === turn.jobId);
    const failure = job?.result?.query_failure;
    return job
      ? `${failure === "access_denied" ? t("Search failed · site refused access", "查询失败 · 网站拒绝访问")
        : failure === "needs_owner" ? t("Needs your input", "等待你接手")
        : failure ? t("No verified result", "未查到可核实的结果")
        : jobStateLabel(job.state, t)} · ${job.request.title}`
      : t(
          "Open the conversation for this action’s details.",
          "打开对话查看这项操作的详情。",
        );
  };
  const jobCard = (job: ComputerJob) =>
    data?.personal_context_visible ? (
      <JobActionCard
        key={job.id}
        job={job}
        onBuyFlight={(id)=>void selectOriginal({job_id:id}).catch(setError)}
        t={t}
        busy={!!jobBusy}
        cancelling={!!jobCancelling || offline}
        fresh={
          !jobsError && !offline && !stale && Date.now() - jobsReadAt < 6000
        }
        available={
          !!(job.action === "computer_use"
            ? ["unknown", "succeeded"].includes(job.state) ||
              (job.request.engine === "managed"
                ? data?.computer?.managed_browser?.enabled &&
                  data.computer.managed_browser.configured
                : data?.computer?.computer_use?.enabled &&
                  data.computer.computer_use.configured)
            : isApplicationAction(job.action)
              ? data?.computer?.applications?.enabled &&
                data.computer.applications.configured
              : isDesktopAction(job.action)
                ? data?.computer?.desktop?.ready
                : isFolderAction(job.action)
                  ? data?.computer?.folder?.configured
                  : data?.computer?.enabled)
        }
        refreshToken={jobsReadAt}
        onAction={(action) => void actOnJob(job, action)}
      />
    ) : null;
  const language = t("en", "zh");
  const voiceActive = microphone;
  const interruptSpeech = data?.voice.provider === "openai_live";
  const interruptLabel = interruptSpeech
    ? t("Stop speaking and keep listening", "停止播报，继续聆听")
    : t("Stop speaking", "停止播报");
  const [liveCamera, setLiveCamera] = useState(false);
  const [rtcStandby, setRtcStandby] = useState(false);
  const [extendedCall, setExtendedCall] = useState(false);
  const [sharedCall, setSharedCall] = useState(false);
  const [rtcMedia, setRtcMedia] = useState(false);
  const [capturing, setCapturing] = useState(false);
  const cameraPreview = useRef<MediaStream | null>(null);
  const { takePreparedVoice, prepared } = usePreparedVoice(
    !!(ownerView && !suspended && !offline && !reconnecting && !voiceActive && !data?.voice.active &&
      data?.voice.supports_webrtc && data.calendar_extras?.preferences?.voice_webrtc),
    language,
    `${data?.voice.config_revision}-${data?.calendar_extras?.preferences?.speech_eagerness}`,
  );
  const omni =
    !!data?.voice.configured &&
    (data.voice.supports_text ?? data.voice.provider === "qwen_omni") &&
    owner.current;
  const unavailable = !data || reconnecting;
  const sharedWake = data?.voice.wake_word?.shared === true;
  const [askRemoteWake, setAskRemoteWake] = useState(false);
  const otherMic = !!(data?.voice.active || (!sharedWake && data?.voice.wake_word?.active));
  const wake = useAliceWake({
    shared: sharedWake,
    language,
    available:
      owner.current &&
      !!data?.voice.configured &&
      !!data.voice.wake_word?.available,
    paused: suspended || reconnecting || mediaOpen !== null || view !== "chat" ||
      (sharedWake && !!data?.voice.active && !voiceActive),
    engaged: voiceState !== "idle" || busy || microphone,
    onWake: (input) => startVoice(true, input),
    ownerKey: owner.current ? data?.principal.id : undefined,
    occupied: otherMic,
  });
  useEffect(()=>{ onWakeListeningChange?.(wake.state === "waiting" || wake.state === "quiet"); return ()=>onWakeListeningChange?.(false); },[wake.state,onWakeListeningChange]);
  const voiceElsewhere =
    otherMic &&
    !wake.enabled &&
    !voiceActive;
  const endCallLabel = wake.enabled
    ? t("End conversation and listen for Alice again", "结束交谈，恢复叫名监听")
    : t("Turn off microphone and switch to text", "关闭麦克风并改用文字");
  useEffect(() => {
    const revision = data?.voice.config_revision;
    if (
      revision &&
      voiceRevision.current &&
      revision !== voiceRevision.current
    ) {
      wake.disable();
      endVoice();
      conversationId.current = undefined;
      setNotice(
        t(
          "Voice service changed. Your next message starts a new context.",
          "语音服务已切换，下条消息将使用新的上下文。",
        ),
      );
    }
    voiceRevision.current = revision;
  }, [data?.voice.config_revision, wake.disable, t]);
  function endVoice() {
    if (immersive && audio.current) showDelivery("neutral");
    setVoiceActivity(undefined);
    setCapturing(false);
    setExtendedCall(false);
    cameraPreview.current = null;
    setLiveCamera(false);
    setRtcMedia(false);
    setRtcStandby(false);
    const engine = audio.current;
    audio.current = null;
    engine?.close();
    modeSwitching.current = false;
    setMicrophone(false);
    setBusy(false);
    setVoiceState("idle");
    setVoiceSlow(false);
    setSharing(false);
    setVisionBusy(false);
    setAttachments(false);
  }
  useEffect(() => {
    if (reconnecting) endVoice();
  }, [reconnecting]);
  useEffect(() => {
    // Never leave a live microphone or shared camera behind a management panel.
    if (view !== "chat" && view !== "price-watches" && audio.current) endVoice();
  }, [view, voiceActive]);
  useEffect(() => {
    const renewed = (event: Event) => {
      submissionGeneration.current += 1;
      pendingHttp.current = null;
      setOutgoingText(null);
      setLiveMessage("");
      if ((event as CustomEvent<{reason?:string}>).detail?.reason !== "connected") commerce.clear();
      typedCommerceReview.current=undefined;
      setTurns([]);
      conversationId.current = undefined;
      fileContext.current = false;
      if (
        (event as CustomEvent<{ reason?: string }>).detail?.reason !==
          "connected" ||
        !owner.current
      )
        chatFiles.clear();
      endVoice();
      if (
        (event as CustomEvent<{ reason?: string }>).detail?.reason ===
          "connected" &&
        owner.current
      )
        wake.rearm();
      else wake.disable();
    };
    window.addEventListener("desk:session", renewed);
    return () => window.removeEventListener("desk:session", renewed);
  }, [wake.rearm, wake.disable, chatFiles.clear]);
  useEffect(() => {
    if (
      data?.personal_context_visible === false ||
      (data?.principal.kind && data.principal.kind !== "owner")
    ) {
      commerce.clear();
      typedCommerceReview.current=undefined;
      setTurns([]);
      chatFiles.clear();
      fileContext.current = false;
      submissionGeneration.current += 1;
      pendingHttp.current = null;
      setOutgoingText(null);
      setLiveMessage("");
      setBusy(false);
    }
  }, [data?.personal_context_visible, data?.principal.kind, chatFiles.clear]);
  useEffect(() => {
    if (suspended && audio.current) endVoice();
  }, [suspended]);
  useEffect(() => {
    audio.current?.refreshContext();
  }, [data?.permissions?.version]);
  const previousTask = useRef(taskId);
  useEffect(() => {
    if (previousTask.current === taskId) return;
    previousTask.current = taskId;
    submissionGeneration.current += 1;
    setOutgoingText(null);
    if (pendingSubmission.current) setText(pendingSubmission.current);
    pendingSubmission.current = null;
    finishTranscript(true);
    endVoice();
    // Keep visible messages and unsent text, but never replay a different task's
    // model context. Reconnecting still requires the next explicit user input.
    conversationId.current = undefined;
    fileContext.current = false;
    setNotice(
      t(
        "Discussion changed. Your next message starts a fresh context; earlier messages stay visible.",
        "讨论对象已切换。下一条消息会使用新的上下文，之前的消息仍可查看。",
      ),
    );
  }, [taskId]);
  useEffect(() => {
    if (
      immersive &&
      (proposals.length > 0 || view !== "chat" || (!busy && pendingMessage))
    )
      onExpandedChange?.(true);
  }, [
    immersive,
    proposals.length,
    view,
    busy,
    pendingMessage,
    onExpandedChange,
  ]);
  useEffect(() => {
    if (immersive && turns.at(-1)?.jobId) onExpandedChange?.(true);
  }, [turns, immersive, onExpandedChange]);
  useEffect(() => {
    if (immersive && !expanded) setView("chat");
  }, [immersive, expanded]);
  const showOrderUpdates = useCallback(
    (updates: CommerceReview[]) => {
      if (
        !updates.length ||
        !owner.current ||
        !activityView.current.privateVisible ||
        !ownerView ||
        !data?.personal_context_visible ||
        !activityView.current.allowOrderUpdates
      )
        return;
      const chat = conversationId.current;
      if (chat) setTurns((old) => appendOrderUpdates(old, updates, chat, t));
    },
    [
      ownerView,
      data?.personal_context_visible,
      t,
    ],
  );
  const savedBasketChat = home.saved.slice().reverse().find(turn => turn.orderKey?.startsWith("shop/"))?.commerceChat;
  useEffect(() => {
    if (!ownerView || !data?.personal_context_visible)
      return;
    let current = true;
    // A flight card and a shopping basket can restore independently into one chat.
    const stillCurrent = (chat: string) => current && (!conversationId.current || conversationId.current === chat);
    void commerce
      .restore(taskId, stillCurrent, savedBasketChat)
      .then((result) => {
        if (result && stillCurrent(result.chat)) {
          conversationId.current = result.chat;
          showOrderUpdates(result.updates);
        }
      })
      .catch(() => {});
    return () => {
      current = false;
    };
  }, [
    ownerView,
    data?.personal_context_visible,
    taskId,
    savedBasketChat,
    commerce.restore,
    showOrderUpdates,
  ]);
  useDraftGuard(!!text.trim() || chatFiles.files.length > 0, busy);
  const reload = useCallback(async () => {
    if (reading.current) return;
    reading.current = true;
    try {
      void loadActivity();
      try {
        if (ownerView) {
          const chat=conversationId.current;
          const updates=await commerce.refresh(chat);
          if(alive.current && chat===conversationId.current) showOrderUpdates(updates);
        }
        const epoch = routineAccess.capture();
        const revision = proposalRevision.current;
        const next = await request<{ proposals: Proposal[] }>(
          "/assistant/proposals",
        );
        if (alive.current && proposalRevision.current === revision) {
          // Leaving the pending list can mean accepted, cancelled or expired.
          // Only the decision receipt can establish whether an action happened.
          setProposalRead({ rows: next.proposals, epoch });
          setReadError(null);
        }
      } catch (e) {
        if (alive.current) setReadError(e);
      }
    } finally {
      reading.current = false;
    }
  }, [language, ownerView, loadActivity, commerce.refresh, showOrderUpdates, routineAccess]);
  useEffect(() => {
    alive.current = true;
    return () => {
      alive.current = false;
      submissionGeneration.current += 1;
      const engine = audio.current;
      audio.current = null;
      engine?.close();
    };
  }, []);
  useEffect(() => {
    const tick = () => {
      if (!document.hidden && !suspended) void reload();
    };
    tick();
    const timer = setInterval(tick, 2000);
    document.addEventListener("visibilitychange", tick);
    return () => {
      clearInterval(timer);
      document.removeEventListener("visibilitychange", tick);
    };
  }, [reload, suspended]);
  const showHttpReply = useCallback(
    async (submitted: string, result: Reply) => {
      const pending = pendingHttp.current;
      const scope = result.google_refresh_scope;
      if (scope) {
        const current = () => pending && pending === pendingHttp.current &&
          pending.generation === submissionGeneration.current &&
          refreshFence.accepts(pending.refreshEpoch);
        if (!current() || scope.review_version !== refreshScope) return;
        // Recheck the exact receipt before displaying a delayed or recovered response.
        const status = await request<GoogleStatus>("/google/status");
        if (!current() || !status.last_refresh_ref || status.last_refresh_ref !== scope.last_refresh_ref)
          return;
      }
      const googleRefreshEpoch = scope ? pending?.refreshEpoch : undefined;
      const submittedFiles = pendingHttp.current?.files ?? [];
      const userText = pendingHttp.current?.display ?? submitted;
      // Timestamps order entries, but two replies can share a timestamp.
      // Keep the card, receipt and restored marker on one unique reply.
      const id = crypto.randomUUID();
      const replyId = result.history_ids?.[1] ?? `reply:${id}`;
      const at = result.history_at ?? new Date().toISOString();
      chatFiles.sent(pendingHttp.current?.fileKeys ?? []);
      setReply(result.google_refresh_scope || result.approval_summary || result.day_focus ? null : result);
      if (immersive && !suspended)
        showDelivery(result.kind === "reply" ? replyDelivery(result.delivery, result.message) : "neutral");
      conversationId.current = result.conversation_id;
      if (result.desk_vision === "choose_source" && immersive && !suspended) {
        onExpandedChange?.(true);
      }
      if(result.kind==="price_watches"){openPriceWatches(undefined,result.watch_draft);}
      if (result.kind === "purchase_history" && result.purchase_filter) {
        purchaseFocus.current=result.purchase_record ? {source:"owner_checkout",id:result.purchase_record,
          task:taskId,filter:"shop",manage:false} : null;
        setHistoryFilter(result.purchase_filter);
        setView("purchases");
        if (immersive && !suspended) onExpandedChange?.(true);
      }
      if(result.conversation_id && result.live_flight_checkout){
        receiveFlight(result.conversation_id,result.live_flight_checkout,{
          id: replyId, at,
        });
        if(immersive && !suspended) onExpandedChange?.(true);
      }
      if ((result.site_review || result.hotel_checkout || result.trip_plan || result.personal_plan || result.schedule_options || result.day_focus) && immersive && !suspended) onExpandedChange?.(true);
      const card = result.shopping_order
        ? { ...result.shopping_order, kind: "shop" as const }
        : result.flight_booking
          ? { ...result.flight_booking, kind: "flight" as const }
          : null;
      const shortlist = !!result.flight_shortlist_chat;
      const catchUp = result.kind === "quiet_catch_up";
      const privateOverview = !!(result.approval_summary || result.day_focus || result.schedule_options);
      const privateChat = card || shortlist || result.site_review || result.catalog_handle || result.flight_alternatives || result.live_flight_checkout || result.hotel_checkout || result.trip_plan || result.personal_plan || catchUp || privateOverview
        ? result.conversation_id : undefined;
      if ((card || shortlist) && result.conversation_id) {
        commerce.receive(result.conversation_id, card, taskId, shortlist);
      }
      typedCommerceReview.current=undefined;
      contextTouched.current = Date.now();
      setBasketEdit(null);
      setLiveMessage("");
      setProgress([]);
      setError(
        result.permission_error ? new ApiError(result.permission_error) : null,
      );
      if (result.catalog_handle && result.conversation_id) {
        rememberCatalogue(result.catalog_handle, result.conversation_id, taskId, replyId);
      }
      const newTurns: ConversationTurn[] = [
          {
            id: result.history_ids?.[0] ?? `message:${id}`,
            at,
            role: "user" as const,
            body: userText,
            googleRefreshEpoch,
            files: submittedFiles,
            kind: catchUp ? result.kind : undefined,
            commerceChat: privateChat,
            approvalTask: privateOverview ? taskId ?? null : undefined,
          },
          {
            id: replyId,
            at,
            role: "assistant" as const,
            googleRefreshEpoch,
            body:
              card && !result.commerce_note
                ? orderStatus(card, t)
                : result.flight_alternatives
                  ? result.flight_alternatives.original
                    ? result.flight_alternatives.alternatives.map(({ segment }) => segment.flight).join(" · ")
                    : t(
                      `${result.flight_alternatives.alternatives.length} available flights`,
                      `有 ${result.flight_alternatives.alternatives.length} 班可选`,
                    )
                  : result.message,
            orderKey:
              card && (!result.commerce_note || (card.kind === "flight" && card.calendar_preview)) ? orderKey(card) : undefined,
            orderVersion: card?.version,
            deskVision: result.desk_vision === "choose_source",
            catchUpRef: result.catch_up_ref,
            choices: result.flight_alternatives,
            catalogHandle: result.catalog_handle,
            tripPlan: result.trip_plan,
            personalPlan: result.personal_plan,
            scheduleOptions: result.schedule_options,
            commerceChat: privateChat,
            approvalTask: privateOverview ? taskId ?? null : undefined,
            approvalSummary: result.approval_summary,
            dayFocus: result.day_focus,
            kind: result.kind,
            jobId: result.job?.id,
            browserProposal: result.proposal?.kind === "browser_research" ? result.proposal.id : undefined,
            siteReview: result.site_review && result.conversation_id
              ? { id: result.site_review.id, chat: result.conversation_id } : undefined,
            hotelReview: result.hotel_checkout && result.conversation_id
              ? {id:result.hotel_checkout.id,chat:result.conversation_id} : undefined,
            turn_work: result.turn_work,
          },
        ];
      setTurns(old => withSavedTurns(old, newTurns).slice(-40));
      if (result.history_ids) home.remember(newTurns);
      setOutgoingText(null);
      pendingHttp.current = null;
    },
    [chatFiles.sent, commerce.receive, home.remember, receiveFlight, immersive, suspended, onExpandedChange, taskId, t, refreshScope, refreshFence],
  );
  useEffect(() => {
    const recovered = (event: Event) => {
      const { operation, result } = (
        event as CustomEvent<{
          operation: { path: string; body: object };
          result: Reply;
        }>
      ).detail;
      const pending = pendingHttp.current;
      if (
        !pending ||
        !alive.current ||
        pending.generation !== submissionGeneration.current ||
        operation.path !== "/assistant/messages/stream" ||
        JSON.stringify(operation.body) !== JSON.stringify(pending.body) ||
        typeof result?.message !== "string"
      )
        return;
      void showHttpReply(pending.message, result)
        .then(() => {
          if (pending.generation !== submissionGeneration.current) return;
          if (pendingHttp.current === pending) {
            pendingHttp.current = null;
            setOutgoingText(null);
          }
          if (result.kind !== "quiet_catch_up" && result.kind !== "approval_status") return reload();
        })
        .catch(setError);
    };
    window.addEventListener("desk:write-recovered", recovered);
    return () => window.removeEventListener("desk:write-recovered", recovered);
  }, [reload, showHttpReply]);
  async function send(e: React.FormEvent | null, choice?: {
    message: string; review?: CommerceRef; display?: string;
    trip?: TripControl;
    personal?: PlanControl;
    siteResearch?: string;
    calendarFlightChoice?: CalendarFlightChoice; catchUpRef?: string;
    basketChange?: { ref: CommerceRef; change: BasketChange }; repeatShop?: string;
    catalogueFilter?: {ref: CommerceRef; query: CatalogueQuery}; realShopQuery?: RealShopQuery; watchReview?:string;
  }) {
    e?.preventDefault();
    if (
      busy ||
      (!choice && !text.trim() && !chatFiles.files.length) ||
      reconnecting ||
      pendingAction ||
      pendingMessage
    )
      return;
    wake.pause();
    followLatest.current = true;
    if (immersive && !suspended) showDelivery("neutral");
    const submitted = choice ? choice.message : text.trim()
      ? text
      : t("Please review these files.", "请帮我看看这些文件。");
    const asksRetail = /(?:查(?:一下)?真[实實]商品|(?:搜索真实|搜尋真實)商品|(?:在|用)\s*shopify|search\s+(?:the\s+)?shopify)/i.test(submitted);
    const comparingFlights = ownerFlight?.chat === conversationId.current &&
      ["offers","searching","review","seller_only"].includes(ownerFlight?.view.state ?? "") &&
      /最便宜|最[低平]|最快|最短|cheapest|lowest (?:total|fare|price)|fastest|shortest (?:flight|travel)/i.test(submitted) &&
      !/商品|购物|購物|哪款|哪件|product|shopping/i.test(submitted);
    const replyingToFlight = !!flightTurn && flightTurn === lastTurn;
    const opensCommerce = asksRetail || replyingToFlight || comparingFlights || opensPurchaseHistory(submitted) || browsesTestShop(submitted) || repeatsShop(submitted);
    const statusAsk = asksApprovalStatus(submitted);
    const catchUp = quietChatIntent(submitted);
    const catchUpRef = catchUp === "ack"
      ? choice?.catchUpRef ?? latestCatchUp?.catchUpRef
      : undefined;
    const editing = choice?.basketChange?.ref ?? (
      !choice && basketEdit?.chat === conversationId.current && basketEdit?.task === taskId ? basketEdit?.ref : undefined
    );
    const review = editing ? undefined : choice?.review ?? (
      !choice && !opensCommerce && !statusAsk && !catchUp && lastTurn?.kind !== "quiet_catch_up" ? typedCommerceReview.current : undefined
    );
    // Saved Work uses the local HTTP worker even when realtime text is available.
    const savedWork = submitted.split(/[\r\n]/).some((line) =>
      /^(?:continue the task from before|继续刚才那个任务|(?:continue work|继续工作)\s+[0-9a-f]{32}\s+v[0-9]+)[ .。]*$/i.test(line.trim())
    );
    // The local handler owns the overview and resolves short approval replies against current records.
    const approvalContext = lastTurn?.approvalSummary || orderRows.some(needsDecision) || proposals.length;
    const approvalReply = approvalContext && /^(?:yes\b|ok(?:ay)?\b|sure\b|approve\b|confirm\b|accept\b|decline\b|cancel\b|go ahead\b|do (?:it|them)\b|all of them\b|both\b|pay\b|book it\b|(?:全部|都|一起)?(?:好|确定|确认|同意|可以|拒绝|取消|接受))/i.test(submitted.normalize("NFKC").trim());
    const shortlistChat = commerce.hasShortlist.current && commerce.tracked.current === conversationId.current;
    // A typed Calendar refresh question needs the authenticated HTTP reply fence.
    const refreshQuestion = /(?:google|谷歌)\s*(?:calendar|日[历曆])/i.test(submitted) &&
      /(?:what|(?:last|latest|recent)\s+(?:confirmed\s+)?(?:refresh|sync)|什么|什麼|甚麼|哪些)/i.test(submitted) &&
      /(?:chang|updat|refresh|sync|更新|刷新|同步|变更|變更|变化|變化|改动)/i.test(submitted);
    const useOmni = omni && !opensCommerce && !editing && !startsFlightCheckout(submitted) && !statusAsk && !approvalReply && !refreshQuestion && !catchUp && !savedWork && !shortlistChat && !choice && !review && !chatFiles.files.length && !fileContext.current;
    if (catchUp && immersive && !suspended) onExpandedChange?.(true);
    if (contextTouched.current && Date.now() - contextTouched.current >= 30 * 60_000
        && !taskId && !editing && !review && !approvalContext && !shortlistChat && !fileContext.current && !chatFiles.files.length) {
      conversationId.current = undefined;
    }
    const previousHttp = pendingHttp.current;
    const generation = ++submissionGeneration.current;
    const refreshEpoch = refreshFence.capture();
    const draft = choice ? undefined : text;
    if (!useOmni) {
      setOutgoingText(choice?.display ?? submitted);
      if (draft !== undefined) setText("");
      if (immersive && !suspended) onExpandedChange?.(true);
    }
    setBusy(true);
    setError(null);
    setNotice("");
    setReply(null);
    setLiveMessage("");
    setProgress([]);
    try {
      if (useOmni) {
        pendingSubmission.current = submitted;
        const engine = await connectConversation("text");
        if (!engine) throw new Error("VOICE_CONNECTION_FAILED");
        await engine.sendText(submitted);
        setText("");
        return;
      }
      const uploaded = catchUp || statusAsk
        ? { conversationId: conversationId.current, references: [], keys: [] }
        : await chatFiles.upload(
            conversationId.current,
            taskId,
            () => alive.current && generation === submissionGeneration.current,
            (id) => {
              conversationId.current = id;
            },
          );
      if (!alive.current || generation !== submissionGeneration.current) return;
      conversationId.current = uploaded.conversationId;
      if (uploaded.references.length) fileContext.current = true;
      const body = {
        message: submitted,
        ...(catchUpRef ? {catch_up_ref: catchUpRef} : {}),
        ...(choice?.review ? {selected_commerce_card: true} : {}),
        ...(editing ? {basket_edit_target:{id:editing.id,version:editing.version,amount_minor:editing.amount_minor}} : {}),
        ...(choice?.basketChange ? {basket_change: choice.basketChange.change} : {}),
        ...(choice?.repeatShop ? {repeat_shop: choice.repeatShop} : {}),
        ...(choice?.realShopQuery ? {public_shop_query: choice.realShopQuery} : {}),
        ...(choice?.siteResearch ? {site_research: choice.siteResearch} : {}),
        ...(choice?.watchReview ? {price_watch_review:choice.watchReview}:{}),
        ...(choice?.trip ? {trip_control:choice.trip}:{}),
        ...(choice?.personal ? {personal_control:choice.personal}:{}),
        ...(choice?.catalogueFilter ? {catalogue_filter:{review:{id:choice.catalogueFilter.ref.id,version:choice.catalogueFilter.ref.version,
          amount_minor:choice.catalogueFilter.ref.amount_minor},query:choice.catalogueFilter.query}} : {}),
        ...(choice?.calendarFlightChoice ? {calendar_flight_choice:choice.calendarFlightChoice} : {}),
        ...(review ? {[review.kind==="shop" ? "shopping_review" : "flight_review"]:{id:review.id,version:review.version,amount_minor:review.amount_minor}} : {}),
        language,
        task_id: taskId ?? null,
        ...(!taskId && ownerView && data?.home_history?.enabled ? {continue_home:true} : {}),
        conversation_id: conversationId.current ?? null,
        ...(uploaded.references.length
          ? { attachment_ids: uploaded.references.map((file) => file.id) }
          : {}),
      };
      pendingHttp.current = {
        body,
        generation,
        refreshEpoch,
        message: submitted,
        display: choice?.display,
        draft,
        fileKeys: uploaded.keys,
        files: uploaded.references,
      };
      const result = (await writeStream(
        "/assistant/messages/stream",
        body,
        (state) => {
          if (!statusAsk && !catchUp && alive.current && generation === submissionGeneration.current) {
            setLiveMessage(state.reply?.google_refresh_scope ? "" : state.message);
            setProgress(state.tools);
          }
        },
      )) as Reply;
      if (!alive.current || generation !== submissionGeneration.current) return;
      await showHttpReply(submitted, result);
      if (!alive.current || generation !== submissionGeneration.current) return;
      if (pendingHttp.current?.generation === generation) {
        pendingHttp.current = null;
        setOutgoingText(null);
      }
      if (!catchUp && !statusAsk && result.kind !== "approval_status") {
        void reload();
        window.dispatchEvent(new Event("desk:jobs"));
      }
    } catch (e) {
      if (!alive.current || generation !== submissionGeneration.current) return;
      if (
        e instanceof ApiError &&
        ["CHAT_FILE_EXPIRED", "CONVERSATION_NOT_FOUND"].includes(e.code)
      ) {
        conversationId.current = undefined;
        fileContext.current = false;
      }
      if (e instanceof ApiError && e.code === "PENDING_WRITE") {
        pendingHttp.current = previousHttp;
        if (previousHttp) previousHttp.generation = generation;
      }
      if (!useOmni) {
        // Keep the bubble for an uncertain delivery. The existing recovery
        // button checks its stored operation instead of sending a second message.
        if (e instanceof ApiError && e.code === "PENDING_WRITE" ||
            pendingWrite()?.path !== "/assistant/messages/stream") {
          setOutgoingText(null);
          if (draft !== undefined) setText(current => current || draft);
          if (pendingHttp.current?.generation === generation && pendingHttp.current !== previousHttp)
            pendingHttp.current = null;
        }
        setError(
          e instanceof ApiError && e.code === "CONNECTION_LOST"
            ? new ApiError("CHAT_DELIVERY_UNCONFIRMED")
            : e instanceof ApiError
              ? e
              : new ApiError(
                  e instanceof Error ? e.message : "CHAT_FILE_FORMAT",
                ),
        );
      } else {
        // No text was admitted yet. Keep the specific connection notice instead
        // of the generic HTTP-write "unknown result" warning.
        setError(null);
        if (audio.current)
          setNotice(
            t(
              "This message was not sent. Check the connection and try again.",
              "这条消息未发送，请检查连接后重试。",
            ),
          );
      }
      pendingSubmission.current = null;
      setBusy(false);
    } finally {
      if (!useOmni && generation === submissionGeneration.current)
        setBusy(false);
    }
  }
  async function recoverMessage() {
    const operation = pendingWrite();
    if (busy || operation?.path !== "/assistant/messages/stream") return;
    const generation = submissionGeneration.current;
    const body = operation.body as {
      message?: string;
      task_id?: string | null;
    };
    if (
      !pendingHttp.current &&
      typeof body.message === "string" &&
      (body.task_id ?? null) === (taskId ?? null)
    )
      pendingHttp.current = {
        body: operation.body as object,
        generation,
        refreshEpoch: refreshFence.capture(),
        message: body.message,
        fileKeys: [],
        files: [],
      };
    setBusy(true);
    setError(null);
    try {
      await retryPending();
      if (alive.current && generation === submissionGeneration.current) {
        setNotice(t("Message checked.", "已核对消息结果。"));
        if (!quietChatIntent(body.message ?? "") && !asksApprovalStatus(body.message ?? "")) void reload();
      }
    } catch (failure) {
      if (alive.current && generation === submissionGeneration.current) {
        if (pendingWrite()?.path !== "/assistant/messages/stream") {
          const draft = pendingHttp.current?.draft;
          pendingHttp.current = null;
          setOutgoingText(null);
          if (draft !== undefined) setText(current => current || draft);
        }
        setError(failure);
      }
    } finally {
      if (generation === submissionGeneration.current) setBusy(false);
    }
  }
  function showDecision(
    result: ProposalDecisionReply,
    action: "confirm" | "cancel",
    kind?: string,
    proposalId?: string,
  ) {
    if (proposalId && (action === "cancel" || result.job || result.queued)) {
      // A pending list fetched before this receipt must never restore the old action.
      proposalRevision.current++;
      setProposalRead(old => ({...old, rows: old.rows.filter(p => p.id !== proposalId)}));
    }
    setNotice(proposalDecisionNotice(result, action, kind, t));
    const jobId = result.job?.id;
    if (
      action === "confirm" &&
      (result.kind ?? kind) === "browser_research" &&
      jobId
    ) {
      setTurns(old => {
        if (old.some(turn => turn.jobId === jobId)) return old;
        const original = proposalId && [...old,...home.saved].find(turn => turn.browserProposal === proposalId);
        if (original) {
          const updated={...original,jobId};
          return old.some(turn=>turn.id === original.id)
            ? old.map(turn=>turn.id === original.id ? updated : turn) : [...old,updated];
        }
        return [...old,{id: `job:${jobId}`, at: new Date().toISOString(), role:"assistant", body:"", jobId}];
      });
    }
  }
  async function decide(
    id: string,
    action: "confirm" | "cancel",
    options?: ProposalDecisionOptions,
  ) {
    const proposal = proposals.find((p) => p.id === id);
    setBusy(true);
    setError(null);
    try {
      const result = await write<ProposalDecisionReply>(
        `/assistant/proposals/${id}/decisions`,
        { action, ...options },
      );
      if (omni) audio.current?.refreshContext();
      showDecision(result, action, proposal?.kind, id);
      if (result.kind === "browser_research" && result.job) {
        await loadActivity();
      }
      await reload();
      await refresh();
      window.dispatchEvent(new Event("desk:calendar"));
      window.dispatchEvent(new Event("desk:tasks"));
    } catch (e) {
      setError(e);
      await reload();
    } finally {
      setBusy(false);
    }
  }
  function finishTranscript(interrupted = false, work?: TurnWork) {
    const speech = speechText.current;
    const id = crypto.randomUUID();
    const at = new Date().toISOString();
    setTurns((old) =>
      [
        ...old,
        ...(speech.user
          ? [{ id: `speaker:${id}`, at, role: "user" as const, body: speech.user }]
          : []),
        ...(speech.assistant
          ? [
              {
                id: `spoken:${id}`,
                at,
                turn_work: work,
                role: "assistant" as const,
                body:
                  speech.assistant +
                  (interrupted ? t(" (interrupted)", "（已打断）") : ""),
              },
            ]
          : []),
      ].slice(-40),
    );
    speechText.current = { user: "", assistant: "" };
    setTranscript("");
  }
  async function switchToText() {
    // Cancelling permission/connection setup must stop late capture immediately.
    if (wake.enabled || !omni || voiceState === "connecting") {
      endVoice();
    } else {
      modeSwitching.current = true;
      setBusy(true);
      setMicrophone(false);
      setVoiceState("connecting");
      try {
        await audio.current?.setMode("text");
      } catch (e) {
        endVoice();
        setError(e);
      }
    }
    requestAnimationFrame(() => composer.current?.focus());
  }
  async function startVoice(wakeTriggered = false, takeWakeInput?: TakeWakeInput, cloudStandby = false) {
    if (reconnecting || busy || !data?.voice.configured) {
      if (wakeTriggered) wake.rearm();
      return;
    }
    setNotice("");
    wake.pause();
    modeSwitching.current = true;
    setBusy(true);
    setMicrophone(true);
    setVoiceState("connecting");
    try {
      if (audio.current) await audio.current.setMode("voice");
      else await connectConversation("voice", wakeTriggered, takeWakeInput, cloudStandby);
    } catch (e) {
      modeSwitching.current = false;
      setBusy(false);
      setMicrophone(false);
      setError(e);
    }
  }
  async function connectConversation(
    mode: "text" | "voice",
    wakeTriggered = false,
    takeWakeInput?: TakeWakeInput,
    cloudStandby = false,
  ) {
    if (audio.current) return audio.current;
    if (reconnecting || !data?.voice.configured) return null;
    // A fresh wake after long local standby must not retry an expired cloud
    // context. Visible messages remain; no paid reconnection is made here.
    if (contextTouched.current && Date.now() - contextTouched.current >= 30 * 60_000)
      conversationId.current = undefined;
    setError(null);
    setVoiceState("connecting");
    setTranscript("");
    setLiveCamera(false);
    setRtcMedia(false);
    setRtcStandby(false);
    setExtendedCall(false);
    setCapturing(false);
    setSharedCall(false);
    setVoiceActivity(undefined);
    setImageCount(0);
    setSharing(false);
    setVisionBusy(false);
    speechText.current = { user: "", assistant: "" };
    let starting: VoiceAudio | null = null;
    const transcriptSession = crypto.randomUUID();
    const spokenDelivery = new SpokenDelivery();
    try {
      const engine = new VoiceAudio((event) => {
        if (!alive.current || audio.current !== engine) return;
        if (event.type === "capture_ready") setCapturing(true);
        if (event.type === "rtc_media") setRtcMedia(true);
        if (event.type === "rtc_standby") {
          setRtcStandby(!!event.active);
          if (event.active) engine.stopVision();
        }
        if (["ready", "turn_complete", "transcript"].includes(event.type))
          contextTouched.current = Date.now();
        if (event.type === "ready") {
          setExtendedCall(!!event.cloud_standby);
          setLiveCamera(event.transport === "webrtc" && !!event.video);
          setRtcMedia(event.transport === "webrtc");
          if (modeSwitching.current) {
            modeSwitching.current = false;
            setBusy(false);
          }
          if (event.conversation_id)
            conversationId.current = event.conversation_id;
          setMicrophone((event.mode ?? mode) === "voice");
          setVoiceState("listening");
        }
        if (event.type === "turn_waiting" || event.type === "interrupted" || event.type === "turn_listening")
          setVoiceSlow(false);
        if (event.type === "turn_listening") setVoiceState("listening");
        if (event.type === "turn_slow") setVoiceSlow(true);
        if (event.type === "turn_work_wait") setVoiceActivity(event.activity);
        if (["turn_listening", "turn_complete", "turn_review", "interrupted", "closed",
             "ended", "error", "turn_waiting", "audio", "site_review"].includes(event.type))
          setVoiceActivity(undefined);
        if (event.type === "turn_timing" && event.turn_id !== undefined) {
          if (event.response_started) setVoiceSlow(false);
        }
        if (event.type === "vision") {
          if (event.active && cameraPreview.current) setSharedCall(true);
          if (!event.active) cameraPreview.current = null;
          setSharing(!!event.active);
        }
        if (event.type === "image_sent" && event.count)
          setImageCount(event.count);
        if (event.type === "vision_error")
          setNotice(
            t(
              "Image sharing stopped. Try a smaller image or reconnect.",
              "图像分享已停止，请尝试较小图片或重新连接。",
            ),
          );
        if (event.type === "state" && event.state) setVoiceState(event.state);
        if (event.type === "audio") {
          setVoiceSlow(false);
          setVoiceState("speaking");
        }
        if (event.type === "turn_complete" || event.type === "interrupted")
          setVoiceState("listening");
        if (event.type === "turn_complete" || event.type === "interrupted") {
          if (immersive && event.type === "interrupted") showDelivery("neutral");
          spokenDelivery.finish();
          if (event.turn_work && Number.isSafeInteger(event.caption_group)) {
            const id = `voice:${transcriptSession}:${event.caption_group}:assistant`;
            setTurns(old => old.map(turn => turn.id === id ? {...turn,turn_work:event.turn_work} : turn));
          }
          finishTranscript(event.type === "interrupted", event.turn_work);
          if (!modeSwitching.current) setBusy(false);
        }
        if (event.type === "history_pair" && event.history_ids && Number.isSafeInteger(event.caption_group)) {
          const [userId, assistantId] = event.history_ids;
          liveFlight.linkHistory(`voice:${transcriptSession}:${event.caption_group}:assistant`, assistantId);
          setTurns(old => old.map(turn => turn.voiceSession === transcriptSession && turn.voiceGroup === event.caption_group
            ? {...turn,historyId:turn.role === "user" ? userId : assistantId} : turn));
        }
        if (event.type === "transcript") {
          const delivery = immersive ? spokenDelivery.receive(event) : null;
          if (delivery) showDelivery(delivery);
          if (Number.isSafeInteger(event.caption_group)) {
            setTurns((old) =>
              appendLiveTranscript(old, transcriptSession, event),
            );
            return;
          }
          const role = event.role === "user" ? "user" : "assistant";
          if (role === "user" && event.text === pendingSubmission.current)
            pendingSubmission.current = null;
          speechText.current[role] = (
            event.final
              ? (event.text ?? "")
              : speechText.current[role] + (event.text ?? "")
          ).slice(0,8000);
          setTranscript(
            (speechText.current.user
              ? t("You: ", "你：") + speechText.current.user + "\n"
              : "") +
              (speechText.current.assistant
                ? t("Companion: ", "助理：") + speechText.current.assistant
                : ""),
          );
        }
        if (event.type === "desk_vision_offer" && event.conversation_id === conversationId.current) {
          const id = "desk-vision/" + transcriptSession + "/" + event.turn_id;
          setTurns(old => old.some(turn => turn.id === id) ? old : [...old, {
            id, role: "assistant", body: "", deskVision: true,
          }]);
          if (immersive && !suspended) onExpandedChange?.(true);
        }
        if(event.type === "flight_checkout" && event.conversation_id && event.conversation_id === conversationId.current && event.live_flight_checkout){
          receiveFlight(event.conversation_id,event.live_flight_checkout,
            spokenReplyAnchor(transcriptSession, event.caption_group));
          if(immersive && !suspended) onExpandedChange?.(true);
        }
        if ((event.type === "price_alert_status" || (event.type === "price_alert_review" && event.watch_draft)) && owner.current &&
            event.conversation_id && event.conversation_id === conversationId.current) {
          openPriceWatches(undefined, event.watch_draft);
        }
        if (event.type === "catalogue_review" && event.conversation_id && event.conversation_id === conversationId.current) {
          const { conversation_id: chat, catalog_handle: handle, message } = event;
          const anchor = spokenReplyAnchor(transcriptSession, event.caption_group);
          if (handle) rememberCatalogue(handle, chat, taskId, anchor.id);
          setTurns(old => {
            const { turns: located, reply } = placeCardAtReply(old, anchor);
            return located.map(turn => turn === reply ? {
              ...turn, commerceChat: chat, catalogHandle: handle, offerNotice: message,
            } : turn).slice(-40);
          });
          if (immersive && !suspended) onExpandedChange?.(true);
        }
        if (event.type === "personal_plan" && (event.personal_plan || event.schedule_options) && event.conversation_id &&
            event.conversation_id === conversationId.current && owner.current) {
          const anchor=spokenReplyAnchor(transcriptSession,event.caption_group);
          setTurns(old=>{
            const {turns:located,reply}=placeCardAtReply(old,anchor);
            return located.map(turn=>turn===reply?{...turn,commerceChat:event.conversation_id,
              personalPlan:event.personal_plan,scheduleOptions:event.schedule_options,offerNotice:event.message}:turn).slice(-40);
          });
          if (immersive && !suspended) onExpandedChange?.(true);
        }
        if (event.type === "trip_plan" && event.trip_plan && event.conversation_id &&
            event.conversation_id === conversationId.current && owner.current) {
          const anchor = spokenReplyAnchor(transcriptSession, event.caption_group);
          setTurns(old => {
            const { turns: located, reply } = placeCardAtReply(old, anchor);
            return located.map(turn => turn === reply ? {
              ...turn, commerceChat: event.conversation_id, tripPlan:event.trip_plan, offerNotice:event.message,
            } : turn).slice(-40);
          });
          if (immersive && !suspended) onExpandedChange?.(true);
        }
        if (event.type === "site_review" && event.conversation_id && event.conversation_id === conversationId.current && owner.current) {
          const { conversation_id: chat, site_review: site, message } = event;
          const anchor = spokenReplyAnchor(transcriptSession, event.caption_group);
          setTurns(old => {
            const { turns: located, reply } = placeCardAtReply(old, anchor);
            return located.map(turn => turn === reply ? {
              ...turn, commerceChat: chat, offerNotice: message,
              siteReview: site ? { id: site.id, chat } : undefined,
            } : turn).slice(-40);
          });
          if (immersive && !suspended) onExpandedChange?.(true);
        }
        if (event.type === "hotel_checkout" && event.conversation_id && event.conversation_id === conversationId.current) {
          const { conversation_id: chat, hotel_checkout: hotel, message } = event;
          const anchor = spokenReplyAnchor(transcriptSession, event.caption_group);
          setTurns((old) => {
            const { turns: located, reply } = placeCardAtReply(old, anchor);
            return located.map(turn => turn === reply ? {
              ...turn, commerceChat: chat, hotelQuote: message,
              hotelReview: hotel ? { id: hotel.id, chat } : undefined,
            } : turn).slice(-40);
          });
          if (immersive && !suspended) onExpandedChange?.(true);
        }
        if(event.type === "shopping_checkout" && event.conversation_id && event.conversation_id === conversationId.current && event.shopping_order){
          commerce.receive(event.conversation_id,{...event.shopping_order,kind:"shop"},taskId);
          if(immersive && !suspended) onExpandedChange?.(true);
        }
        if (event.type === "proposal" || event.type === "proposals_changed")
          void reload();
        if (event.type === "jobs_changed") {
          window.dispatchEvent(new Event("desk:jobs"));
          if (immersive) onExpandedChange?.(true);
        }
        if (event.type === "error") {
          if (["VOICE_TURN_TIMEOUT", "VOICE_PLAYBACK_UNCONFIRMED", "VOICE_CONNECT_TIMEOUT", "VOICE_CONNECTION_FAILED",
            "AUDIO_CONNECTION_SLOW", "VOICE_INPUT_RATE_LIMITED", "VOICE_INPUT_BACKLOG",
            "VOICE_EMPTY_RESPONSE", "VOICE_RTC_FAILED", "VOICE_STANDBY_UNAVAILABLE"].includes(event.code ?? "")) {
            wake.rearm();
          } else wake.failed();
          modeSwitching.current = false;
          if (pendingSubmission.current) setText(pendingSubmission.current);
          pendingSubmission.current = null;
          audio.current = null;
          engine.close();
          setSharing(false);
          setVisionBusy(false);
          setNotice(errorText(new ApiError(event.code ?? "VOICE_CONNECTION_FAILED"), t));
          setVoiceState("idle");
          setMicrophone(false);
          setBusy(false);
          if (
            [
              "TASK_NOT_FOUND",
              "PRIVATE_TASK_HIDDEN",
              "INVALID_TASK_CONTEXT",
              "TASK_CONTEXT_NOT_ALLOWED",
            ].includes(event.code ?? "")
          ) {
            setNotice(
              t(
                "This task is not available for this conversation. Review it in Tasks or end the task discussion.",
                "当前会话无法读取这件事务。请在事务中核对，或结束事务讨论。",
              ),
            );
          }
          if (event.code === "CONVERSATION_SCOPE_CHANGED") {
            conversationId.current = undefined;
            setNotice(
              t(
                "The discussion context changed. Send again to start with the selected task.",
                "讨论上下文已变化。再次发送会使用当前选中的事务开始新会话。",
              ),
            );
          }
          if (event.code === "CONVERSATION_NOT_FOUND") {
            conversationId.current = undefined;
            setNotice(
              t(
                "The live session expired. Send again to continue here.",
                "实时连接已过期，再次发送即可在这里继续。",
              ),
            );
          }
        }
        if (event.type === "rejected") {
          if (pendingSubmission.current) setText(pendingSubmission.current);
          pendingSubmission.current = null;
          setBusy(false);
          setNotice(
            t(
              "Wait for the current reply or stop it first.",
              "请等待当前回复，或先停止回复。",
            ),
          );
        }
        if (event.type === "closed" || event.type === "ended") {
          if (event.type === "closed" || ["idle", "session_limit", "stopped"].includes(event.reason ?? "")) {
            wake.rearm();
          } else wake.failed();
          modeSwitching.current = false;
          if (pendingSubmission.current) setText(pendingSubmission.current);
          pendingSubmission.current = null;
          finishTranscript(true);
          audio.current = null;
          setVoiceState("idle");
          setSharing(false);
          setVisionBusy(false);
          setMicrophone(false);
          setBusy(false);
          if (event.reason === "memory_changed") {
            setNotice(
              t(
                "Saved memory changed. The next message will use the updated memory in a fresh context.",
                "记忆已更新。下一条消息会在新的对话上下文中使用最新记忆。",
              ),
            );
          }
        }
      });
      starting = engine;
      audio.current = engine;
      const url = new URL("/api/voice/ws", apiOrigin());
      url.protocol = url.protocol === "https:" ? "wss:" : "ws:";
      await engine.start(
        () =>
          handoverTicket(
            async () =>
              (
                await request<{ ticket: string }>("/voice/tickets", {
                  method: "POST",
                  body: "{}",
                })
              ).ticket,
            () => alive.current && audio.current === engine,
          ),
        language,
        url.href,
        {
          mode,
          wakeTriggered,
          cloudStandby,
          rtc: mode === "voice" ? takePreparedVoice() : undefined,
          takeWakeInput,
          conversationId: conversationId.current,
          taskId,
        },
      );
      return engine;
    } catch (e) {
      if (!alive.current || audio.current !== starting) return;
      wake.failed();
      endVoice();
      setError(null);
      const cause = e instanceof Error ? e.name : "";
      setNotice(
        cause === "NotAllowedError" ? t("Allow microphone access for this page in your browser.","请允许此网页使用麦克风。")
        : cause === "NotFoundError" ? t("This device has no available microphone.","这台设备没有可用的麦克风。")
        : cause === "NotReadableError" ? t("The browser could not open this microphone.","浏览器未能打开所选麦克风。")
        : e instanceof ApiError ? errorText(e,t)
        : t("Could not start the voice connection. You can keep typing here.","语音连接未能启动，可以继续在这里输入。")
      );
      return null;
    }
  }
  async function shareVisual(kind: "image" | "screen", file?: File) {
    const engine = audio.current;
    setVisionBusy(true);
    setNotice("");
    try {
      if (kind === "screen") await engine?.shareScreen();
      else if (file) await engine?.shareImage(file);
    } catch {
      if (alive.current && audio.current === engine)
        setNotice(
          t(
            "Sharing did not start. Check permission, image size, and the voice connection.",
            "分享未开始，请检查权限、图片大小和语音连接。",
          ),
        );
    } finally {
      if (alive.current && audio.current === engine) setVisionBusy(false);
    }
  }
  const privateOrdersVisible = ownerView && !!data?.personal_context_visible && !reconnecting;
  const canReviewFindings = privateOrdersVisible && !taskId && !reconnecting && !!data?.initiative?.enabled;
  const renderFinding = (finding: InitiativeFinding, readOnly = false) => (
    <InitiativeMessage key={finding.id} finding={finding} readOnly={readOnly} t={t}
      expandedSources={expandedFindings.includes(finding.id)} onSourcesChange={showFindingSources}
      onOpenTask={onOpenTask} onOpenMemory={onOpenMemory} onOpenCalendar={onOpenCalendar}
      focusNoticeId={readOnly ? undefined : cueFindingId ?? focusNoticeId}
      onFocused={() => { setCueFindingId(undefined); onFocusNoticeConsumed?.(); }} />
  );
  const activeChat = conversationId.current;
  const orderRows =
    privateOrdersVisible &&
    activeChat &&
    commerce.tracked.current === activeChat
      ? commerce.rows
      : [];
  const liveCard = !suspended && !reconnecting && privateOrdersVisible && ownerFlight && ownerFlight.chat === activeChat && ownerFlight.task === taskId
    ? <LiveFlightCheckout key={ownerFlight.view.id ?? ownerFlight.chat} view={ownerFlight.view} canTestPayment={data?.test_purchases?.flights} chat={ownerFlight.chat} t={t} onOpenCalendar={onOpenCalendar} onUpdate={updateFlight} onPriceWatch={openPriceWatches} onSource={(id)=>selectOriginal({proposal_id:id})}/>
    : null;
  const {turns:visibleTurns, reply:flightTurn} = placeCardAtReply(withSavedTurns(home.saved, turns).filter(turn =>
    (turn.googleRefreshEpoch === undefined || refreshFence.accepts(turn.googleRefreshEpoch)) &&
    (!turn.commerceChat || (privateOrdersVisible &&
      (turn.kind !== "quiet_catch_up" || turn.commerceChat === activeChat))) &&
    (turn.approvalTask === undefined ||
      (turn.approvalTask === (taskId ?? null) && turn.commerceChat === activeChat))
  ), liveCard ? ownerFlight?.anchor : undefined,
    liveCard && ownerFlight?.view.receipt?.ticket_numbers?.length ? ownerFlight.view.id : undefined);
  const latestCatchUp = visibleTurns.filter(turn =>
    turn.kind === "quiet_catch_up" && turn.role === "assistant"
  ).at(-1);
  const lastTurn = visibleTurns.at(-1);
  const latestOffers = new Map<string, ConversationTurn>();
  for (const turn of visibleTurns) {
    if (turn.siteReview) latestOffers.set(turn.siteReview.id, turn);
    if (turn.hotelReview) latestOffers.set(turn.hotelReview.id, turn);
    if (turn.catalogHandle) {
      if (turn.catalogHandle.replaces) latestOffers.delete(turn.catalogHandle.replaces);
      latestOffers.set(turn.catalogHandle.token, turn);
    }
    if (turn.orderKey && turn.commerceChat === activeChat) latestOffers.set(turn.orderKey, turn);
  }
  const focusTurn = focusedOrderTurn(visibleTurns, orderRows);
  const focusedOrder = focusTurn
    ? orderRows.find((row) => orderKey(row) === focusTurn.orderKey)
    : orderRows.find(needsOwnerReview);
  const otherOrders = orderRows.filter(row =>
    row !== focusedOrder && !latestOffers.has(orderKey(row)));
  const editedOrder = basketEdit && basketEdit.chat === activeChat && basketEdit.task === taskId
    ? orderRows.find(row => row.kind === "shop" && row.id === basketEdit.ref.id && row.version === basketEdit.ref.version)
    : undefined;
  const orderActions = {
    t,
    onPriceWatch:openPriceWatches,
    busy: busy || unavailable || !!pendingAction || !!chatFiles.files.length,
    onDecision: (message: string, review: CommerceRef) =>
      void send(null, { message, review }),
    onFilterCatalogue: (message:string, ref:CommerceRef, query:CatalogueQuery) =>
      void send(null, {message, catalogueFilter:{ref,query}}),
    onEditBasket: (ref: CommerceRef) => {
      if (!activeChat || ref.kind !== "shop") return;
      setBasketEdit({ref,chat:activeChat,task:taskId});
      typedCommerceReview.current=undefined;
      if (immersive && !suspended) onExpandedChange?.(true);
      requestAnimationFrame(() => composer.current?.focus());
    },
  };
  const hasChoices =
    privateOrdersVisible &&
    focusTurn?.commerceChat === activeChat &&
    !!focusTurn?.choices;
  const needsOrderReview =
    focusedOrder &&
    needsOwnerReview(focusedOrder);
  const homeOrder = focusedOrder && showOrderOnHome(focusedOrder, focusTurn, allowOrderUpdates)
    ? focusedOrder
    : undefined;
  const openOrder =
    lastTurn?.kind !== "quiet_catch_up" && ((homeOrder && needsOrderReview) || hasChoices || focusTurn?.approvalTask !== undefined) &&
    !liveMessage &&
    !busy &&
    !speechText.current.assistant;
  const homeAnswer = lastTurn?.kind === "quiet_catch_up" ? "" : homeOrder
    ? homeOrder.kind === "flight" && homeOrder.calendar_preview
      ? t("Review flight calendar times", "核对航班日程")
      : orderStatus(homeOrder, t)
    : hasChoices && focusTurn ? focusTurn.body
    : lastTurn?.jobId && !lastTurn.body ? turnText(lastTurn)
    : latestAssistantReply(visibleTurns, turns);
  function turnBody(turn: ConversationTurn) {
    if (turn.scheduleOptions && turn === lastTurn && turn.commerceChat === activeChat && privateOrdersVisible) {
      return <ScheduleChoices options={turn.scheduleOptions} t={t} message={turn.offerNotice || turn.body}
        disabled={busy || !!text.trim() || suspended} send={(message, personal) => {
          if (voiceActive) endVoice();
          void send(null, { message, personal });
        }} />;
    }
    if (turn.dayFocus) {
      if (!privateOrdersVisible || suspended) return null;
      if (turn !== lastTurn) return <p>{turn.body}</p>;
      return <DayFocus focus={turn.dayFocus} summary={turn.body} t={t} onOpenTask={onOpenTask}
        revision={data?.tasks.revision}
        refresh={() => void send(null, {message: t("Recheck today’s priorities", "重新核对今天的安排")})}
        disabled={busy || voiceActive || !!text.trim()} />;
    }
    if (turn.personalPlan && privateOrdersVisible && !suspended) {
      const plan=turn.personalPlan;
      const durable = plan.stage === "saved" || !!plan.plans?.length;
      const restored = durable && turn === lastTurn && !!data?.chat_instance && !activeChat && !!turn.commerceChat;
      const current=turn===lastTurn && (restored || !turn.commerceChat||turn.commerceChat===activeChat);
      // Saved rows refresh independently on another device. A count in the
      // original sentence can be stale as soon as one of them is withdrawn.
      const showSummary=current && !plan.plans?.length && plan.stage!=="saved" && plan.stage!=="preference_saved";
      return <>
        {restored && <button type="button" className="text-button" disabled={busy || !!text.trim() || !!pendingMessage}
          onClick={() => void send(null, { message: t("My saved plans", "我的安排") })}>
          {t("Refresh my plans", "刷新我的安排")}
        </button>}
        {showSummary && <p data-quote-list="true">{turn.offerNotice||turn.body}</p>}
        <PersonalPlanCard key={plan.id} t={t} card={plan} current={current} parent={taskId} chat={activeChat}
          disabled={!current || restored || busy || orderActions.busy || !!pendingMessage || !!text.trim()}
          inspect={()=>{ followLatest.current=false; }}
          send={(message,personal)=>{if(voiceActive)endVoice();void send(null,{message,personal});}}
          changed={updated=>{
            if(!alive.current || conversationId.current!==activeChat)return;
            setTurns(old=>old.map(item=>{
              const prior=item.personalPlan;
              if(!prior)return item;
              if(prior.id===updated.id || prior.id===plan.id && !!prior.replacing)return {...item,personalPlan:updated};
              if(!prior.plans?.some(p=>p.id===updated.id))return item;
              return {...item,personalPlan:{...prior,plans:prior.plans.map(p=>p.id===updated.id?updated:p)}};
            }));
            void refresh();
          }}/>
      </>;
    }
    if (turn.tripPlan && privateOrdersVisible && !suspended) {
      const plan = turn.tripPlan;
      const current = turn === lastTurn && (!turn.commerceChat || turn.commerceChat === activeChat);
      const summary = turn.offerNotice || turn.body;
      const panel = <TripPlan key={plan.id} t={t} plan={plan} current={current}
        follow={number=>{
          if(voiceActive)endVoice();
          void send(null,{message:t("Prepare and monitor this trip","准备并跟进这趟行程"),
            personal:{id:plan.id,action:"trip",number}});
        }}
        inspect={() => { followLatest.current = false; }}
        disabled={!current || !activeChat || orderActions.busy || !!text.trim() || !!pendingMessage}
        choose={(message,trip) => {
          if (voiceActive) endVoice();
          void send(null,{message,trip});
        }}/>;
      return current ? <>{summary && <p data-quote-list="true">{summary}</p>}{panel}</> :
        <EarlierTrip label={plan.city+" · "+t("Earlier plan","之前的机酒方案")}
          inspect={() => { followLatest.current=false; }}>
          {summary && <p>{summary}</p>}{panel}
        </EarlierTrip>;
    }
    if (turn.siteReview && privateOrdersVisible && !suspended) {
      const { id } = turn.siteReview;
      if (latestOffers.get(id) !== turn) return <p>{turn.body || turn.offerNotice}</p>;
      return <SiteOffers key={id} review={turn.siteReview} t={t} earlier={turn !== lastTurn && !busy}
        onContinue={record=>{
          if (voiceActive) endVoice();
          purchaseFocus.current=record?{source:"owner_checkout",id:record,task:taskId,filter:"shop",manage:false}:null;
          setHistoryFilter("shop");
          setView("purchases");
        }}
        onResearch={data?.computer?.managed_browser?.enabled && data.computer.managed_browser.configured
          && turn.siteReview.chat === activeChat && !busy && !voiceActive
          ? label=>void send(null,{siteResearch:id,message:t(`Check public offers at ${label}`,`请在 ${label} 核对网页报价`)})
          : undefined} />;
    }
    if (turn.hotelReview && privateOrdersVisible && !suspended) {
      const id = turn.hotelReview.id;
      if (latestOffers.get(id) !== turn)
        return <p>{turn.body.split("\n")[0] || t("Hotel options", "酒店报价")}</p>;
      const notice = turn.hotelQuote || turn.body;
      return <>
        {notice && !notice.includes("\n\n") && <p>{notice}</p>}
        <HotelSandboxCheckout key={id} review={turn.hotelReview} t={t}
          onAlert={version => openPriceWatches(id, {kind:"hotel", source_version:version})} />
      </>;
    }
    if (turn.hotelQuote && privateOrdersVisible && !suspended)
      return <p>{turn.hotelQuote}</p>;
    if (turn.catalogHandle && turn.commerceChat) {
      const token = turn.catalogHandle.token;
      if (!privateOrdersVisible || turn.commerceChat !== activeChat ||
          latestOffers.get(token) !== turn)
        return <p>{turn.body || turn.offerNotice}</p>;
      return <>
        {(turn.offerNotice || turn.body) && <p>{turn.offerNotice || turn.body}</p>}
        <RealShopResults key={token} handle={turn.catalogHandle} chat={turn.commerceChat} t={t}
          onAlert={() => openPriceWatches(token, {kind: "catalog"})}
          onSearch={query=>void send(null,{message:t(`Search Shopify for ${query.query}`, `查真实商品 ${query.query}`),realShopQuery:query})} />
      </>;
    }
    if (turn.offerNotice && !turn.body) return <p>{turn.offerNotice}</p>;

    if (turn.deskVision) return <>
      {turn.body && <p>{turn.body}</p>}
      <button type="button" className="secondary" onClick={() => setMediaOpen("vision")}>
        <Camera size={16} />{t("Open desk vision", "打开桌面识别")}
      </button>
    </>;
    if (turn.catchUpRef && turn === latestCatchUp) {
      const label = t("Mark these updates as read", "把这些进展标为已读");
      return <>
        <p>{turn.body}</p>
        <button type="button" className="secondary" disabled={busy || unavailable || !!pendingAction}
          onClick={() => void send(null, { message: label, catchUpRef: turn.catchUpRef })}>
          {label}
        </button>
      </>;
    }
    if (turn === flightTurn && liveCard) return <>
      {turn.body && turn.kind !== "live_flight_checkout" && <p>{turn.body}</p>}
      {liveCard}
    </>;
    if (turn.jobId && !turn.body) return null;
    if (
      turn === focusTurn &&
      focusedOrder &&
      turn.orderKey === orderKey(focusedOrder)
    ) {
      return <OrderCard row={focusedOrder} {...orderActions} />;
    }
    if (turn.orderKey && latestOffers.get(turn.orderKey) === turn) {
      const row = orderRows.find(item => orderKey(item) === turn.orderKey);
      if (row && row !== focusedOrder) return (
        <details className="commerce-history">
          <summary>{orderStatus(row, t)}</summary>
          <OrderCard row={row} {...orderActions} />
        </details>
      );
    }
    if (
      turn.choices &&
      privateOrdersVisible &&
      turn.commerceChat === activeChat
    ) {
      const options = (
        <FlightChoices
          result={turn.choices}
          t={t}
          busy={orderActions.busy || !!text.trim()}
          onSelect={(message,display,calendarFlightChoice) => void send(null, { message,display,calendarFlightChoice })}
        />
      );
      return turn === focusTurn ? (
        options
      ) : (
        <details>
          <summary>{turn.body}</summary>
          {options}
        </details>
      );
    }
    return <p>{turnText(turn)}</p>;
  }
  const checkIn = immersive && (
    <AliceCheckIn
      t={t}
      compact={compactHome}
      visible={!expanded && !suspended && !busy && !voiceActive && (!compactHome || view === "chat")}
      onOpenConversation={(id) => {
        followLatest.current = false;
        setCueFindingId(id);
        onExpandedChange?.(true);
      }}
      onOpenTask={onOpenTask}
      onReviewSurface={onReviewSurface}
    />
  );
  return (
    <div
      ref={panelFootprint}
      className={`workspace-panel assistant-panel ${immersive ? `phone-assistant ${expanded ? "expanded" : "compact"}` : ""}`}
      onKeyDown={(event) => {
        if (event.key === "Escape" && (menu || attachments)) {
          event.preventDefault();
          event.stopPropagation();
          setMenu(false);
          setAttachments(false);
          menuButton.current?.focus();
        }
      }}
    >
      {mediaOpen === "vision" && !suspended && (
        <Suspense fallback={null}><DeskVisionPanel t={t} onClose={() => setMediaOpen(null)} onUse={(summary) => {
          setText(previous => previous ? previous + "\n" + summary : summary);
          setMediaOpen(null); setView("chat"); onExpandedChange?.(true);
          if (microphone) void switchToText();
          requestAnimationFrame(() => composer.current?.focus());
        }} /></Suspense>
      )}
      {mediaOpen === "devices" && !suspended && (
        <MediaDevicePanel
          t={t}
          onDeskVision={() => setMediaOpen("vision")}
          onClose={() => setMediaOpen(null)}
          voiceActive={voiceActive}
          onStandby={prepared && !voiceActive && !audio.current && !busy && !unavailable && !voiceElsewhere
            ? () => { setMediaOpen(null); void startVoice(false, undefined, true); }
            : undefined}
          onShareLive={voiceActive && liveCamera && ownerView && !sharing && !unavailable
            ? (stream) => {
                const engine = audio.current;
                if (!engine) {
                  stream.getTracks().forEach(track => track.stop());
                  return;
                }
                cameraPreview.current = stream;
                setMediaOpen(null);
                void engine.shareLiveVideo(stream).catch(() => {
                  stream.getTracks().forEach(track => track.stop());
                  if (cameraPreview.current === stream) cameraPreview.current = null;
                  if (engine === audio.current)
                    setNotice(t("Sharing failed. The camera is off.", "共享未成功，摄像头已关闭。"));
                });
              } : undefined}
          canShare={
            voiceActive &&
            !!data?.voice.supports_images &&
            !unavailable &&
            voiceState !== "connecting"
          }
          onShare={(video) => {
            if (!audio.current) throw new Error("VOICE_VISION_NOT_READY");
            audio.current.shareCameraFrame(video);
          }}
        />
      )}
      {taskTitle && (
        <p className="assistant-context-label">
          <span>
            {t("Discussing: ", "当前讨论：")}
            <strong>{taskTitle}</strong>
          </span>
          {onClearTask && (
            <button className="text-button" onClick={onClearTask}>
              {t("End task discussion", "结束事务讨论")}
            </button>
          )}
        </p>
      )}
      {immersive && !expanded && homeHint}
      {!compactHome && checkIn}
      <div className="assistant-toolbar">
        {immersive && view === "chat" && (
          <button
            className="text-button phone-conversation-toggle"
            onClick={() => onExpandedChange?.(!expanded)}
          >
            {expanded ? <ArrowLeft size={17} /> : <MoreHorizontal size={17} />}
            {expanded
              ? t("Back to Alice", "返回 Alice")
              : t("Conversation", "本次对话")}
          </button>
        )}
        {view !== "chat" && (
          <button
            className="text-button assistant-back"
            onClick={() => {
              setView("chat");
              queueMicrotask(() => composer.current?.focus());
            }}
          >
            <ArrowLeft size={17} />
            {t("Back to chat", "返回对话")}
          </button>
        )}
        {compactHome && checkIn}
        <button
          ref={menuButton}
          className="icon-button"
          aria-label={t("More assistant options", "更多助理选项")}
          aria-expanded={menu}
          onClick={() => {
            setMenu(!menu);
            setAttachments(false);
          }}
        >
          <MoreHorizontal size={21} />
        </button>
        {menu && (
          <div
            ref={menuPanel}
            className="assistant-menu"
            onKeyDown={(event) => {
              if (event.key === "Escape") {
                event.preventDefault();
                event.stopPropagation();
                setMenu(false);
                menuButton.current?.focus();
              }
            }}
          >
            {privateOrdersVisible && <button type="button" onClick={()=>{
              setView("chat");setMenu(false);onExpandedChange?.(true);
              setText(t("Search Shopify for ", "查真实商品 "));
              requestAnimationFrame(()=>composer.current?.focus());
            }}>{t("Find real products", "查真实商品")}</button>}
            {privateOrdersVisible && <button onClick={() => {
              onExpandedChange?.(true);
              setHistoryFilter("all");
              purchaseFocus.current=null;
              setView("purchases");
              setMenu(false);
            }}>{t("Purchase history", "购买记录")}</button>}
            {privateOrdersVisible&&<button type="button" disabled={busy||!!text.trim()} onClick={()=>{
              if(voiceActive)endVoice();
              setMenu(false);setView("chat");onExpandedChange?.(true);
              void send(null,{message:t("My saved plans","我的安排")});
            }}>{t("My plans","我的安排")}</button>}
            {privateOrdersVisible&&<button type="button" onClick={()=>openPriceWatches()}>{t("Price alerts","价格提醒")}</button>}
            <SharedSignOut t={t} />
            {canReviewFindings && <button onClick={() => {
              onExpandedChange?.(true);
              setView("followups");
              setMenu(false);
            }}>{t("Follow-up history", "主动跟进记录")}</button>}
            {audio.current && (
              <button onClick={endVoice}>{t("Disconnect", "断开连接")}</button>
            )}
            <button
              onClick={() => {
                setMenu(false);
                setMediaOpen("devices");
              }}
            >
              <Camera size={18} />
              {t("Camera & microphone", "摄像头与麦克风")}
            </button>
            <a href={`?surface=avatar&lang=${language}`} target={isNative ? "_self" : "_blank"} rel="noreferrer">
              <Box size={18} />
              {t("Character & appearance", "角色与外观")}
            </a>
            <button
              onClick={() => {
                setView("help");
                setMenu(false);
              }}
            >
              <HelpCircle size={18} />
              {t("What can I ask?", "可以问些什么？")}
            </button>
          </div>
        )}
      </div>
      {view === "purchases" && !privateOrdersVisible && !suspended && (
        <section className="purchase-history" aria-label={t("Purchase history", "购买记录")}>
          <h3>{t("Purchases","购买记录")}</h3>
          {reconnecting ? <>
            <p>{t("Your orders are hidden while offline. Reconnecting checks the existing record without repeating a payment.",
              "连接中断时会隐藏订单。恢复后只读取原记录，不会重复付款。")}</p>
            <AssistantRefreshStatus reconnecting t={t} onRetry={()=>void refresh()} />
          </> : <p role="status">{t("Sign in as the owner and show personal information to view purchases.",
            "请使用本人登录并开启个人信息显示，再查看订单。")}</p>}
        </section>
      )}
      {view === "purchases" && privateOrdersVisible && !suspended &&
        <PurchaseHistory key={JSON.stringify([data?.principal.id,taskId,historyFilter])} t={t} task={taskId} initial={historyFilter} focus={purchaseFocus}
          onOpenCalendar={onOpenCalendar}
          onRepeat={(id) => {setView("chat");void send(null, {message:t("Reprice this shopping order", "重新核对这张购物单的现价"), repeatShop:id});}} />}
      {view === "followups" && canReviewFindings && (
        <InitiativeHistory t={t} renderFinding={row => renderFinding(row, true)}
          scope={JSON.stringify([data.principal.id, data.home_history?.generation,
            data.initiative?.revision, data.initiative?.last_checked_at, data.initiative?.mail_check?.at])} />
      )}
      <section
        className={view === "price-watches" ? "assistant-chat alert-view" : "assistant-chat"}
        hidden={view !== "chat" && view !== "price-watches"}
        aria-label={t("Conversation", "对话")}
      >
        {view === "price-watches" && privateOrdersVisible && !suspended && (
          <PriceWatches key={JSON.stringify([data?.principal.id, taskId, watchSource, watchDraft])}
            t={t} task={taskId} preferred={watchSource} draft={watchDraft}
            onReview={id => {
              if (voiceActive) endVoice();
              setView("chat");
              void send(null, { message: t("Recheck my price alert", "按价格提醒重新核价"), watchReview: id });
            }} />
        )}
        <ConversationScroll followLatest={followLatest}>
          {(!immersive || expanded) && <OtherOrders rows={otherOrders} {...orderActions} current={!!focusedOrder}/>}
          {(!immersive || expanded) && home.older && !taskId &&
            <button type="button" className="text-button" disabled={home.loadingOlder} onClick={()=>{ followLatest.current=false; home.loadOlder(); }}>
              {t("Earlier messages","更早的消息")}
            </button>}
          {(!immersive || expanded) && privateOrdersVisible && data?.initiative?.mail_check?.error === "APP_RECONNECT_REQUIRED" &&
            <a className="text-button" href="/?page=assistant&settings=connections">
              {t("Reconnect Gmail to resume mail reminders", "重新连接 Gmail 以恢复邮件提醒")}
            </a>}
          {(!immersive || expanded) && !taskId && privateOrdersVisible && !reconnecting && (
            <MailReplyReminders t={t} />
          )}
          {(!immersive || expanded) && home.failed && <button type="button" className="text-button" onClick={home.retry}>
            {t("Retry loading the conversation", "重新读取对话记录")}
          </button>}
          {(!immersive || expanded) && privateOrdersVisible && !reconnecting &&
            jobs
              .filter(
                (job) =>
                  attentionJobs.includes(job.id) &&
                  !visibleTurns.some((turn) => turn.jobId === job.id),
              )
              .slice(0, 3)
              .map(jobCard)}
          {(!immersive || expanded) &&
            conversationWithFindings(reconnecting ? [] : visibleTurns, privateOrdersVisible ? [
              ...(data?.initiative?.findings ?? []),
              ...(!taskId ? data?.initiative?.history ?? [] : []),
              ...(!taskId ? data?.initiative?.withdrawn ?? [] : []),
              ...(!taskId ? data?.initiative?.acknowledged ?? [] : []),
            ] : []).map(item => {
              if ("finding" in item) return renderFinding(item.finding);
              const turn = item.turn;
              return (
              <div className={`assistant-turn ${turn.role}`} key={turn.id}>
                {turn.files?.length ? (
                  <div className="message-files">
                    {turn.files.map((file) => (
                      <span key={file.id}>{file.name}</span>
                    ))}
                  </div>
                ) : null}
                {turn.role === "assistant" && privateOrdersVisible && !reconnecting &&
                  <TurnWorkDetails work={turn.turn_work} linkedJobId={turn.jobId} onInspect={()=>{followLatest.current=false;}} job={turn.jobId ? jobs.find(job => job.id===turn.jobId) : undefined} t={t} />}
                {turnBody(turn)}
                {turn.jobId &&
                  (!immersive || expanded) &&
                  jobs.filter((job) => job.id === turn.jobId).map(jobCard)}
              </div>
            );})}
          {(!immersive || expanded) && !reconnecting && outgoingText && (
            <div className="assistant-turn user"><p>{outgoingText}</p></div>
          )}
          {immersive && !expanded && (
            <HomeCaption
                text={openOrder ? homeAnswer : liveMessage || speechText.current.assistant ||
                  (!speechText.current.user ? homeAnswer : "")}
                preview={openOrder || (!voiceActive && !liveMessage) ? {
                  label: openOrder ? t("Review in conversation", "在对话中核对") : t("Read the latest reply", "查看最新回复"),
                  open: () => {
                    followLatest.current = true;
                    onExpandedChange?.(true);
                  },
                } : undefined}
              />)}
          {(!immersive || expanded) && liveMessage && (
            <p className="assistant-turn assistant" aria-live="polite">
              {liveMessage}
            </p>
          )}
          {(!immersive || expanded) && busy && privateOrdersVisible && progress.length > 0 &&
            <TurnWorkDetails pending={progress} t={t} />}
          {(!immersive || expanded) && transcript && (
            <p className="assistant-turn voice-transcript" aria-live="polite">
              {transcript}
            </p>
          )}
          {pendingAction && !busy && (
            <button
              className="secondary"
              disabled={!!jobBusy}
              onClick={async () => {
                setJobBusy("recovery");
                try {
                  const recovered = (await retryPending()) as
                    ProposalDecisionReply | undefined;
                  setError(null);
                  setJobActionError(null);
                  if (
                    recovered &&
                    pendingAction.path.startsWith("/assistant/proposals/")
                  ) {
                    const action = (pendingAction.body as { action?: string })
                      .action;
                    if (action === "confirm" || action === "cancel")
                      showDecision(recovered, action, recovered.kind, pendingAction.path.split("/")[3]);
                  }
                  await reload();
                  await loadActivity();
                  void refresh();
                } catch (reason) {
                  setJobActionError(reason);
                } finally {
                  setJobBusy(null);
                }
              }}
            >
              {t("Recover previous action", "核对上一项操作")}
            </button>
          )}
          {!!jobActionNotice && <p role="status">{jobActionNotice}</p>}
          {!!jobActionError && (
            <p className="error-message" role="alert">
              {errorText(jobActionError, t)}
            </p>
          )}
          {(!immersive || expanded) &&
            (!!jobsError || !!readError || reconnecting) && (
              <AssistantRefreshStatus
                reconnecting={reconnecting}
                t={t}
                onRetry={() => void reload()}
              />
            )}
          {immersive && !expanded && jobAttention > 0 && (
            <button
              className="assistant-attention"
              onClick={() => onExpandedChange?.(true)}
            >
              <FolderCheck size={16} />
              {t(
                `${jobAttention} action(s) need your attention`,
                `${jobAttention} 项操作需要你处理`,
              )}
            </button>
          )}
          {busy && (
            <p className="assistant-pending" role="status">
              {t("Thinking…", "处理中…")}
            </p>
          )}
          {(!immersive || expanded) && focusedOrder && !focusTurn && <OrderCard row={focusedOrder} {...orderActions}/>}
          {proposals.filter((proposal) => proposal.kind !== "followed_reply_draft").map((proposal) => (
            <ProposalActionCard
              key={proposal.id}
              proposal={proposal}
              t={t}
              busy={busy || unavailable}
              onDecision={(action, options) =>
                void decide(proposal.id, action, options)
              }
            />
          ))}

          {notice && (
            <p className="assistant-notice" role="status">
              {notice}
            </p>
          )}
          {!!error && !pendingMessage && (
            <p className="error-message" role="alert">
              {errorText(error, t)}
            </p>
          )}
        </ConversationScroll>
        <div
          className="assistant-input-area"
          hidden={view === "price-watches" && !voiceActive}
          id={workspace ? "desktop-chat-composer" : undefined}
        >
          {pendingMessage && !busy && (
            <div className="assistant-delivery-recovery" role="status">
              <span>
                {t("Message delivery needs checking.", "消息发送结果待核对。")}
              </span>
              <button
                className="secondary"
                disabled={unavailable}
                aria-label={t("Check message delivery", "核对消息发送结果")}
                onClick={() => void recoverMessage()}
              >
                {t("Check", "核对")}
              </button>
            </div>
          )}
          {data?.voice.configuration_error === "OPENAI_REGION_UNSUPPORTED" && (
            <p role="status" className="workspace-hint">
              {t(
                "The assistant service is unavailable from this connection.",
                "当前连接暂时无法使用助理服务。",
              )}
            </p>
          )}
          {voiceActive ? (
            <div
              className="assistant-call"
              role="group"
              aria-label={t("Voice conversation", "语音对话")}
            >
              <div className="assistant-call-status" role="status">
                <span
                  className={`assistant-voice-orb state-${voiceState}`}
                  aria-hidden="true"
                >
                  <span />
                  <span />
                  <span />
                  <span />
                  <span />
                </span>
                <span>
                  {rtcStandby
                    ? t("Cloud standby · Mic on", "云端待机 · 麦克风开")
                    : voiceActivity ? {
                        plan: t("Checking your plan…","正在核对安排…"),
                        trip: t("Comparing trips…","正在核对日历和机酒…"),
                        hotel: t("Checking hotel rates…", "正在查酒店房价…"),
                        flight: t("Checking flights…", "正在查航班…"),
                        catalog: t("Checking products…", "正在核对商品…"),
                        merchant: t("Checking your selected site…", "正在核对指定网站…"),
                        review: t("Checking your selection…", "正在核对所选项目…"),
                        alerts: t("Reading price alerts…", "正在查看价格提醒…"),
                      }[voiceActivity]
                    : voiceSlow
                    ? t("Waiting for a reply…", "正在等候回复…")
                    : voiceState === "connecting"
                      ? rtcMedia ? t("Listening…", "正在聆听…")
                        : capturing ? t("Mic on · Speak now", "已开麦，可以说话") : t("Connecting…", "正在连接…")
                      : voiceState === "speaking"
                        ? t("Speaking…", "正在说话…")
                        : voiceState === "thinking"
                          ? t("Thinking…", "正在思考…")
                          : extendedCall ? t("Cloud mic · Up to 10 min", "云端收音 · 最长 10 分钟")
                          : t("Listening…", "正在聆听…")}
                </span>
              </div>
              <div className="assistant-call-actions">
                <button
                  className="icon-button"
                  aria-label={t("Camera & microphone", "摄像头与麦克风")}
                  disabled={sharing && liveCamera}
                  title={t("Camera & microphone", "摄像头与麦克风")}
                  onClick={() => setMediaOpen("devices")}
                >
                  <Camera size={20} />
                </button>
                {data?.voice.supports_images &&
                  data.principal.kind === "owner" && (
                    <button
                      className="icon-button"
                      aria-label={t(
                        "Share an image or screen",
                        "分享图片或屏幕",
                      )}
                      aria-expanded={attachments}
                      title={t("Share an image or screen", "分享图片或屏幕")}
                      onClick={() => setAttachments(!attachments)}
                    >
                      <Plus size={20} />
                    </button>
                  )}
                <button
                  className="icon-button"
                  aria-label={interruptLabel}
                  title={interruptLabel}
                  onClick={() => audio.current?.interrupt(interruptSpeech)}
                  disabled={voiceState === "connecting"}
                >
                  <Square size={17} />
                </button>
                <button
                  className="assistant-mic end-call"
                  aria-label={endCallLabel}
                  title={endCallLabel}
                  onClick={() => void switchToText()}
                >
                  <MicOff size={20} />
                </button>
              </div>
            </div>
          ) : (
            <form
              className={`assistant-composer ${fileDrag ? "file-drag" : ""}`}
              onSubmit={send}
              onDragOver={(event) => {
                if (
                  filesEnabled &&
                  !busy &&
                  event.dataTransfer.types.includes("Files")
                ) {
                  event.preventDefault();
                  setFileDrag(true);
                }
              }}
              onDragLeave={(event) => {
                if (!event.currentTarget.contains(event.relatedTarget as Node))
                  setFileDrag(false);
              }}
              onDrop={(event) => {
                if (!event.dataTransfer.files.length) return;
                event.preventDefault();
                setFileDrag(false);
                if (filesEnabled && !busy)
                  chatFiles.add(Array.from(event.dataTransfer.files));
              }}
              onPaste={(event) => {
                if (!filesEnabled || busy || !event.clipboardData.files.length)
                  return;
                event.preventDefault();
                chatFiles.add(Array.from(event.clipboardData.files));
              }}
            >
              <ComposerFiles
                files={chatFiles.files}
                locked={busy}
                onRemove={chatFiles.remove}
                t={t}
              />
              {basketEdit && basketEdit.chat === activeChat && basketEdit.task === taskId &&
                <div className="composer-basket-context">
                  <span>{t("Editing this basket", "正在调整这份购物清单")}</span>
                  <button type="button" className="text-button" onClick={()=>setBasketEdit(null)}>{t("Cancel selection","取消选择")}</button>
                </div>}
              {!!chatFiles.error && (
                <p className="error-message" role="alert">
                  {errorText(chatFiles.error, t)}
                </p>
              )}
              <textarea
                ref={composer}
                aria-label={t("Message the assistant", "向助理发送消息")}
                value={text}
                onChange={(e) => {
                  if (!text.trim()) {
                    const pendingLiveFare = ownerFlight?.view.state === "review" &&
                      ownerFlight.chat === conversationId.current && ownerFlight.task === taskId;
                    const otherOffer = lastTurn?.siteReview || lastTurn?.hotelReview || lastTurn?.catalogHandle || lastTurn?.tripPlan || lastTurn?.personalPlan;
                    typedCommerceReview.current = !pendingLiveFare && !otherOffer && commerce.tracked.current === conversationId.current
                      ? typedReviewRef(commerce.rows, commerce.hasShortlist.current)
                      : undefined;
                  }
                  setText(e.target.value);
                }}
                disabled={busy}
                maxLength={3000}
                rows={1}
                placeholder={
                  basketEdit ? t("Change items, quantities or budget…","说明要调整的商品、数量或预算…") : taskId
                    ? t(
                        "What changed since your last update?",
                        "上次记录后，有什么新进展？",
                      )
                    : t("Message Alice…", "输入你的想法…")
                }
                onKeyDown={(e) => {
                  if (
                    e.key === "Enter" &&
                    !e.shiftKey &&
                    !e.nativeEvent.isComposing
                  ) {
                    e.preventDefault();
                    e.currentTarget.form?.requestSubmit();
                  }
                }}
              />
              <div className="assistant-composer-actions">
                <button
                  type="button"
                  className="icon-button"
                  ref={attachmentButton}
                  aria-label={t("Add to message", "添加到消息")}
                  aria-haspopup="menu"
                  aria-expanded={attachments}
                  disabled={busy}
                  onClick={() => {
                    setAttachments(!attachments);
                    setMenu(false);
                  }}
                >
                  <Plus size={21} />
                </button>
                <button
                  type="button"
                  className="icon-button assistant-camera"
                  aria-label={t("Camera & microphone", "摄像头与麦克风")}
                  onClick={() => setMediaOpen("devices")}
                >
                  <Camera size={20} />
                </button>
                {busy && omni ? (
                  <button
                    type="button"
                    className="assistant-mic"
                    aria-label={t("Stop reply", "停止回复")}
                    onClick={() => audio.current?.interrupt()}
                  >
                    <Square size={17} />
                  </button>
                ) : text.trim() || chatFiles.files.length ? (
                  <button
                    className="assistant-mic"
                    disabled={busy || reconnecting || !!pendingAction || pendingMessage}
                    aria-label={t("Send message", "发送消息")}
                  >
                    <Send size={20} />
                  </button>
                ) : (
                  <button
                    type="button"
                    className="assistant-mic"
                    disabled={
                      !data?.voice.configured ||
                      reconnecting ||
                      busy ||
                      voiceElsewhere
                    }
                    aria-label={t("Start conversation", "开始交谈")}
                    title={
                      voiceElsewhere
                        ? t(
                            "Voice is active in another window",
                            "另一个窗口正在监听或交谈",
                          )
                        : !data?.voice.configured
                          ? t("Voice service not configured", "语音服务未配置")
                          : t("Start conversation", "开始交谈")
                    }
                    onClick={() => void startVoice()}
                  >
                    <Mic size={21} />
                  </button>
                )}
              </div>
            </form>
          )}
          {attachments && !voiceActive && (
            <ComposerMenu
              t={t}
              trigger={attachmentButton}
              onClose={closeAttachments}
              filesEnabled={filesEnabled && !busy}
              onFiles={() => {
                closeAttachments();
                fileInput.current?.click();
              }}
              onDetachFiles={!busy && conversationId.current && (fileContext.current || chatFiles.error ||
                (error instanceof ApiError && ["CHAT_FILE_COUNT","CHAT_FILE_CAPACITY"].includes(error.code))) ? async () => {
                const id=conversationId.current; closeAttachments();
                try {
                  await request(`/assistant/attachments/${encodeURIComponent(id!)}`,{method:"DELETE"});
                  if(id===conversationId.current){fileContext.current=false;setError(null);setNotice(t("Previous files detached.","已移除先前引用的附件。"));}
                } catch(reason){setError(reason);}
              } : undefined}
              onBriefing={() => {
                setText(t("What is on today?", "今天的行程"));
                closeAttachments();
                composer.current?.focus();
              }}
            />
          )}
          {attachments &&
            voiceActive &&
            data?.voice.supports_images &&
            ownerView && (
              <div className="assistant-attachments">
                <button
                  type="button"
                  className="text-button"
                  disabled={
                    visionBusy || sharing || voiceState === "connecting"
                  }
                  onClick={() => imageInput.current?.click()}
                >
                  <ImagePlus size={17} />
                  {t("Share an image", "分享图片")}
                </button>
                <button
                  type="button"
                  className="text-button"
                  disabled={
                    visionBusy ||
                    voiceState === "connecting" ||
                    !navigator.mediaDevices?.getDisplayMedia
                  }
                  onClick={() =>
                    sharing
                      ? audio.current?.stopVision()
                      : void shareVisual("screen")
                  }
                >
                  <MonitorUp size={17} />
                  {sharing
                    ? t("Stop screen sharing", "停止屏幕分享")
                    : t("Share selected screen", "分享所选屏幕")}
                </button>
                <small>
                  {t(
                    "Selected images are sent to the cloud assistant.",
                    "选定的画面会发送给云端助手。",
                  )}
                </small>
              </div>
            )}
          <input
            ref={fileInput}
            type="file"
            accept={CHAT_FILE_ACCEPT}
            multiple
            hidden
            onChange={(event) => {
              if (filesEnabled && !busy)
                chatFiles.add(Array.from(event.target.files ?? []));
              event.target.value = "";
            }}
          />
          <input
            ref={imageInput}
            type="file"
            accept="image/jpeg,image/png,image/webp"
            hidden
            onChange={(event) => {
              const file = event.target.files?.[0];
              event.target.value = "";
              if (file && voiceActive) void shareVisual("image", file);
            }}
          />
          {sharing && (
            <div className="assistant-sharing" role="status">
              {liveCamera && <video autoPlay playsInline muted aria-label={t("Shared camera view", "正在分享的画面")}
                ref={element => {
                  if (element && element.srcObject !== cameraPreview.current) element.srcObject = cameraPreview.current;
                }} />}
              <span>{liveCamera ? t("Sharing live camera with Alice", "正在向 Alice 分享实时画面")
                : t("Screen sharing on", "正在分享屏幕")}</span>
              <button
                className="text-button"
                onClick={() => audio.current?.stopVision()}
              >
                {t("Stop sharing", "停止分享")}
              </button>
            </div>
          )}
          <div className="assistant-input-preferences">
            {voiceActive && (extendedCall || sharedCall)
              ? <small>{t("Review changes on screen", "本次修改需确认")}</small>
              : <PermissionControl t={t} />}
            {ownerView && data?.voice.configured && (
              <label className="alice-wake-toggle">
                <input
                  type="checkbox"
                  checked={wake.enabled}
                  disabled={
                    reconnecting ||
                    !data.voice.wake_word?.available ||
                    voiceElsewhere
                  }
                  title={
                    voiceElsewhere
                      ? t(
                          "Voice is active in another window",
                          "另一个窗口正在监听或交谈",
                        )
                      : !data.voice.wake_word?.available
                        ? t("Wake is not ready", "唤醒暂未就绪")
                        : sharedWake ? t("Send microphone audio to your Alice server for name detection",
                            "将麦克风声音发送到你的 Alice 服务器识别唤醒词")
                        : t(
                            "Listen locally for Alice; start cloud voice only when called",
                            "本地等待 Alice，叫到名字才连接云端语音",
                          )
                  }
                  onChange={(event) => {
                    if (event.target.checked) {
                      if (sharedWake) {
                        setAskRemoteWake(true);
                        return;
                      }
                      setNotice("");
                      endVoice();
                      wake.enable();
                    } else {
                      wake.disable();
                      endVoice();
                    }
                  }}
                />
                {t("Say Alice", "叫 Alice 唤醒")}
              </label>
            )}
          </div>
          {askRemoteWake && sharedWake && !suspended && ownerView && (
            <Modal title={t("Enable wake on this page?", "在当前页面开启语音唤醒？")}
              closeLabel={t("Close", "关闭")} onClose={()=>setAskRemoteWake(false)}>
              <p>{t("While listening, this page streams microphone audio to your Alice server to detect the name, including when another tab is active. The detector does not record it. Calling Alice starts an OpenAI voice session.",
                "开启后，包括切换到其他标签页时，麦克风声音会持续传到你的 Alice 服务器识别唤醒词。识别过程不录音保存。叫到 Alice 后会开启 OpenAI 语音对话。")}</p>
              <div className="workspace-inline-actions">
                <button className="primary" type="button" disabled={unavailable || voiceElsewhere}
                  onClick={()=>{setAskRemoteWake(false);setNotice("");endVoice();wake.enable();}}>
                  {t("Enable for this page", "仅本页开启")}
                </button>
                <button className="secondary" type="button" onClick={()=>setAskRemoteWake(false)}>{t("Cancel","取消")}</button>
              </div>
            </Modal>
          )}
          {((immersive && !expanded && ownerView && data?.voice.configured) ||
            (wake.enabled && wake.state !== "active") || wake.state === "error") && (
            <p className="alice-wake-status" role="status">
              {(!wake.enabled && wake.state !== "error") || wake.state === "active" ? null
                : wake.state === "waiting"
                ? sharedWake ? t("Your Alice server is listening for the name","Alice 服务器正接收麦克风声音，等待唤醒") : t(
                    "Listening on this microphone for Alice",
                    "正用此页面的麦克风等待你叫 Alice",
                  )
                : wake.state === "quiet"
                  ? sharedWake ? t("Listening on the server · microphone is quiet","服务端监听中 · 麦克风当前安静") : t("Listening locally · microphone is quiet", "本地监听中 · 麦克风当前安静")
                : wake.state === "no_input"
                  ? t("No sound from this microphone. Check your input in Camera & microphone.", "未收到麦克风输入，可在「摄像头与麦克风」检查输入。")
                : wake.state === "starting"
                  ? sharedWake ? t("Preparing server listening…", "正在连接唤醒服务…") : t("Preparing local listening…", "正在准备本地监听…")
                  : wake.state === "error"
                    ? t(
                        "Wake listening stopped. You can use the microphone button.",
                        "唤醒监听已停止，可用麦克风按钮交谈。",
                      )
                    : t("Listening paused", "唤醒监听已暂停")}
            </p>
          )}
          {editedOrder?.kind === "shop" && basketEdit && !voiceActive && (!immersive || expanded) &&
            <details className="basket-edit-controls" key={editedOrder.id + editedOrder.version}>
              <summary>{t("Edit quantities or budget", "调整数量或预算")}</summary>
              <BasketQuantityEditor order={editedOrder} t={t} disabled={busy || unavailable || !!pendingAction}
                onClose={() => setBasketEdit(null)}
                onPrice={(message, change) => void send(null, {message, basketChange: {ref: basketEdit.ref, change}})} />
            </details>}

          {immersive &&
          !expanded &&
          (!!jobsError || !!readError || reconnecting) ? (
            <AssistantRefreshStatus
              reconnecting={reconnecting}
              t={t}
              onRetry={() => void reload()}
            />
          ) : !immersive ? (
            <p className="assistant-caption">
              {voiceElsewhere
                ? t(
                    "Voice is active in another window",
                    "另一个窗口正在监听或交谈",
                  )
                : wake.enabled && !voiceActive
                  ? t("Cloud voice disconnected", "云端语音未连接")
                  : voiceActive
                    ? voiceState === "connecting"
                      ? t("Preparing voice…", "正在准备语音…")
                      : t(
                          "Speak naturally. Your mic is on.",
                          "直接交谈，麦克风已开启。",
                        )
                    : data?.voice.configured
                      ? t("Voice ready", "语音已就绪")
                      : data?.text_ai?.configured
                        ? data?.permissions?.mode === "full"
                          ? t(
                              "Actions follow your permission setting.",
                              "操作遵循你的权限设置。",
                            )
                          : t(
                              "Review changes before saving.",
                              "修改会先交给你确认。",
                            )
                        : t(
                            "Local mode · calendar, tasks & notes",
                            "本地模式 · 日历、事务与笔记",
                          )}
              {imageCount > 0 && (
                <span>
                  {" "}
                  ·{" "}
                  {t(
                    `${imageCount} image frames sent`,
                    `已发送 ${imageCount} 帧图片`,
                  )}
                </span>
              )}
            </p>
          ) : null}
        </div>
      </section>
      <section
        hidden={view !== "help"}
        className="assistant-secondary assistant-help"
      >
        <h3>{t("A little help with your day", "帮你理清一天")}</h3>
        <ReplyOwedAsk
          t={t}
          onAsk={(phrase) => {
            setText(phrase);
            setView("chat");
            queueMicrotask(() => composer.current?.focus());
          }}
        />
        <p>
          {t(
            "Ask about today or next week, keep track of a task, or prepare a note. Changes wait for your review.",
            "可以查询今天或下周的日程、跟进一件事务，或准备一份笔记。修改会先交给你核对。",
          )}
        </p>
        <ul>
          <li>{t("What is on today?", "今天的行程")}</li>
          <li>{t("What should I do next?", "接下来做什么？")}</li>
          <li>{t("What is on next week?", "下周有什么日程？")}</li>
          <li>{t("Who do I need to reply to?", "我该回复谁？")}</li>
          <li>{t("Track: finish the project report", "跟进：完成项目报告")}</li>
          <li>{t("Prep me for my next meeting", "下一场会要准备什么")}</li>
          <li>
            {t("Remember: I prefer morning meetings", "记住：我喜欢上午开会")}
          </li>
          <li>{t("Save note: project ideas", "保存笔记：项目想法")}</li>
          <li>{t("When am I free tomorrow?", "我明天什么时候有空？")}</li>
          <li>{t("What am I waiting on?", "我在等什么")}</li>
        </ul>
        <p>
          {t(
            "Save your conversation and completed voice captions in privacy preferences. Reopen Alice to continue or start a new conversation.",
            "在隐私偏好里可保存对话和最终语音转写。重新打开 Alice 就能继续，也可以另开对话。",
          )}
        </p>
        {reply?.mode && (
          <small>
            {t("Last reply mode: ", "上次回复模式：")}
            {reply.mode}
          </small>
        )}
      </section>
    </div>
  );
}
