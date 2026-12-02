# Group 2 · A minute to continue speaking

3 December 2026, Hong Kong. Self-reviewed the final application `410f073d` and preceding turn-handling and transport candidates `d6a1a06e` and `f9ee6622` on the normal Mac Web origin and original iPhone Simulator. The reported late-night session had authenticated to the provider and played four successive turns. In the fifth turn no tool had started and no reply audio had reached the desk. The browser sent its timeout message after approximately 9.6 seconds of server-side waiting.

## Why the conversation ended

The October workspace integration armed a browser timer after a presumed end of speech. Its ten-second expiry closed the entire audio engine. The November GPT-Live integration retained that code on a full-duplex connection. December’s sequential tool-result fix preserved the browser timer for plain voice. In a recreation, the old browser signaled a second period of speech before the first deadline, but closed the call less than five seconds after that second period ended. [October implementation](https://github.com/tantalum666/FYP/commit/71e4bd8a76533cb4a734dbf04e89f158432ed303) · [November Live integration](https://github.com/tantalum666/FYP/commit/461d1350867c513043c2f11624dee0a9c9c59669) · [Prior tool acceptance](../2026-12-02-voice-stability/verification.md).

## Current behavior

The owner selected a one-minute wait for everyday Live voice. The desk treats an acoustic pause as provisional while an utterance is unfinished. New speech reopens the same logical turn. The desk now owns the turn deadline and reports actual output/work admission to the browser. A normal answer plays as soon as it arrives. Fifty-five seconds of hesitation does not require a second wake word. Sustained silence returns the user to local listening after 60 seconds. If a transcribed thought remains unanswered at that boundary, the ongoing Live session can receive one turn-taking cue with a short allowance for its audio. Microphone energy without words cannot request that cue. An actual tool has its own execution limit and external actions retain their confirmation boundary.

| Browser scenario | Observed outcome |
| --- | --- |
| Former build, repeated hesitation | One call closed with a reply timeout before the speaker’s final clause. |
| Continue near the end of a minute | The speaker paused about 55 seconds and added more speech, then finished after the first minute had elapsed. The same call spoke a clarification. |
| Recognized, unfinished thought | A single cue was delivered after about 60 seconds and the same connection took the continuation. |
| No further recognized words | After 60.05 seconds from the acoustic end the silent session returned to local wake. No second cloud connection opened. |
| Interrupt an answer or run two reads | A genuine interruption produced a new turn; both calendar and task results were read and the last output played. |

The desktop replay used 1315 × 760. Narrow-screen idle recovery used 390 × 840. The frontend had 450 passing checks and the focused Python suite had 145. A simulated clock covered the 59.99 and 60.00 second boundaries. [Measured results](checks.json) · [Home after a continued utterance](continued-on-home.png). The model shown is Alice Chan (Uniform ver.) by edisonlee55 / yuna0x0, adapted by Group 2 under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/).

## Microphone arrival rate

A separate paid call reached GPT-Live successfully but later received the provider’s explicit input_audio_rate_limit_exceeded error. It had previously been displayed as a configuration rejection. A local rate-checking provider reproduced the failure when 800 ms of buffered microphone audio arrived in one burst. The final adapter sends PCM in recorded order at its sample rate, without accumulating send credits during a network stall. Stop and permission controls stay independent of the paced sender. Unsent audio is released on disconnect. The same burst test passed; the provider accepted the first 760 ms on schedule, after which the test client explicitly stopped. [OpenAI WebSocket audio guidance](https://developers.openai.com/api/docs/guides/voice-websockets?api=live).

An intermediate simulator compilation ran out of disk space. Only regenerable compiler caches were cleared and the subsequent frozen native build passed. A concurrent synthetic Web trial under storage pressure lost its recording and was inconclusive. A fresh, individually logged replay of the final bundle produced both the expected spoken answer and a persisted server receipt. The final idle replay measured 60.43 seconds from the last input boundary to local standby.

A subsequent real call identified a second transport edge. The paced adapter kept its send timing within one millisecond but exhausted its initial six-second backlog while upstream writes were slow. The paced queue in `e16b8242` preserves speech and coalesces adjacent frames into slightly larger, evenly paced packets during a delay. When falling behind, it elides only redundant near-silence after a 600 ms quiet prefix and retains the newest 120 ms leading into the next syllable. It continues to transmit ordinary silence when the connection is healthy. Buffered speech has a finite one-minute memory bound and is discarded on stop. In a delayed-provider reproduction, the former queue rejected input before the last spoken marker. The final provider received and answered that marker in about one second, in order, within one connection. A further final-bundle test returned to local standby about 60.97 seconds after the last acknowledged playback.

## Hearing a reply about the conversation

One extended real test reproduced the route and return date after a 55-second microphone pause, but the later question about the already-stated departure city was transcribed and produced no audible reply before the idle handover. The previous policy treated the word for itinerary as sufficient to block both the assistant caption and audio until the calendar had been queried. At the time this suppression did not have a separate counter.

A controlled provider emitted exactly the same genuine caption and audio for the same question to both builds. The previous build withheld both outputs. The corrected build delivered them. It evaluates the entire current utterance, distinguishes the source being requested, and retains genuine tool requirements once work begins. A late historical transcript fragment cannot reclassify current speech. In the converse test, a supposed meeting count was still withheld without a calendar read. A subsequent calendar-then-task request with real fixture reads delivered both results. New content-free counters distinguish suppressed output from a provider that sent none.

## Final everyday acceptance

At 01:48 Hong Kong time, the normal Chrome flow completed a 145.7-second conversation through the existing configured proxy. One synthesized wake word led to one microphone acquisition and one real GPT-Live 1.1 / A3 v9 connection. The speaker paused 55.44 seconds before continuing an unfinished itinerary. Alice spoke the matching origin, destination and return date. At 129.92 seconds, a separate follow-up asked for the origin from that same conversation and Alice spoke “香港”. All five playback receipts finished as played. No business tool was called. The provider finalized 142 voice seconds and the local admission meter added no outstanding reservation. The transport preserved the spoken segments and kept its peak queue to 1.16 seconds in this call.

The ordinary Mac service and the installed existing iPhone Simulator reported `410f073d`. The simulator’s native bridge read the configured voice service. The owner’s existing Chrome tab was refreshed with no active call or draft and displayed local wake standby. Acoustic and provider timing in this acceptance used a controlled input; the original failed interaction was diagnosed from its content-free receipt.

## Review scope

Read the project entry instructions, current product, handoff and relevant decisions, the previous voice acceptance, local wake and Live contracts and the Git history of the timer. Reviewed the installed provider adapter against OpenAI’s [Live conversation events and context updates](https://developers.openai.com/api/docs/guides/live-conversations). The frontend debugging and API troubleshooting workflows were used. Local Playwright exercised the ordinary Web app with controlled microphone input. The dedicated Browser plugin skill was absent. The frozen Web and native resources were checked for parity. The operator retained the normal account, store and native app data during the release. Technical receipts contain timing and outcomes; raw owner speech and private itineraries are excluded. The source product contract, voice guide, decisions, handoff and work log have been updated.
