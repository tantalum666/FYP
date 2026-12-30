# Group 2 · Software maintenance contract

## 30 December · Other merchants

- [Checkout records](../backend/desk/merchant_sites/owner_checkout.py) use the existing scoped review table. Compare the row version and storage serial on every transition. [Purchases](../backend/desk/purchase_history.py) separates amounts entered by the user, verified provider orders, test captures and original seller charges. [Local recovery](../backend/desk/merchant_sites/local_receipts.py) only reconnects opted-in rows after passive expiry and a new authenticated session. Sign-out revokes recovery in the same transaction as the plan permissions.
- [Zinc guest checkout](../backend/desk/merchant_sites/guest_checkout.py) owns the isolated review and one-time submission. The [protocol adapter](../backend/desk/merchant_sites/zinc_guest.py) pins server, tool, product, estimate and original order. The [frame host](../frontend/src/workspace/ZincReview.tsx) can prompt a user decision. Its messages cannot submit an order by themselves.
- [Trial checkout](../backend/desk/merchant_sites/trial_checkout.py) and the [Stripe test adapter](../backend/desk/merchant_sites/stripe_test.py) bind a synthetic test line to the reference subtotal and an explicitly configured sandbox. A lost creation response permits a read of the original. Never create another session as a recovery action. [Owner handoff](../frontend/src/workspace/OwnerCheckout.tsx) and [test payment](../frontend/src/workspace/StripeTrial.tsx) use the same records in chat and purchase history.

- [Site requests](../backend/desk/merchant_sites/request.py) validate public criteria. [Routing](../backend/desk/merchant_sites/routing.py) uses actual owner words and the previous relevant turn. The existing text, voice and browser services retain their original scope checks.
- [SiteOffers](../backend/desk/merchant_sites/service.py) binds a result to a login, task, conversation and privacy epoch. Public lookups and the WooCommerce, Mews and Zinc test adapters are isolated. [Decisions](../backend/desk/merchant_sites/actions.py) recheck the exact quote and claim the write once. Purchase history can verify an original receipt without obtaining checkout authority.
- [Marketplace identities](../backend/desk/merchant_sites/marketplace.py) bind the merchant, country and listing to [public sources](../backend/desk/merchant_sites/market_search.py). [Corrections](../backend/desk/merchant_sites/market_review.py) change the selected review version. [Zinc](../backend/desk/merchant_sites/zinc_test.py) accepts only sandbox credentials and verifies item, shipping, account, authorization and delivery on readback. [Marketplace cards](../frontend/src/workspace/MarketplaceOffers.tsx) keep those test amounts separate from reference prices.
- [useSiteReview](../frontend/src/workspace/useSiteReview.ts) reads the card, performs explicit actions and handles expiry, focus and late replies. [SiteOffers](../frontend/src/workspace/SiteOffers.tsx) renders the evidence and approved next steps inline. [Operator setup](other-merchants.md)

## 29 December · Ownership of new behavior

