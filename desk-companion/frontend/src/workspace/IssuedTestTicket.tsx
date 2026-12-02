import { CheckCircle2, Plane, RotateCw } from "lucide-react";
import type { Translate } from "../types";
import type { LiveCheckout, LiveLeg } from "./LiveFlightCheckout";
import { formatCurrencyMinor } from "./commercePresentation";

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

export function IssuedTestTicket({ fare, receipt, t, busy, check, error }: {
  fare: Fare; receipt: NonNullable<LiveCheckout["receipt"]>; t: Translate;
  busy: boolean; check: () => void; error: string;
}) {
  return <section className="commerce-order issued-test-ticket" aria-label={t("Nuitée test flight", "Nuitée 测试机票")}>
    <header>
      <div><Plane size={18} aria-hidden="true" /> Nuitée Air · {t("Test ticket", "测试客票")}</div>
      <strong><CheckCircle2 size={16} aria-hidden="true" /> {t("Ticket issued", "已出票")}</strong>
    </header>
    <Direction label={t("Outbound", "去程")} legs={fare.outbound} />
    <Direction label={t("Return", "回程")} legs={fare.inbound} />
    <dl>
      <div><dt>{t("Passenger", "旅客")}</dt><dd>John Doe</dd></div>
      <div><dt>{t("Checked baggage", "托运行李")}</dt><dd>{fare.checked_bags ?? 0} × {fare.checked_bag_kg ?? 0} kg</dd></div>
      <div><dt>{t("Booking reference", "订座编号")}</dt><dd>{receipt.pnr}</dd></div>
      <div><dt>{t("Test e-ticket", "测试电子客票号")}</dt><dd>{receipt.ticket_numbers?.join(", ")}</dd></div>
    </dl>
    <div className="ticket-payment"><div><b>{t("Verified charge", "已核实扣款")}</b><small>{t("FYP test merchant", "FYP 演示商户")} · Visa 4242</small></div>
      <strong>{formatCurrencyMinor(receipt.charged_minor!, receipt.currency ?? fare.currency)}</strong>
    </div>
    <footer>
      {fare.fare_conditions && <details><summary>{t("Fare conditions", "退改条款")}</summary>
        {fare.fare_conditions.refundable && <p>{t("Refund", "退票")} · {fareRule(fare.fare_conditions.refundable, t)}</p>}
        {fare.fare_conditions.changeable && <p>{t("Change", "改签")} · {fareRule(fare.fare_conditions.changeable, t)}</p>}
      </details>}
      <button type="button" className="secondary" disabled={busy} onClick={check}><RotateCw size={14} aria-hidden="true" /> {t("Check original order", "查回原订单")}</button>
    </footer>
    {error && <p role="status">{error}</p>}
  </section>;
}
