import { useEffect, useRef, useState } from "react";
import { ArrowUpRight, RefreshCw } from "lucide-react";
import { ApiError, request } from "../api";
import type { Translate } from "../types";
import { formatCurrencyMinor } from "./commercePresentation";
import { historyState, reference, type OwnerRecord } from "./buyerRecord";
import "./owner-checkout.css";
import { KeepReceipt } from "./KeepReceipt";

type Props = {
  record: OwnerRecord;
  t: Translate;
  update: (r: OwnerRecord) => void;
  reload: () => void;
};
export function StripeTrial({ record: r, t, update, reload }: Props) {
  const trial = r.trial!;
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState("");
  const [link, setLink] = useState("");
  const active = useRef<AbortController | null>(null);
  const returning = useRef(false);
  const money = (n: number) => formatCurrencyMinor(n, r.currency, t);
  const unpaid = r.status === "trial_due";
  async function check(open = false) {
    if (active.current) return;
    const ctrl = new AbortController();
    active.current = ctrl;
    setBusy(true);
    setProblem("");
    setLink("");
    let tab: Window | null = null;
    if (open) {
      tab = window.open("about:blank", "_blank");
      if (tab) tab.opener = null;
    }
    try {
      const fresh = await request<{
        record: OwnerRecord;
        payment_url?: string;
      }>("/assistant/site-offers/" + r.id + "/trial/check", {
        method: "POST",
        signal: ctrl.signal,
        body: JSON.stringify(reference(r)),
      });
      if (
        ctrl.signal.aborted ||
        fresh.record.id !== r.id ||
        !fresh.record.trial ||
        fresh.record.version <= r.version
      ) {
        tab?.close();
        return;
      }
      update(fresh.record);
      if (
        open &&
        fresh.record.status === "trial_due" &&
        fresh.payment_url &&
        /^https:\/\/checkout\.stripe\.com\/[cg]\/pay\/cs_test_[a-zA-Z0-9]+(?:[?#][^\s\\]*)?$/.test(
          fresh.payment_url,
        )
      ) {
        if (tab) {
          returning.current = true;
          tab.location.replace(fresh.payment_url);
          tab = null;
        } else if (!document.hidden) setLink(fresh.payment_url);
      } else {
        tab?.close();
        if (open && fresh.record.status === "trial_due")
          setProblem(
            t(
              "This test merchant is unavailable.",
              "测试商户暂不可用，请勿重复建单。",
            ),
          );
      }
    } catch (err) {
      tab?.close();
      if (!ctrl.signal.aborted)
        setProblem(
          err instanceof ApiError && err.code === "SITE_REVIEW_CHANGED"
            ? t(
                "The status changed. Reload this record.",
                "状态已变，请重新读取这笔记录。",
              )
            : t(
                "I couldn’t verify this test payment. Keep the original checkout and check again.",
                "暂时无法核实测试付款，请保留原单，稍后再核对。",
              ),
        );
    } finally {
      if (active.current === ctrl) {
        active.current = null;
        setBusy(false);
      }
    }
  }
  useEffect(() => {
    const onReturn = () => {
      if (document.hidden) {
        setLink("");
        return;
      }
      if (returning.current && navigator.onLine && !active.current) {
        returning.current = false;
        void check();
      }
    };
    window.addEventListener("focus", onReturn);
    window.addEventListener("online", onReturn);
    document.addEventListener("visibilitychange", onReturn);
    return () => {
      window.removeEventListener("focus", onReturn);
      window.removeEventListener("online", onReturn);
      document.removeEventListener("visibilitychange", onReturn);
    };
  });
  useEffect(
    () => () => {
      active.current?.abort();
      active.current = null;
    },
    [r.id],
  );
  return (
    <section
      className="commerce-order site-offers buyer-panel"
      aria-label={t("Test card checkout", "测试收银台")}
      data-read-start=""
    >
      <div className="site-heading">
        <strong>{t("Alice · Stripe test", "Alice · Stripe 试付")}</strong>
        <span role="status">
          {problem ? t("Last known status", "上次状态") + " · " : ""}
          {historyState(r, t)}
        </span>
      </div>
      <div className="buyer-item">
        <strong>{r.selected.title}</strong>
        <small>
          {r.label} · {r.selected.market} · {r.selected.item_code} ×{" "}
          {r.selected.units}
        </small>
        <div className="buyer-total">
          <span>{t("Test subtotal", "试付小计")}</span>
          <strong>{money(trial.amount)}</strong>
        </div>
      </div>
      {trial.captured != null && (
        <div className="buyer-result">
          <div className="buyer-total">
            <span>{t("Captured in test", "已核实测试扣款")}</span>
            <strong>{money(trial.captured)}</strong>
          </div>
          {!!trial.refunded && (
            <>
              <div className="buyer-total">
                <span>{t("Test refund", "测试退款")}</span>
                <b>{money(trial.refunded)}</b>
              </div>
              <div className="buyer-total">
                <span>{t("Test net", "测试净额")}</span>
                <b>{money(trial.captured - trial.refunded)}</b>
              </div>
            </>
          )}
          <small>
            {t("Test reference ending ", "测试单尾号 ")}
            {trial.reference}
          </small>
        </div>
      )}
      <p>
        {t(
          "This is a Stripe sandbox. Nothing is bought from the seller, charged to a real card or shipped.",
          "这是 Stripe 沙盒。不会向商城下单、真实扣款或发货。",
        )}
      </p>
      {unpaid && (
        <>
          <p className="site-disclosure">
            {t(
              "Use Stripe’s test Visa only. Check for the Sandbox label first. Return here to verify the result.",
              "请确认收银台标有 Sandbox，只用测试卡。回到此页会核对一次结果。",
            )}
          </p>
          <details>
            <summary>
              {t("How to fill in the test page", "测试收银台怎么填？")}
            </summary>
            <p>
              {t(
                "Select Card. Use Stripe’s public test Visa 4242 4242 4242 4242, a future expiration date and any three-digit CVC. Use fictional details. Don’t save the card.",
                "选择 Card。使用 Stripe 公开测试 Visa 4242 4242 4242 4242、未来有效期和任意三位安全码。其余填虚构资料，不要保存卡。",
              )}
            </p>
          </details>
        </>
      )}
      {r.status === "trial_checking" && (
        <p>
          {t(
            "The session is not verified. Don't start another one.",
            "创建结果尚未核实，请勿再次创建。",
          )}
        </p>
      )}
      {problem && <p role="alert">{problem}</p>}
      <div className="site-actions">
        {link && unpaid ? (
          <a
            className="primary buyer-jump"
            href={link}
            target="_blank"
            rel="noreferrer noopener"
            onClick={() => (returning.current = true)}
          >
            {t("Open Stripe test page", "打开 Stripe 测试页")}
            <ArrowUpRight size={16} />
          </a>
        ) : (
          unpaid &&
          !problem && (
            <button
              type="button"
              className="primary"
              disabled={busy}
              onClick={() => void check(true)}
            >
              {t("Continue to Stripe test", "前往 Stripe 试付")}
              <ArrowUpRight size={16} />
            </button>
          )
        )}
        {!problem ? (
          <button
            type="button"
            className="secondary"
            disabled={busy}
            onClick={() => void check()}
          >
            <RefreshCw size={15} />
            {t("Verify test payment", "核对测试付款")}
          </button>
        ) : (
          <button
            type="button"
            className="secondary"
            disabled={busy}
            onClick={reload}
          >
            {t("Reload record", "重新读取记录")}
          </button>
        )}
      </div>
      {busy && (
        <small role="status">
          {t("Checking Stripe…", "正在向 Stripe 核对…")}
        </small>
      )}
      {!problem && (
        <KeepReceipt
          key={r.id}
          record={r}
          t={t}
          update={update}
          reload={reload}
          blocked={busy}
        />
      )}
    </section>
  );
}
