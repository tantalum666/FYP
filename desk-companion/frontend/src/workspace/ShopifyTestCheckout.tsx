import { useCallback, useEffect, useState } from "react";
import { ApiError, request } from "../api";
import type { Translate } from "../types";
import { formatCurrencyMinor } from "./commercePresentation";

type Result = { total_minor: number; currency: string; quantity: number } & (
  | { state: "awaiting_test_payment"; checkout_url: string }
  | { state: "completed"; order: string }
);

/** Only for a verified, unpaid Shopify development-store invoice. */
export function ShopifyTestGuide({ t }: { t: Translate }) {
  return (
    <details className="shopify-test-guide">
      <summary>{t("How do I fill in the test gateway?", "测试网关怎么填？")}</summary>
      <p>{t(
        "Use the development store’s Test payment gateway only. Never enter a real card. For an approval, enter 1 as the card number, Test payment gateway as the name, a future expiry and 111 for the security code.",
        "仅限开发店的 Test payment gateway，请勿填写真实银行卡。模拟成功时，卡号只填 1，持卡人填 Test payment gateway，有效期选未来日期，安全码填 111。",
      )}</p>
    </details>
  );
}

export function ShopifyTestCheckout({
  path, quantity, currency, unit, checkedAt, existing, showTest, onStart, recheck, t,
}: {
  path: string; quantity: number; currency: string; unit: number; checkedAt: string;
  existing: boolean; showTest?: boolean; onStart: () => void; recheck: () => void; t: Translate;
}) {
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState<Result>();
  const [error, setError] = useState<string>();
  const resume = existing || !!result;
  const changed = error === "SHOPIFY_TEST_REVIEW_REQUIRED" || error === "SHOPIFY_OPTION_CHANGED";
  const review = useCallback(async (readOnly: boolean, signal?: AbortSignal) => {
    setBusy(true);
    setError(undefined);
    try {
      const value = await request<Result>(path, readOnly ? { signal } : {
        method: "POST",
        body: JSON.stringify({ quantity, currency, unit_minor: unit, checked_at: checkedAt, confirm_test_draft: true }),
      });
      if (signal?.aborted) return;
      if (value.currency !== currency || value.quantity !== quantity || value.total_minor !== quantity * unit)
        throw new ApiError("SHOPIFY_OPTION_CHANGED");
      setResult(value);
    } catch (err) {
      if (!signal?.aborted) setError(err instanceof ApiError ? err.code : "CONNECTION_LOST");
    } finally {
      if (!signal?.aborted) setBusy(false);
    }
  }, [path, quantity, unit, currency, checkedAt]);

  useEffect(() => {
    if (!existing) return;
    const controller = new AbortController();
    void review(true, controller.signal);
    return () => controller.abort();
  }, [existing, review]);

  return (
    <details className="shopify-test" open={existing || showTest || undefined}>
      <summary>{t("Test payment with Shopify", "用 Shopify 测试付款")} · {formatCurrencyMinor(unit * quantity, currency)}</summary>
      <p>{t("Create a separate dev-store draft for the item subtotal. It won't order from this seller or ship anything.",
        "用商品小计在开发店创建独立测试草稿。原商家不会收到订单，也不会发货。")}</p>
      {error && <p role="alert">{changed
        ? t("The item changed. Verify it again.", "所选商品或价格有变，请重新核价。")
        : t("I couldn't verify the test order. Check the original receipt in Purchase history.",
            "测试订单尚未核实，请在购买记录里核对原单。")}</p>}
      {!error && result?.state === "completed"
        ? <p role="status">{t("Shopify verified the test payment", "Shopify 已核实测试付款")} · {result.order}</p>
        : <>
          {!error && result?.state === "awaiting_test_payment" && (
            <>
              <p role="status">{t("Use only the Test payment gateway. Return here to check the order.",
                "请只使用 Test payment gateway。完成测试后返回这里核对结果。")}</p>
              <ShopifyTestGuide t={t} />
            </>
          )}
          <div className="classroom-search-actions">
            {!error && result?.state === "awaiting_test_payment" && (
              <a className="secondary" target="_blank" rel="noopener noreferrer"
                href={result.checkout_url}>{t("Open test checkout", "打开测试结账页")}</a>
            )}
            <button type="button" className="secondary" disabled={busy}
              onClick={() => {
                if (changed) return recheck();
                if (!resume) onStart();
                void review(resume);
              }}>
              {busy ? t("Checking…", "正在核对…") : changed ? t("Check price", "重新核价")
                : resume ? t("Check test payment", "核对测试付款")
                : error ? t("Check original draft", "核对原草稿") : t("Create test draft", "创建测试草稿")}
            </button>
          </div>
        </>}
    </details>
  );
}
