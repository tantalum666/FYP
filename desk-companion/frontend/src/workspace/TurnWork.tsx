import { useEffect, useState } from "react";
import { request } from "../api";
import type { Translate } from "../types";
import type { ToolProgress } from "../replyStream";
import type { ComputerJob } from "./jobTypes";
import { jobStateLabel } from "./jobTypes";

export interface TurnWork {
  elapsed_ms: number;
  steps: {
    tool: string;
    outcome: string;
    at_ms: number;
    saved: boolean;
    risk?: string;
    source?: string;
    model?: string;
    duration_ms?: number;
  }[];
}

const names: Record<string, [string, string]> = {
  plate_summary: ["Check tasks and calendar", "核对待办和日历"],
  prepare_owner_plan: ["Prepare plan for review","准备安排，等你核对"],
  plan_calendar: ["Check calendar availability","核对日历空档"],
  plan_shopping: ["Compare shopping list on Shopify","分项比较 Shopify 商品"],
  plan_receipts: ["Check original receipts","核实原订单回执"],
  public_shop_search: ["Search Shopify Global Catalog", "查询 Shopify 商品目录"],
  shopify_variant: ["Check seller and variant", "核对商家与款式"],
  review_current_offer: ["Review the selected offer", "核对当前报价"],
  nuitee_hotel_prebook: ["Verify room and total", "核对房型和总价"],
  read_public_page: ["Read the public page", "读取公开网页"],
  browser_research_draft: ["Prepare browser task", "准备网页操作"],
  browser_research_status: ["Check browser result", "核对网页结果"],
  owner_clock: ["Read desk time", "读取桌面时间"],
  calendar_query: ["Read calendar", "查看日历"],
  weather_query: ["Look up weather", "查询天气"],
  desk_vision_open: ["Open desk vision", "打开桌面识别"],
  connected_app_query: ["Check connected app", "查询已连接应用"],
  live_flight_search: ["Search flights", "查询航班"],
  hotel_rate_search: ["Prepare hotel lookup", "整理酒店查询"],
  merchant_search: ["Check the chosen site", "核对指定网站"],
  local_hotel_request: ["Handle hotel request on this Mac", "本机处理酒店请求"],
  openai_sessions: ["OpenAI Sessions", "OpenAI 文字会话"],
  nuitee_hotel_rates: ["Look up Nuitée room rates", "Nuitée 查询房价"],
};

function duration(ms: number, t: Translate) {
  if (ms < 1000) return t(`${Math.round(ms)} ms`, `${Math.round(ms)} 毫秒`);
  const value = (ms / 1000).toFixed(ms < 10000 ? 1 : 0);
  return t(`${value} s`, `${value} 秒`);
}

/** Only the server's observations for this reply. The authoritative action card owns approvals. */
export function TurnWorkDetails({
  work,
  pending,
  job: currentJob,
  linkedJobId,
  onInspect,
  t,
}: {
  work?: TurnWork;
  pending?: ToolProgress[];
  job?: ComputerJob;
  linkedJobId?: string;
  onInspect?: () => void;
  t: Translate;
}) {
  const [open, setOpen] = useState(false);
  type JobRecord = ComputerJob & {
    history: { at: string; state: ComputerJob["state"] }[];
  };
  const [record, setRecord] = useState<JobRecord>();
  const [readFailed, setReadFailed] = useState(false);
  const jobId = currentJob?.id ?? linkedJobId,
    version = currentJob?.version;
  const job = currentJob ?? (record?.id === jobId ? record : undefined);
  useEffect(() => {
    if (!open || !jobId) return;
    let active = true;
    setReadFailed(false);
    void request<{ job: JobRecord }>(
      `/computer/jobs/${encodeURIComponent(jobId)}`,
    )
      .then(({ job: current }) => {
        if (active && current.id === jobId) setRecord(current);
      })
      .catch(() => {
        if (active) {
          setReadFailed(true);
          setRecord(undefined);
        }
      });
    return () => {
      active = false;
    };
  }, [open, jobId, version]);
  if (!work && !pending?.length && !jobId) return null;
  const steps = work?.steps ?? [];
  const reported = job?.result?.verified
    ? job.result.readback?.elapsed_seconds
    : undefined;
  const browserMs =
    typeof reported === "number" && Number.isFinite(reported) && reported >= 0
      ? reported * 1000
      : 0;
  const elapsed = duration((work?.elapsed_ms ?? 0) + browserMs, t);
  const label = (tool: string) =>
    names[tool] ? t(...names[tool]) : tool.replaceAll("_", " ");
  return (
    <details
      className="turn-work"
      onToggle={(e) => {
        setOpen(e.currentTarget.open);
        if (e.currentTarget.open) onInspect?.();
      }}
    >
      <summary>
        {work
          ? t(`Worked for ${elapsed}`, `用时 ${elapsed}`)
          : pending?.length
            ? t("Working…", "处理中…")
            : t("Work details", "工作记录")}
      </summary>
      {steps.length > 0 && (
        <ol>
          {steps.map((step, index) => (
            <li key={index}>
              <span>
                {label(step.tool)}
                {step.model && ` · ${step.model}`}
              </span>
              <span>
                {step.outcome === "ok"
                  ? step.saved
                    ? t("Saved", "已保存")
                    : step.risk === "draft"
                      ? t("Prepared for review", "已准备，待确认")
                      : t("Completed", "已完成")
                  : t("Failed", "失败")}{" "}
                · {duration(step.duration_ms ?? step.at_ms, t)}
              </span>
              {step.source?.startsWith("https://") && (
                <a href={step.source} target="_blank" rel="noreferrer">
                  {step.source}
                </a>
              )}
              {step.outcome !== "ok" && <small>{step.outcome}</small>}
            </li>
          ))}
        </ol>
      )}
      {pending?.length ? (
        <ol>
          {pending.map((step, i) => (
            <li key={i}>
              <span>{label(step.tool)}</span>
              <span>
                {step.phase === "started"
                  ? t("Working", "进行中")
                  : step.outcome && step.outcome !== "ok"
                    ? t("Failed", "失败")
                    : t("Completed", "已完成")}
              </span>
            </li>
          ))}
        </ol>
      ) : null}
      {work && browserMs > 0 && (
        <p>
          {t("Reply", "回复")} {duration(work.elapsed_ms, t)} ·{" "}
          {t("Browser", "浏览器")} {duration(browserMs, t)}
        </p>
      )}
      {job && (
        <p>
          {job.request.title} · {jobStateLabel(job.state, t)}
        </p>
      )}
      {job?.result?.verified &&
        typeof job.result.readback?.activity_count === "number" && (
          <p>
            {t(
              `${job.result.readback.activity_count} browser actions recorded`,
              `浏览器记录了 ${job.result.readback.activity_count} 步操作`,
            )}
          </p>
        )}
      {job && record?.id === job.id && (
        <ol>
          {record.history.map((event, i) => (
            <li key={i}>
              <span>{jobStateLabel(event.state, t)}</span>
              <time dateTime={event.at}>
                {new Date(event.at).toLocaleTimeString()}
              </time>
            </li>
          ))}
        </ol>
      )}
      {readFailed && (
        <p>
          {t(
            "Couldn’t read this task’s history.",
            "暂时无法读取这项任务的记录。",
          )}
        </p>
      )}
      {!currentJob &&
        record?.result?.verified &&
        record.result.readback?.report && (
          <p>{record.result.readback.report}</p>
        )}
      {work && !steps.length && !jobId && (
        <p>{t("No tool calls in this reply.", "这轮回复没有调用工具。")}</p>
      )}
    </details>
  );
}
