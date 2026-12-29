# Group 2 · OpenAI voice and Alice wake listening

## 29 December · Wake, voice turn and return to listening

The keyword detector aligns the name with the onset of speech. It can finish local analysis of a drawn-out name after a quiet ending. This processing grants no permission to send standby audio. The fixed acknowledgement can play without the streaming buffer, while the first request waits for the existing connection. Measure detection, the first audible cue, Live readiness, first response and return to listening separately.

During a tool call, Alice distinguishes a withheld introduction from the new answer. A deliberate interruption can opt to keep listening on the same call, flush playback and retire late output from the interrupted turn. Ending a call still releases it. The existing 60-second interval and usage accounting remain. A new voice session offers flight search only when the service has an eligible source. Test payment requires separate enrolment.

[Wake measurements](../../output/qa/2026-12-29-alice-daily/verification.md#v1) · [Playback and interruptions](../../output/qa/2026-12-29-alice-daily/verification.md#v2) · [Multiple listeners](../../output/qa/2026-12-29-alice-daily/verification.md#x2). Recorded samples and simulated handshakes cannot establish live room performance or a production connection time.

## 28 December · Wake listening on a shared service

On a [shared desk](shared-desk.md) microphone audio for wake detection leaves the device for the private service only after this page's explicit opt-in. The local desktop preference cannot enable it. Each valid owner session can have one listener, up to three at once. During an active Live call other detection pauses. After detection the authenticated wake connection may return a single-use ticket and a short existing greeting clip. The regular handshake still checks the call slot. A scheduled cue is distinct from audible output, speech recognition and Live readiness. [Replay measurements and limitations](../../output/qa/2026-12-27-alice-everywhere/verification.md)

## 27 December · Spoken planning

Explicit plan requests share the existing spoken-turn timing, cancellation and deduplication checks with itinerary requests. Only an unambiguous read can be prepared while waiting for a missing model call. A withheld opening phrase and a heard post-tool reply are tracked separately. A one-time voice recovery may read a desk-generated summary. It cannot repeat a purchase, publish a calendar entry or approve a proposal. [Evidence](../../output/qa/2026-12-27-personal-agent/verification.md).

## 27 December 2026 · Trip routing and voice during a slow lookup

An unambiguous travel wish can reach the same owner-scoped read if the voice model gives general advice without calling a tool. A later provider request for the same caption shares the result. A locally started read cannot submit a provider function-call ID, change an order or open a checkout. New speech invalidates the pending spoken result. The desk may request one short readback after an entire travel reply was withheld. Speech and camera permissions remain unchanged.

The WebRTC sideband checks its connection every 20 seconds and waits up to 40 seconds for a Pong. This tolerates a slow reader while retaining a finite timeout. A single dropped connection does not cause an automatic second paid call. [Trip verification](../../output/qa/2026-12-26-personal-trips/verification.md) · [WebSocket latency](https://websockets.readthedocs.io/en/stable/topics/keepalive.html#latency-issues).

## 26 December 2026 · Fast start and standby

Use the existing Alice conversation. Turn on **Say Alice** for local name detection. With the operator option enabled and **Fast start** selected, a visible owner page prepares a [WebRTC connection](https://developers.openai.com/api/docs/guides/voice-webrtc?api=live#use-instant-connect). The idle peer has transceivers and a data channel, with no microphone or camera attached. The preparation request includes network negotiation data, language, voice choice and generic instructions. It excludes owner history, persona text and enabled tools. The backend retains the answer. It releases that answer only after the normal voice ticket, active-call slot and usage reservation. A stale or failed preparation leaves standard voice available. Once released, a failure ends the call without a second paid attempt.

The client can capture after wake and buffer the start of the request before the peer connects. A local matching greeting, microphone capture, media transmission, the provider's startup event and verified application control have separate timing. The peer carries microphone audio and optional video. It never plays the unchecked remote track. Server controls and the authenticated browser socket carry tool execution, captions, verified PCM and playback acknowledgements. The [sideband](https://developers.openai.com/api/docs/guides/voice-server-controls?api=live) overlaps TLS setup with media negotiation and verifies the provider session, unique preparation reference, permissions, model and voice. It adds private context only after verification. Speech preferences and the short recap wait for input so an entirely silent session can enter standby and close cleanly. Output from the wrong session cannot enable an action.

**During a call**, a 60-second provider idle interval allows [standby](https://developers.openai.com/api/docs/guides/live-conversations#configure-standby). The microphone still sends audio to OpenAI, any nearby speech can resume the same session, and [duration charges](https://developers.openai.com/api/docs/guides/voice-latency-cost?api=live) continue. This allows slow multi-supplier reads to finish while inference is active. Compared with the earlier 15-second interval, more silence can be billed at the active rate. Normal calls retain the one-minute idle exit. For a talk with longer gaps, open **Camera & microphone** before starting and select cloud standby once. This deliberately starts a paid call lasting at most ten minutes. It never renews automatically. Turning off the microphone closes it immediately. Local name detection resumes only if previously enabled. The standby choice applies to this call only.

**Video** starts from local preview. Share explicitly on a compatible active call. The first video track waits for a matching desk acknowledgement. Leaving the page, pausing inference, stopping sharing or ending a call stops the shared track. Previous frames can remain in context. On an extended call or after sharing video, automatic software changes stay disabled until the call ends, even if the saved permission mode is full. Review drafts on screen. Safety stop remains available. Video and voice presence confer no purchase authority. [Operator setup and rollback](operator-guide.md) · [Measurements](../../output/qa/2026-12-26-alice-webrtc/verification.md)

## 26 December 2026 · GPT-Live 1.2

Every OpenAI Live session requests `gpt-live-1.2`. The service reader migrates old explicit `gpt-live-1` and `gpt-live-1.1` values on startup. An unexpected model, output voice, PCM format or reply timing in the server receipt stops the call. Absent fields stay unconfirmed. Use the previous software and its saved profile together for rollback. Legacy pins alone no longer select the previous model.

Use the existing Voice settings for a built-in or registered voice. Preview playback uses the authenticated fetch path, including the native iPhone session, and releases the audio on a change. A device can supply its own private WAV previews. Saving a choice takes effect on the next call. Calendar and assistant preferences carry `speech_eagerness`. Low waits for more of a phrase, medium is the default and high can begin during a pause. Older clients can save other preferences without replacing the saved timing.

On a local wake the existing version-specific clip takes precedence. If missing, an explicitly provisioned fixed greeting may match the exact voice, description, delivery instructions, language and model. A returned setting can therefore reuse that clip. A preview can never be a greeting. Without a matching clip, request a single greeting using the official startup developer message. The provider does not guarantee speech on silence. Check local playback, upstream readiness and the actual answer separately.

Use the provider's acknowledgement delay and one silent thinking update per confirmed Responses delegation. Keep sending microphone audio while waiting for a withheld announcement to end. Deliver the tool receipt promptly, recheck the active turn and cancellation before resuming speech. A verified checkout review may be waiting on the owner even without another spoken response. A quote list does not qualify. A proposal still requires separate review and authorization.

When a spoken checked-bag requirement arrives while the initial search is running, re-read the same utterance before presenting the first result. Only an active, unselected search in the same login, conversation and supplier account can be refined. A negative, carry-on reference or different caption group cannot add a fee.

For a verified HKD flight review, hold the candidate PCM until the spoken amount passes the existing decimal-unit check. Keep the twelve-second audio buffer. An overlong response can request the same single correction as a wrong amount. The eight-second stall check applies once content has started. The existing thirty-second maximum per attempt remains. If the readback fails, discard the rejected PCM and label the displayed total as unspoken. Only an active owner review with a matching private clip can play the short direction to the card. The counters `unspoken_reviews` and `review_notices` distinguish the withheld price and the notice from a successful price readback. Playback itself still requires a separate client event.

[Provider instructions for predictable greetings](https://developers.openai.com/api/docs/guides/live-conversations#greet-before-the-caller-speaks) · [Timing, voices and field verification](../../output/qa/2026-12-26-live12/verification.md)

## 13 December · First words during connection

When Live becomes ready, the Web client sends the audio already captured after detection. The next microphone frame can arrive while those bytes are still in the browser's send queue. For at most one second, the client counts the measured startup upload separately from the 64,000-byte limit on live traffic. The existing total burst limit still applies. Normal checks resume as soon as the queue drains below the live limit, the allowance expires or capture stops. A genuinely slow connection now reports an audio delay in the conversation.

Check both a wake handoff and a regular microphone start. Preserve frame order, fail a persistent stall and clear the allowance across mode changes. [Browser and voice verification](../../output/qa/2026-12-13-shopify-development-store/verification.md)

While the opted-in local listener is waiting, a temporary transport failure or an excessive send queue can renew the local connection once. The same authorized microphone stays open. After 750 ms the client requests a fresh local ticket. It discards sound captured during the interruption and rejects late callbacks from the prior socket. A new, complete keyword must reach the local detector before Live can start. A normal close, denied initial connection, server refusal, stopped microphone or second failure ends the attempt. Device suspension still limits background operation.

## 12 December · Acknowledgement, input and spoken fares

The first authorized listener loads both the keyword spotter and whole-word recognizer before reporting ready. Reopening the listener checks the file digests again and can reuse the two inference engines. Each connection starts with a fresh stream, noise estimate, input buffer and word history. A cancelled native operation must drain before a new stream uses the engines. Owner logout during setup or decoding suppresses the pending event.

The everyday Mac uses the standard macOS process class for the local voice service. Measure the gap between a call and a response separately from connection setup, local audio delivery and a spoken answer from Live.

For browser acceptance, verify actual visibility changes. Some test runners keep both tabs focused. A stream of all-zero frames also cannot prove that a spoken name reached the detector. In a disposable Chrome profile with native tab visibility, check non-silent samples, one local detection, one Live handoff, playback completion and the conversation after returning. Use synthetic input for network tests and keep the owner's original recording on the device.

The local keyword path checks a complete greeting and name against the existing bilingual acoustic model. A clear longer word can veto one trailing keyword hit for 450 ms. After a match, the Web client keeps its authorized microphone. The server can send a short, preverified, fixed response in the selected voice. The lookup key includes the voice ID, settings version, language and Live model. The asset is a private mono 24 kHz PCM16 WAV between 0.2 and 2 seconds in the existing voice-samples directory. It contains a generated acknowledgement only. If it is missing or does not match, Live generates the greeting. The server never builds the asset from a caller or conversation.

Local acknowledgement, Live readiness and actual response playback have distinct signals. Speech after the cue can wait through the existing ten-second connection window. A regular microphone start keeps its five-second buffer. A cue cannot approve an action or count as a model response. Web clients that have not negotiated it keep the existing greeting flow.

A read can finish during the opening words of an announcement. On a continuous PCM stream Alice withholds the rest of that announcement through a 200 ms quiet boundary. A brief continuation after an unheard interjection stays with the caller’s first clause. A price readback checks the exact amount, waits for a real pause and falls back to the verified caption on a stalled stream. A transport delay alone cannot certify that a sentence ended. [Replay, real Live calls and browser evidence](../../output/qa/2026-12-12-connect-shopify-live/verification.md)

## 6 December · Audible first response during fare lookup

Normal microphone write time belongs within the PCM frame interval. The paced Live sender re-anchors after a transport stall and keeps speech ordered. In a backlog it retains the beginning and end of sustained very quiet room noise. A complete spoken fare request keeps early voice fragments off the speaker until the verified lookup starts or returns results. The grounded reply is delivered as a complete utterance, with current options in the same conversation.

## 6 December · Calling Alice in the ordinary Mac conversation

The streaming spotter handles a name inside a request. When a person calls the name on its own, the desk can also check the whole utterance after 300 ms of quiet, or 550 ms for a drawn-out name. This uses the same pinned, bilingual acoustic weights on the desk. The second check discards longer speech, requires the full name including its final consonant and distinguishes an explicitly decoded different name. The local check retains the quiet final consonant and can shorten a drawn-out call while keeping its original pitch. The bounded audio buffer and acoustic output are transient. The browser opens Live only after the desk emits the wake event.

## 3 December · One minute for continuous speech

The owner selected 60 seconds for the everyday GPT-Live voice conversation. Alice answers as soon as speech is available. A pause inside an unfinished utterance gives the speaker time to continue in the same call. Resuming the sentence starts the wait at its new end. A genuinely idle call returns to local wake listening after one minute. A recognized, unanswered fragment can receive one clarification cue inside the existing connection, with a short grace period for its audio. Ordinary room noise cannot request that cue.

The desk controls Live turn deadlines. It sends the browser a playback measurement when audio or work actually begins. Captured end-of-speech timestamps remain available for latency measurements. The browser no longer runs a competing deadline on the first quiet patch. The tool registry still enforces each operation’s own timeout and approvals. A missing playback acknowledgement, failed transport, or expired spending authority has a separate outcome. [Incident, history, and measured behavior](../../output/qa/2026-12-03-conversation-pauses/verification.md).

The WebSocket sender spaces microphone frames at their recorded rate. During jitter it keeps a bounded in-memory speech queue, preserves both edges of a pause and elides redundant near-silence only when behind. Stop and authorization checks stay responsive and unsent samples are discarded during shutdown. An upstream input-rate error identifies the audio stream in the UI.

A request to repeat a plan from the current conversation can be answered from that conversation. Explicit reads and factual questions about the saved calendar are checked against the calendar. Grounding is reevaluated from revised speech; an actual outstanding tool requirement remains binding. Counters distinguish withheld calendar claims from a missing output packet.

## 2 December · First call, interruptions and local recovery

While the desk prepares its keyword model, the browser holds up to two seconds of microphone input for local recognition. Only the separate, post-detection stream can reach Live. The recognizer learns a short-term room noise level and preserves syllable endings. The normal word has both common English unstressed vowel pronunciations and the Mandarin pronunciation. All processing before detection stays on the connected desk.

A microphone energy spike during an answer keeps its current playback identity. A new user caption can interrupt the response. A response without a matching acoustic endpoint uses its own timing. On the 2 December build, a ten-second reply timeout ended that cloud session. The 3 December policy above replaces this behavior for ordinary live speech. If the owner enabled hands-free listening, the page returns to the local detector and requires another keyword before a new cloud call. The compact Home controls occupy the same position as captions and listening states change. [Incident, tests and deployed results](../../output/qa/2026-12-02-voice-stability/verification.md).

For sequential reads, the server labels outgoing audio with the round of tool results that produced it. The Web and desk audio clients acknowledge actual playback for each new round. A late acknowledgement from an earlier lookup cannot complete a later one. The 2 December build capped the wait for a sequence of reads at 30 seconds. The 3 December Live setting grants one minute for a reply and retains the registry execution bounds. The calendar-then-tasks replay covers this distinction.

## 2 December · Keyword detection through to A3 playback

The local keyword spotter preserves soft speech onset after a long quiet interval. Standby indicates whether this page is receiving sound and whether the microphone stream has stalled. A detected call gives a short local cue. The same microphone and AudioContext continue into the ordinary Live session. Only post-detection audio reaches Live. Old untimed worklets acquire fresh input after detection. The normal Web home received and played an A3 greeting after the keyword without a microphone-button start. [Real provider and local recognition checks](../../output/qa/2026-12-02-wake-inbox-appearance/verification.md).

## 1 December · A3 on the normal Web home

The existing GPT-Live 1.1 WebSocket returned a Mandarin answer using the registered A3 v9 voice. The normal browser played 1.50 seconds of returned audio. [Ordinary microphone and output evidence](../../output/qa/2026-12-01-a3-live-web/verification.md).

## Historical daily voice · 21 November 2026

The configured Live model goes into the actual `session.start` payload. On 21 November the daily Mac used `gpt-live-1.1`, A3 v9 and `gpt-6.2-sol` delegation. That build accepted an explicit `gpt-live-1` pin. A returned model mismatch stops the session. Final billed duration comes from `session.closed.usage.seconds`. The adapter also preserves a valid active/paused split when the provider supplies it.

Historical November choice, superseded by the optional WebRTC path on 26 December. Local name detection and a single active WebSocket were used then. [Model](https://developers.openai.com/api/docs/models/gpt-live-1.1) · [WebRTC standby](https://developers.openai.com/api/docs/guides/live-conversations#managing-idle-sessions) · [Actual A3 voice readback](../../output/qa/2026-11-21-alice-hands-live11/verification.md).

## 9 November voice selection · A3

The owner explicitly selected A3 / Alice · Taiwan Light. Existing owner/versioned APIs now read version9on Mac/Pi with the exact saved A3 ID/original description and preserved language-following delivery. Both serve the cached A3 sample byte-for-byte; Web/phone browser share Mac and the running native phone Simulator still points to Pi8891. Original A and its sample remain available. No new cloud generation, source rebuild, restart or forced interruption. [Current activation QA](../../output/qa/2026-11-09-a3-default/verification.md).

All audition budgets remain closed. This verifies configuration/cache; native/Pi acoustics and English/Cantonese quality remain separate listening checks. The earlier original-A selection below is superseded by this explicit choice.

## 9 November original A applied to all surfaces

The owner explicitly selected original A / Alice · Taiwan Sweet. Mac and Pi owner/versioned settings read version7 with the exact original voice ID/description and the same language-following delivery; each serves the original cached WAV byte-for-byte. Web/phone browser share Mac; the installed/running native Simulator process points at Pi8891. This is actual default configuration readback, not a claim of native/Pi microphone playback quality. Web was visibly opened for owner testing. [Activation QA](../../output/qa/2026-11-09-original-a-three-surfaces/verification.md).

A1 was rejected as older, A2 remained insufficiently young, and A3/Light used the last authorized attempt for a new adult18voice. A3 finalized8seconds and full fixed text but is only an audition. The USD0.05 refinement scope is exhausted/CLOSED at conservative USD0.0300833, including the earlier unknown reservation. No paid attempts remain. Source232b065 and existing voice/tool authority are unchanged; prior defaults/settings are privately saved.

## 9 November sweet Taiwan-Mandarin auditions

The owner rejected the GPT-SoVITS public-reference sound and requested a sweet, soft, cute/youthful feminine Taiwan-Mandarin delivery. A fresh explicit USD0.10 / two-session /40-second authorization produced two original young-adult voices: Alice · Taiwan Sweet and Alice · Taiwan Soft. Both rendered the same short text, confirmed the requested distinct voice IDs and returned final usage:9seconds and11seconds. Conservative accounting USD0.0183333; this ledger is closed and all older ledgers remain closed. No microphone, delegated model, business tool or production-setting change was involved. Creation metadata/audio/voice IDs stay private.

The owner retained A as promising but too mature, then explicitly approved a single USD0.03 /20-second younger-delivery audition using the same saved A voice. A1 returned the same requested voice and complete text,9providerseconds, conservative USD0.00825; its separate ledger is closed. The refinement uses a clear, light young-adult college-freshman delivery. Original A is preserved, A1 was rejected as older; the dated A2/A3 comparison and closed authorization are in the voice brief, and the subsequent original-A activation is recorded above. These are Taiwan-Mandarin direction samples, not a naturalness, English/Cantonese or physical-playback pass. Follow the [current voice brief](../../planning/2026-11-09/alice-sweet-taiwan-voice.md) and [actual QA](../../output/qa/2026-11-09-sweet-taiwan-audition/verification.md); do not continue paid iteration from the closed authorization.

## 9 November earlier GPT-SoVITS technical trial

The owner selected reference-based customization and then GPT-SoVITS testing. The [isolated CPU trial](sovits-evaluation.md) generated six technical samples and measured streaming PCM receipt, but did not replace the Live voice route. The owner subsequently rejected those samples' sound. Cantonese pronunciation/numeric accuracy and interruption/latency stability remain unresolved. Local synthesis/ASR used no hosted-model generation; its technical evidence does not become voice approval. A preferred authorized reference would be needed if that route is revisited.

## 8 November evening: verified voice selection and review delivery

A fresh owner-approved USD1 round is closed at conservativeUSD0.346456, with all five sessions finalized. Original, Gleam and the new Alice · Bright samples each returned actual Mandarin/English/Cantonese text and audio; provider echoes matched the requested voice. Bright is selected for the normal Mac runtime and its real sample is cached. This supersedes the earlier lack of a successful audition for the original voice; the earlier failed ledger remains closed and separate.

The successful full-browser run used the then-current29-tool catalog, three delegated responses and49providerseconds. First audible output after three inputs was about1.488s/1.633s/1.254s; this includes acknowledgments, not first useful task-answer latency. The later OAuth/read integration extends the catalog to30tools and has local protocol coverage, not another paid full-browser run. Naturalness and accent quality remain subjective; no human acoustic acceptance is claimed.

Sustained120ms input onset avoids treating every energy flicker as a new utterance. Playback retains80ms initial/120ms recovery lead and a bounded30second queue, with rebuffer diagnostics. A delivered proposal emits `turn_review` and clears the response deadline without pretending that speech played; the first browser run exposed that timeout and remains recorded as failed. Requested/provider-confirmed voice and settings version are retained as private diagnostics. A returned mismatching voice fails closed. [Current QA](../../output/qa/2026-11-08-caption-mail-voice/verification.md).

## 8 November: transcript groups, voice preferences and slow startup

`live_captions.py` groups display fragments from validated `start_ms`/`end_ms` on the provider session timeline; it does not call a gap “provider-final” or use playback completion as conversation history. `conversationTranscript.ts` updates stable speaker messages and selects only the newest reply on the compact home. Accepted Live text enters the existing bounded conversation buffer after the current grounding gate. Late older fragments cannot replace the latest reply. The provider supplies no completed-turn marker; the 700 ms input-gap/assistant-response display rule remains a presentation heuristic, not identity or action authority.

`voice_settings.py` stores owner-selected Live voice and delivery wording in two additive private SQLite tables. The owner/version/idempotence boundary uses the existing operation service. Changes during an active session are refused; choices apply on the next explicit/wake-triggered session. Custom voice IDs are allowlisted from owner registration, transmitted as `{id: ...}`, and never used as file paths. Cached previews use a hashed local filename, owner authentication and size/symlink checks. No preview is generated automatically. Full runtime backups include these tables; portable personal-history exports deliberately exclude project-bound provider resources.

Official [custom voice documentation](https://developers.openai.com/api/docs/guides/custom-voices) supports free prompt-to-voice creation for GPT Live. One original light/warm adult feminine voice was created for Alice with natural Mandarin, English and colloquial Hong Kong Cantonese as the design goal. Its metadata was accepted by `session.started`, but the first USD0.25-capped audition produced no speech and no final usage receipt. USD0.249 remains conservatively reserved in the now-closed ledger; it is not confirmed spend. A saved voice resource is not a successful naturalness audition. Realtime and Qwen are unchanged and do not receive this Live-only prompt voice.

That trial exposed silent warmup filling the old five-second pre-ready speech buffer, and a client disconnect ending receipt collection. Silent startup now retains only half a second of preroll while the separate ten-second connection deadline applies; voiced pre-ready audio retains the original five-second safety bound. `voice_shutdown.py` drains final Live/backend receipts with one socket reader even after the browser disconnects. Missing receipts still remain unknown. A 6.5-second delayed-start offline browser replay and disconnect/finalization tests pass. No additional paid generation followed the closed audition ledger. [Actual scope and results](../../output/qa/2026-11-08-dialogue-voice/verification.md).

Historical baseline: 2 November 2026, Asia/Hong_Kong. Owner requested OpenAI integration and selected calling Alice to wake. This replaces the earlier Qwen-only manual-preview choice for the current software session; Qwen, Gemini and other candidates remain available for comparison.

## Historical interaction · 7 November

The primary Web chat retains Alice, shared tasks, memories, permissions and action cards. Enable **Say Alice to wake** once and allow the microphone. While waiting, PCM goes only to the connected desk's local keyword detector. On this Mac preview both browser and detector are on the same machine. Calling Alice or its Mandarin pronunciation wakes the normal voice client; only then does it request an OpenAI session.

On the everyday Mac Web home, switching to another open Chrome tab keeps the opted-in microphone session running. The avatar renderer pauses and visual sharing stops when Alice's tab becomes hidden. On return, the workspace reads current owner state without opening a new audio session just because polling paused in the background. Browser or OS suspension still controls when the page can run. [Chrome page lifecycle](https://developer.chrome.com/docs/web-platform/page-lifecycle-api).

The call accepts successive spoken turns without another button. After 60 seconds of genuine inactivity, the desk ends the Live session and local listening resumes. The overall session bound remains 600 seconds. Provider errors stop automatic listening. A brief loss of the local keyword socket has its own recovery described above. Turning off the switch, changing identity, leaving the relevant view or closing the page releases the appropriate capture/socket resources. Returning from a temporarily suspended view can resume an enabled local listener; page reload restores a saved owner/origin-scoped opt-in only when the browser reports microphone permission already granted. Unsupported or ungranted permission leaves it off without prompting. This is not an OS-login/background daemon or a claim of native-phone background operation.

Typing a submitted message pauses local waiting without deleting the standing wake choice. With Live selected, typed input uses the existing Responses text path; Live is voice-only in this implementation. Long-idle client context is cleared before reuse so a new wake does not depend on an expired30-minute server context. Provider changes end the old connection and clear its resume handle without rewriting visible messages or unsent input.


## 7 November complete-catalog startup repair

The owner's normal wake attempts exposed a defect the restricted query smoke trial did not cover: schema flattening removed business title properties. The complete27-tool startup now preserves property names and passes an actual OpenAI preflight (old payload400, repaired payload200). The current shared Microphone selector applies the same exact input to preview, wake and voice; the normal Mac Web origin now selects its built-in microphone rather than an implicit system default.

A separate complete-app browser evaluation used real native capture permission/lifecycle and synthetic transmitted speech, the full production tool catalog, actual Live/Responses, calendar lookup and browser playback acknowledgement. Three sessions finalized and returned to local waiting; the final answered Alice identity and two fictional meeting times correctly. USD0.1864995conservative accounting, USD0.50repair ledger closed. Useful post-input playback6.393seconds remains above the approximate5second target. The prior USD1trial below used a restricted tool list; its scope does not substitute for this full-catalog check. [Repair QA](../../output/qa/2026-11-07-alice-wake-repair/verification.md).

Provider rejection records bounded error identifiers and phase, without raw error messages or private input. The UI distinguishes configuration rejection from microphone permission and clears a previous failure when a new deliberate attempt starts. Errors still stop paid retries.

## 7 November Live implementation

The owner selected GPT Live as the primary voice route and retained Realtime as a comparison option. `openai_live.py` adapts native Live sessions and Responses delegation to the existing VoiceService/ToolDispatcher. Speech uses gpt-live-1; delegated business reasoning and independent text/browser requests use gpt-6.1-sol. `configure_openai.py --voice-provider openai_realtime` explicitly selects the retained comparison route. There is no silent provider fallback, new business queue or frontend credential.

Alice identity is included both in the speech instructions and in the invariant shared persona rules, including previously saved custom personas. Calling Alice starts a short greeting and accepts successive spoken turns. Local keyword listening and cloud voice share one locked slot. Same-owner session renewal rearms local listening; it does not automatically reopen paid voice after a failure.

Live backend completion is not spoken-output completion. Quiet caption grouping is explicitly a local display boundary; user transcript fragments remain unfinalized in the voice ledger. Shutdown requests session.close and drains the final usage receipt. Cumulative duration replaces earlier snapshots, backend receipts are deduplicated, and incomplete receipts stay marked unconfirmed. Thirty-second inactivity and the existing 600-second overall limit apply; a maximum of twelve delegated backend responses bounds a session. These limits are not an account-wide dollar cap.

No image or typed command is sent through this Live adapter. The shared camera panel still supports local preview; explicit cloud frame sharing remains available with a compatible selected provider such as Realtime. Existing owner authority, tool versions, confirmation, cancellation and result checks remain in the business services.

The fresh owner-approved USD1 /45-second synthetic trial is closed: local Hey Alice detection, correct Alice identity, a real calendar_query over two fictional meetings at10:30/14:00, returned audio, no calendar writes and released session slot. Provider duration20seconds; two delegated requests with5830input/133output tokens. Conservative accounting USD0.0518613333, not an invoice. The trial was manually stopped after the complete answer; idle closure was checked separately with offline protocol tests. Human microphone/speaker/AEC quality and a controlled Live-versus-Realtime comparison remain open. [Full QA](../../output/qa/2026-11-07-alice-home-wake/verification.md).

Current Mac uses Web5190/API8831, the approved private key reference, verified pinned wake models and the shared [Alice home](alice-home.md). Pi readiness/activation is recorded separately in that QA. Earlier runtime/default statements below are dated historical evidence, not instructions to restore those settings.

## Responsibilities

- `voice_protocols.py` holds the shared response/cancel/grouped-tool lifecycle and existing Qwen/Gemini formats. `openai_voice.py` adds the OpenAI GA format, event aliases and streaming16-to24k resampling. Existing browser/local-worker16k input and24k playback contracts remain intact.
- `VoiceService` retains authenticated tickets, session/task context, tool dispatch, independent authority, response grounding, cancellation and usage records. OpenAI uses the same business services; no second task/approval/queue system exists. Application-owned cancellation avoids double-cancelling through automatic server VAD.
- `WakeListening` owns only a short-lived owner/session/origin-checked local PCM channel and one detector slot. It cannot call a provider or execute business tools. Its tokens expire, are single-use, and audio rate/size are bounded.
- `WakeAudio` owns browser capture/local transport; `useAliceWake` coordinates local waiting and the existing cloud conversation. Local microphone state is not labelled microphone-off while the listener is armed.
- The pinned existing sherpa-onnx bilingual model uses fixed Alice phone sequences and a short silence prefill. Model files remain ignored runtime assets; raw audio is neither logged nor saved by this channel. Keyword-only activation can still misfire on similar words or background speech containing the name; human/noise/AEC validation remains open.

## 2 November Mac preview configuration (historical)

Vite5191 proxies API8861 with synthetic `work-ui-01` data. API uses this worktree's frozen `.venv` with the existing audio extra. Explicit settings are `DESK_VOICE_PROVIDER=openai_realtime`, `DESK_VOICE_MODEL=gpt-realtime-2.1`, voice `marin`, `DESK_WAKE_ENABLED=1`, and an absolute DESK_WAKE_MODEL_DIR pointing to the verified ignored model cache. DESK_OPENAI_CREDENTIAL_FILE points to the previously confirmed private FYP env file. Explicit project-file selection takes precedence over a generic OPENAI_API_KEY; secrets stay backend-only and are not copied to this branch.

Standalone text/background providers, scheduler and computer execution remain off in this particular UI preview. Explicit realtime typed/voice requests still work through OpenAI. This is not a Pi deployment or unattended cross-application runtime. Keep the current service configuration when reopening the preview; do not silently revert to a providers-off environment.

## Evidence and model choice

The live smoke test uses synthetic Mandarin and an isolated real VoiceService/calendar fixture. Mini first exposed timezone-free tool arguments, then an output cap that truncated speech, then completed with an incorrect9:30->10:30 spoken time. Shared date descriptions, explicit owner-clock use, output allowance and factual instructions were improved. Full Realtime2.1 then returned3 meetings at9:30/14:00/16:00 correctly. The prompt also changed before the full-model check, so this is not a controlled ranking or an accuracy percentage. The current default preview uses the passing full configuration; Mini remains a lower-cost candidate requiring more evidence.

Local model inference, actual local WebSocket detection and browser waiting/stop checks are separate from the paid model result. No live human wake-to-speaker/AEC or long-running background success rate is claimed. [QA and failures](../../output/qa/2026-11-02-openai-alice-wake/verification.md).

## Costs and test authorization

Current [OpenAI pricing](https://developers.openai.com/api/docs/pricing) gives audio input/output per1M tokens of USD10/20 for Mini and32/64 for full2.1. The [cost guide](https://developers.openai.com/api/docs/guides/voice-latency-cost) describes10 input and20 output audio tokens/second, VAD filtering of empty audio, and no Realtime connection fee. New audio alone therefore costs approximately USD0.006/0.024 per input/output minute on Mini, or0.0192/0.0768 on full. History, text, tools and separate transcription add costs; caching is not guaranteed. These are not total-bill quotes.

For30 conversational minutes/day split evenly between human and assistant, new-audio estimates are Mini USD0.45/day or13.50/30days; full USD1.44/day or43.20/30days. GPT-Live1 is a different service, USD0.05 per active session minute including silence, plus backend work:8 connected hours/day would be USD24/day before backend costs. Local wake/idle closure also benefits Live; it is not inherently unsuitable for short, explicitly managed sessions.

This requested test round was limited to USD1 and is closed. Returned usage gives an uncached/ASR upper estimate0.1692086; conservative accounting is0.6499936 including an incomplete first-call receipt reservation. This is not a verified provider bill. [Budget receipt](../../output/qa/2026-11-02-openai-alice-wake/budget-summary.json). No more agent-paid checks follow from the closed round; ordinary owner-initiated use is separate. The earlier reported approximatelyUSD170 credit was not re-audited as a current balance.

The USD1 ceiling applies to this experiment controller, not to normal owner usage or an account-wide daily/monthly hard limit. No provider billing setting was changed.

## 4 November integration

This implementation is part of the unified PR74–77/main candidate. The described normal preview is the preserved Nov2 environment, not a newly deployed merged runtime. Local integration tests use a separate providers-off fixture. No new paid or human-media test is implied. [Merge QA](../../output/qa/2026-11-04-merge-74-77/verification.md).


## 6 November Pi integration (superseded default)

The earlier Pi checkpoint added shared Alice/conversation with automatic local entry
and retained Qwen Omni. The owner's later OpenAI-default instruction supersedes
that provider choice; the runtime status below is current. Read-only wake weights
load successfully using a temporary keyword file, and the frozen audio extra
includes numpy. Pi currently exposes no capture device. No new OpenAI/Qwen paid
trial or human wake accuracy result was produced. A standalone synthetic Alice
sample on Mac did not trigger and remains a recorded gap. See the [actual Pi QA](../../output/qa/2026-11-06-passwordless-device/verification.md).

## 6 November OpenAI default and browser release

At the 6 November checkpoint, Mac and Pi explicitly selected OpenAI Realtime2.1; independent text/Work and
browser computer calls use OpenAI Responses with GPT6.1Sol. Existing supplier
adapters remain available, but there is no silent fallback to Qwen. Keys are read
from approved owner-private files, and background model generation stays off.

Mac's free model catalog check succeeded and normal service configuration is
ready. Pi's provider returned `unsupported_country_region_territory`; this is
shown explicitly and generation is disabled there. A local Alice wake detector
being available does not overcome that provider refusal. No model-generation,
human wake or microphone trial was performed in this release. The new public
browser's real execution checks use scripted planning, including on Pi.
[Current source, deployment and QA](../../output/qa/2026-11-06-openai-agent-merge/verification.md).


## 7 November Pi VPS route

The owner subsequently directed Pi to use the existing owned VPS. That explicit
route now returns authenticated model-list200and Realtime session.created;
normal voice/text/computer configuration is ready and the old direct-path region
flag is cleared. See [transport and actual limits](openai-vps.md). No microphone,
audio input, response.create, generated answer or paid voice trial occurred.
