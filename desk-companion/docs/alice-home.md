# Group 2 · Shared Alice home

## 29 December · Conversation and return

On a screen at least 940 CSS pixels wide and 480 high the expanded conversation can sit beside Alice. Narrow layouts prioritize the active conversation. The composer stays reachable above the phone keyboard. The newest answer starts at a readable position and the user can still scroll back. Expanding a message or opening a task keeps the current draft. A price card belongs to its original reply. Changing subjects leaves an earlier plan or review available in context without keeping it at the bottom.

A submitted message appears immediately. Only the original operation can be recovered if transport fails. Saved language choice takes precedence over a previously bookmarked initial language. Check the long captions, unavailable service states and two-device path in the [visual review](../../output/qa/2026-12-29-alice-daily/verification.md#u1).

Check the entry stylesheet before exposing private controls. A failed transfer can load the same file one more time. If a required file stays unavailable, offer a manual reload without resubmitting any conversation or checkout. Opening the conversation changes opacity while keeping active controls stationary.

On a short phone viewport, the portrait camera fits between the safe area and the visible composer. A growing draft scrolls inside the field. A space too small for the greeting target keeps the composer and navigation accessible and hides the greeting. The full view returns on the same canvas when space permits. [Mobile checks](../../output/qa/2026-12-29-alice-daily/verification.md#u3)

## Web home layout · 6 December

The regular Web home keeps the composer at the bottom and reserves a band for captions. Speech captions show up to two wrapped lines at a time. The finished reply has a one-line preview that opens the full conversation. The toolbar shows a reminder only while a cue is available. Open it for the full text and the same conversation, task or acknowledgement actions. On a narrow Web window, the calendar and to-do sections sit side by side with one preview each. [Browser checks](../../output/qa/2026-12-06-home-density/verification.md).

## Current order conversation · 21 November

The home keeps the normal avatar and a short latest reply. A price or flight choice opens the regular conversation at the owner's request. Background order updates use the same line. The app can restore an authorized conversation without automatically opening its sheet. [Simulator comparison](../../output/qa/2026-11-21-quiet-order-followup/verification.md).

## 16 November contextual movement

Alice retains her position/scale while greeting responses vary across wave, smile/nod, curious tilt and compact open-hand explanation. Idle adds occasional glances/shoulder relaxation; listening/thinking/speaking use short contextual cues with quiet gaps. No permanent motion toolbar or new polling was added. A person can interrupt idle movement, and a finished action accepts the next click immediately. [Current motion contract](avatar.md) / [QA](../../output/qa/2026-11-16-alice-variety/verification.md).

## 13 November natural character motion

The shared AliceScene/A1Canvas now adds an initial brief wave and a click/tap greeting. The transparent silhouette target has a keyboard-accessible label, is disabled while obscured/inactive, and disappears with reduced motion or the static fallback. It does not add a permanent toolbar or change Alice's size. Calendar, header and conversation controls remain above it.

Idle/attention/listening/thinking/speaking gestures reuse the existing renderer, playback level and local AssistantPanel state. A suspended/unmounted conversation releases its presentation cue; one source cannot erase another's cue. An offline desk does not replay a stale server speaking state. Gestures and expressions never imply tool approval or successful work. [Implementation and verification](avatar.md).

The owner's reversed-palm/rigidity correction applies to the shared Web, phone and device scene. Both hands are anatomically checked on the actual Alice rig; elbow, wrist and finger motion settle at different times. A compatible frontend overlay was applied to the original Mac/Pi520ab563 backend instead of rolling out unrelated Grok integration features. The native Simulator was rebuilt and its initial greeting/return recorded. Pi files and the Mac-rendered device page passed; Pi's local kiosk render is unconfirmed after relay loss. [Cross-surface receipt](../../output/qa/2026-11-13-alice-motion-repair/verification.md).

## 9 November shared dark controls

Native phone header, conditions and agenda use the same safe-area inset. The actual Simulator revealed a clock/connection-label overlap missed by a zero-inset browser viewport; shared positioning fixes it without resizing Alice.

Composer, file activity and browser forms now switch dark foreground/background together. + is a compact menu; ordinary file addition stays in the composer. Phone multiple files form a horizontal strip. Unconfirmed message delivery expands Conversation and presents an accessible recovery row above the input instead of overlapping the clock/scene. Calendar, Alice size and avatar assets are unchanged. [Attachment contract](chat-attachments.md).

## 8 November evening: caption contrast and measured phone space

Long latest replies wrap within58characters with a dark translucent caption background, so pale avatar legs no longer reduce text contrast. The compact transcript scrolls within120px/20dvh. The immersive footer no longer displays the provider/microphone technical line. Actual errors and required reviews remain visible. `useAssistantFootprint` measures the existing panel with one ResizeObserver; the phone agenda scrolls above its actual height rather than relying on a fixed288px reserve. Alice's scene size is unchanged. [Current QA](../../output/qa/2026-11-08-caption-mail-voice/verification.md).

## 8 November: latest reply and readable conversation

The home shows only the newest assistant reply, clearing the previous reply while a new user turn is waiting. Conversation expands into distinct user/assistant messages. Live transcript display uses session-timeline groups, independently of playback completion; late fragments update the original message. History remains bounded RAM with the existing identity/task lifecycle, not a new permanent archive.

The owner explicitly removed recognized-input/“use as Work goal” cards from Conversation. This supersedes the earlier 8 November hide-while-compact workaround below. Actual requested business proposals and their required approval controls remain. Expanded chat uses a dark, nearly opaque surface, contrasting text/bubbles, independently scrolling history and a nonshrinking composer. Optional file activity is reached from the existing menu rather than an always-visible chat link. Short-screen calendar space is reserved only when the compact transcript contains content. [Current QA](../../output/qa/2026-11-08-dialogue-voice/verification.md).

7 November 2026. The owner selected the dark phone visual for Web, phone and Pi, with Alice occupying the main space. The later decisions remove framed calendar/task cards, the white composer and the welcome question. Phone keeps a full month overview, time/date and weather beside a large Alice; it does not replace the month with one line or shrink Alice to make a dashboard.

## Composition and ownership

`AliceScene` renders the existing licensed AliceChan through A1Canvas, its fallback and Plan/More controls. Canvas CSS dimensions match its layout container independently of renderer pixel ratio. `AliceHome` composes Web/Pi; PhoneApp reuses the scene, agenda and conditions while preserving its own navigation and keyboard lifecycle. There is no permanent Web sidebar; the existing navigation opens through More.

`AliceAgenda` presents the existing parent calendar read and WorkspaceContext task snapshot. No additional calendar/task polling exists. Existing private-display, stale-connection and owner-context checks mask content. On phone, the left column has a full month grid, with its own bounded scroll area on shorter screens; it cannot flow into the weather or composer. Selecting the month opens the existing complete calendar.

ConversationWorkspace/AssistantPanel remains mounted across navigation, preserving unsent input, selected discussion, action cards and the existing permission controls. The dark translucent composer retains one camera/microphone entry and one voice entry. Detailed conversation expands on demand. Input height is measured before paint, and compact history is bounded. Background read failures use one concise AssistantRefreshStatus row with read-only Retry, outside the input area. Failed writes keep their existing explicit recovery flow.

## Location and weather

HomeConditions uses the existing workspace preference: automatic, Hong Kong or off. Automatic location first queries browser permission. It never requests permission during ordinary refresh when the result is prompt, denied or unsupported. Existing permission allows one shared location read; an application deadline clears the position watch after five seconds, including a stalled permission dialog. Concurrent updates share one request. A failed attempt records only a failure flag and requires a deliberate click on the location label before retrying. No coordinates are written to browser storage.

Successful coordinates are rounded to 0.1 degree before being sent in a POST body to the same desk. A ten-minute memory cache avoids repeated positioning. Revoked permission prevents cache reuse. A manual location request is consumed once; later refreshes recheck permission and location. If location or nearby weather is unavailable, the display falls back to Hong Kong. The label identifies Nearby or Hong Kong and links to the actual weather source. No synthetic temperature is shown as live weather.

`weather.py` owns fixed HKO/Open-Meteo requests, validation, a bounded shared memory cache, timeouts and fallback. WorkspaceData and HomeConditions reuse this service, rather than starting a second weather backend. The server coarsens coordinates again, does not log them, and uses neither redirects nor an ambient proxy. The weather-off preference suppresses automatic Home requests. An explicit city question uses a separate destination scoped to that read and leaves this preference untouched. [Conversation weather](daily-presence.md#spoken-work-and-weather). Permissions-Policy permits same-origin geolocation; browser permission remains required.

## Wake and voice

[OpenAI/Alice](openai-alice-wake.md) defines the local wake and GPT Live lifecycle. The switch means local waiting for Alice, not a continuously connected paid Live session. One shared server lock protects wake/cloud capture ownership across tabs. Another window's capture is shown explicitly instead of spawning a competing connection. Initial microphone permission and deliberate opt-in remain necessary.

## Evidence and remaining limits

[This round's QA](../../output/qa/2026-11-07-alice-home-wake/verification.md) separates local regression checks, browser rendering and recovery, the capped synthetic real-provider trial and Pi deployment. Native-phone background listening, human acoustic interruption/AEC and physical Pi microphone/speaker acceptance are not established by a rendered page. Camera preview remains local; GPT Live in this release supports voice, while typed chat uses the normal Responses path and Realtime remains the explicit image-capable comparison option.


7 November wake repair: the Camera & microphone panel now has one explicit input selector shared by its local meter, local Alice detector and voice client. Re-enabling wake clears the stale voice failure notice. Full-catalog startup and browser playback/idle recovery are verified in the [repair QA](../../output/qa/2026-11-07-alice-wake-repair/verification.md); a waiting label alone is not end-to-end acceptance.

Historical 8 November workaround, superseded by the owner decision above: optional recognized-input/voice-to-Work details stay mounted but hidden on the compact home and appear when Conversation expands. This preserves in-progress review state without covering Alice/calendar during ordinary speech. Offline browser show/hide/content-retention checks passed; no extra model call.
