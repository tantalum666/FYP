import { DateTime } from "luxon";
import type { EventInput, Language, Occurrence, View } from "./types";

export const locale = (language: Language) =>
  language === "en" ? "en-GB" : "zh-CN";
export const inZone = (iso: string, zone: string) =>
  DateTime.fromISO(iso, { zone });
export const dayISO = (date: DateTime) => date.toISODate()!;
export function savedEventPosition(event: EventInput, displayZone: string) {
  if (event.all_day) return { date: event.start_local.slice(0, 10), hour: 8 };
  const start = DateTime.fromISO(event.start_local, {
    zone: event.timezone,
  }).setZone(displayZone);
  return { date: dayISO(start), hour: start.hour };
}
export function monthDays(anchor: DateTime) {
  const start = anchor.startOf("month").startOf("week");
  const end = anchor.endOf("month").endOf("week").plus({ milliseconds: 1 });
  const count = Math.round(end.diff(start, "days").days);
  return Array.from({ length: count }, (_, i) => start.plus({ days: i }));
}
export function viewRange(anchor: DateTime, view: View) {
  if (view === "month")
    return {
      start: anchor.startOf("month").startOf("week"),
      end: anchor.endOf("month").endOf("week").plus({ milliseconds: 1 }),
    };
  const start = anchor.startOf(view === "week" ? "week" : "day");
  return {
    start,
    end: start.plus(view === "week" ? { weeks: 1 } : { days: 1 }),
  };
}
export function occursOn(event: Occurrence, date: DateTime, zone: string) {
  return (
    inZone(event.start, zone) < date.plus({ days: 1 }).startOf("day") &&
    inZone(event.end, zone) > date.startOf("day")
  );
}
export function eventTime(event: Occurrence, zone: string, language: Language) {
  if (event.all_day) return language === "en" ? "All day" : "全天";
  return (
    inZone(event.start, zone).toFormat("HH:mm") +
    " – " +
    inZone(event.end, zone).toFormat("HH:mm")
  );
}

export function timeZoneName(zone: string, language: Language, at = Date.now()) {
  if (zone === "Asia/Hong_Kong") return language === "zh" ? "香港时间" : "Hong Kong time";
  try {
    return new Intl.DateTimeFormat(locale(language), { timeZone: zone, timeZoneName: "long" })
      .formatToParts(at).find((part) => part.type === "timeZoneName")?.value ?? zone;
  } catch {
    return zone;
  }
}

/** Always derive the label, calendar day and clock from the same zone. */
export function eventClock(event: Occurrence, zone: string, language: Language) {
  const start = inZone(event.start, zone).setLocale(locale(language));
  const end = inZone(event.end, zone).setLocale(locale(language));
  const spansDays = start.toISODate() !== end.toISODate();
  return {
    date: start.toLocaleString(DateTime.DATE_HUGE),
    zone: timeZoneName(zone, language, start.toMillis()),
    time: !event.all_day && spansDays
      ? `${start.toFormat("HH:mm")} – ${end.toLocaleString(DateTime.DATE_MED)} ${end.toFormat("HH:mm")}`
      : eventTime(event, zone, language),
  };
}
export function title(
  event: { title: string; redacted?: boolean },
  language: Language,
) {
  return event.redacted
    ? language === "en"
      ? "Private event"
      : "私人事项"
    : event.title;
}
