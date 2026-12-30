import { useEffect, useRef, useState } from "react";
import {
  ArrowUpRight,
  CheckCircle2,
  RefreshCw,
  ShieldCheck,
} from "lucide-react";
import { ApiError, request } from "../api";
import { isNative } from "../native";
import type { Translate } from "../types";
import {
  historyState,
  reference,
  storeUrl,
  type OwnerRecord,
} from "./buyerRecord";
import { formatCurrencyMinor } from "./commercePresentation";
import { BuyerReport } from "./BuyerReport";
import { ZincReview, type Review } from "./ZincReview";
import "./owner-checkout.css";
import { StripeTrial } from "./StripeTrial";
import { KeepReceipt } from "./KeepReceipt";

type Result = { record: OwnerRecord; payment_url?: string };
const hosted = new Set([
  "requesting",
  "payment_due",
  "provider_check",
  "placed",
  "provider_failed",
]);
function reason(error: unknown, t: Translate) {
  switch (error instanceof ApiError ? error.code : "") {
    case "MARKET_OTHER_LOGIN":
      return t(
        "This record has moved to another login. Reload to continue.",
        "另一台设备已接手，请重新读取。",
      );
    case "SITE_REVIEW_CHANGED":
      return t(
        "This selection changed. Check the latest version.",
        "这笔记录已经更新，请查看最新内容。",
      );
    case "MARKET_REVIEW_EXPIRED":
      return t(
        "The estimate has expired. Please start a new search.",
        "费用预览已过期，请重新查询。",
      );
    case "MARKET_TOTAL_CHANGED":
      return t(
        "Please verify the changed total on your receipt.",
        "请按原站收据重新确认金额。",
      );
    case "MARKET_GUEST_UNAVAILABLE":
      return t(
        "The provider is unavailable. No result was verified.",
        "暂时无法连接服务商，未取得新结果。",
      );
    case "MARKET_RECEIPT_MISMATCH":
      return t(
        "The provider's details do not match. Review the original first.",
        "服务商返回的资料不一致，请先核对原单。",
      );
    case "MARKET_NO_PAYMENT_REFERENCE":
      return t(
        "No payment reference was returned. Check your email or the original store before paying again.",
        "没有收到付款编号，请先查看收据或原站，切勿重复付款。",
      );
    default:
      return t(
        "I couldn't verify the outcome. Reload this record before doing anything else.",
        "未能确认结果。请重新读取这笔记录，不要重复付款。",
      );
  }
}
export function OwnerCheckout(props: {
  record: OwnerRecord;
  t: Translate;
  update: (r: OwnerRecord) => void;
  reload: () => void;
}) {
  return props.record.trial ? (
    <StripeTrial {...props} />
  ) : (
    <OriginalCheckout {...props} />
  );
}

