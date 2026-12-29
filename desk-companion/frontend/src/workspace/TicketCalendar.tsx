import type { Translate } from "../types";
import { calendarFitLabel } from "./commercePresentation";

interface CalendarDirection {
  direction: "outbound" | "inbound";
  status?: "saved" | "removed";
  title?: string;
  ref?: string;
  start_local?: string;
  end_local?: string;
  timezone?: string;
  fit?: "clear" | "conflict" | "unknown";
}
export interface ItineraryCalendar {
  state: "preview" | "saved";
  directions: CalendarDirection[];
  expired?: boolean;
}

export function TicketCalendar({
  value,
  t,
  busy,
  preview,
  save,
  open,
}: {
  value?: ItineraryCalendar;
  t: Translate;
  busy: boolean;
  preview?: () => void;
  save?: () => void;
  open?: (ref: string, dateHint?: string) => void;
}) {
  if (!value && !preview) return null;
  if (!value)
    return (
      <button
        type="button"
        className="secondary"
        disabled={busy}
        onClick={preview}
      >
        {t("Add to calendar", "加入日历")}
      </button>
    );
  const review = value.state === "preview";
  return (
    <section
      className="ticket-calendar"
      aria-label={t("Calendar for this ticket", "这张票的航班日程")}
    >
      <strong>
        {review
          ? t("Review calendar times", "核对日历时间")
          : t("Calendar entries", "航班日程")}
      </strong>
      {value.directions.map((part) => (
        <div className="ticket-calendar-leg" key={part.direction}>
          <b>
            {part.direction === "outbound"
              ? t("Outbound", "去程")
              : t("Return", "回程")}
          </b>
          {part.status === "removed" ? (
            <span>{t("Removed from calendar", "已从日历移除")}</span>
          ) : (
            <>
              <span>
                {part.start_local?.slice(0, 16).replace("T", " ")} →{" "}
                {part.end_local?.slice(0, 16).replace("T", " ")} ·{" "}
                {part.timezone === "Asia/Hong_Kong" ? t("Hong Kong time", "香港时间") : part.timezone}
              </span>
              {part.fit && part.fit !== "clear" && (
                <span role="status">{calendarFitLabel(part.fit, t)}</span>
              )}
              {part.ref && open && (
                <button
                  className="text-button"
                  type="button"
                  onClick={() =>
                    open(part.ref!, part.start_local?.slice(0, 10))
                  }
                >
                  {part.direction === "outbound"
                    ? t("View outbound event", "查看去程日程")
                    : t("View return event", "查看回程日程")}
                </button>
              )}
            </>
          )}
        </div>
      ))}
      {review && save && preview &&
        (value.expired ? (
          <button
            type="button"
            className="secondary"
            disabled={busy}
            onClick={preview}
          >
            {t("Recheck calendar times", "重新核对日历时间")}
          </button>
        ) : (
          <button
            type="button"
            className="primary"
            disabled={busy}
            onClick={save}
          >
            {t(
              `Save ${value.directions.length} calendar event${value.directions.length === 1 ? "" : "s"}`,
              `确认保存 ${value.directions.length} 项航班日程`,
            )}
          </button>
        ))}
    </section>
  );
}
