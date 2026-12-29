import { ArrowUpRight, Check, Clock3, Dot } from "lucide-react";
import type { Translate } from "../types";
import { useCalendarLabel } from "./SharedAccess";
import { formatCurrencyMinor } from "./commercePresentation";
import {
  clockLabel,
  stateLabel,
  type PersonalPlan,
  type PlanAction,
} from "./personalPlan";

type Details = { card: PersonalPlan; t: Translate };

function interval(start: string, end: string) {
  return (
    start.slice(5, 16).replace("T", " ") +
    " – " +
    (start.slice(0, 10) === end.slice(0, 10)
      ? end.slice(11, 16)
      : end.slice(5, 16).replace("T", " "))
  );
}

export function TimeBlocks({ card, t }: Details) {
  const calendar = useCalendarLabel(t, card.google);
  if (!card.events?.length) return null;
  return (
    <div>
      <div className="agenda-subhead">
        <Clock3 size={14} />
        {card.timezone}
        {card.google && <span>{calendar}</span>}
      </div>
      <ol className="agenda-blocks">
        {card.events.map((event, i) => (
          <li key={event.id || event.start_local}>
            <time dateTime={event.start_local}>
              {interval(event.start_local, event.end_local)}
            </time>
            <span>
              {event.location ||
                event.notes ||
                (card.events!.length > 1
                  ? event.title
                  : event.busy
                    ? t("Busy", "占用此时间")
                    : t("Tentative", "暂定备忘"))}
            </span>
          </li>
        ))}
      </ol>
    </div>
  );
}

export function ListQuotes({
  card,
  t,
  send,
  disabled,
}: Details & { send: PlanAction; disabled: boolean }) {
  if (!card.items?.length) return null;
  const money = (n: number) => formatCurrencyMinor(n, "HKD", t);
  return (
    <div>
      <ol className="agenda-items">
        {card.items.map((row, i) => (
          <li key={i}>
            <div>
              <strong>
                {i + 1}. {row.label} × {row.quantity}
              </strong>
              {row.status === "found" ? (
                <>
                  <div>
                    {row.seller} · {row.product}
                  </div>
                  <small>
                    {row.reason === "preferred"
                      ? t("Brand match", "品牌偏好匹配")
                      : row.reason === "value"
                        ? t("Price & reviews", "兼顾价格与评价")
                        : t("Lowest in this batch", "本批在售最低价")}
                    {row.rating
                      ? " · " +
                        row.rating.value +
                        "/5 · " +
                        t(
                          row.rating.count + " reviews",
                          row.rating.count + " 条评价",
                        )
                      : t(" · No rating verified", " · 暂无可核实评价")}
                  </small>
                </>
              ) : (
                <small className="agenda-alert">
                  {row.status === "retained"
                    ? t("Kept on the list", "已保留，尚未重新查价")
                    : row.status === "unavailable"
                      ? t("Shopify unavailable", "暂时连不上 Shopify")
                      : t("No matching HKD price", "尚无匹配的港币报价")}
                </small>
              )}
              {!!row.applied?.length && (
                <small>
                  {t("Used", "已参考")} · {row.applied.join(" / ")}
                </small>
              )}
            </div>
            {row.number && (
              <button
                type="button"
                disabled={disabled}
                className="agenda-open"
                aria-label={t("View sellers for ", "比较商家 · ") + row.label}
                onClick={() =>
                  send(t("Compare sellers for ", "比较商家 · ") + row.label, {
                    action: "item",
                    number: i + 1,
                    id: card.id,
                  })
                }
              >
                {money(row.amount_minor!)}
                <ArrowUpRight size={15} />
              </button>
            )}
          </li>
        ))}
      </ol>
      <div className={"plan-detail-line" + (card.over ? " agenda-alert" : "")}>
        <span>
          {card.complete
            ? t("Subtotal", "商品小计")
            : t("Verified items only", "已核实部分")}
        </span>
        <strong>
          {card.subtotal_minor ? money(card.subtotal_minor) : "—"}
          {card.budget_minor && " / " + money(card.budget_minor)}
        </strong>
      </div>
    </div>
  );
}