function OriginalCheckout({
  record: r,
  t,
  update,
  reload,
}: {
  record: OwnerRecord;
  t: Translate;
  update: (next: OwnerRecord) => void;
  reload: () => void;
}) {
  const [mode, setMode] = useState<"view" | "paid" | "retract">("view");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState("");
  const [review, setReview] = useState<Review | null>(null);
  const [payment, setPayment] = useState<string>();
  const [reopen, setReopen] = useState(false);
  const active = useRef<AbortController | null>(null);
  const returning = useRef<string | null>(null);
  const region = useRef<HTMLDivElement>(null);
  const x = r.selected;
  const url = storeUrl(r);
  const external = hosted.has(r.status);
  const money = (amount: number, currency = r.currency) =>
    formatCurrencyMinor(amount, currency, t);
  const price = x.unit_minor != null ? money(x.unit_minor * x.units) : null;
  const editable = r.editable && !busy;
  const done = r.status === "reported" || r.status === "unpaid";
  const details = r.provider_result;
  const total = r.report;
  const show = () =>
    requestAnimationFrame(() =>
      region.current?.scrollIntoView({ block: "nearest" }),
    );
  useEffect(() => {
    const hide = () => {
      if (document.hidden) {
        setReview(null);
        setPayment(undefined);
        setReopen(false);
      }
    };
    document.addEventListener("visibilitychange", hide);
    return () => {
      document.removeEventListener("visibilitychange", hide);
      active.current?.abort();
      active.current = null;
    };
  }, [r.id]);
  useEffect(() => {
    setMode("view");
    setReview(null);
    setError("");
    if (r.status !== "at_store") setReopen(false);
  }, [r.id, r.version]);
  useEffect(() => {
    const returned = () => {
      if (
        document.hidden ||
        !navigator.onLine ||
        active.current ||
        returning.current !== r.id ||
        r.status !== "payment_due" ||
        !r.editable
      )
        return;
      returning.current = null;
      void act("guest/check");
    };
    window.addEventListener("focus", returned);
    window.addEventListener("online", returned);
    document.addEventListener("visibilitychange", returned);
    return () => {
      window.removeEventListener("focus", returned);
      window.removeEventListener("online", returned);
      document.removeEventListener("visibilitychange", returned);
    };
  }, [r.id, r.version, r.status, r.editable]);
  async function act(kind: string, fields: Record<string, unknown> = {}) {
    if (active.current) return;
    const ctl = new AbortController();
    active.current = ctl;
    setBusy(kind);
    setError("");
    setPayment(undefined);
    const init: RequestInit = {
      method: "POST",
      signal: ctl.signal,
      body: JSON.stringify({ ...reference(r), ...fields }),
    };
    const path = "/assistant/site-offers/" + r.id + "/";
    let tab: Window | null = null;
    if (kind === "store" && !isNative) {
      tab = window.open("about:blank", "_blank");
      if (tab) tab.opener = null;
    }
    try {
      if (kind === "guest/review") {
        const checked = await request<Review>(path + kind, init);
        if (!ctl.signal.aborted && !document.hidden) {
          setReview(checked);
          show();
        }
        return;
      }
      const data: Result = kind.startsWith("guest/")
        ? await request<Result>(path + kind, init)
        : {
            record: await request<OwnerRecord>(path + "record", {
              ...init,
              body: JSON.stringify({
                ...reference(r),
                ...fields,
                action: kind,
              }),
            }),
          };
      if (
        ctl.signal.aborted ||
        data.record.id !== r.id ||
        data.record.version <= r.version
      ) {
        tab?.close();
        return;
      }
      setMode("view");
      setReview(null);
      update(data.record);
      if (
        kind === "store" &&
        url &&
        storeUrl(data.record) === url &&
        data.record.status === "at_store"
      ) {
        if (tab) {
          tab.location.replace(url);
          tab = null;
        } else if (!document.hidden) setReopen(true);
      } else tab?.close();
      if (
        data.payment_url &&
        !document.hidden &&
        data.record.status === "payment_due" &&
        /^https:\/\/checkout\.stripe\.com\/(?:c|g)\/pay\/cs_(?:live|test)_[a-zA-Z0-9]{6,240}(?:[?#][^\s\\]*)?$/.test(
          data.payment_url,
        )
      )
        setPayment(data.payment_url);
      show();
    } catch (e) {
      tab?.close();
      if (!ctl.signal.aborted) {
        setReview(null);
        setError(reason(e, t));
        show();
      }
    } finally {
      if (active.current === ctl) {
        active.current = null;
        setBusy("");
      }
    }
  }
  function report() {
    setMode("paid");
    show();
  }
  const refresh = (
    <button
      className="text-button"
      type="button"
      onClick={() => {
        setError("");
        setPayment(undefined);
        reload();
      }}
      disabled={!!busy}
    >
      <RefreshCw size={15} />
      {t("Reload record", "重新读取记录")}
    </button>
  );
  return (
    <section
      className="commerce-order site-offers buyer-panel"
      data-read-start=""
      aria-label={t("Your checkout", "本人结账")}
    >
      <div className="site-heading">
        <strong>
          {r.label} · {x.market}
        </strong>
        <span role="status" className="buyer-state" data-outcome={r.status}>
          {historyState(r, t)}
        </span>
      </div>
      <div className="buyer-item">
        <strong>{x.title}</strong>
        <small>
          {[
            x.seller,
            x.condition &&
              (x.condition === "new"
                ? t("New", "全新")
                : x.condition === "used"
                  ? t("Used", "二手")
                  : x.condition === "open_box"
                    ? t("Open box", "已开箱")
                    : t("Refurbished", "翻新")),
            x.options?.color,
            x.options?.size,
            t("Quantity ", "数量 ") + x.units,
            !x.title.includes(x.item_code) && x.item_code,
          ]
            .filter(Boolean)
            .join(" · ")}
        </small>
        {price && (
          <div className="buyer-total">
            <span>{t("Reference subtotal", "商品参考小计")}</span>
            <b>{price}</b>
          </div>
        )}
      </div>
      <div ref={region} className="buyer-steps">
        {(!r.editable || error) && (
          <div className="buyer-help">
            {error ? (
              <p role="alert">{error}</p>
            ) : (
              <p>
                {t(
                  "Another login controls this record. Taking over will disable its controls. No payment permission is transferred.",
                  "另一台设备管理这笔记录。接手后原页面将不能修改，不会转移付款权限。",
                )}
              </p>
            )}
            <div className="site-actions">
              {r.can_take && !error && (
                <button
                  type="button"
                  className="primary"
                  disabled={!!busy}
                  onClick={() => void act("take")}
                >
                  {t("Take over record", "接手记录")}
                </button>
              )}
              {refresh}
            </div>
          </div>
        )}
        {total && mode !== "paid" && (
          <div className="buyer-result">
            <div className="buyer-total">
              <span>{t("Total you reported", "你登记的实付总额")}</span>
              <strong>{money(total.amount_minor, total.currency)}</strong>
            </div>
            {!!total.returned_minor && (
              <>
                <div className="buyer-total">
                  <span>{t("Reported refund", "登记退款")}</span>
                  <b>{money(total.returned_minor, total.currency)}</b>
                </div>
                <div className="buyer-total">
                  <span>{t("Net spending", "净支出")}</span>
                  <b>
                    {money(
                      total.amount_minor - total.returned_minor,
                      total.currency,
                    )}
                  </b>
                </div>
              </>
            )}
            <p>
              {[
                t("Quantity ", "购买数量 ") + total.units,
                total.order_tail &&
                  t("Order ending ", "订单尾号 ") + total.order_tail,
              ]
                .filter(Boolean)
                .join(" · ")}
            </p>
            <p className="site-disclosure">
              {t(
                "Recorded by you. The store hasn't independently verified this payment.",
                "根据你提供的信息保存，尚未经原商城核验。",
              )}
            </p>
          </div>
        )}
        {r.status === "unpaid" && mode === "view" && (
          <p>
            {t(
              "You marked this unpaid. No order was cancelled at the store.",
              "你已注明未付款。Alice 未在商家处取消任何订单。",
            )}
          </p>
        )}
        {r.editable && !error && !external && mode === "view" && !done && (
          <>
            {r.status === "chosen" && !review && (
              <>
                <p>
                  {t(
                    "I saved this in Purchases. Select the right options and check stock, delivery and the final total on the store's site.",
                    "已保存到「购买记录」。请在商家页面选好规格和数量，核对库存、配送及最终总价。",
                  )}
                </p>
                <div className="site-actions">
                  <button
                    type="button"
                    className="primary"
                    disabled={!url || !!busy}
                    onClick={() => void act("store")}
                  >
                    {t("Continue on ", "去 ") + r.label + t("", " 结账")}
                    <ArrowUpRight size={15} />
                  </button>
                  {r.can_quote && !isNative && (
                    <button
                      type="button"
                      className="secondary"
                      disabled={!!busy}
                      onClick={() => void act("guest/review")}
                    >
                      {t(
                        "US delivery · estimate with Zinc",
                        "送往美国 · 查看 Zinc 预估总价",
                      )}
                    </button>
                  )}
                </div>
                {r.can_quote && !isNative && (
                  <small>
                    {t(
                      "For the US option, Zinc receives the listing, price and quantity to prepare checkout. No address or card is shared.",
                      "选择美国配送时，仅向 Zinc 发送商品、标价和数量以估算费用。此步无需地址和卡号。",
                    )}
                  </small>
                )}
              </>
            )}
            {review && (
              <ZincReview
                t={t}
                review={review}
                record={r}
                disabled={!!busy}
                onClose={() => setReview(null)}
                onConfirm={(body) => void act("guest/approve", body)}
              />
            )}
            {r.status === "at_store" && (
              <p>
                {t(
                  "Did you finish checkout? Check your store order first. Opening a page does not confirm payment.",
                  "原站付款完成了吗？请按商家订单核对结果。打开页面不会自动记作已付。",
                )}
              </p>
            )}
            {r.status === "unsure" && (
              <p role="status">
                {t(
                  "Check the original store or receipt first. Don't pay a second time.",
                  "请先查看原站订单或收据，核对清楚前不要再次付款。",
                )}
              </p>
            )}
            {r.status === "at_store" && url && (
              <a
                href={url}
                target="_blank"
                className={
                  reopen || isNative ? "primary buyer-jump" : "buyer-jump"
                }
                rel="noreferrer noopener"
              >
                {reopen || isNative
                  ? t("Open store in a new tab", "打开原站商品页")
                  : t("View listing again", "再看原商品页")}
                <ArrowUpRight size={15} />
              </a>
            )}
            {!review && (
              <div className="site-actions buyer-choices">
                <button
                  type="button"
                  className={r.status === "chosen" ? "text-button" : "primary"}
                  disabled={!!busy}
                  onClick={report}
                >
                  {t("I paid", "我已付款")}
                </button>
                <button
                  type="button"
                  className="text-button"
                  disabled={!!busy}
                  onClick={() => void act("unpaid")}
                >
                  {t("I didn't pay", "我没付款")}
                </button>
                {r.status !== "unsure" && r.status !== "chosen" && (
                  <button
                    type="button"
                    className="text-button"
                    disabled={!!busy}
                    onClick={() => void act("unsure")}
                  >
                    {t("Not sure yet", "暂不确定")}
                  </button>
                )}
              </div>
            )}
          </>
        )}
        {r.editable && !error && done && mode === "view" && (
          <div className="site-actions">
            <button
              type="button"
              className="text-button"
              disabled={!!busy}
              onClick={report}
            >
              {t("Correct record", "更正记录")}
            </button>
            {total && (
              <button
                type="button"
                className="text-button"
                disabled={!!busy}
                onClick={() => setMode("retract")}
              >
                {t("Mark unpaid", "改为未付")}
              </button>
            )}
          </div>
        )}
        {r.editable && !error && mode === "retract" && (
          <>
            <p>
              {t(
                "Remove the reported amount? This won't cancel or refund an actual order.",
                "清除登记的金额并改为未付？这不会取消原站订单或申请退款。",
              )}
            </p>
            <div className="site-actions">
              <button
                className="secondary"
                type="button"
                disabled={!!busy}
                onClick={() => void act("unpaid")}
              >
                {t("Confirm correction", "确认更正")}
              </button>
              <button
                className="text-button"
                type="button"
                disabled={!!busy}
                onClick={() => setMode("view")}
              >
                {t("Back", "返回")}
              </button>
            </div>
          </>
        )}
        {r.editable && !error && mode === "paid" && (
          <BuyerReport
            record={r}
            t={t}
            busy={!!busy}
            submit={(fields) => void act("reported", fields)}
            cancel={() => setMode("view")}
          />
        )}
        {external && (
          <>
            {details && (
              <div className="buyer-result">
                <div className="buyer-total">
                  <span>
                    <CheckCircle2 size={15} />
                    {t("Original order amount", "原单金额")}
                  </span>
                  <strong>{money(details.total)}</strong>
                </div>
                <small>
                  {t("Zinc order ending ", "Zinc 订单尾号 ") +
                    details.order_tail}
                </small>
              </div>
            )}
            {r.estimate && (
              <div className="buyer-total">
                <span>{t("Estimated total", "预估含费总额")}</span>
                <b>{money(r.estimate.total)}</b>
              </div>
            )}
            <p>
              {r.status === "placed"
                ? t(
                    "Zinc returned a matching retailer order. The card capture has not been independently confirmed.",
                    "Zinc 已返回匹配的商家订单，尚未独立核实银行卡扣款。",
                  )
                : r.status === "provider_failed"
                  ? t(
                      "Zinc did not complete the order. Check your bank for any hold release.",
                      "Zinc 未能完成订单。预授权解除情况请以银行记录为准。",
                    )
                  : r.recovered && r.status === "payment_due"
                    ? t(
                        "Only the record was restored. Verify the original checkout before you pay.",
                        "只恢复了这笔记录。请先核对原收银台的结果，切勿重复付款。",
                      )
                    : payment
                      ? t(
                          "Enter your details on Stripe only. Returning here checks the original status once.",
                          "只在 Stripe 付款页填写配送与支付资料。返回此页时会自动查一次原单。",
                        )
                      : r.status === "payment_due"
                        ? t(
                            "Check the original payment status when you return. No second payment will be created.",
                            "回来后请核对原付款状态，不会创建第二次付款。",
                          )
                        : t(
                            "The outcome is not yet verified. Check Zinc and your receipt before taking further action.",
                            "结果尚未核实，请只查原单和收据，不要重复支付。",
                          )}
            </p>
            {payment && editable && r.status === "payment_due" && (
              <a
                className="primary buyer-jump"
                target="_blank"
                rel="noopener noreferrer"
                href={payment}
                onClick={() => {
                  returning.current = r.id;
                }}
              >
                <ShieldCheck size={16} />
                {t("Pay securely on Stripe", "本人前往 Stripe 付款")}
              </a>
            )}
            {r.editable && r.status !== "provider_failed" && !error && (
              <button
                type="button"
                className="secondary"
                disabled={!!busy}
                onClick={() => void act("guest/check")}
              >
                <RefreshCw size={15} />
                {t("Check original status", "核对原单状态")}
              </button>
            )}
          </>
        )}
        {busy && (
          <small role="status">
            {busy === "guest/review"
              ? t("Checking US delivery fees…", "正在查询美国配送费用…")
              : busy === "guest/check"
                ? t("Checking the original…", "正在核对原单…")
                : t("Working…", "处理中…")}
          </small>
        )}
        {mode === "view" && !review && !error && !payment && (
          <KeepReceipt
            key={r.id}
            record={r}
            t={t}
            update={update}
            reload={reload}
            blocked={!!busy}
          />
        )}
      </div>
    </section>
  );
}