- `day_focus.py` uses the scoped day summary, existing task ordering and calendar coverage. The conversation retains a bounded time constraint. Rechecking a suggestion reads current business state. `DayFocus` only presents the result and navigates.
- `personal_plans/agenda.py` calculates feasible alternatives. The existing plan service owns revision, approval, transactional updates and follow-up. The trip inventory service can reuse a valid batch without mutating older cards.
- `browser_report.py` checks website outcomes at the shared receipt boundary. The Sessions adapter owns read-only output recovery. Voice playback and the avatar respond to the same audible signal.
- The catalog adapter validates product and variant evidence. The catalog service serializes selection and rechecks both checkout routes. The original merchant adapter owns the final receipt. Login state, review and merchant authority are checked independently.
- Export reads use one snapshot. The [recovery utility](../scripts/recover_business_backup.py) uses the same business allowlist and preview validator outside the live service. [Result checks](../../output/qa/2026-12-29-alice-daily/verification.md#s2)

## 17 November conversation-to-browser ownership

`browser_research.py` translates reviewable tool drafts into existing JobService work and projects independently reopened results. AssistantService owns the same proposal lock/expiry/decision receipt; JobService retains all queue, hash/version, owner/session/provider and cancellation checks. BrowserResearchReview is a small shared component; AssistantPanel reuses existing activity reads and pending-write recovery. No second planner, queue, transcript database or polling loop.

TextPlan tool names derive from the registry's `text` flag, preventing registered software connectors from silently disappearing from text chat. Owner-only filters and intentional non-text physical/posture channels remain. A browser proposal cannot supply cloud consent or be auto-approved by Full access. Cached chat/decision responses recover live job state; source text never authorizes a follow-up action. [Contract](conversation-browser.md).

## 9 November attachment ownership

ComposerMenu, ComposerFiles and useChatFiles own menu/render/selected-file preparation respectively. ChatAttachments reuses existing Conversations RAM, owner/task/session scope and invalidation; TextAssistant/AgentLoop/Responses still own generation and tools. No second transcript store, request queue or background poll is added. Raw file bytes are bounded and not placed in durable sources or browser pending writes. [Contract](chat-attachments.md).

## 8 November evening: connected apps and playback ownership

[Connected apps](connected-apps.md) separates static manifests, shared OAuth lifecycle, provider reads/senders and existing AssistantService reviews. AppConnectionsPanel owns one temporary authorization poll; provider content cannot install new tools or grants. Gmail/Graph writes reserve a durable attempt before dispatch and recover accepted receipts without resending uncertainty. Auth tokens and app secrets stay in private host configuration/runtime.

CaptureTimeline owns sustained speech onset; PlaybackSchedule owns bounded audio scheduling/measurements. VoiceTurns explicitly recognizes a delivered review without inventing playback completion. useAssistantFootprint observes layout only and updates the agenda reserve without changing Alice's renderer or introducing polling/chat state. [QA](../../output/qa/2026-11-08-caption-mail-voice/verification.md).

## 8 November transcript and voice settings ownership

`LiveCaptionGroups` owns bounded presentation grouping; `Conversation.append_voice_fragment` updates the existing login/task-scoped RAM buffer. `conversationTranscript.ts` owns client speaker-message updates and latest-reply selection. Audio timing/acknowledgement remains in VoiceTurns/VoiceAudio, not a second chat store. Accepted assistant fragments reach history only after grounding checks.

`VoiceSettings` owns additive owner-only private preferences and registered original voice metadata. VoiceService snapshots these at startup; existing operation/version checks govern writes, with no provider request during save. VoiceSettingsPanel owns its draft, recovery and cached-player cleanup. Voice input review components remain as legacy code/API coverage but are no longer mounted in ordinary Conversation, per the owner's explicit request. Business approval/card services remain intact.

`finalize_live` owns bounded final-receipt draining after client loss and never creates competing socket readers. Silent pre-ready capture is bounded separately from spoken pre-ready capture. Full private stopped/checkpointed backups are required before activating the new tables; portable personal exports are not provider-project configuration backups. [QA](../../output/qa/2026-11-08-dialogue-voice/verification.md).

1 November 2026: the [interface copy contract](ui-copy.md) makes concise default views a shared UI requirement. Work results/actions precede optional details; native disclosures retain mounted form state, and phone Work uses the existing guarded list/detail selection. No new queue, request lifecycle or backend authority was introduced. [Current UI QA](../../output/qa/2026-10-31-ui-copy-cleanup/verification.md):303 frontend tests and type/build pass; earlier backend/native results below retain their original scope.

2026-10-31：[PR5整合](pr5-integration.md)保留现有业务／权限核心。持久 Work 是对现有记录和子操作的编排，不能另建事实／执行器替代主线；旧 demo-record 与 A1 路线由当前实现取代。
30 October2026. The current checkpoint implements bounded application operations and passes a scripted browser/Calc/Writer/PDF task with changed constraints and restart recovery. Earlier task/file/phone, shared permissions and OpenAI evaluation work remains in place; autonomous voice completion is still untested. Selected-task context and interaction recovery remain in place. The owner requests focused documentation reading, maintainable implementation and GitHub publication of meaningful milestones.

2 November 2026: ConversationWorkspace owns the persistent desktop panel and scoped draft boundary; AssistantPanel retains conversation/actions/voice. LocalCapture owns device permission races and release; MediaDevicePanel owns local preview/meter UI; VoiceAudio retains one-frame transport. No parallel model client or queue. [Contract](desktop-conversation.md) / [QA](../../output/qa/2026-11-02-conversation-desktop/verification.md).

2 November2026 OpenAI/wake: voice_protocols owns shared wire response/cancellation lifecycle; openai_voice adapts GA format and rate without business authority. VoiceService retains the single model slot, tool dispatcher and current checks. WakeListening owns only local owner-scoped keyword PCM, while WakeAudio/useAliceWake coordinate existing media. No model request comes from the detector itself. [Contract](openai-alice-wake.md) / [QA](../../output/qa/2026-11-02-openai-alice-wake/verification.md).

## Frontend responsibilities

| Module | Responsibility |
|---|---|
| [MemoryPanel](../frontend/src/workspace/MemoryPanel.tsx) / [MemoryFactList](../frontend/src/workspace/MemoryFactList.tsx) | Panel owns requests, versions and draft protection; list owns fact rendering and transient local search. Searching does not write or fetch. During correction, the search and competing fact actions are disabled so the same draft stays visible |
| [PermissionsPanel](../frontend/src/workspace/PermissionsPanel.tsx) / [PermissionService](../backend/desk/permissions.py) | UI owns explicit choice and recoverable setting request; server owns versioned standing authority. WorkspaceProvider accepts authoritative receipts and rejects older reads |
| [JobActionCard](../frontend/src/workspace/JobActionCard.tsx) / [jobRequests](../frontend/src/workspace/jobRequests.ts) | Shared inline/activity rendering and action requests; AssistantPanel owns scoped reads and existing refresh lifecycle, no per-card polling |
| [ProposalActionCard](../frontend/src/workspace/ProposalActionCard.tsx) / [TaskJobs](../frontend/src/workspace/TaskJobs.tsx) | Reviewable business proposal presentation; compact task evidence and continuation into the same assistant |
| [PhoneScreen](../frontend/src/phone/PhoneScreen.tsx) | Navigation screen, back/focus behavior and existing draft registry; actual editors retain their own dialogs |
| [PhoneApp](../frontend/src/phone/PhoneApp.tsx) | Compose the phone surface, selected panel/task, native route intents and user notices; it does not implement each management page or duplicate the calendar polling machinery |
| [PhoneHome](../frontend/src/phone/PhoneHome.tsx) / [AliceScene](../frontend/src/companion/AliceScene.tsx) | PhoneHome reuses the shared licensed scene, renderer fallback and Plan/More controls; AliceAgenda separately presents existing calendar/task reads |
| [PhonePlan](../frontend/src/phone/PhonePlan.tsx) | Day/month calendar and tasks; refuse a section change while its form/progress draft is dirty or busy |
| [PhoneManagement](../frontend/src/phone/PhoneManagement.tsx) | More navigation and existing memory/style/settings/activity/connections panels, inside their draft-guard scope |
| [usePhoneCalendar](../frontend/src/phone/usePhoneCalendar.ts) / [calendar-reader](../frontend/src/phone/calendar-reader.ts) | One scoped refresh lifecycle for home and selected dates; reuse the home query when it already covers the selected day, read independent ranges concurrently, coalesce bursts and discard superseded/closed-scope results |
| [usePhoneEnvironment](../frontend/src/phone/usePhoneEnvironment.ts) | Viewport, foreground, modal and reduced-motion state; listeners and timer have one cleanup owner |
| [useCalendarEditor](../frontend/src/components/useCalendarEditor.ts) | Shared web/phone new/edit state and defaults. A late event read cannot reopen an editor after its detail was closed. `newEvent()` is a no-argument UI callback; explicit-date intents use `newEventOnDate(date)` |
| [ConnectionView](../frontend/src/components/ConnectionView.tsx) | Shared connection recovery/pairing UI; no application password form |
| [useWorkspaceSession](../frontend/src/useWorkspaceSession.ts) / [session](../frontend/src/session.ts) | Shared initial and expired-session handling. Only server-enabled local preview bootstraps an owner cookie; recovery keeps mounted unsent work and never retries a write automatically |

Calendar results are tied to both range and session. Leaving a range/screen discards future commits from its old reader; it does not claim to cancel an already-sent native HTTP request. Failed reads remain retryable. Polling/assistant activity reads stop while the relevant phone surface is suspended or hidden.

A phone panel owns its form guard. A draft in the underlying assistant does not prevent opening/closing a read-only plan; it does prevent changing the selected discussion. A progress note inside Tasks blocks Calendar/Tasks switching. Close offers Continue or explicit Discard. Notices for a blocked action render inside the active navigation/editor surface. Full-screen management no longer nests a page inside a generic root modal.

## Selected task and AI context

The selected task ID is sent in the initial WebSocket handshake. The server validates its type/length, requires an owner principal, and reads the real task through the existing TaskService, including its private-display policy. It supplies only id, version, title, status, next step, deadline and timezone as explicitly untrusted context. A client-supplied title/version does not define the task.

Omni replay is bound to both owner login and selected task. Reusing a conversation ID for another task, or switching from a task into general chat, returns`CONVERSATION_SCOPE_CHANGED` before opening a provider connection. A missing/invalid/hidden task or insufficient principal also fails before a provider connection and releases the active slot.

The snapshot refreshes at connection start, before each text submission and on explicit context refresh. It is a discussion reference, not proof of completion or authority to mutate. The model must read current task details/version before preparing changes; existing proposal review, confirmation and operation IDs remain authoritative. Voice does not gain an untested live task-subscription guarantee.

Changing the selected discussion closes the old media connection, drops its resume handle, and preserves visible messages/unsent input. The next explicit input starts the new context. There is no automatic paid reconnection. The old bounded RAM entry expires under the existing policy; this does not promise deletion from a provider.

Qwen Omni remains the tested integration baseline, not the only/final model choice. The new behavior was tested with scripted providers and actual local services, not new hosted-model quality/latency experiments. Existing alternative adapters and future comparison work remain separate.

## Validation and publication

The [29 October QA](../../output/qa/2026-10-29-assistant-permissions/verification.md) records489 backend/89 frontend checks, Ruff/types/build, actual inline approvals, standing permission, response-loss recovery, cross-client task results and a fresh native build/install/launch. Native touch/soft-keyboard acceptance remains open: the current input automation did not deliver a reliable app transition. The earlier450/89 integration and303/65 #60 results are historical. Historical real-model results are not counted as new passes. See [historical delivery notes](delivery-readiness.md) for that checkpoint. Use [current acceptance criteria](../../quality-gates.md) and the [active handoff](../../handoff.md) when choosing the next journey.

The branch retains main's Vite8.3.5 dependency. Validation runs locally: backend lint/tests, frontend tests/build and scoped interaction checks, with models and executors disabled unless separately authorized. The owner does not want GitHub CI; the workflow was removed. Do not recreate it or treat Actions/account limits as unfinished work. Relevant local checks remain mandatory before publication.

Before another substantial change, read the focused contract and relevant implementation, preserve the user's data/dirty work, use the existing service boundaries and validate the affected behavior. Add abstractions only where they clarify a real responsibility or remove duplication; line count alone is not quality. Update this contract when ownership or lifecycle changes.

## Active memory projection

MemoryService owns `active_facts()`, a model-safe current snapshot of all active facts under the existing200-fact cap; deleted, superseded and read-time-expired rows are absent. `for_model()` keeps the recent40 prompt window. Query tools rank the whole active set but return at most8; draft version checks and exact local forgetting also use the whole set. Owner checks remain at the calling boundary and confirmations recheck versions.

Conversation revision hashes that whole snapshot, while the initial prompt stays at40. Older facts can enter replay through search, so removal/expiry outside the prompt window must also invalidate RAM replay and recall focus. This reuses the existing Conversations lifecycle, without a second cache/store or automatic provider call.

## Integrated review invariants

- WorkspaceProvider owns the principal-transition boundary. A changed principal kind/id remounts private views and clears stale pending data; a same-principal preview renewal preserves input. Late replies cannot restore an unmounted identity.
- SSE transport owns framing and completion acknowledgement. EOF alone retains the original operation; recovery uses the same endpoint/key and updates only the matching conversation/draft.
- The existing Conversations pool owns temporary context. HTTP/realtime views and recall focus reuse it; no duplicate global transcript table or second model loop. Durable principal-scoped receipts are separate from login/task-scoped history.
- Shared tool validation preserves omitted fields. Read tools recheck current state; effects keep durable idempotence. Forgetting redacts/tombstones matching historical copies without deleting execution keys.
- Backup apply checks owner authority before cached results. Stored job requests are fully validated, note, folder, fixed-desktop and application executor families round-trip, and imported folders pass normal path/fingerprint controls.
- Current notification/proactivity services reuse existing preferences and scheduler. Advanced memory UI is disclosed on demand instead of expanding mobile primary navigation.

## Standing authority and receipt ownership

[Assistant permissions](assistant-permissions.md) specifies the service boundary. Owner policy applies only to new eligible actions after current session/version/cancellation checks. Physical and background authority stays separate. JobService preserves its one queue and rechecks automatic policy before dispatch; automatic completion/source is never labeled user_confirmed.

TextAssistant serializes request-cache lookup/application/persistence and reuses existing confirmation receipts after interruption. Retention deletes forgotten reply bodies but keeps content-free retired identities in the existing operation ledger, preventing replay from putting forgotten user text into new RAM context. The newest regression reproduces that RAM leak before repair and checks both languages/restart/conflicting keys afterward.

The frontend permission request intentionally bypasses the normal pending business-write queue so a lost file response cannot block revocation. Inline recovery preserves other unsent text. Job detail responses are tied to the selected task/scope; TaskPanel refresh includes workspace revision and refuses a mismatched detail. The latest CSS fix separates a long task title from its End task discussion control on narrow screens.

## OpenAI evaluation boundary (29 October)

The opt-in `scripts/openai_voice_eval.py` runner is separate from production voice selection. `voice_eval/budget.py` owns durable reservations and closing; `fixtures.py` owns paced synthetic speech and isolated existing FYP services; `session.py` owns Realtime/Live wire handling. Tool definitions, authorization and business effects reuse existing code. No second production transcript store, executor queue or frontend model key is introduced.

[QA](../../output/qa/2026-10-29-openai-realtime/verification.md) records16 paid short sessions,11 final controlled checks,USD0.3035168833 conservative usage and a closed ledger.504 full backend/15 focused checks pass; frontend/native source was not changed in this round. The initial Live pause/completion bug, language-following failures and ambiguous memory acknowledgment remain in the evidence. Production integration and human audio acceptance are still separate work.

## Complex application-task fixture boundary (30October)

`evals/app_workflow_v1/inputs` contains only fictional source material. Its controller and `scripts/app_workflow_reference.py` are evaluation infrastructure, never a model tool or production application executor. Six offline checks validate the constraint changes, versions, calendar conflict and cost arithmetic; they do not certify GUI execution. [Acceptance contract](../../planning/2026-10-30/complex-application-acceptance.md) requires independent app evidence and keeps current task/job/permission services as the implementation base. Do not implement the whole fixture as a privileged one-shot solver or silently expand existing note-only actions into arbitrary shell access.

## Real application execution boundary (30 October)

The [application contract](application-execution.md) assigns typed intents to `application_models`, transport/source scope to `application_runtime`, version/staging/reconciliation to `application_executor`, and actual UNO/CDP calls to `application_bridge`. JobService retains its single queue and projects stage state from existing jobs; TaskService completion stays separate. No controller/reference solver is a model tool. `ApplicationPreview` renders the reviewed patch, while shared cards/ExportLink/TaskJobs own existing approval, readback and downloads.

[Actual QA](../../output/qa/2026-10-30-application-execution/verification.md) records 524 backend/89 frontend checks and real Linux apps, application/process restart, same-file recovery, calendar identity, web/phone approval and cancellation. The ordinary HTTP model still stops after one effect-producing tool. Durable evidence enables a future continuation loop but is not that loop; all new model calls remain off.

## Offline mailbox boundary (3 November)

[Mailbox journey](mailbox-journey.md) owns fixture validation, the read offset, the history cursor, and the thread-to-task link. `TaskService` owns the commitment, `AssistantService` owns the review draft, and `Notifier` owns delivery. Quiet-hour mailbox notices wait for the existing rules tick instead of a second notifier. Portable JSON backup exports and validates that ingest state with the same owner preview and apply route as the other business bundles. A mailbox draft is not in the automatic software-permission set, and confirming it cannot send mail. No Gmail, Outlook, or paid model client belongs in this path.
## Offline calendar fixture boundary (3 November)

`offline_calendar` loads local `desk-calendar-fixture-v1` files and calls TaskService, the calendar event store, assistant proposals, and NoticeInbox. One event or series keeps one task id. Omitted location, notes, and reminders stay stored. Advice cites the fixture event and observation time, and owner confirm only records that no invite was accepted. Revoke, disconnect, and interrupt are not successful syncs. Quiet-hour notices stay in `offline_calendar_notice_holds` until the existing rules tick publishes them through Notifier. Portable JSON backup includes that cursor state; preview validation and owner apply are required, and a second sync keeps the same task. Google and Outlook stay disconnected. Contract: [offline calendar journey](offline-calendar-journey.md).

## Offline journey integration (4 November)

MailboxService and OfflineCalendarService own incremental source state while TaskService/Store retain business data and receipts. Revoke commits without waiting for a whole batch; each next item checks current authority/state. MailboxBackup separates portable validation from ingest. ExchangeService validates each bundle and its references, then restores all three under the existing owner apply transaction.

ShoppingService admits tracking Work with the existing AgentRunService's internal `start_paused` option. Explicit sync repairs absent portable Work links on the same task; old execution/session authority is not restored. ShoppingNotices holds pending deliveries and delegates to Notifier/rules tick, including after restore.

JourneyAdvice and proposalDecision share source/effect presentation across Web/phone and use the existing decision endpoint. They introduce no model client, approval queue or polling lifecycle. The primary-chat/OpenAI stack from PR74–77 is now combined with these journeys; [compatibility evidence](../../output/qa/2026-11-04-grok-journey-review/compatibility.json) is not deployment.


## Live browser observation and evaluation (7 November)

`computer_use_observation` owns capture identity and admitted storage; the existing worker keeps input and browser lifecycle. `computer_use_protocol` canonicalizes only empty optional pointer modifiers from the real API and leaves nonempty/unknown fields rejected. JobService and PermissionService retain authority; usage receipts are attached even when a completed response is discarded by cancellation.

EventInput's model schema describes offset-free local times plus its existing timezone field and exposes its unchanged default10-minute reminder. The runtime validator is not relaxed. OpenAITextAdapter includes the JSON format instruction in the input message for actual provider preflight compatibility.

The opt-in `live_agent_eval` runner reuses production providers/jobs/tools in isolated test stores. `live_eval_budget` is an evaluation-only durable monetary ledger, separate from normal call-count limits. It never installs a second production task store/agent loop. Actual model decisions, scripted free regressions, connector-assisted email delivery and native FYP capability are labelled separately in the [QA](../../output/qa/2026-11-07-live-agent-eval/verification.md).


## Shared home, weather and Live boundary (7 November)

[Alice home](alice-home.md) assigns shared rendering to AliceScene/AliceAgenda/HomeConditions, surface composition to existing app shells, and business reads to existing calendar/WorkspaceContext paths. weatherLocation owns a shared permission-aware position attempt and failure flag; weather.py owns bounded provider caching. Neither creates a second calendar/task poller. AssistantRefreshStatus consolidates read failures; existing write recovery remains explicit.

OpenAILiveProtocol owns Live wire adaptation, nested backend events, resampling and receipt accounting. VoiceService/ToolDispatcher retain authority, context and lifecycle. Local wake and cloud voice share one lock; persisted intent stores no microphone permission or credential. LoopbackCookieScope selects a port-specific name and preserves all existing security checks. The opt-in live_voice_acceptance runner alone owns the fresh capped synthetic experiment; it does not start during normal application boot. [Validation](../../output/qa/2026-11-07-alice-home-wake/verification.md).


## Complete voice catalog and selected input (7 November repair)

`flatten_schema` distinguishes schema annotation keys from business names inside properties/patternProperties and preserves literal enum/const values. The complete-catalog regression checks every required business field, and actual API preflight plus browser acceptance cover the normal27-tool setup. Narrow read-only model fixtures must be labelled as such.

`media/microphone.ts` owns one per-browser input selection and capture constraints, reused by MediaDevicePanel, WakeAudio and VoiceAudio. Enumeration belongs to the mounted device panel; no extra poller or capture manager was added. Explicit input survives blocked storage in page memory. VoiceService retains safe failure code/phase, and the Live adapter retains only bounded provider identifiers. [Repair evidence](../../output/qa/2026-11-07-alice-wake-repair/verification.md).
