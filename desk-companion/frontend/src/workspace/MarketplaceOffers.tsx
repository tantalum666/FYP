import { useState } from "react";
import { ArrowUpRight, CheckCircle2, RefreshCw } from "lucide-react";
import type { Translate } from "../types";
import type { SiteView, Offer, Action } from "./useSiteReview";
import { formatCurrencyMinor } from "./commercePresentation";
import "./marketplace.css";

type Props = {
  view: SiteView;
  t: Translate;
  busy?: Action;
  error: boolean;
  onContinue?: (id?: string) => void;
  act: (action: Action, number?: number, units?: number) => Promise<void>;
};

function SiteLink({ url, children }: { url: string; children: string }) {
  return (
    <a
      className="market-link"
      target="_blank"
      rel="noopener noreferrer"
      referrerPolicy="no-referrer"
      href={url}
    >
      {children}
      <ArrowUpRight size={14} />
    </a>
  );
}

function TestReceipt({ view, t, act, busy, error }: Props) {
  const item = view.selected!;
  const proof = view.receipt;
  const confirmed = view.state === "confirmed" && proof;
  const amount = (v?: number | null) =>
    v == null ? "" : formatCurrencyMinor(v, "USD", t);
  const phases = {
    ordered: t("Test order placed", "模拟订单已下单"),
    shipped: t("Simulated shipment", "模拟订单已发货"),
    delivered: t("Simulated delivery verified", "模拟订单已送达"),
    failed: t("Test order did not complete", "测试订单未完成"),
  };
  const decision = view.state === "review";
  const [method, setMethod] = useState<"stripe" | "zinc">("stripe");
  const trial = decision && view.trial_offer;
  const pending = view.state === "checking" || view.state === "unverified";
  const closed = view.state === "declined";
  return (
    <>
      <div className="site-heading">
        <strong>
          {view.label} · {item.market}
        </strong>
        <span>
          {trial
            ? t("Practice checkout", "购物演练")
            : t("Zinc simulation", "Zinc 购物演练")}
        </span>
      </div>
      {closed ? (
        <p>{t("Closed without submitting.", "已关闭，没有提交。")}</p>
      ) : (
        <>
          {pending && (
            <p role="status">
              {view.state === "checking"
                ? t(
                    "Checking Zinc's test order. I won't submit it again.",
                    "正在向 Zinc 核对测试订单，不会重复提交。",
                  )
                : t(
                    "I couldn't verify the result. Check this original order before taking another action.",
                    "结果待核实，请只查原单，避免重复下单。",
                  )}
            </p>
          )}
          {confirmed && (
            <>
              <div className="site-result" role="status">
                {confirmed.phase !== "failed" && <CheckCircle2 size={17} />}
                {confirmed.phase && phases[confirmed.phase]}
              </div>
              {confirmed.phase !== "failed" && !confirmed.paid && (
                <p>
                  {t(
                    "Authorization only. No card capture verified.",
                    "测试卡只有预授权，未核实扣款。",
                  )}
                </p>
              )}
            </>
          )}
          <div className="market-selected">
            <strong>{view.listing?.title || item.title}</strong>
            {view.listing?.seller && <small>{view.listing.seller}</small>}
            <div>
              {[
                item.options?.color,
                item.options?.size,
                t("Quantity " + item.units, "数量 " + item.units),
              ]
                .filter(Boolean)
                .join(" · ")}
            </div>
            {view.listing?.total_minor != null && (
              <div className="market-receipt-line">
                <span>{t("Listing reference", "商品参考小计")}</span>
                <strong>
                  {formatCurrencyMinor(
                    view.listing.total_minor,
                    view.listing.currency,
                    t,
                  )}
                </strong>
              </div>
            )}
            {view.listing?.variants && (
              <p className="site-disclosure">
                {t(
                  "This page offers multiple variants. The simulation cannot confirm which one is in stock.",
                  "原站有多种规格，演练不代表指定规格有货。",
                )}
              </p>
            )}
            <div>
              {view.item_url && (
                <SiteLink url={view.item_url}>
                  {view.label + " · " + item.item_code}
                </SiteLink>
              )}
            </div>
          </div>
          {trial && view.can_simulate && (
            <div
              className="market-paths"
              role="group"
              aria-label={t("Choose a test", "选择演练方式")}
            >
              <button
                type="button"
                aria-pressed={method === "stripe"}
                disabled={!!busy}
                onClick={() => setMethod("stripe")}
              >
                {t("Pay on a test page", "本人试付")}
              </button>
              <button
                type="button"
                aria-pressed={method === "zinc"}
                disabled={!!busy}
                onClick={() => setMethod("zinc")}
              >
                {t("Simulate delivery", "模拟配送")}
              </button>
            </div>
          )}
          {decision && !view.can_simulate && !trial ? (
            <p role="status">
              {t(
                "The price or test access expired. Search again.",
                "报价或试付授权已过期，请重新查询。",
              )}
            </p>
          ) : trial && (method === "stripe" || !view.can_simulate) ? (
            <>
              <p>
                {t(
                  "Review the subtotal on Alice’s Stripe test checkout. No retailer order, actual charge or delivery. Shipping and taxes are excluded.",
                  "按商品小计在 Alice 的 Stripe 测试收银台试付。不含运税，不向商城下单，不真实扣款或发货。",
                )}
              </p>
              <div className="site-actions">
                <button
                  type="button"
                  className="primary"
                  disabled={!!busy || error}
                  onClick={() => void act("trial")}
                >
                  {t("Prepare test checkout", "准备测试付款") +
                    " · " +
                    formatCurrencyMinor(trial.amount, trial.currency, t)}
                </button>
                <button
                  type="button"
                  className="secondary"
                  disabled={!!busy}
                  onClick={() => void act("decline")}
                >
                  {t("Cancel", "取消")}
                </button>
              </div>
            </>
          ) : (
            decision && (
              <>
                <p>
                  {t(
                    "Zinc receives the item link, quantity and options with a fictional US recipient. No real order, payment or shipment.",
                    "仅向 Zinc 沙盒提交商品链接、数量和规格，使用虚构的美国收件人。商城不会收到订单，不扣款、不发货。",
                  )}
                </p>
                <div className="market-receipt-line">
                  <span>{t("Simulated order limit", "模拟订单上限")}</span>
                  <strong>{amount(item.total_minor)}</strong>
                </div>
                <p className="site-disclosure">
                  {t(
                    "Zinc calculates test amounts separately from the listing. A simulated card authorization also includes test processing fees.",
                    "演练金额由 Zinc 模拟生成，与商城标价无关。测试卡预授权还包括模拟处理费。",
                  )}
                </p>
                <div className="site-actions">
                  <button
                    type="button"
                    className="primary"
                    onClick={() => void act("confirm")}
                    disabled={!!busy || error || !item.total_minor}
                  >
                    {t("Confirm test order", "确认模拟下单")}
                  </button>
                  <button
                    type="button"
                    className="secondary"
                    onClick={() => void act("decline")}
                    disabled={!!busy}
                  >
                    {t("Cancel", "取消")}
                  </button>
                </div>
              </>
            )
          )}
          {confirmed && (
            <>
              {confirmed.phase !== "failed" && (
                <>
                  {[
                    [t("Simulated order", "模拟订单金额"), proof?.total_minor],
                    [t("Simulated fees", "模拟处理费"), proof?.fee_minor],
                    [
                      t("Test card authorization", "测试卡预授权"),
                      proof?.held_minor,
                    ],
                    [t("Simulated capture", "模拟扣款"), proof?.captured_minor],
                  ].map(
                    ([title, v]) =>
                      typeof v === "number" && (
                        <div className="market-receipt-line" key={title}>
                          <span>{title}</span>
                          <strong>{amount(v)}</strong>
                        </div>
                      ),
                  )}
                </>
              )}
              <p className="site-disclosure">
                {t("Zinc test reference ", "Zinc 测试单号 ")}
                {confirmed.number}
              </p>
            </>
          )}
          {(pending || confirmed) && (
            <>
              <p className="site-disclosure">
                {t(
                  "No real order, charge or delivery.",
                  "没有真实订单、扣款或配送。",
                )}
              </p>
              <button
                className="secondary"
                disabled={!!busy}
                type="button"
                onClick={() => void act("check")}
              >
                <RefreshCw size={15} />
                {t("Check original record", "核对原单")}
              </button>
            </>
          )}
          {busy && (
            <p role="status">
              {busy === "trial"
                ? t("Preparing test checkout…", "正在准备测试收银台…")
                : busy === "confirm"
                  ? t("Submitting once…", "正在提交，请勿重复操作…")
                  : t("Checking the test record…", "正在核对测试记录…")}
            </p>
          )}
        </>
      )}
    </>
  );
}

