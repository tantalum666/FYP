export type Language = "en" | "zh";
export type Page =
  | "assistant"
  | "today"
  | "calendar"
  | "tasks"
  | "inbox"
  | "memory"
  | "persona"
  | "records"
  | "device";
export type View = "day" | "week" | "month";
export type Frequency = "none" | "daily" | "weekly" | "monthly" | "yearly";
export type EventColor = "lavender" | "blue" | "sage" | "peach";
export interface EventInput {
  title: string;
  start_local: string;
  end_local: string;
  timezone: string;
  all_day: boolean;
  calendar: "personal" | "study";
  color: EventColor;
  visibility: "private" | "displayable";
  busy: boolean;
  location: string;
  notes: string;
  recurrence: { frequency: Frequency; interval: number; until: string | null };
  reminder_minutes: number[];
}
export interface Occurrence extends EventInput {
  id: string;
  version: number;
  occurrence_key: string;
  start: string;
  end: string;
  completed: boolean;
  is_exception: boolean;
  conflicts: string[];
  redacted?: boolean;
  origin: "manual" | "sample";
  series_recurrence: EventInput["recurrence"];
}
export interface Settings {
  timezone: string;
  hide_private: boolean;
  version: number;
}
export interface Reminder {
  inbox_state?: "unread" | "read" | "cleared";
  visibility?: "private" | "displayable";
  id: string;
  title: string;
  redacted: boolean;
  status: string;
  due_at: string;
  snooze_until: string | null;
  version: number;
}
export interface CalendarDeadline {
  task_id: string; title: string; due_at: string; is_sample: boolean; visibility: "private" | "displayable";
}

export interface Snapshot {
  revision: number;
  server_time: string;
  settings: Settings;
  occurrences: Occurrence[];
  task_deadlines?: CalendarDeadline[];
  event_count: number;
  has_samples: boolean;
  reminders: Reminder[];
  device: Record<string, string>;
}
export interface RecordEntry {
  sequence: number;
  at: string;
  action: string;
  title: string | null;
  details: Record<string, unknown>;
}
export interface Session {
  principal?: { kind: string; id: string; name: string };
  local_preview?: boolean;
  username: string;
  settings: Settings;
}
export type Translate = (en: string, zh: string) => string;

export function editable(event: EventInput): EventInput {
  return {
    title: event.title,
    start_local: event.start_local.slice(0, 16),
    end_local: event.end_local.slice(0, 16),
    timezone: event.timezone,
    all_day: event.all_day,
    calendar: event.calendar,
    color: event.color,
    visibility: event.visibility,
    busy: event.busy,
    location: event.location,
    notes: event.notes,
    recurrence: { ...event.recurrence },
    reminder_minutes: [...event.reminder_minutes],
  };
}
