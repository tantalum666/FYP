import { CheckCircle2, Plane, RotateCw } from "lucide-react";
import type { Translate } from "../types";
import type { LiveCheckout, LiveLeg } from "./LiveFlightCheckout";
import { formatCurrencyMinor } from "./commercePresentation";
import { TicketCalendar, type ItineraryCalendar } from "./TicketCalendar";
import { cancellationDestination } from "./FlightCancellation";

type Fare = NonNullable<LiveCheckout["choices"]>[number];

export function fareRule(value: string, t: Translate) {
  if (value === "Yes") return t("Permitted", "允许");
  if (value === "No") return t("Not permitted", "不允许");
  return value;
}

function Direction({ label, legs }: { label: string; legs: LiveLeg[] }) {
  if (!legs.length) return null;
  return <div className="ticket-direction">
    <span>{label}</span>
    <div>{legs.map((leg, index) =>
      <div className="ticket-segment" key={index}>
        <b>{leg.origin} → {leg.destination}</b> <span>{leg.flight}</span>
        <small>{leg.departs?.replace("T", " ")} → {leg.arrives?.replace("T", " ")}</small>
      </div>
    )}</div>
  </div>;
}

export function IssuedTestTicket({ fare, receipt, estimate, t, busy, check, quoteRefund, cancelTickets, error, calendar, previewCalendar, saveCalendar, onOpenCalendar }: {
  calendar?: ItineraryCalendar; previewCalendar: () => void; saveCalendar: () => void; onOpenCalendar?: (ref: string, dateHint?: string) => void;
  fare: Fare; receipt: NonNullable<LiveCheckout["receipt"]>; t: Translate;
  estimate?: LiveCheckout["refund_estimate"]; busy: boolean; check: () => void; quoteRefund: () => void; cancelTickets:()=>void; error: string;
}) {
  return <section className="commerce-order issued-test-ticket" aria-label={t("Nuitée test flight", "Nuitée 测试机票")}>
    <header>
      <div><Plane size={18} aria-hidden="true" /> Nuitée Air · {t("Test ticket", "测试客票")}</div>
      <strong><CheckCircle2 size={16} aria-hidden="true" /> {t("Ticket issued", "已出票")}</strong>
    </header>
    <Direction label={t("Outbound", "去程")} legs={fare.outbound} />
    <Direction label={t("Return", "回程")} legs={fare.inbound} />
    <small>{t("Airport local times", "起降均为机场当地时间")}</small>
    <dl>
      <div><dt>{t("Passenger", "旅客")}</dt><dd>{receipt.ticket_holders?.map(person => person.name).join(t(", ", "、")) ?? "John Doe"}</dd></div>
      <div><dt>{t("Checked baggage", "托运行李")}</dt><dd>{fare.checked_bags ?? 0} × {fare.checked_bag_kg ?? 0} kg</dd></div>
      <div><dt>{t("Booking reference", "订座编号")}</dt><dd>{receipt.pnr}</dd></div>
      <div><dt>{t("Test e-ticket", "测试电子客票号")}</dt><dd>{receipt.ticket_holders
        ? receipt.ticket_holders.map(person => <div key={person.ticket_number}>{person.name} · {person.ticket_number}</div>)
        : receipt.ticket_numbers?.join(", ")}</dd></div>
    </dl>
    <div className="ticket-payment"><div><b>{t("Verified charge", "已核实扣款")}</b><small>{t("Stripe test merchant", "Stripe 测试商户")} · Visa 4242</small></div>
      <strong>{formatCurrencyMinor(receipt.charged_minor!, receipt.currency ?? fare.currency)}</strong>
    </div>
    {receipt.supplier_settled_minor != null && <p>
      {t("Nuitée agency settlement after currency conversion", "Nuitée 换算后的商户结算金额")} · {formatCurrencyMinor(receipt.supplier_settled_minor, fare.currency)}
    </p>}
    <footer>
      <details><summary>{t("Fare conditions", "退改条款")}</summary>
        {fare.fare_conditions?.refundable && <p>{t("Refund", "退票")} · {fareRule(fare.fare_conditions.refundable, t)}</p>}
        {fare.fare_conditions?.changeable && <p>{t("Change", "改签")} · {fareRule(fare.fare_conditions.changeable, t)}</p>}
        <button type="button" className="secondary" disabled={busy} onClick={quoteRefund}>{t("Get refund estimate", "查询退票估价")}</button>
      </details>
      <button type="button" className="secondary" disabled={busy} onClick={check}><RotateCw size={14} aria-hidden="true" /> {t("Check original order", "查回原订单")}</button>
    </footer>
    <TicketCalendar value={calendar} t={t} busy={busy} preview={previewCalendar} save={saveCalendar} open={onOpenCalendar}/>
    {estimate && <section aria-label={t("Refund estimate", "退票试算")} className="ticket-estimate">
      <b>{estimate.expired ? t("Expired refund estimate", "已过期的退票试算") : t("Supplier’s refund estimate", "供应商退票试算")}</b>
      <p>{t("Potential refund", "预计可退")} · {estimate.refund_minor == null ? t("Not supplied", "待确认") : formatCurrencyMinor(estimate.refund_minor, estimate.currency)}</p>
      <p>{t("Estimated penalty", "预计退票费")} · {estimate.penalty_minor == null ? t("Not supplied", "待确认") : formatCurrencyMinor(estimate.penalty_minor, estimate.currency)}</p>
      <small>{t("Estimate valid until", "试算有效至")} {new Intl.DateTimeFormat(t("en-HK","zh-HK"), {
        dateStyle:"short", timeStyle:"short",timeZone:"Asia/Hong_Kong"}).format(new Date(estimate.expires))} HKT</small>
      {estimate.destination&&<p>{t("Expected refund destination","预计退款去向")} · {cancellationDestination(estimate.destination,t)}</p>}
      {!estimate.expired && estimate.refund_minor!=null && estimate.penalty_minor!=null && <>
        <p>{t("All tickets in this test booking will be cancelled. The final refund can be lower, including zero. A verified cash refund goes back to the original test Visa.",
          "继续将取消本单全部测试客票。最终可退金额可能更低，也可能为零。已核实的现金退款将退回原测试 Visa。")}</p>
        <button className="secondary" type="button" disabled={busy} onClick={cancelTickets}>
          {t("Confirm cancellation of all test tickets","确认取消本单全部测试客票")}
        </button>
      </>}
    </section>}
    {error && <p role="status">{error}</p>}
  </section>;
}