export function Preferences({ card, t }: Details) {
  if (card.change)
    return (
      <div className="agenda-revision">
        {card.change.before && (
          <div>
            <small>{t("Currently", "原来")}</small>
            <span>{card.change.before}</span>
          </div>
        )}
        {card.change.after && (
          <div>
            <small>{t("Save as", "改为")}</small>
            <strong>{card.change.after}</strong>
          </div>
        )}
        <small>
          {card.change.after
            ? ["travel", "project", "meal"].includes(card.category ?? "")
              ? t(
                  "You can edit or remove this in Memory.",
                  "保存在「记忆」，之后可修改或删除。",
                )
              : t(
                  "Stored in Memory. Size and color may be sent with matching product searches. Only the desk ranks by brand.",
                  "保存在「记忆」。查同类商品时会带上尺码和颜色，品牌偏好仅在桌面排序。",
                )
            : t(
                "Deletes this group and its previous versions.",
                "将删除本组偏好及其历史版本。",
              )}
        </small>
      </div>
    );
  if (!card.preferences) return null;
  return (
    <div className="agenda-revision">
      {card.preferences.map((p, i) => (
        <div key={i}>
          {p.conflict && (
            <small className="agenda-alert">
              {t("Conflict · not applied", "同类偏好有冲突，未使用")}
            </small>
          )}
          <span>{p.body}</span>
        </div>
      ))}
      {!card.preferences.length && (
        <span>
          {t("No reusable preferences yet.", "暂时没有已保存的常用偏好。")}
        </span>
      )}
      <small>
        {t(
          "Try “I usually wear white XL T-shirts” or “Forget my T-shirt preferences”.",
          "可以说「以后买 T 恤默认白色 XL」或「忘掉我的 T 恤偏好」。",
        )}
      </small>
    </div>
  );
}

export function OriginalOrders({ card, t }: Details) {
  if (!card.orders) return null;
  const sources: Record<string, string> = {
    shopify: "Shopify",
    air: t("Flight", "机票"),
    hotel: t("Hotel", "酒店"),
    shop: t("Test shop", "测试商店"),
    flight_sandbox: t("Test ticket", "测试机票"),
  };
  return (
    <div className="agenda-orders">
      {card.orders.map((row, i) => (
        <div className="plan-detail-line" key={i}>
          <span>
            {sources[row.source] || row.source} ·{" "}
            {row.at ? clockLabel(row.at, card.timezone) : "—"}
          </span>
          <span>
            {row.verified_at ? <Check size={15} /> : <Dot size={15} />}{" "}
            {stateLabel(row.status, t)}
            {row.charged_minor != null &&
              " · " +
                (row.source === "hotel" && row.payment_basis !== "captured"
                  ? t("Payment total ", "付款金额 ") : t("Paid ", "已付 ")) +
                formatCurrencyMinor(row.charged_minor, row.currency, t)}
            {row.held_minor != null &&
              " · " +
                t("Held ", "预授权 ") +
                formatCurrencyMinor(row.held_minor, row.currency, t)}
            {row.refund_minor != null &&
              " · " +
                t("Refund ", "退款 ") +
                formatCurrencyMinor(row.refund_minor, row.currency, t)}
          </span>
        </div>
      ))}
      <small>
        {t(
          "Only existing orders were checked. No new payment.",
          "只核对已有订单，不会重新付款。",
        )}
      </small>
    </div>
  );
}

export function TripStatus({ card, t }: Details) {
  if (card.kind !== "trip") return null;
  const money = (n: number) => formatCurrencyMinor(n, "HKD", t);
  const obs = card.observation;
  const mode =
    card.mode === "sandbox"
      ? t("Sandbox", "沙盒试算")
      : t("Estimate", "查询估价");
  if (card.stage === "saved")
    return (
      <div className="agenda-tracking">
        <div className="plan-detail-line">
          <span>
            {card.route} · {mode}
          </span>
          {card.initial_minor && (
            <small>
              {t("When saved ", "保存时 ") + money(card.initial_minor)}
            </small>
          )}
        </div>
        {obs && (
          <div className="plan-detail-line" role="status">
            <b
              className={
                obs.state === "lower"
                  ? "agenda-ok"
                  : obs.state === "checked"
                    ? ""
                    : "agenda-alert"
              }
            >
              {stateLabel(obs.state, t)}
            </b>
            {obs.total_minor != null && (
              <strong>{money(obs.total_minor)}</strong>
            )}
            {card.checked && (
              <small>{clockLabel(card.checked, card.timezone)}</small>
            )}
          </div>
        )}
        {card.watching && card.expires ? (
          <small>
            {(card.across_logins
              ? t("Every 3 hours until ", "每 3 小时复查，至 ")
              : t("Monitoring until ", "跟进至 ")) +
              clockLabel(card.expires, card.timezone)}
            {card.next_price_check &&
              card.next_price_check < card.expires &&
              " · " +
                t("Next ", "下次 ") +
                clockLabel(card.next_price_check, card.timezone)}
          </small>
        ) : (
          <small>
            {t("Automatic rechecks are off.", "目前未自动核对机酒及日历。")}
          </small>
        )}
      </div>
    );
  return (
    <div className="agenda-cost">
      <div className="plan-detail-line">
        <span>
          {mode} · {t(card.party + " adult(s)", card.party + " 位成人")}
          {card.bag ? " · " + card.bag + " kg" : ""}
        </span>
        <strong>{money(card.subtotal_minor!)}</strong>
      </div>
      <small>
        {t("Return flights ", "往返机票 ") + money(card.air_minor!)} ·{" "}
        {t("Stay ", "住宿 ") + money(card.stay_minor!)}
      </small>
    </div>
  );
}
