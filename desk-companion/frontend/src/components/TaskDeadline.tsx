import { ListTodo } from "lucide-react";
import { inZone } from "../dates";
import type { CalendarDeadline, Translate } from "../types";

export function deadlinesOn(
  rows: CalendarDeadline[] = [],
  date: string,
  zone: string,
) {
  return rows.filter((row) => inZone(row.due_at, zone).toISODate() === date);
}

export function TaskDeadline({
  item,
  zone,
  t,
  onOpen,
}: {
  item: CalendarDeadline;
  zone: string;
  t: Translate;
  onOpen?: (id: string) => void;
}) {
  const time = inZone(item.due_at, zone).toFormat("HH:mm");
  const label = t("Task due", "待办截止") + " " + time + " · " + item.title;
  const title = item.is_sample
    ? item.title.replace(/^(?:【示例】|\[(?:sample|example)\])\s*/i, "")
    : item.title;
  const body = (
    <>
      <span className="deadline-title">{title || item.title}</span>
      <span className="deadline-meta">
        <ListTodo size={13} aria-hidden="true" />
        <time dateTime={item.due_at}>{time}</time>
        {item.is_sample && <small>{t("Example", "示例")}</small>}
      </span>
    </>
  );
  return onOpen ? (
    <button
      type="button"
      className="calendar-task-deadline"
      title={label}
      aria-label={label}
      onClick={() => onOpen(item.task_id)}
    >
      {body}
    </button>
  ) : (
    <span className="calendar-task-deadline" title={label} aria-label={label}>
      {body}
    </span>
  );
}
