import { ArrowUpRight, CalendarDays, Clock3, Hourglass, Mail, RefreshCw } from "lucide-react";
import type { Translate } from "../types";
import { useCalendarLabel } from "./SharedAccess";
import "./day-focus.css";

type TaskRef = { id: string; title: string };
export type Focus = {
  google:
    "not_connected" | "reconnect" | "unavailable" | "not_checked" | "checked";
  timezone: string;
  as_of: string;
  revision: number;
  slot?: { start: string; end: string; minutes: number };
  primary?: TaskRef & {
    next_step: string;
    checklist_done?: boolean;
    due: string | null;
    overdue: boolean;
  };
  waiting?: TaskRef & { for: string };
  mail?: TaskRef;
  next_event?: { title: string; ongoing: boolean; time: string };
};

export function DayFocus({
  focus,
  summary,
  t,
  onOpenTask,
  refresh,
  disabled,
  revision,
}: {
  focus: Focus;
  summary: string;
  t: Translate;
  onOpenTask?: (id: string) => void;
  refresh: () => void;
  disabled: boolean;
  revision?: number;
}) {
  const { primary, waiting, slot, mail, next_event: next } = focus;
  const source = useCalendarLabel(t, focus.google);
  const changed = revision !== undefined && revision > focus.revision;
  const old = changed || Date.now() - Date.parse(focus.as_of) > 5 * 60 * 1000;
  const uncertain =
    focus.google === "unavailable" || focus.google === "reconnect";
  const labels = [
    primary && { ...primary, label: t("Open task", "查看待办") },
    waiting &&
      waiting.id !== mail?.id && {
        ...waiting,
        label: t("Follow up", "查看等待事项"),
      },
    mail && { ...mail, label: t("Read reply", "查看回复") },
  ];
  return (
    <section
      data-read-start
      className="day-focus"
      aria-label={t("Today's priorities", "今日重点")}
    >
      {old ? (
        <p>
          {changed
            ? t(
                "Your plans changed. Check again before starting.",
                "安排有变，重新核对后再开始。",
              )
            : t("This suggestion may be out of date.", "这份建议可能已过时。")}
        </p>
      ) : (
        <>
          {primary ? (
            <div className="day-focus-main">
              <strong>
                <span>{t("Start with", "建议先做")}</span> {primary.title}
              </strong>
              {primary.overdue ? (
                <span className="day-focus-alert">
                  {t("Overdue", "已逾期")}
                </span>
              ) : (
                primary.due && (
                  <span>
                    {primary.due} {t("deadline", "到期")}
                  </span>
                )
              )}
              {primary.next_step && <p>{primary.next_step}</p>}
              {primary.checklist_done && <p>{t(
                "Every step is checked. Review the task before marking it complete.",
                "清单已经全部勾选，可以核对后标记完成。",
              )}</p>}
            </div>
          ) : !waiting && !next && !mail ? (
            <p>{summary}</p>
          ) : null}
          {primary && slot && (
            <div className="day-focus-block">
              <Clock3 size={16} aria-hidden="true" />
              <strong>
                {slot.start}–{slot.end}
              </strong>
              <span>
                {t(
                  `${slot.minutes} min suggested`,
                  `建议用 ${slot.minutes} 分钟`,
                )}
              </span>
            </div>
          )}
          {primary && !primary.checklist_done && !slot && !uncertain && (
            <p>
              {t(
                "I couldn't find a clear time in this window.",
                "这段时间里没找到合适的空档。",
              )}
            </p>
          )}
          {next && (
            <p className="day-focus-row">
              <CalendarDays size={16} aria-hidden="true" />
              <span><b>{next.ongoing ? t("Now", "正在进行") : next.time}</b>{"  "}
                {next.title || t("Busy", "已有安排")}</span>
            </p>
          )}
          {waiting && waiting.id !== mail?.id && (
            <p className="day-focus-row">
              <Hourglass size={16} aria-hidden="true" />
              <span>{t("Waiting", "等待中")} · {waiting.title}
                {waiting.for && ` · ${waiting.for}`}</span>
            </p>
          )}
          {mail && (
            <p className="day-focus-row">
              <Mail size={16} aria-hidden="true" />
              <span>{t("New reply", "收到回复")} · {mail.title}</span>
            </p>
          )}
          <small>
            {source}
            {focus.google === "not_connected"
              ? t(" only", "（未连接 Google）")
              : ""}{" "}
            ·{" "}
            {focus.timezone === "Asia/Hong_Kong"
              ? t("Hong Kong time", "香港时间")
              : focus.timezone}
          </small>
        </>
      )}
      <div className="day-focus-links">
        {!old &&
          onOpenTask &&
          labels.map(
            (item) =>
              item && (
                <button
                  key={item.id + item.label}
                  className="text-button"
                  data-primary={item.id === primary?.id || undefined}
                  onClick={() => onOpenTask(item.id)}
                  disabled={disabled}
                >
                  {item.label}
                  <ArrowUpRight size={15} aria-hidden="true" />
                </button>
              ),
          )}
        <button className="text-button" onClick={refresh} disabled={disabled}>
          <RefreshCw size={14} aria-hidden="true" />
          {t("Check again", "重新核对")}
        </button>
      </div>
    </section>
  );
}
