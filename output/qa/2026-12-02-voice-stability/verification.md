# Group 2 · Wake recognition, continuous speech and sequential reads

2–3 December 2026, Hong Kong. Self-review of application revisions `b06ea649` and `22f6beaf` on top of [PR 198](https://github.com/tantalum666/FYP/pull/198). Entry under test was the ordinary Mac Web home on port 8831. Acceptance included a spoken follow-up in the same Live call, recovery after a deliberately silent provider and two successive read tools in one reply.

## Where the failures occurred

The preceding build could discard the name spoken while its local detector was starting. A microphone energy pulse during an answer could be treated as a new utterance. A provider-initiated reply could also inherit an acoustic timestamp from a different utterance. A cloud error disarmed local wake for the remainder of that page visit. In the compact Home layout the toolbar moved vertically when changing from standby to the call and when captions appeared. The replica measured 88 CSS pixels of toolbar movement and 20 pixels of movement for the preference row.

A later real interaction identified a further case. Both the calendar read and the subsequent task read succeeded. After sound for the first result had played, the browser suppressed another playback acknowledgement for the second result. Starting the new read cleared the server’s earlier progress, while the original ten-second timer continued to count from the start of the utterance. A two-read replay against the preceding release returned both tool results and reproduced the ten-second timeout.

## Behavior verified

| From the ordinary home | Observation |
| --- | --- |
| Speak once before the keyword detector is ready | The old bundle missed the call during a delayed startup. The corrected bundle recognized the same audio once and opened one cloud-protocol connection. Up to two seconds of preroll go only to the local detector. |
| Play two speech segments with three overlapping energy pulses | The old bundle recorded five turns. The revised flow played the two intended segments. A distinct, recognized interruption during a greeting still opened a new turn, including when the greeting caption arrived before its first audio packet. |
| Withhold a reply | The ten-second silence check fired. The page returned to local listening, and the next distinct keyword opened a new call. The cloud connection stayed closed between those two calls. |
| Change between waiting, talking, captions and recovery | On 1315 × 760 desktop and 390 × 840 narrow views, the toolbar, preference row, avatar canvas and document scroll position each moved zero CSS pixels in the measured runs. The browser kept the same document. [Fixture screenshot](home-voice.png). |
| Read the calendar and then the task list | Each returned result has its own playback acknowledgement. A rendered packet from a previous read cannot satisfy the next one. Verified read progress can update the waiting period within a total ceiling of 30 seconds. Silence, repeated delivery and unfinished writes retain their separate limits. |
| Real A3 conversation through the configured proxy | At 23:28, one synthetic “爱丽丝” on the normal Web home opened one real GPT-Live 1.1 / A3 v9 session. The subsequent Mandarin addition question produced the spoken answer five. Both replies were recorded as played. The second reply’s first sound was measured at 1.51 seconds. The local proxy’s active connection matched the actual server process and destination during this call. |

On 3 December at 00:00 Hong Kong time, a synthetic microphone on the normal Mac home called Alice once and requested the December 3 calendar and a search for a specific sample task. The real GPT-Live 1.1/A3 v9 session stayed open for both the greeting and the answer. Independent service records show successful calendar_query and task_query reads. The browser played the answer mentioning the requested sample task. The final audible tool round and the number of requested tool rounds were both two. A matching connection through the configured local proxy was observed on this precise run. The provider finalized 38 voice seconds. All business operations in the acceptance call were reads.

A separate attempt at 23:54 was refused locally before provider connection. The existing budget rule requires a 625-second reservation window within the same Hong Kong accounting day. The refusal added zero usage and is distinct from the reproduced ten-second reply timeout. Daily and monthly limits and routing settings were preserved.

The Home screenshot uses synthetic content and the Alice Chan (Uniform ver.) model by edisonlee55 / yuna0x0, adapted by Group 2 under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/).

## Wake coverage

The local model uses a running noise floor, a brief hold for syllable endings and the two common unstressed vowels of the English name. In the development set, 39 synthetic positive trials across three sound levels improved from 31 detections to 38. The 30 negative trials produced four false wakes before and three after. In a separate set of 14 phrases and voices replayed under three conditions, both versions detected 18 of 21 positive trials and neither triggered on the 21 negative trials. The harder fan condition still yielded some misses. These are test counts for specified inputs. They do not measure an individual user’s success rate. [Counts and layout measurements](checks.json).

## Review and release

Checked the daily and development project instructions, current product, handoff and decisions, the wake and voice responsibilities, the earlier voice release and the earlier compact layout measurements. Compared the installed keyword spotter and the application’s existing WebSocket adapter with the official [Live greeting and continuous-input semantics](https://developers.openai.com/api/docs/guides/live-conversations#greet-before-the-caller-speaks). The adapter keeps its configured model and voice. Local keyword detection has no cloud connection. Reviewed the owner’s referenced routing chat privately and verified the current route without changing network settings.

The frontend debugging and OpenAI API troubleshooting skills guided the checks. The dedicated Browser plugin skill was absent, so local Playwright exercised the ordinary UI with synthetic microphone input. Normal Chrome was checked separately. The release operator verified the frozen Web assets, native build, same-server connection and retained owner data. Project changes update the voice contract, UI behavior, product, decisions, handoff and work log. Private recordings, user content, proxy configuration and credentials are excluded from this evidence.
