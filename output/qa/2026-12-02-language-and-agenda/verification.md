# Group 2 · Weather in natural conversation and one task across the workspace

2 December 2026, Hong Kong. The owner reported that rearranging a Chinese question could lose its meaning and that dated tasks disappeared from Calendar and the morning briefing. The first implementation was self-reviewed at `beecc8fb`. Real-provider acceptance found a separate false geographic match. The corrected application revision is `510f5e5a59577e2ae1bed1ecfb7092d2a48f93f2`.

## Evidence from the original desk

The open task list contained 53 labeled weekly examples. The breakfast task had a stored deadline of 3 December at 18:00 Hong Kong time. The calendar endpoint for 30 November–6 December returned zero event occurrences and had no task-deadline field. The 08:01 morning notice said there were zero calendar items and zero followed-up tasks. Calendar read only events, and the briefing excluded examples and tasks without automatic follow-up. On the previous build, three inverted single-location questions missed the direct route. Another included a comma in the proposed city name.

## Chinese requests and geographic identity

Weather subject, destination, start day and duration are extracted independently. The last completed weather exchange can supply an omitted place or date range when the owner changes one detail. The shortcut requires the matching operation in the same scoped, visible conversation. Its arguments stay in memory. Novel or compound language continues through the official Sessions and application Functions, with the original approval checks. [Sessions](https://developers.openai.com/api/docs/guides/agents-api/sessions) · [Functions](https://developers.openai.com/api/docs/guides/agents-api/tools/functions).

Eight ordinary messages were sent consecutively in the same isolated signed-in conversation with real public providers. Each ran one weather tool, returned the expected number of consecutive dates in the destination timezone, and included precipitation information.

| User wording | Verified destination | Forecast days |
| --- | --- | ---: |
| 天气怎么样，墨尔本明天？ | Melbourne, Australia | 1 |
| 未来七天，帮我查一下天气，首尔的。 | Seoul, South Korea | 7 |
| 那换成柏林呢？ | Berlin, Germany | 7 |
| 圣保罗呢？ | São Paulo, Brazil | 7 |
| 那明天呢？ | São Paulo, Brazil | 1 |
| 未来三天的天气，开普敦，帮我看看。 | Cape Town, South Africa | 3 |
| 会下雨吗，明天布宜诺斯艾利斯？ | Buenos Aires, Argentina | 1 |
| 天气，后天，加拿大的多伦多。 | Toronto, Canada | 1 |

The eight turns took 0.88–2.91 seconds in this sample. Two additional trials deliberately disabled both online geocoding and Open-Meteo forecasts while leaving the public MET Norway connection live. Munich and Wellington each returned three dates for their own coordinates. The secondary source supplies precipitation for the periods it covers. Ambiguous city names request clarification, and absent weather data is reported as unavailable. The offline GeoNames city archive contains 34,255 records, supplemented by the online resolver for smaller places and named sites. [Geocoding service](https://open-meteo.com/en/docs/geocoding-api) · [GeoNames source and license](https://www.geonames.org/export/) · [Weather data attribution](../../../desk-companion/THIRD_PARTY.md).

A separate paid GPT-6.2 Sol turn through the normal Mac conversation asked whether to leave an umbrella at the hotel for a walk in Lisbon the day after tomorrow. The model understood the sentence and requested weather, but the first provider search returned a neighborhood. That response was rejected as a city-level result. A frozen read of the final version observed an online match for Bairro Alto (GeoNames 6930127), verified the exact Chinese alias for Lisbon (2267057), and sent 38.73° N, 9.15° W to the forecast service. The city record is at 38.72509° N, 9.14980° W. Checks also covered Melbourne with an offered suburb, ambiguous homonyms, fixed sites and an unrecognized approximate place that must be confirmed before requesting a forecast. [Lisbon city record](https://www.geonames.org/2267057/lisbon.html).

The corrected normal GPT-6.2 Sol turn used one weather Function and answered in 19.19 seconds. It named Lisbon, gave 4 December in local time and reported the sourced 8–13°C range and peak hourly precipitation probability of 0%. The reference supplied directly to the city forecast gave the same date, range and probability.

## Task deadlines, calendar and notifications

The calendar supplies a read-only projection of visible, open task deadlines with their original IDs and timestamps in the same database snapshot as the events and revision. A task has no fabricated duration or reserved calendar time. Undated tasks count toward open work. Closing or rescheduling a task removes or moves its deadline on the next read. Private tasks are concealed from a paired display and from the owner when private mode is active.

The current-day morning receipt shows a live summary and a link to the next task. The original delivered text remains stored. Earlier briefings describe the scope they actually counted. A day with no deadlines can still show overdue and upcoming tasks. Sample membership comes from the creation receipt, and the example label remains visible. The calendar projection does not create events, enable follow-up or send notifications.

The original Mac rendered the same breakfast task under 3 December in day, week and month views. Each calendar click and the link from the morning brief opened the task details with the same ID confirmed by independent HTTP readback. On 2 December the current plan showed 53 open examples, one earlier overdue item, zero due that day and the next deadline at 18:00 on 3 December. Seven consecutive date-range reads on the final normal service recovered all 53 example task IDs and exact due times once, from 26 November 2026 to 25 November 2027. The existing 08:01 delivery and all disabled example timers were preserved. The iPhone 17 Pro Simulator (402 × 874) showed the date, title and 18:00 deadline, and tapping opened the original task. [Week view](calendar-week.png) · [Morning brief](morning-brief.png). Both screenshots use the isolated acceptance desk.

## Verification and release

The first focused backend selections passed 52 and 46 checks respectively, with overlapping coverage. The additional privacy check passed against an authenticated owner, a paired display and hidden context. After correcting geographic identity, 58 affected weather, named-site and conversation tests passed. The UI was built with TypeScript and Vite and the native Simulator application was built with Xcode. Chromium exercised the rendered entries and checked the detail API. The final change touched backend geocoding and tests. Binary comparison verified identical Web and native interface assets across both application revisions, excluding the intentionally updated build marker. The normal release operator verified the original profile, provider connections, chat data, native data and working composer on activation. The Pi and physical iPhone were outside this release.

Read the current AGENTS instructions, the 2 December product and handoff sections, relevant decisions, the prior weather and year-of-examples acceptance, focused UI and official Sessions guidance, and the source paths for calendar, task, notification, privacy, geocoding, forecast and conversation handling. The frontend debugging skill's dedicated Browser skill was absent from the catalog. Local Playwright was used for repeatable fixture and ordinary Mac checks. The report, product and focused guides, decision log, handoff and work log were updated. The private operator evidence keeps live account state and IDs outside Git.
