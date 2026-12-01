# A3 live voice recovered on the ordinary Mac Web home

On 1 December 2026 at 21:26 Hong Kong time, the daily Mac Web application `6bbdbe11` completed a Mandarin voice turn with the real GPT-Live 1.1 service and the existing version 9 A3 custom voice. The test used the normal listening button on port 8831, a dedicated Chrome profile and a synthetic microphone input. The browser rendered the actual streamed audio through its normal Web Audio output.

| Check | Observation |
| --- | --- |
| Prior refusal | At 20:07 the same installed Web entry returned the provider’s region refusal before the voice session could start. |
| Access on the configured service connection | At 21:21 the existing FYP credential retrieved model `gpt-live-1.1` with HTTP 200. The app used the same running backend and the same versioned selection and service environment as the prior check. |
| Input and reply | The synthetic input was “请只用普通话重复这四个字：紫色雨伞。” The input caption contained the full phrase. The returned assistant caption was “紫色雨伞。” The ordinary transcript stored exactly one matching user turn and one matching Alice turn during the test. |
| Identity | The remote ready event named `gpt-live-1.1`. The provider’s returned voice matched the requested custom voice ID. The app selected A3 (Alice · Taiwan Light), voice settings version 9. |
| Audio | 15 packets, 36,000 mono PCM samples at 24 kHz and 1.50 seconds of non-silent output. The browser’s hardware-output clock marked first playback 1,409 ms after the detected input endpoint. The client reported all 15 packets with zero rebuffering. The server’s turn outcome was `played`. |
| Close and usage | The final provider receipt reported 8 voice seconds with finalization and backend receipt accounting complete. The local estimate rose by US$0.012239. Outstanding local reservations were zero after closing. The browser and the server recorded no error in this session. |

The session was accepted on Alice’s configured normal connection. The earlier refusal and later success establish a change in upstream access. The evidence does not establish which individual network or provider change caused it. No service restart, model replacement, key rotation, A3 edit or network reconfiguration was performed for this recovery. The trial exercised the normal browser capture and playback logic with known speech. It did not sample the owner’s room or measure sound pressure from the physical speakers.

Reviewed the project entry, current product/voice requirements, handoff and related decisions, the 21 November Live 1.1 acceptance, the 1 December refused-start evidence, the installed voice configuration, Live protocol, output clock and finalization/metering paths. The provider’s [Live WebSocket guide](https://developers.openai.com/api/docs/guides/voice-websockets?api=live) and [GPT-Live-1.1 model reference](https://developers.openai.com/api/docs/models/gpt-live-1.1) were checked. The output WAV and detailed private receipts remain with the operator. Code and deployment retain their existing revision.
