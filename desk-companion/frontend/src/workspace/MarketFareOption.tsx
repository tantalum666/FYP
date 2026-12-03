import type { Translate } from "../types";
import type { LiveCheckout, LiveLeg } from "./LiveFlightCheckout";

type Option = NonNullable<LiveCheckout["choices"]>[number];

function schedule(legs: LiveLeg[], t: Translate) {
  const first = legs[0]?.departs;
  const last = legs.at(-1)?.arrives;
  if (!first || !last) return "";
  const days = (Date.parse(last.slice(0,10) + "T00:00:00Z") - Date.parse(first.slice(0,10) + "T00:00:00Z")) / 86400000;
  let clock = first.slice(11,16) + "–" + last.slice(11,16);
  if (Number.isInteger(days) && days !== 0) {
    const offset = days > 0 ? "+" + days : String(days);
    clock += t(` (${offset}d)`, `（${offset} 天）`);
  }
  const stops = legs.length - 1;
  return clock + " · " + (stops ? t(`${stops} stop${stops === 1 ? "" : "s"}`, `中转 ${stops} 次`) : t("Nonstop", "直飞"));
}

export function MarketFareOption({ offer, price, t, disabled, select }: {
  offer: Option; price: string; t: Translate; disabled: boolean; select: () => void;
}) {
  const outward = offer.outbound;
  const inward = offer.inbound;
  const numbers = [...outward,...inward].map(leg => leg.flight).filter(Boolean);
  return <button type="button" className="secondary market-fare-option" disabled={disabled} onClick={select}>
    <span className="market-fare-heading">
      <b>{offer.number}. {outward[0]?.origin} → {outward.at(-1)?.destination}</b>
      <strong>{(offer.passenger_count ?? 1) > 1 && t(`Total for ${offer.passenger_count} · `, `${offer.passenger_count} 人合计 · `)}{price}</strong>
    </span>
    <span>{t("Outbound", "去程")} {schedule(outward,t)}</span>
    {inward.length > 0 && <span>{t("Return", "回程")} {schedule(inward,t)}</span>}
    <small>{offer.checked_bags != null && offer.checked_bag_kg != null &&
      <>{t("Checked", "托运")} {offer.checked_bags} × {offer.checked_bag_kg} kg · </>}{numbers.join(" / ")}</small>
  </button>;
}
