import { useState } from "react";
import type { Translate } from "../types";
import { formatCurrencyMinor } from "./commercePresentation";
import {
  cents,
  currencies,
  displayAmount,
  type OwnerRecord,
} from "./buyerRecord";

export function BuyerReport({
  record: r,
  busy,
  t,
  submit,
  cancel,
}: {
  record: OwnerRecord;
  busy: boolean;
  t: Translate;
  submit: (fields: Record<string, unknown>) => void;
  cancel: () => void;
}) {
  const before = r.report;
  const [currency, setCurrency] = useState(before?.currency ?? r.currency);
  const [value, setValue] = useState(
    before ? displayAmount(before.amount_minor, before.currency) : "",
  );
  const [units, setUnits] = useState(before?.units ?? r.selected.units);
  const [tail, setTail] = useState(before?.order_tail ?? "");
  const [refund, setRefund] = useState(
    before?.returned_minor
      ? displayAmount(before.returned_minor, before.currency)
      : "",
  );
  const [agree, setAgree] = useState(false);
  const [failed, setFailed] = useState(false);
  const amount = cents(value, currency);
  const returned =
    refund.trim() === "" || /^0(?:\.0{1,2})?$/.test(refund.trim())
      ? 0
      : cents(refund, currency);
  const badRefund = returned == null || returned > (amount ?? 0);
  const validTail = tail === "" || /^[0-9a-zA-Z]{4}$/.test(tail);
  const differs =
    units !== r.selected.units ||
    currency !== r.currency ||
    (amount != null &&
      r.selected.unit_minor != null &&
      amount !== r.selected.unit_minor * r.selected.units);
  const changed = !!before || r.status === "unpaid" || differs;
  const invalid = !amount || !validTail || badRefund || (changed && !agree);
  function reset() {
    setAgree(false);
    setFailed(false);
  }
  return (
    <form
      className="buyer-report"
      onSubmit={(e) => {
        e.preventDefault();
        if (invalid) {
          setFailed(true);
          return;
        }
        submit({
          action: "reported",
          currency,
          actual_minor: amount,
          returned_minor: returned,
          actual_units: units,
          order_tail: tail || null,
          accept_change: changed && agree,
        });
      }}
    >
      <h4>{t("Record the payment you made", "登记你在原站的付款")}</h4>
      <div className="buyer-amount">
        <label>
          {t("Currency", "币种")}
          <select
            disabled={busy}
            value={currency}
            onChange={(e) => {
              reset();
              setCurrency(e.target.value);
              setValue("");
              setRefund("");
            }}
          >
            {currencies.map((code) => (
              <option key={code}>{code}</option>
            ))}
          </select>
        </label>
        <label>
          {t("Total paid incl. shipping and tax", "实际支付总额（含税运）")}
          <input
            autoComplete="off"
            maxLength={10}
            inputMode="decimal"
            placeholder={
              currency === "VND" || currency === "JPY" ? "0" : "0.00"
            }
            disabled={busy}
            value={value}
            onChange={(e) => {
              reset();
              setValue(e.target.value);
            }}
          />
        </label>
      </div>
      <div className="buyer-amount">
        <label>
          {t("Quantity", "购买数量")}
          <select
            disabled={busy}
            value={units}
            onChange={(e) => {
              reset();
              setUnits(Number(e.target.value));
            }}
          >
            {Array.from({ length: 20 }, (_, i) => (
              <option key={i} value={i + 1}>
                {i + 1}
              </option>
            ))}
          </select>
        </label>
        <label>
          {t("Order ID · last 4 only (optional)", "订单号末 4 位（选填）")}
          <input
            value={tail}
            disabled={busy}
            autoComplete="off"
            placeholder={t("Order ID only", "不要填卡号")}
            onChange={(e) => {
              reset();
              setTail(e.target.value);
            }}
            maxLength={4}
            onPaste={(e) => {
              const s = e.clipboardData.getData("text").trim();
              if (s.length > 4) {
                e.preventDefault();
                setTail("");
                setFailed(true);
              }
            }}
          />
        </label>
      </div>
      {before && (
        <div className="buyer-amount">
          <label>
            {t("Refund received", "已到账退款")}
            <input
              disabled={busy}
              autoComplete="off"
              inputMode="decimal"
              maxLength={10}
              placeholder="0"
              value={refund}
              onChange={(e) => {
                reset();
                setRefund(e.target.value);
              }}
            />
          </label>
          <small>
            {t(
              "Enter the total already refunded in the same currency. This won't request a refund.",
              "仅记录同币种累计已到账退款，不会向商家申请退款。",
            )}
          </small>
        </div>
      )}
      {changed && (
        <label className="buyer-consent">
          <input
            type="checkbox"
            checked={agree}
            disabled={busy || amount == null}
            onChange={(e) => {
              setAgree(e.target.checked);
              setFailed(false);
            }}
          />
          <span>
            {differs
              ? t(
                  "The total or quantity changed. I checked the store receipt.",
                  "金额、币种或数量有变，我已与原站收据核对。",
                )
              : t(
                  "I checked the correction against my order.",
                  "我已核对原单，确认更正。",
                )}
          </span>
        </label>
      )}
      {failed && (
        <p role="alert">
          {!amount
            ? t(
                "Enter the final amount in this currency.",
                "请按所选币种填写实际支付金额。",
              )
            : badRefund
              ? t(
                  "Check the refund amount. It can't exceed the payment.",
                  "请核对退款金额，不能超过实付总额。",
                )
              : !validTail
                ? t(
                    "Enter just the last four letters or digits of the order ID.",
                    "订单号末 4 位只能填字母或数字。",
                  )
                : changed && !agree
                  ? t(
                      "Confirm the change against your receipt.",
                      "请先核对收据并勾选确认。",
                    )
                  : t(
                      "Only the last four characters are needed.",
                      "只需要订单号的末 4 位。",
                    )}
        </p>
      )}
      <p className="site-disclosure">
        {t(
          "Saved as your own record. No charge or merchant verification.",
          "仅保存为本人记录，不发起扣款，也不代表商家已核验。",
        )}
      </p>
      <div className="site-actions">
        <button disabled={busy} type="submit" className="primary">
          {t("Save payment", "保存付款记录")}
          {amount != null
            ? " · " + formatCurrencyMinor(amount, currency, t)
            : ""}
        </button>
        <button
          disabled={busy}
          type="button"
          className="text-button"
          onClick={cancel}
        >
          {t("Back", "返回")}
        </button>
      </div>
    </form>
  );
}