export function MarketplaceOffers(props: Props) {
  const { view, t, act, busy, error } = props;
  const [quantity, setQuantity] = useState(1);
  const q = view.query;
  const units = view.unit_only ? quantity : q?.quantity;
  const results = view.offers ?? [];
  if (view.native_test && results[0]?.url) {
    return (
      <section
        className="commerce-order site-offers market-offers"
        aria-label="eBay Sandbox"
        data-read-start=""
      >
        <div className="site-heading">
          <strong>eBay Sandbox</strong>
          <span>{t("Test listing", "官方测试商品")}</span>
        </div>
        <p>
          {t("Item ", "商品编号 ")}
          {results[0].item_code}
        </p>
        <p className="site-disclosure">
          {t(
            "Check the total and payment options on eBay's test site. Alice has no order receipt.",
            "请在 eBay 测试站核对含税运总价和付款选项。Alice 尚未收到订单回执。",
          )}
        </p>
        <SiteLink url={results[0].url}>
          {t("Open eBay Sandbox", "在 eBay 沙盒查看")}
        </SiteLink>
      </section>
    );
  }
  const condition = {
    new: t("New", "全新"),
    used: t("Used", "二手"),
    open_box: t("Open box", "已开箱"),
    refurbished: t("Refurbished", "翻新"),
  };
  function renderOffer(item: Offer, i: number) {
    const shortage =
      item.listed_units != null && (units ?? 1) > item.listed_units;
    const name =
      item.title === view.label + " · " + item.item_code
        ? undefined
        : item.title;
    return (
      <div
        key={item.item_code}
        className="market-choice"
        data-picked={view.focus === i + 1 || undefined}
      >
        <span className="site-rank">{i + 1}</span>
        <div className="market-copy">
          <strong>{name || view.label + " · " + item.item_code}</strong>
          <small>
            {[
              item.seller,
              item.condition && condition[item.condition],
              name && item.item_code,
            ]
              .filter(Boolean)
              .join(" · ")}
          </small>
          {shortage ? (
            <small role="status">
              {t("Not enough units listed.", "页面显示数量不足。")}
            </small>
          ) : (
            (units ?? 1) > 1 &&
            item.listed_units == null && (
              <small>
                {t(
                  "Check the requested quantity on site.",
                  "还需在原站确认能否买到所需数量。",
                )}
              </small>
            )
          )}
          {item.variants && (
            <small>
              {t(
                "Multiple options. Confirm your variant on site.",
                "有多种规格，请在原站选定款式。",
              )}
            </small>
          )}
        </div>
        <div className="site-price">
          {item.total_minor != null ? (
            <>
              <strong>
                {formatCurrencyMinor(item.total_minor, item.currency, t)}
              </strong>
              <small>
                {view.unit_only
                  ? t("Reference per item", "单件参考价")
                  : t("Reference subtotal", "参考小计")}
              </small>
            </>
          ) : (
            <strong>{t("Check on site", "原站核价")}</strong>
          )}
        </div>
        <div className="market-options">
          {item.url && (
            <SiteLink url={item.url}>
              {t("View on " + view.label, "在 " + view.label + " 查看")}
            </SiteLink>
          )}
          {item.basis === "index" && item.citation && (
            <SiteLink url={item.citation}>
              {t("Source · ", "来源 · ") + (item.citation_host || "")}
            </SiteLink>
          )}
          {item.open_record && props.onContinue ? (
            <button
              type="button"
              className="primary"
              disabled={!!busy}
              onClick={() => props.onContinue?.(item.open_record!)}
            >
              {t("Continue existing record", "继续原记录")}
            </button>
          ) : (
            !view.test_requested && (
              <button
                type="button"
                className="primary"
                aria-label={t(
                  "Continue checkout for option " + (i + 1),
                  "第 " + (i + 1) + " 项本人结账",
                )}
                onClick={() => void act("handoff", i + 1, units)}
                disabled={!!busy || error || shortage}
              >
                {t("I'll check out", "本人结账")}
              </button>
            )
          )}
          {view.can_rehearse && item.card_only !== false && (
            <button
              type="button"
              className="secondary"
              aria-label={t(
                "Test option " + (i + 1),
                "用第 " + (i + 1) + " 项演练",
              )}
              onClick={() => void act("test", i + 1, units)}
              disabled={!!busy || error || shortage}
            >
              {t("Test checkout", "模拟下单")}
            </button>
          )}
        </div>
      </div>
    );
  }
  const summary = [
    q?.product !== view.label ? q?.product : null,
    q?.color,
    q?.size,
    !view.unit_only && "× " + units,
  ]
    .filter(Boolean)
    .join(" · ");
  return (
    <section
      className="commerce-order site-offers market-offers"
      aria-label={view.label}
      data-read-start=""
    >
      {view.market_test ? (
        <TestReceipt {...props} />
      ) : (
        <>
          <div className="site-heading">
            <strong>
              {view.label} · {view.market}
            </strong>
            <span>
              {view.test_requested
                ? t("Test checkout", "购物演练")
                : t("Product links", "商品链接")}
            </span>
          </div>
          {view.focus && (
            <p role="status" className="market-focus">
              {t(
                "Selected option " + view.focus,
                "已选第 " + view.focus + " 项",
              )}
              {view.unit_only &&
                view.test_requested &&
                view.can_rehearse &&
                t(". How many would you like to simulate?", "。想演练买几件？")}
            </p>
          )}
          {summary && <p className="site-summary">{summary}</p>}
          <p className="site-disclosure">
            {results[0]?.basis === "link"
              ? t(
                  "Your link. The price and stock have not been verified.",
                  "这是你提供的链接，尚未核实价格和库存。",
                )
              : view.source === "amazon" &&
                  results.some((i) => i.basis === "index")
                ? t(
                    "Matched by ASIN using public sources. Check Amazon for current price, stock and shipping.",
                    "根据公开信息中的 ASIN 定位 Amazon 商品。现价、库存和配送以 Amazon 为准。",
                  )
                : t(
                    "Prices may change. This comparison excludes shipping, tax and seller ratings. Check stock and options on site.",
                    "参考价可能变化，比价未计运税和卖家评价。规格和库存以原站为准。",
                  )}
          </p>
          {view.comparison && (
            <p className="site-comparison">
              {t(view.comparison.en, view.comparison.zh)}
            </p>
          )}
          {view.unit_only && (view.can_rehearse || !view.test_requested) && (
            <label className="market-units">
              {view.test_requested
                ? t("Test quantity", "演练数量")
                : t("Quantity", "购买数量")}
              <select
                value={quantity}
                onChange={(e) => setQuantity(Number(e.currentTarget.value))}
              >
                {Array.from({ length: 20 }, (_, i) => (
                  <option key={i} value={i + 1}>
                    {i + 1}
                  </option>
                ))}
              </select>
            </label>
          )}
          <div className="site-list">
            {results.map((v, i) =>
              (view.focus ? i + 1 === view.focus : i < 3)
                ? renderOffer(v, i)
                : null,
            )}
          </div>
          {results.length > (view.focus ? 1 : 3) && (
            <details>
              <summary>
                {t("More options", "更多商品")} ·{" "}
                {results.length - (view.focus ? 1 : 3)}
              </summary>
              <div className="site-list">
                {results.map((v, i) =>
                  (view.focus ? i + 1 !== view.focus : i >= 3)
                    ? renderOffer(v, i)
                    : null,
                )}
              </div>
            </details>
          )}
          {view.search_url && (
            <SiteLink url={view.search_url}>
              {t("More on " + view.label, "继续在 " + view.label + " 搜索")}
            </SiteLink>
          )}
          {view.test_requested && !view.can_rehearse && (
            <p role="status">
              {t(
                "This test service isn't connected. Nothing was ordered.",
                "测试服务未连接，没有提交订单。",
              )}
            </p>
          )}
          {busy === "handoff" && (
            <p role="status">{t("Saving your selection…", "正在保存选款…")}</p>
          )}
          {busy === "test" && (
            <p role="status">
              {t("Preparing a simulation…", "正在准备模拟订单…")}
            </p>
          )}
        </>
      )}
    </section>
  );
}
