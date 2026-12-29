import type { Translate } from "../types";
import type { Proposal, ProposalDecisionOptions } from "./assistantTypes";
import "./computer-use.css";
import { QuoteScope } from "./CommerceQuote";
import { OpenOnDevice } from "./OpenOnDevice";

export function BrowserResearchReview({
  proposal,
  t,
  busy,
  onDecision,
}: {
  proposal: Proposal;
  t: Translate;
  busy: boolean;
  onDecision: (
    action: "confirm" | "cancel",
    options?: ProposalDecisionOptions,
  ) => void;
}) {
  const browser = proposal.data.browser;
  if (!browser) return null;
  const connector =
    browser.quote_request?.kind === "flight" &&
    browser.quote_request.provider === "kiwi";
  return (
    <article className="assistant-action-card assistant-proposal browser-research-review">
      <span className="workspace-eyebrow">
        {connector
          ? t("Kiwi.com flight search", "Kiwi.com 航班查询")
          : t("Browse the web", "浏览网页")}
      </span>
      <h3>{browser.title}</h3>
      {browser.quote_request && (
        <QuoteScope request={browser.quote_request} t={t} />
      )}
      <p style={{ overflowWrap: "anywhere" }}>
        {browser.start_url.startsWith("demo:")
          ? t("Local rehearsal", "本地演练")
          : browser.allowed_origins.join(" · ")}
      </p>
      <details>
        <summary>{t("Task details", "任务详情")}</summary>
        <p style={{ whiteSpace: "pre-wrap", overflowWrap: "anywhere" }}>
          {browser.goal}
        </p>
        <p style={{ overflowWrap: "anywhere" }}>{browser.start_url}</p>
        <p>
          {t(
            "Research and comparison only. Purchases and bookings need a separate supported step.",
            "本次用于查找与比较；下单和预订需要另行处理。",
          )}
        </p>
      </details>
      <p>{connector
        ? t("Only the shown itinerary is sent to Kiwi.com.", "仅将上述行程发给 Kiwi.com。")
        : t("OpenAI will process this task and screenshots from the listed sites.", "OpenAI 将处理本次任务和所列网站的页面截图。")}</p>
      <div className="workspace-inline-actions">
        <button
          className="primary"
          disabled={busy}
          onClick={() =>
            onDecision(
              "confirm",
              connector ? { share_itinerary: true } : { share_screen: true },
            )
          }
        >
          {connector ? t("Allow fare search", "允许查价") : t("Allow cloud browsing", "允许云端浏览")}
        </button>
        <button
          className="secondary"
          disabled={busy}
          onClick={() => onDecision("cancel")}
        >
          {t("Cancel", "取消")}
        </button>
      </div>
      {!connector && !busy && <OpenOnDevice request={browser} t={t}/>}
    </article>
  );
}
