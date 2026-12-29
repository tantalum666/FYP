import {
  CalendarDays,
  ChevronLeft,
  ChevronRight,
  Plus,
} from "lucide-react";
import { dayISO, eventTime, locale, timeZoneName, title } from "../dates";
import type { EventInput, Language, Occurrence, Translate } from "../types";
import { useDraftState } from "../components/DraftGuard";
import { TaskDeadline, deadlinesOn } from "../components/TaskDeadline";
import { MonthGrid } from "../components/Calendar";
import { TaskPanel } from "../workspace/TaskPanel";
import type { usePhoneCalendar } from "./usePhoneCalendar";

export function PhonePlan({
  calendar,
  t,
  language,
  offline,
  planTab,
  onNew,
  onOpen, onTask,
  onPlan,
  onDiscuss,
  initialTaskId,
}: {
  calendar: ReturnType<typeof usePhoneCalendar>;
  t: Translate;
  language: Language;
  offline: boolean;
  planTab: "calendar" | "tasks";
  initialTaskId?: string;
  onNew: () => void;
  onOpen: (event: Occurrence) => void;
  onTask: (id:string) => void;
  onPlan: (event: EventInput) => void;
  onDiscuss: (id: string, title: string) => void;
}) {
  const guard = useDraftState();
  const changingBlocked = guard.dirty || guard.busy;
  const {
    date,
    setDate,
    month,
    setMonth,
    anchor,
    zone,
    todayKey,
    snapshot,
    daysEvents,
  } = calendar;
  const due = deadlinesOn(snapshot?.task_deadlines, dayISO(anchor), zone);
  return (
    <>
      {changingBlocked && (
        <p className="phone-plan-edit-status" role="status">
          {t(
            "Save or discard your current edit before changing sections.",
            "切换分类前，请先保存或放弃当前编辑。",
          )}
        </p>
      )}
      {planTab === "tasks" ? (
        <TaskPanel key={initialTaskId} initialTaskId={initialTaskId} t={t} zone={zone} onPlan={onPlan} onDiscuss={onDiscuss} />
      ) : (
        <>
          <div className="phone-plan-toolbar">
            <button
              className="text-button"
              onClick={() => {
                setDate(todayKey);
                setMonth(false);
              }}
            >
              {t("Today", "今天")}
            </button>
            <button className="text-button" onClick={() => setMonth(!month)}>
              {month ? t("Day list", "当天列表") : t("Month", "月历")}
            </button>
            <button className="primary" onClick={() => onNew()}>
              <Plus size={17} />
              {t("New", "新增")}
            </button>
          </div>
          <div className="phone-date-row">
            <button
              className="icon-button"
              aria-label={t("Previous date", "上一日期")}
              onClick={() =>
                setDate(
                  dayISO(anchor.minus(month ? { months: 1 } : { days: 1 })),
                )
              }
            >
              <ChevronLeft />
            </button>
            <label>
              <span>
                {anchor
                  .setLocale(locale(language))
                  .toFormat(language === "zh" ? "yyyy年M月d日" : "d MMMM yyyy")}
              </span>
              <input
                type="date"
                aria-label={t("Choose date", "选择日期")}
                value={date}
                onChange={(e) => {
                  if (e.target.value) setDate(e.target.value);
                }}
              />
            </label>
            <button
              className="icon-button"
              aria-label={t("Next date", "下一日期")}
              onClick={() =>
                setDate(
                  dayISO(anchor.plus(month ? { months: 1 } : { days: 1 })),
                )
              }
            >
              <ChevronRight />
            </button>
          </div>
          {month && snapshot && (
            <MonthGrid
              anchor={anchor}
              events={snapshot.occurrences}
              deadlines={snapshot.task_deadlines} onTask={onTask}
              zone={zone}
              language={language}
              onOpen={onOpen}
              onDay={(day) => {
                setDate(dayISO(day));
                setMonth(false);
              }}
              t={t}
            />
          )}
          <div className="phone-agenda">
            {due.map(item => <TaskDeadline key={item.task_id} item={item} zone={zone} t={t} onOpen={onTask} />)}
            {daysEvents === null ? (
              <p role="status">{t("Loading your day…", "正在读取当天安排…")}</p>
            ) : daysEvents.length || due.length ? (
              daysEvents.map((event) => (
                <button
                  key={event.id + event.occurrence_key}
                  onClick={() => onOpen(event)}
                  className={`phone-event ${event.completed ? "completed" : ""}`}
                >
                  <span>{eventTime(event, zone, language)}</span>
                  <strong>{title(event, language)}</strong>
                  <small>
                    {event.completed
                      ? t("Completed", "已完成")
                      : event.location ||
                        (event.calendar === "study"
                          ? t("Study", "学习")
                          : t("Personal", "个人"))}
                    {event.conflicts.length > 0 &&
                      t(" · Time conflict", " · 时间冲突")}
                  </small>
                  <ChevronRight size={18} />
                </button>
              ))
            ) : (
              <div className="phone-empty">
                <CalendarDays size={28} />
                <h3>{t("No events on this day", "当天没有日程")}</h3>
              </div>
            )}
          </div>
          <p className="phone-zone">
            {timeZoneName(zone, language, anchor.toMillis())}
            {offline ? t(" · May be out of date", " · 可能不是最新状态") : ""}
          </p>
        </>
      )}
    </>
  );
}
