# Group 2 · Desktop conversation and local media

## 27 December · Review a plan in its own turn

The composer, voice transcripts and reopened conversation use the same plan card. A past plan collapses when the owner changes topic. Use **My plans** for current progress. An explicit reference can reopen an approved itinerary by city after restart. An ordinal alone cannot reach into unrelated history. Review the proposed calendar entries, tasks and monitoring period before confirming. [Examples and limits](personal-plans.md).

## 26 December · Trip cards

In the normal conversation, a broad trip request opens one comparison. A tab changes the preview and tells this owner's active conversation which option is on screen. Selecting an option rechecks the calendar. Earlier comparisons collapse after the topic changes. A failed sync indicates that the number must be specified. A new price search supersedes earlier positions. [Examples and defaults](trip-planning.md).

## 26 December · Responding during a call

On the ordinary assistant page, the capture indicator appears when local capture is available. The caller can speak while Alice connects. The tool status follows the current turn and clears when the tool returns, the owner interrupts, or the turn changes. The conversation distinguishes microphone activity, cloud standby, checking a selection and delivered audio. A quoted amount must pass the same checks as before. A card can be available first.

Camera and microphone controls contain the optional one-call standby and local video preview. On a compatible active call, **Share live video** sends the selected stream only after server acknowledgement. The stop control stays visible. The private price alert view keeps the active microphone controls available. Hardware, embedded browser support and foreground restrictions still apply. [Voice lifecycle](openai-alice-wake.md) · [Field checks](../../output/qa/2026-12-26-alice-webrtc/verification.md)

## 26 December · Voice replies and selection

In Assistant style, select an available preview before saving. Changing the selection stops the previous clip. Only Save voice updates the next call. The calendar and assistant preferences set reply timing. Users who pause between a date, destination or quantity can choose the setting that waits longer.

Voice and text keep the same checkout controls. A checked test item can display the test review and wait for the owner. The agent cannot submit a purchase by speaking. A list, a conflict or an expired option still needs a response. [Interaction verification](../../output/qa/2026-12-26-live12/verification.md)

## 13 December · Test checkout recovery

In Purchase history, select an outstanding Shopify test checkout and verify the original. The same user may resume the unpaid draft after the item cards expire. Opening an existing receipt does not create a draft. [Real checkout evidence](../../output/qa/2026-12-13-shopify-development-store/verification.md)

A merchant handoff and a test draft have separate identities in the item details. Repeated typing or incoming captions must leave a single test panel. Switching to test payment hides the original seller's checkout and keeps the checked product visible for confirmation.

The confirmation shows the seller's checked options and quantity. If the test gateway link is available, expand the adjacent instructions for Shopify’s simulated approval. A receipt displays the guide only after a fresh check confirms that the original draft is still unpaid.

## 12 December · Product lists and speech

A message appears above the composer when sent. The catalogue card shows three choices at a time. Previous and Next move through offers already received. Find more on Shopify asks for the next supplier batch. The number on an item stays attached to the same seller and variant. Selecting a different page closes the detail pane. A later search, a different login or a discarded session cannot reuse an expired price.

The voice handshake can request a local acknowledgement on a wake event. The app continues to show connection progress until Live is ready. Follow-up speech stays in the existing audio graph. [Checks on desktop and at 390 pixels](../../output/qa/2026-12-12-connect-shopify-live/verification.md)

## 12 December · Reading and restoring quotes

An owner who enables chat history can return to the questions and comparisons surrounding a quote. Only the current login can restore the private action. The newly retained shopping and flight dialogue is for display and excluded from saved model context. The latest review for each order occupies its own reply. A tall list opens at its heading. Reading earlier messages takes precedence over late fare updates. Sending a new question resumes following the latest reply. [Desktop and narrow-window checks](../../output/qa/2026-12-12-commerce-continuity/verification.md)

## 24 November · Captions and continuing a conversation

The compact Home speaks in two displayed lines at a time. Streaming fragments update the current pair. A whole paragraph arriving in one packet still advances through the wrapped pairs at a readable pace. Font, zoom and viewport width determine the line breaks. Expanded Conversation retains the complete utterance.

The signed-in owner can opt into saving ordinary text on this desk. Reopening the page restores recent prose from the existing local conversation store. The original active session can continue within its own login. On a new login or backend restart, approved history supplies context to a new model session. Historical text confers no permission to resume a prior checkout or private action. The owner can separately retain completed Live captions. Recording is off by default, and this option stores text only. [Acceptance](../../output/qa/2026-11-24-continuity/verification.md).

## 9 November + menu and attachments

The shared composer now has a compact Add files or photos / Browse the web / Today’s briefing menu. File chips and image thumbnails stay local until Send, survive failed delivery, and can be removed. Message recovery stays above the input; history remains separate. [Attachment lifecycle](chat-attachments.md) reuses the existing conversation/permission/receipt services.

## 8 November evening follow-up

Latest captions have a bounded dark surface and the immersive provider/microphone footer is removed. Expanded Conversation still retains separate exchanges. Apps & devices opens the shared [Google/Microsoft connections](connected-apps.md), with official browser consent and existing in-conversation email review. Actual Mac Gmail authorization and one self-email/readback passed; Microsoft account authorization is deferred. [QA](../../output/qa/2026-11-08-caption-mail-voice/verification.md).

