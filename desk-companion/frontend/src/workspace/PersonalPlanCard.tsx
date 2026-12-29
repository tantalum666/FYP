import { useEffect, useRef, useState } from "react";
import {
  CalendarCheck,
  Check,
  ListChecks,
  RefreshCw,
  ChevronDown,
} from "lucide-react";
import { request, write } from "../api";
import { PlanMaterials } from "./PlanMaterials";
import type { Translate } from "../types";
import { formatCurrencyMinor } from "./commercePresentation";
import {
  clockLabel,
  issue,
  type Decide,
  type PersonalPlan,
  type PlanAction,
} from "./personalPlan";
import {
  ListQuotes,
  OriginalOrders,
  Preferences,
  TimeBlocks,
  TripStatus,
} from "./PlanDetails";
import "./personal-plan.css";
import { useSharedDesk } from "./SharedAccess";
import { useWorkspace } from "./WorkspaceContext";

type Props = {
  card: PersonalPlan;
  t: Translate;
  chat?: string;
  parent?: string;
  disabled: boolean;
  current: boolean;
  send: PlanAction;
  inspect: () => void;
  changed: (value: PersonalPlan) => void;
  expanded?: boolean;
  onRead?: (value: PersonalPlan) => void;
};
const path = (id: string) => "/assistant/plans/" + encodeURIComponent(id);

function Checklist({
  card,
  t,
  disabled,
  decide,
}: Pick<Props, "card" | "t" | "disabled"> & { decide: (d: Decide) => void }) {
  if (!card.steps?.length) return null;
  const saved = card.stage === "saved";
  const done = card.steps.filter((s) => s.done).length;
  const items = card.steps.map((s, i) => (
    <li key={i}>
      {saved ? (
        <label>
          <input
            type="checkbox"
            checked={s.done}
            disabled={disabled}
            onChange={(e) =>
              decide({
                action: "step",
                step: i + 1,
                done: e.currentTarget.checked,
              })
            }
          />
          <span>{s.title}</span>
        </label>
      ) : (
        s.title
      )}
    </li>
  ));
  const count = card.steps.length;
  return (
    <details
      className="agenda-steps"
      open={saved && card.kind !== "trip" && count < 5}
    >
      <summary>
        <ListChecks size={16} />
        {t("Checklist", "准备清单")} · {saved ? done + " / " : ""}
        {count}
        <ChevronDown size={15} />
      </summary>
      <ol>{items}</ol>
    </details>
  );
}

