import type { Translate } from "../types";
import { ApiError } from "../api";

export type PlanControl = {
  id: string;
  action:
    | "trip"
    | "resume"
    | "refresh"
    | "item"
    | "list"
    | "preferences"
    | "orders"
    | "reschedule"
    | "habit"
    | "adjust"
    | "alternatives";
  number?: number;
};
export type ScheduleOptions = {
  id: string;
  expires: string;
  choices: { sessions: number; minutes: number }[];
};
export type Decide = {
  action: "save" | "stop" | "undo" | "check" | "renew" | "step" | "complete";
  watch?: boolean;
  across_logins?: boolean;
  calendar?: boolean;
  reminders?: boolean;
  step?: number;
  done?: boolean;
};
export type PlanAction = (words: string, control: PlanControl) => void;
type Product = {
  label: string;
  quantity: number;
  number?: number;
  product?: string;
  count?: number;
  status: "found" | "no_match" | "unavailable" | "retained";
  seller?: string;
  amount_minor?: number;
  lowest_minor?: number;
  reason?: "lowest" | "value" | "preferred";
  applied?: string[];
  rating?: { value: number; count: number };
};
type Order = {
  at: string;
  source: string;
  status: string;
  currency: string;
  verified_at?: string;
  charged_minor?: number;
  payment_basis?: "captured" | "intent_and_booking";
  held_minor?: number;
  refund_minor?: number;
};
export type PersonalPlan = {
  category?: string;
  replacing?: boolean;
  keep_calendar?: boolean;
  id: string;
  title: string;
  kind: string;
  stage: "draft" | "read" | "saved" | "preference_saved";
  timezone: string;
  expires?: string;
  version?: number;
  due?: string;
  assumed_time?: boolean;
  steps?: { title: string; done: boolean }[];
  events?: {
    id?: string;
    title: string;
    notes?: string;
    location?: string;
    start_local: string;
    end_local: string;
    busy: boolean;
    reminder_minutes: number[];
    timezone: string;
  }[];
  google?: "checked" | "not_connected";
  next_check?: string;
  check_in?: string;
  applied?: string[];
  notes?: string[];
  itinerary?: {
    legs: {
      from: string;
      to: string;
      depart: string;
      arrive: string;
      flight: string;
    }[];
    stay: string;
    checkin: string;
    checkout: string;
  };
  status?: string;
  paused?: boolean;
  next_step?: string;
  event_changed?: boolean;
  mode?: string;
  route?: string;
  target_minor?: number;
  air_minor?: number;
  stay_minor?: number;
  subtotal_minor?: number;
  initial_minor?: number;
  party?: number;
  bag?: number;
  nationality?: string;
  items?: Product[];
  orders?: Order[];
  budget_minor?: number;
  complete?: boolean;
  over?: boolean;
  watch?: boolean;
  watching?: boolean;
  watch_until?: string;
  extended_until?: string;
  across_logins?: boolean;
  watch_minutes?: number;
  can_renew?: boolean;
  starts_soon?: boolean;
  calendar?: boolean;
  reminders?: boolean;
  proactive?: boolean;
  checked?: string;
  next_price_check?: string;
  observation?: {
    state: string;
    total_minor?: number;
    stay_minor?: number;
    air_minor?: number;
  };
  change?: { before?: string; after?: string };
  preferences?: { category: string; body: string; conflict: boolean }[];
  patterns?: string[];
  forgotten?: boolean;
  body?: string;
  plans?: PersonalPlan[];
};

export function clockLabel(instant: string, zone: string) {
  if (!instant.endsWith("Z") && !instant.includes("+"))
    return instant.slice(5, 16).replace("T", " ");
  const parts = new Intl.DateTimeFormat("en-GB", {
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
    hourCycle: "h23",
    timeZone: zone,
  }).formatToParts(new Date(instant));
  const val = (type: string) => parts.find((p) => p.type === type)?.value;
  return (
    val("month") + "-" + val("day") + " " + val("hour") + ":" + val("minute")
  );
}

export function issue(e: unknown, t: Translate) {
  switch (e instanceof ApiError ? e.code : "") {
    case "PLAN_ALREADY_SAVED":
      return t(
        "Already saved. Reopen My plans for the current status.",
        "已经保存过了。请打开「我的安排」核对进度。",
      );
    case "CHECK_IN_IN_PAST":
      return t(
        "The reminder time has passed. Reschedule or turn off reminders.",
        "提醒时间已过，请重新试排或取消勾选提醒。",
      );
    case "PLAN_EVENT_CHANGED":
      return t(
        "A calendar entry changed. No entries were removed.",
        "有日程已被修改，没有移除任何日程。",
      );
    case "PLAN_CONFLICT":
      return t(
        "A new conflict blocked this plan. Nothing was added.",
        "日历有新冲突，没有新增任何日程或待办。",
      );
    case "PLAN_CALENDAR_UNVERIFIED":
      return t(
        "I couldn't recheck the calendar. No changes.",
        "日历复核失败，没有写入任何安排。",
      );
    case "PLAN_WATCH_SCOPE_CHANGED":
      return t(
        "Sign in and check your calendar connection and reminder settings.",
        "请核对登录、日历连接和主动提醒设置。",
      );
    case "PLAN_WATCH_LIMIT":
      return t(
        "Up to three trips can be checked at once.",
        "最多同时跟进三趟行程。",
      );
    case "PLAN_CHECKING":
      return t(
        "Already checking. Open My plans shortly.",
        "正在查询，稍后在「我的安排」里查看结果。",
      );
    case "VERSION_CONFLICT":
    case "PLAN_EXPIRED":
    case "CONVERSATION_SCOPE_CHANGED":
      return t(
        "This preview changed. Reopen My plans or ask for a new preview.",
        "预览已失效。请打开「我的安排」或重新试排。",
      );
    default:
      return t(
        "I couldn't confirm the result. Check My plans before retrying.",
        "还没核实结果，请先在「我的安排」里查看进度。",
      );
  }
}

export function stateLabel(code: string, t: Translate) {
  switch (code) {
    case "conflict":
      return t("Calendar conflict", "日历有新冲突");
    case "changed":
      return t("Original pair not found", "未找到相同机酒组合");
    case "unverified":
      return t("Check incomplete", "核实未完成");
    case "checked":
      return t("Prices checked", "已核对报价");
    case "lower":
      return t("Below target", "机酒降至目标价内");
    case "hotel_confirmed":
      return t("Confirmed, payment unverified", "已确认，付款待核实");
    case "shopify_test_paid":
    case "hotel_paid":
    case "paid":
      return t("Test payment verified", "已核实测试付款");
    case "shopify_test_pending":
      return t("Test payment pending", "测试付款待确认");
    case "ticketed_held":
    case "held":
    case "ticketed_authorization_only":
      return t("Authorization only", "仅获预授权");
    case "refunded":
      return t("Refund verified", "已核实退款");
    case "failed":
      return t("Failed", "未成功");
    case "ticketed_paid":
    case "ticketed":
      return t("Ticket issued", "已出票");
    case "paid_pending_ticket":
      return t("Paid, awaiting ticket", "已付款，待出票");
    case "booked":
      return t("Booked, ticket unverified", "已预订，出票待核实");
    default:
      return t("Review in Purchase history", "请在购买记录里核对");
  }
}
