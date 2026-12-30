import type { Translate } from "../types";
import type { Offer } from "./useSiteReview";

export const outcomes: Record<string, [string, string]> = {
  trial_checking: ["Test result unknown", "测试付款待核对"],
  trial_due: ["Awaiting test payment", "等待本人试付"],
  trial_expired: ["Test checkout expired", "试付已过期"],
  trial_paid: ["Test charge verified", "测试扣款已核实"],
  trial_refunded: ["Test refund verified", "测试退款已核实"],
  chosen: ["Ready for checkout", "待你结账"],
  at_store: ["Check your result", "待你确认结果"],
  unsure: ["Check the original first", "结果待核对"],
  reported: ["Paid · recorded by you", "本人记录已付"],
  unpaid: ["Not paid · recorded by you", "本人记录未付"],
  requesting: ["Request sent · check before retrying", "付款请求待核对"],
  payment_due: ["Waiting for your payment", "等待你付款"],
  provider_check: ["Verifying the original", "待核对原单"],
  placed: ["Order verified by Zinc", "Zinc 已核实订单"],
  provider_failed: ["Order did not complete", "订单未完成"],
};

export type Estimate = {
  items: number;
  tax: number;
  shipping: number;
  fee: number;
  total: number;
  hold: number;
  cap: number;
};
export type OwnerRecord = {
  id: string;
  version: number;
  item: string;
  url: string;
  currency: string;
  task_id: string | null;
  label: string;
  selected: Offer & { units: number; item_code: string; market: string };
  editable: boolean;
  can_take: boolean;
  can_quote: boolean;
  status: string;
  at: string;
  retain_until?: string;
  recovered?: boolean;
  updated_at?: string;
  report?: {
    amount_minor: number;
    returned_minor?: number;
    currency: string;
    units: number;
    order_tail?: string;
  };
  estimate?: Estimate;
  trial?: {
    amount: number;
    captured?: number;
    refunded?: number;
    reference?: string;
  };
  provider_result?: { total: number; order_tail: string; phase: string };
};
export function reference(r: OwnerRecord) {
  return {
    item: r.item,
    units: r.selected.units,
    task_id: r.task_id,
    version: r.version,
  };
}
export function historyState(record: OwnerRecord, t: Translate) {
  if (record.report?.returned_minor)
    return record.report.returned_minor === record.report.amount_minor
      ? t("Full refund · recorded by you", "本人记录全额退款")
      : t("Partial refund · recorded by you", "本人记录部分退款");
  return t(...(outcomes[record.status] ?? outcomes.unsure));
}
export const currencies = [
  "USD",
  "HKD",
  "SGD",
  "EUR",
  "GBP",
  "JPY",
  "CAD",
  "AUD",
  "TWD",
  "MYR",
  "THB",
  "PHP",
  "VND",
  "IDR",
];
export function cents(text: string, currency: string) {
  const whole = currency === "JPY" || currency === "VND";
  const v = text.normalize("NFKC").trim();
  if (!(whole ? /^\d{1,9}$/ : /^\d{1,7}(?:\.\d{1,2})?$/).test(v)) return null;
  const [units, fraction = ""] = v.split(".");
  const amount = whole
    ? Number(units)
    : Number(units) * 100 + Number(fraction.padEnd(2, "0"));
  return amount > 0 && amount <= 999999999 ? amount : null;
}
export function displayAmount(amount: number, currency: string) {
  return currency === "JPY" || currency === "VND"
    ? String(amount)
    : (amount / 100).toFixed(2);
}
export function storeUrl(row: OwnerRecord) {
  try {
    const u = new URL(row.url);
    const expected = row.selected.item_code.replace(".", "/");
    const host = {
      amazon: /^www\.amazon\.(com|co\.uk|co\.jp|ca|sg|com\.au|de)$/,
      ebay: /^www\.ebay\.(com|co\.uk|com\.hk|ca|com\.au|de)$/,
      shopee: /^shopee\.(sg|tw|com\.my|co\.th|ph|vn|co\.id)$/,
    }[row.selected.site ?? ""];
    const path = { amazon: "/dp/", ebay: "/itm/", shopee: "/product/" }[
      row.selected.site ?? ""
    ];
    if (
      u.protocol === "https:" &&
      !u.username &&
      !u.password &&
      !u.port &&
      !u.search &&
      !u.hash &&
      host?.test(u.hostname) &&
      u.pathname === path + expected
    )
      return u.href;
  } catch {
    /* no link for an unrecognised listing */
  }
  return undefined;
}