function PlanReview({
  card: source,
  t,
  chat,
  parent,
  disabled,
  current,
  send,
  inspect,
  changed,
  expanded = true,
  onRead,
}: Props) {
  const shared = useSharedDesk();
  const revision = useWorkspace().data?.tasks.revision;
  const readGeneration = useRef(0);
  const [refreshFailed, setRefreshFailed] = useState(false);
  const [retry, setRetry] = useState(0);
  const [card, setCard] = useState(source);
  const [pending, setPending] = useState("");
  const [error, setError] = useState("");
  const [calendar, setCalendar] = useState(!!source.calendar);
  const [watch, setWatch] = useState(!!source.watch && !source.starts_soon);
  const [extended, setExtended] = useState(false);
  const [reminders, setReminders] = useState(!!source.reminders);
  const [undo, setUndo] = useState(false);
  const [dismissed, setDismissed] = useState(false);
  const [expired, setExpired] = useState(false);
  const lock = useRef(false);
  const saved = card.stage === "saved";
  const ready = current && !pending && !disabled && !refreshFailed;
  const ongoing =
    saved && !["cancelled", "completed"].includes(card.status || "");
  const close = () => setUndo(false);
  const draft = card.stage === "draft";
  const reviewable = draft && ready && !expired && !!chat;
  const money = (n: number) => formatCurrencyMinor(n, "HKD", t);
  function act(action: Decide) {
    if (lock.current || !ready) return;
    readGeneration.current++;
    lock.current = true;
    inspect();
    close();
    setPending(action.action);
    setError("");
    const body = {
      task_id: parent ?? null,
      conversation_id: chat,
      version: card.version,
      ...action,
    };
    const url = path(card.id) + "/decision";
    const operation =
      action.action === "check"
        ? request<PersonalPlan>(url, {
            method: "POST",
            body: JSON.stringify(body),
          })
        : write<PersonalPlan>(url, body);
    void operation
      .then((res) => {
        setCard(res);
        changed(res);
      })
      .catch((e) => {
        setError(issue(e, t));
        if (saved) setRetry(n => n + 1);
      })
      .finally(() => {
        setPending("");
        lock.current = false;
      });
  }
  useEffect(() => {
    if (!current || !draft || !card.expires) return;
    const time = Date.parse(card.expires);
    const check = () => setExpired(time <= Date.now());
    check();
    const timer = window.setTimeout(check, Math.max(0, time - Date.now() + 30));
    document.addEventListener("visibilitychange", check);
    return () => {
      window.clearTimeout(timer);
      document.removeEventListener("visibilitychange", check);
    };
  }, [draft, card.expires, current]);
  useEffect(() => {
    if (!current || !ongoing || !expanded) return;
    const controller = new AbortController();
    const update = () => {
      if (document.hidden || lock.current) return;
      const generation = ++readGeneration.current;
      const query = parent ? "?task_id=" + encodeURIComponent(parent) : "";
      void request<PersonalPlan>(path(card.id) + query, {
        signal: controller.signal,
      })
        .then((next) => {
          if (lock.current || controller.signal.aborted || generation !== readGeneration.current) return;
          if (next.id !== card.id || next.stage !== "saved" || (next.version ?? 0) < (card.version ?? 0)) return;
          setCard(next);
          setRefreshFailed(false);
          onRead?.(next);
        })
        .catch(() => {
          if (!controller.signal.aborted && generation === readGeneration.current) setRefreshFailed(true);
        });
    };
    // Reuse the existing workspace revision. No timer or fetch per collapsed row.
    update();
    document.addEventListener("visibilitychange", update);
    return () => {
      controller.abort();
      document.removeEventListener("visibilitychange", update);
    };
  }, [current, ongoing, expanded, card.id, card.version, parent, revision, retry, onRead]);
  if (dismissed)
    return (
      <small>
        {t("Preview closed. Nothing changed.", "已收起预览，没有修改。")}
      </small>
    );
  if (card.stage === "preference_saved")
    return (
      <div className="agenda-success" role="status">
        <Check size={16} />
        {card.forgotten
          ? t("Preference removed", "偏好已删除")
          : t("Preference saved", "偏好已保存")}
        {card.body && " · " + card.body}
      </div>
    );
  if (saved && !ongoing)
    return (
      <div className="agenda-success" role="status">
        <Check size={16} />
        {card.status === "completed"
          ? t("Completed · ", "已完成 · ")
          : t("Schedule removed · ", "已撤回安排 · ")}
        {card.title}
      </div>
    );
  const showTime = !!card.events?.length;
  const canRefresh = !!card.steps?.length;
  const renew = card.can_renew && !!chat;
  return (
    <section
      className="agenda-plan"
      aria-label={card.title}
      data-quote-list="true"
      data-plan-stage={card.stage}
      onPointerDown={inspect}
      aria-busy={!!pending}
    >
      <div className="plan-detail-line agenda-heading">
        <strong>{card.title}</strong>
        {saved ? (
          <span className="agenda-ok">
            <Check size={15} />
            {t("Saved", "已保存")}
          </span>
        ) : (
          draft && (
            <small>
              {expired ? t("Expired", "已过期") : t("For review", "待确认")}
            </small>
          )
        )}
      </div>
      {card.due && card.kind !== "trip" && card.kind !== "meal" && (
        <div className="agenda-due">
          {(card.assumed_time
            ? t("Proposed deadline ", "暂定截止 ")
            : t("Due ", "截止 ")) + clockLabel(card.due, card.timezone)}
        </div>
      )}
      <TripStatus card={card} t={t} />
      {!!card.applied?.length && (
        <small>
          {t("Defaults applied", "已参考偏好")} · {card.applied.join(" · ")}
        </small>
      )}
      <TimeBlocks card={card} t={t} />
      <ListQuotes card={card} t={t} send={send} disabled={!ready || expired} />
      <OriginalOrders card={card} t={t} />
      <Preferences card={card} t={t} />
      {card.patterns?.map((pattern, index) => (
        <div className="agenda-pattern" key={pattern}>
          <small>
            {t(
              "Repeated in two or more approved plans. Not saved yet.",
              "至少两份已确认安排里都有这项选择，尚未记住。",
            )}
          </small>
          <span>{pattern}</span>
          <div className="agenda-actions">
            <button
              type="button"
              disabled={!ready}
              onClick={() =>
                send(
                  t("Review recurring preference ", "核对常用偏好 ") +
                    (index + 1),
                  { id: card.id, action: "habit", number: index + 1 },
                )
              }
            >
              {t("Review preference", "核对这项偏好")}
            </button>
          </div>
        </div>
      ))}
      {!!card.notes?.length && (
        <div className="agenda-notes">
          {card.notes.map((n, i) => (
            <small key={i}>{n}</small>
          ))}
        </div>
      )}
      <Checklist card={card} t={t} disabled={!ready} decide={act} />
      {!card.event_changed && (
        <PlanMaterials key={card.version ?? 0} card={card} t={t} />
      )}
      {card.event_changed && (
        <small className="agenda-alert">
          {t(
            "Some calendar entries were edited or removed.",
            "部分日程已修改或移除。",
          )}
        </small>
      )}
      {saved && !!card.next_check && (
        <small>
          {t("Next check-in ", "准备提醒 ") +
            clockLabel(card.next_check, card.timezone)}
        </small>
      )}
      {draft && current && !expired && canRefresh && (
        <div className="agenda-effects">
          {showTime && (
            <label>
              <input
                type="checkbox"
                disabled={!reviewable || card.keep_calendar}
                checked={calendar}
                onChange={(e) => setCalendar(e.currentTarget.checked)}
              />
              {shared ? t("Add to my Alice service calendar", "写入我的 Alice 服务日历") : t("Add to private desk calendar", "写入桌面私人日历")}
            </label>
          )}
          {(!!card.check_in || showTime) && card.reminders && (
            <label>
              <input
                type="checkbox"
                disabled={!reviewable}
                checked={reminders}
                onChange={(e) => setReminders(e.currentTarget.checked)}
              />
              {t("Remind me", "提醒我")}
              {card.check_in && (
                <span>{clockLabel(card.check_in, card.timezone)}</span>
              )}
              {calendar && card.events?.[0]?.reminder_minutes[0] && (
                <span>
                  {t(" + before events", " + 日程前 ")}{" "}
                  {card.events[0].reminder_minutes[0]} {t("min", "分钟")}
                </span>
              )}
            </label>
          )}
          {card.kind === "trip" && card.watch_until && (
            <div>
              <label>
                <input
                  type="checkbox"
                  disabled={!reviewable || !card.proactive || card.starts_soon}
                  checked={watch}
                  onChange={(e) => setWatch(e.currentTarget.checked)}
                />
                {t("Watch trip price and conflicts", "跟进机酒价格和日历冲突")}
              </label>
              {watch && !!card.extended_until && (
                <label>
                  <input
                    type="checkbox"
                    disabled={!reviewable}
                    checked={extended}
                    onChange={(e) => setExtended(e.currentTarget.checked)}
                  />
                  {t(
                    "Keep checking after session expiry for up to 7 days",
                    "登录自然到期后继续检查，最多 7 天",
                  )}
                </label>
              )}
              {watch && (
                <small>
                  {extended
                    ? t(
                        "Check the same trip and calendar every 3 hours until ",
                        "每 3 小时复查原航班、房型和日历，至 ",
                      )
                    : t(
                        "Check the same flights and room every 30 minutes until ",
                        "每 30 分钟复查原航班和房型，至 ",
                      )}
                  {clockLabel(
                    (extended && card.extended_until) || card.watch_until,
                    card.timezone,
                  )}
                  {t(
                    " or sign-out. Notify me on conflict, change or price drop to ",
                    "。主动退出登录或停止跟进即结束。冲突、条件变化或降至 ",
                  )}
                  {money(card.target_minor!)}
                  {t(".", " 时通知。")}
                </small>
              )}
              {card.starts_soon && (
                <small>
                  {t(
                    "Not enough time for another check before sign-out or departure.",
                    "距离登录失效或出发不足 30 分钟。",
                  )}
                </small>
              )}
            </div>
          )}
          {card.proactive === false && (
            <small className="agenda-alert">
              {t(
                "Proactive notifications are off.",
                "主动提醒已关闭，待办跟进暂不推送。",
              )}
            </small>
          )}
        </div>
      )}
      {current && draft && (
        <div className="agenda-actions">
          {!expired && (
            <>
              <button
                type="button"
                className="agenda-primary"
                disabled={!reviewable}
                onClick={() =>
                  act({
                    action: "save",
                    calendar,
                    watch,
                    reminders,
                    across_logins: watch && extended,
                  })
                }
              >
                {card.change
                  ? card.change.after
                    ? t("Save preference", "保存偏好")
                    : t("Confirm deletion", "确认删除")
                  : card.replacing
                    ? t("Confirm update", "确认更新安排")
                    : calendar
                      ? t("Save schedule & checklist", "保存日程和清单")
                      : watch
                        ? t("Save and monitor", "保存并跟进")
                        : t("Save checklist", "保存清单")}
              </button>
              <button
                type="button"
                disabled={!ready}
                onClick={() => setDismissed(true)}
              >
                {t("Not now", "暂不保存")}
              </button>
            </>
          )}
          {canRefresh && (
            <button
              type="button"
              className="agenda-light"
              disabled={!ready}
              onClick={() =>
                send(t("Refresh the plan", "重新核对安排"), {
                  id: card.id,
                  action: "refresh",
                })
              }
            >
              <RefreshCw size={14} />
              {card.kind === "shopping" || card.kind === "trip"
                ? t("Recheck", "重新核对")
                : t("Reschedule", "重新试排")}
            </button>
          )}
        </div>
      )}
      {current && saved && (
        <div className="agenda-actions">
          {(card.kind === "meal" || card.kind === "project") &&
            !card.event_changed && (
              <button
                type="button"
                disabled={!ready}
                onClick={() =>
                  send(
                    t("Recheck and reschedule ", "按现在的空档重新试排 · ") +
                      card.title,
                    { id: card.id, action: "reschedule" },
                  )
                }
              >
                <RefreshCw size={15} />
                {t("Reschedule", "重新试排")}
              </button>
            )}
          {["shopping", "trip"].includes(card.kind) && (
            <button
              type="button"
              className="agenda-primary"
              disabled={!ready}
              onClick={() =>
                send(
                  t("Recheck prices for ", "按原条件重新查价 · ") + card.title,
                  { id: card.id, action: "resume" },
                )
              }
            >
              {t("Recheck prices", "重新查价")}
            </button>
          )}
          {card.kind === "trip" &&
            ["changed", "conflict"].includes(card.observation?.state ?? "") && (
              <button
                type="button"
                disabled={!ready}
                onClick={() =>
                  send(
                    t("Compare alternatives for ", "查找备选方案 · ") +
                      card.title,
                    { id: card.id, action: "alternatives" },
                  )
                }
              >
                {t("Compare alternatives", "查看备选方案")}
              </button>
            )}
          {card.watching && (
            <>
              <button
                type="button"
                disabled={!ready}
                onClick={() => act({ action: "check" })}
              >
                {t("Check now", "立即检查")}
              </button>
              <button
                type="button"
                disabled={!ready}
                onClick={() => act({ action: "stop" })}
              >
                {t("Stop monitoring", "停止跟进")}
              </button>
            </>
          )}
          {renew && (
            <button
              type="button"
              disabled={!ready}
              onClick={() => act({ action: "renew" })}
            >
              {t("Monitor for this login", "本次登录期间继续跟进")}
            </button>
          )}
          <button
            type="button"
            disabled={!ready}
            onClick={() => act({ action: "complete" })}
          >
            <CalendarCheck size={15} />
            {t("Mark complete", "标为完成")}
          </button>
          {!undo ? (
            <button
              type="button"
              disabled={!ready || card.event_changed}
              className="agenda-light"
              onClick={() => setUndo(true)}
            >
              {t("Undo plan", "撤回安排")}
            </button>
          ) : (
            <div className="agenda-actions">
              <small>
                {t(
                  "Cancel this task and remove future entries only? Past and ongoing sessions and orders stay unchanged.",
                  "取消待办并移除未开始的日程？已开始的日程和订单都会保留。",
                )}
              </small>
              <button
                type="button"
                disabled={!ready}
                onClick={() => act({ action: "undo" })}
              >
                {t("Confirm removal", "确认撤回")}
              </button>
              <button type="button" disabled={!ready} onClick={close}>
                {t("Keep", "保留")}
              </button>
            </div>
          )}
        </div>
      )}
      {refreshFailed && (
        <div className="agenda-alert" role="alert">
          {t("Showing the last saved version. Check again before editing.", "这里是上一次保存的内容，请重新核对后再修改。")}
          <button type="button" onClick={() => setRetry(n => n + 1)}>
            {t("Check again", "重新核对")}
          </button>
        </div>
      )}
      {pending && (
        <small role="status">
          {pending === "check"
            ? t("Checking current prices…", "正在核对最新报价…")
            : t("Checking the result…", "正在核实结果…")}
        </small>
      )}
      {error && (
        <div className="agenda-alert" role="alert">
          {error}
        </div>
      )}
    </section>
  );
}

