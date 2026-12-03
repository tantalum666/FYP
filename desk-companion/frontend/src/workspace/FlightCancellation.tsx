import type { Translate } from "../types";
import { formatCurrencyMinor } from "./commercePresentation";

export type Cancellation = {
  stage: string;
  requested_at: string;
  airline_status?: string;
  card_refunded_minor?: number;
  net_minor?: number;
  final?: {
    airline_status: string;
    currency: string;
    refund_minor: number;
    penalty_minor: number;
    destination: string;
  };
};
export type CalendarCleanup = {
  directions: {
    direction: string;
    title: string;
    start_local: string;
    timezone: string;
  }[];
  kept: number;
  removed: number;
  token: string | null;
};
export function cancellationStage(stage: string | undefined, t: Translate) {
  switch (stage) {
    case "refunded":
      return t(
        "Tickets cancelled · original test card refunded",
        "客票已取消，原测试卡退款已核实",
      );
    case "no_cash_due":
      return t(
        "Tickets cancelled · no cash refund due",
        "客票已取消，供应商确认现金退款为零",
      );
    case "voucher":
      return t(
        "Tickets cancelled · airline travel credit",
        "客票已取消，供应商发放旅行抵用额",
      );
    case "awaiting_final_terms":
      return t(
        "Tickets cancelled · final refund amount pending",
        "客票已取消，最终退款金额待供应商确认",
      );
    case "settlement_to_verify":
      return t(
        "Tickets cancelled · refund destination needs checking",
        "客票已取消，退款去向待核实",
      );
    case "card_needs_attention":
      return t(
        "Tickets cancelled · card refund needs checking",
        "客票已取消，原卡退款待核实",
      );
    case "awaiting_card":
      return t(
        "Tickets cancelled · waiting for the original card refund",
        "客票已取消，等待原测试卡退款",
      );
    default:
      return t(
        "Cancellation requested · waiting for the airline",
        "已发出退票请求，等待航空公司确认",
      );
  }
}
export function cancellationDestination(
  value: string | undefined,
  t: Translate,
) {
  const names: Record<string, [string, string]> = {
    original_payment: ["Original payment method", "原支付方式"],
    agency_deposit: ["Agency deposit", "代理商余额"],
    bsp_settlement: ["Airline settlement", "航空结算"],
    voucher: ["Airline travel credit", "航空旅行抵用额"],
    manual: ["Manual settlement", "人工处理"],
  };
  return t(...(names[value ?? ""] ?? ["Awaiting confirmation", "待核实"]));
}
export function FlightCancellation({
  value,
  t,
  charge,
  currency,
  count,
  check,
  busy,
  error,
  calendar,
  removeCalendar,
}: {
  value: Cancellation;
  t: Translate;
  charge?: number;
  currency: string;
  count: number;
  check: () => void;
  busy: boolean;
  error: string;
  calendar?: CalendarCleanup;
  removeCalendar: (token: string) => void;
}) {
  const final = value.final;
  return (
    <section
      className="commerce-order issued-test-ticket flight-cancellation"
      aria-label={t("Test flight cancellation", "测试机票退票进度")}
    >
      <header>
        <b>{t("Nuitée Air · Test booking", "Nuitée Air · 测试预订")}</b>
      </header>
      <h4>{cancellationStage(value.stage, t)}</h4>
      <p>
        {t(
          `All ${count} ticket(s) in this booking`,
          `本单全部 ${count} 张测试客票`,
        )}
      </p>
      <dl>
        {charge != null && (
          <div>
            <dt>{t("Original card charge", "原卡实扣")}</dt>
            <dd>{formatCurrencyMinor(charge, currency, t)}</dd>
          </div>
        )}
        {final && (
          <>
            <div>
              <dt>{t("Airline’s final refund", "供应商最终可退")}</dt>
              <dd>
                {formatCurrencyMinor(final.refund_minor, final.currency, t)}
              </dd>
            </div>
            <div>
              <dt>{t("Cancellation charge", "退票费")}</dt>
              <dd>
                {formatCurrencyMinor(final.penalty_minor, final.currency, t)}
              </dd>
            </div>
            <div>
              <dt>{t("Supplier refund destination", "供应商退款去向")}</dt>
              <dd>{cancellationDestination(final.destination, t)}</dd>
            </div>
          </>
        )}
        {value.card_refunded_minor != null && (
          <div>
            <dt>{t("Verified original-card refund", "原卡已退金额")}</dt>
            <dd>
              {formatCurrencyMinor(value.card_refunded_minor, currency, t)}
            </dd>
          </div>
        )}
        {value.net_minor != null && (
          <div>
            <dt>{t("Net paid", "净扣款")}</dt>
            <dd>{formatCurrencyMinor(value.net_minor, currency, t)}</dd>
          </div>
        )}
      </dl>
      <button
        type="button"
        className="secondary"
        disabled={busy}
        onClick={check}
      >
        {t("Check the original cancellation", "查回原退票进度")}
      </button>
      {calendar && (
        <section
          className="ticket-calendar"
          aria-label={t(
            "Calendar entries for this cancelled trip",
            "已取消行程的日历记录",
          )}
        >
          <strong>{t("Your saved itinerary", "已保存的航班日程")}</strong>
          {calendar.directions.map((d) => (
            <p key={d.direction}>
              {d.title} · {d.start_local.replace("T", " ")} {d.timezone}
            </p>
          ))}
          {calendar.kept > 0 && (
            <p>
              {t(
                `Kept ${calendar.kept} edited calendar entries.`,
                `已保留你修改过的 ${calendar.kept} 项日程。`,
              )}
            </p>
          )}
          {calendar.removed > 0 && (
            <p>
              {t(
                `${calendar.removed} entries have been removed.`,
                `已有 ${calendar.removed} 项原航班日程移出日历。`,
              )}
            </p>
          )}
          {calendar.token && (
            <button
              type="button"
              className="secondary"
              disabled={busy}
              onClick={() => calendar.token && removeCalendar(calendar.token)}
            >
              {t(
                `Remove ${calendar.directions.length} unchanged calendar entries`,
                `移除这 ${calendar.directions.length} 项未改动的航班日程`,
              )}
            </button>
          )}
        </section>
      )}
      {error && <p role="status">{error}</p>}
    </section>
  );
}