## 8 November conversation repair

Compact Alice captions show the latest reply; expanded Conversation retains separate exchanges. The user removed Voice input/Work conversion cards from this view. The former voice-review-screen description below is historical; its backend snapshot/authority contract remains, but the normal chat no longer mounts that screen. Required action approvals stay with the relevant action. Dark transcript text/menu contrast and input/history scrolling are checked on Web and phone.

More → Assistant style now includes Alice's voice and a collapsed Speaking style editor. Owner-only settings are versioned and apply at the next GPT Live session. Saving a choice does not connect to a provider. Cached sample playback appears only when an actual preview file is available. Built-in options remain; original prompt-voice registration is private operator setup, not an unrestricted client upload/clone feature. [Verification and remaining audition gap](../../output/qa/2026-11-08-dialogue-voice/verification.md).

Historical 2 November 2026 direction: a responsive Codex/ChatGPT/Grok-style primary conversation page with usable Mac camera/microphone. This supersedes the older desktop modal/docked assistant arrangement. The 7 November owner decision now unifies the visual treatment through the shared [Alice home](alice-home.md), while preserving each surface's navigation.

## Page and lifecycle

The default Web route is `?page=assistant`. The primary page now combines a large Alice, background calendar/tasks and a persistent dark composer. Plan opens the existing calendar; More opens existing management navigation on all Web widths. Keep the composer visible at normal and zoomed window sizes.

ConversationWorkspace keeps the shared AssistantPanel mounted across navigation with a separate draft-guard scope. Unsent text/messages stay in memory; leaving chat suspends media. Logout protects unsent/in-flight chat, and the existing principal boundary clears private state on identity change. This does not add persistent chat history or a second model/approval/queue service.

Alice retains its licensed appearance. The shared home has explicit responsive scene geometry; old floating-position preferences are not rewritten. Existing contextual approvals and concise-copy rules remain authoritative.

## Local devices and provider

The camera button opens a device panel. Open camera requests video only; Test microphone meters audio locally, without recording, speaker loopback or upload. The Microphone selector stores an explicit per-browser input; local testing, Alice wake and cloud capture all use that same exact device. It does not alter system-wide audio settings. Changing it stops the local test and applies to the next capture; selection is disabled during a voice call. LocalCapture owns stream lifetime, including late/cancelled/superseded permission requests. Stop, close and background release the streams.

Share this frame explicitly sends one frame during a compatible active voice call, using VoiceAudio's existing bounded encoding, rate and disconnect checks. This is not continuous camera streaming. Preview alone is not evidence of model understanding.

The main microphone starts the existing provider-backed session. With Qwen Omni configured, explicit typed/voice input uses the same model path. Opening the page/device panel makes no paid request. The earlier manual-preview-only choice was followed by the explicit OpenAI trial request; that new bounded experiment is now closed. Normal owner use still starts explicitly.

## Historical 2 November preview (superseded)

Vite127.0.0.1:5191 proxies API127.0.0.1:8861 using synthetic `.runtime/work-ui-01`. The newer [OpenAI/Alice contract](openai-alice-wake.md) records the current full Realtime2.1 configuration, private credential-file reference and local keyword model. The earlier Qwen manual-preview choice below is historical. Current owner request separately authorized a small OpenAI trial, now closed; ordinary owner use remains explicit.

When reopening this preview, preserve its current configured provider instead of silently presenting a providers-off QA environment. No key belongs in frontend/Git. Scheduler/computer execution is still off in this UI runtime. Preserve the distinction between ready configuration, returned model output and verified user-visible results.

## Current 7 November status

Mac Web5190/API8831 selects GPT Live for voice, GPT6.1Sol for independent typed work, and pinned local Alice wake. See [voice lifecycle and actual capped trial](openai-alice-wake.md) and [current UI/activation QA](../../output/qa/2026-11-07-alice-home-wake/verification.md). The following older validation counts retain their original scope.

## Verification

[QA](../../output/qa/2026-11-02-conversation-desktop/verification.md) records 309 frontend checks, actual browser/draft/permission behavior, and Mac camera/microphone acquisition. Cloud speech/image understanding, native touch/keyboard and sustained operation remain separate. Use a separate QA tab for viewport emulation; clear it afterwards and do not resize the owner's active review tab.

## 6 November goal change

An explicit text goal change, including a held-out source layout, can update an existing Work run without leaving the conversation. A reviewed voice snapshot uses that same turn when the message carries its `voice_origin_ref`. The voice review screen can send that snapshot with `voice_steer` when one current run is clear, or when the owner picks among several. The same turn then shows one verified result for the new goal. A later turn in that same conversation can ask to see that verified file again, without another executor run. An explicit continue phrase advances that run once and shows the verified file. A later phrase takes one more step only while the run is still open. The phrases, the one-run rule, and interruption recovery are in [conversation goal changes](conversation-work.md). The composer and Alice surface are unchanged.

## 4 November integration

This implementation is part of the unified PR74–77/main candidate. The described normal preview is the preserved Nov2 environment, not a newly deployed merged runtime. Local integration tests use a separate providers-off fixture. No new paid or human-media test is implied. [Merge QA](../../output/qa/2026-11-04-merge-74-77/verification.md).