function SavedRow(props: Props & {index: number}) {
  const {card, index, t, inspect} = props;
  const [expanded, setExpanded] = useState(index === 0);
  const [lastRead, setLastRead] = useState(card);
  const item = (lastRead.version ?? 0) > (card.version ?? 0) ? lastRead : card;
  return (
    <details open={expanded} onToggle={e => {
      setExpanded(e.currentTarget.open);
      if (e.currentTarget.open && index > 0) inspect();
    }}>
      <summary>
        <span>{index + 1} · {item.title}</span>
        <small>
          {item.status === "completed" ? t("Done", "已完成")
            : item.status === "cancelled" ? t("Removed", "已撤回") : item.due?.slice(0, 10)}
        </small>
      </summary>
      <PlanReview {...props} expanded={expanded} onRead={setLastRead} />
    </details>
  );
}

export function PersonalPlanCard(props: Props) {
  const { card, t, current, inspect, send, disabled } = props;
  if (!current)
    return (
      <details className="agenda-earlier" onToggle={inspect}>
        <summary>
          {card.title} · {t("Earlier plan", "之前的安排")}
        </summary>
        <small>
          {t(
            "Ask for My plans to see current progress.",
            "说「我的安排」查看已保存的计划和进度。",
          )}
        </small>
      </details>
    );
  if (!card.plans) return <PlanReview key={card.id} {...props} />;
  return (
    <div className="agenda-list" data-quote-list="true">
      {card.plans.map((item, i) => (
        <SavedRow key={item.id} {...props} card={item} index={i} />
      ))}
      <div className="agenda-actions">
        <button
          type="button"
          disabled={disabled}
          onClick={() =>
            send(t("My preferences", "我的偏好"), {
              id: card.id,
              action: "preferences",
            })
          }
        >
          {t("My preferences", "我的偏好")}
        </button>
        <button
          type="button"
          disabled={disabled}
          onClick={() =>
            send(t("Verify my orders", "核实我的订单"), {
              id: card.id,
              action: "orders",
            })
          }
        >
          {t("Verify orders", "核实订单")}
        </button>
      </div>
    </div>
  );
}
