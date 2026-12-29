import { Check, CircleAlert, FileText, LoaderCircle, Hand, Monitor } from "lucide-react";
import { useState } from "react";
import { ApiError, errorText } from "../api";
import type { Translate } from "../types";
import {
  isDesktopAction,
  isFolderAction,
  isApplicationAction,
  jobCancellable,
  jobStateLabel,
  ownerWallCopy,
  readBackCopy,
  recoveryCopy,
  reviewAvailable,
} from "./jobTypes";
import type { ComputerJob } from "./jobTypes";
import type { JobAction } from "./jobRequests";
import { ApplicationPreview } from "./ApplicationPreview";
import { ExportLink } from "./ExportLink";
import { ComputerScreen } from "./ComputerScreen";
import { OwnerPageControls } from "./OwnerPageControls";
import { ManagedBrowserSignIn } from "./ManagedBrowserSignIn";
import { CommerceQuote } from "./CommerceQuote";
import { OpenOnDevice } from "./OpenOnDevice";

export function JobActionCard({
  job,
  t,
  busy,
  cancelling,
  fresh,
  available,
  onAction,
  compact = true,
  refreshToken,
  onContinue,
  onBuyFlight,
}: {
  job: ComputerJob;
  t: Translate;
  busy: boolean;
  cancelling: boolean;
  fresh: boolean;
  available: boolean;
  onAction: (action: JobAction) => void;
  compact?: boolean;
  refreshToken?: number;
  onContinue?: () => void;
  onBuyFlight?: (jobId: string) => void;
}) {
  const [exportError, setExportError] = useState<unknown>(null);
  const application = isApplicationAction(job.action);
  const computer = job.action === "computer_use";
  const lookupIssue = computer && job.result?.query_failure;
  const connector =
    job.request.quote_request?.kind === "flight" &&
    job.request.quote_request.provider === "kiwi";
  const signingIn =
    computer &&
    job.request.engine === "managed" &&
    job.state === "running" &&
    !!job.result?.owner_input &&
    !job.cancel_requested;
  const step = job.request.step;
  const waiting = [
    "queued",
    "running",
    "verifying",
    "cancel_requested",
  ].includes(job.state);
  const writing = [
    "save_note",
    "save_folder_file",
    "linux_note_preview",
    "application",
  ].includes(job.action);
  const destination = isFolderAction(job.action)
    ? job.request.folder_label
    : isDesktopAction(job.action)
      ? t("Linux workspace notes", "Linux 工作空间笔记")
      : t("Desk Companion notes", "Desk Companion 笔记");
  return (
    <article
      className={`assistant-action-card state-${lookupIssue ? "failed" : job.state}`}
      aria-label={job.request.title}
    >
      <header>
        {lookupIssue ? (
          <CircleAlert size={18} />
        ) : signingIn || (computer && job.result?.outcome === "needs_owner") ? (
          <Hand size={18} />
        ) : job.state === "succeeded" ? (
          <Check size={18} />
        ) : waiting ? (
          <LoaderCircle size={18} />
        ) : computer ? (
          <Monitor size={18} />
        ) : (
          <FileText size={18} />
        )}
        <div>
          <span className="action-state">
            {lookupIssue
              ? lookupIssue === "needs_owner" ? t("Needs you", "需要你接手") : t("Search failed", "查询失败")
              : signingIn
              ? t("Waiting for sign-in", "等待登录")
              : job.state === "review"
                ? t("Permission needed", "需要你的允许")
                : computer && job.state === "succeeded"
                  ? job.result?.outcome === "needs_owner"
                    ? t("Needs you", "需要你接手")
                    : t("Ready for review", "可以核对了")
                  : computer && job.state === "owner_takeover"
                    ? t("Waiting for you", "等待你接手")
                    : computer && job.state === "running"
                      ? t("Using the browser", "正在操作浏览器")
                      : jobStateLabel(job.state, t)}
          </span>
          <h4>{job.request.title}</h4>
        </div>
      </header>
      {lookupIssue && (
        <p role="status" aria-live="polite">
          {lookupIssue === "access_denied"
            ? t("The website refused access. Alice could not verify this search result.",
                "网站拒绝访问，Alice 没有核实到这次查询的结果。")
            : lookupIssue === "needs_owner"
              ? t("The site requires a step only you can complete. The result is still unknown.",
                  "网站需要你亲自操作，查询结果仍未核实。")
              : t("I couldn't verify the requested information. Check the original site or try later.",
                  "这次未能取得可核实的结果。可以打开原网站查看，或稍后重试。")}
        </p>
      )}
      {!application && !computer && (
        <p>
          {writing
            ? t("Save a new file in ", "在以下位置保存新文件：")
            : t("Check the saved file in ", "核验以下位置的已有文件：")}
          {destination}.
        </p>
      )}
      {computer && (
        <p className="computer-use-destination">
          {job.request.start_url?.startsWith("demo:")
            ? t("Local rehearsal", "本地演练")
            : job.request.start_url}{" "}
          ·{" "}
          {job.result?.readback?.data_scope === "owner_authorized_account"
            ? t("Account pages you allowed", "你允许访问的账号页面")
            : connector
              ? t("Read-only Kiwi.com flight search", "Kiwi.com 只读航班查询")
              : t("Browsing and preparation", "浏览与准备")}
        </p>
      )}
      {computer && !connector && job.request.engine === "managed" &&
        !job.result?.readback?.quote && !job.cancel_requested &&
        (job.state === "failed" || job.state === "unknown" ||
          (job.state === "succeeded" && job.result?.verified)) &&
        <OpenOnDevice request={job.request} t={t} />}
      {signingIn && (
        <ManagedBrowserSignIn job={job} refreshToken={refreshToken} t={t} />
      )}
      {computer && job.state === "review" && (
        <small>
          {connector
            ? t(
                "Kiwi.com receives only the reviewed flight search details.",
                "Kiwi.com 仅接收已核对的航班查询条件。",
              )
            : t(
                "Page screenshots are processed in the cloud. Final submissions need you.",
                "网页截图会交给云端助手处理，最终提交由你操作。",
              )}
        </small>
      )}
      {computer && job.state === "owner_takeover" && (
        <p>
          {job.result?.takeover_available
            ? t(
                ...(ownerWallCopy(job.result?.wall) ?? [
                  job.result?.needed ||
                    "This page needs you before Alice can continue.",
                  "这一页需要你处理，Alice 才能继续。",
                ]),
              )
            : t(
                "This page needs your attention. An interactive browser is not connected yet.",
                "这个网页需要你处理，目前尚未连接可接管的浏览器。",
              )}
        </p>
      )}
      {computer &&
        job.state === "owner_takeover" &&
        job.result?.phase === "held" &&
        job.result?.takeover_available && (
          <OwnerPageControls job={job} refreshToken={refreshToken} t={t} />
        )}
      {computer && job.result?.outcome === "needs_owner" && (
        <p>
          {job.result.readback?.reason === "provider_step_unavailable"
            ? t(
                "Alice could not complete this step. Check the connection before continuing.",
                "Alice 未能完成这一步，请检查连接后再继续。",
              )
            : job.request.start_url?.startsWith("demo:")
              ? t(
                  "Stopped before submission; no order or booking was made.",
                  "已停在提交前，没有下单或预订。",
                )
              : t(
                  "Complete account or submission steps on the website in your own browser.",
                  "账号或提交步骤需要在你自己的浏览器中完成。",
                )}
        </p>
      )}
      {isDesktopAction(job.action) && writing && (
        <p>
          {t(
            "Use Mousepad to save the text, then open it in Chromium to verify the result.",
            "使用 Mousepad 保存文字，再在 Chromium 中打开并核验结果。",
          )}
        </p>
      )}
      {application && step && <small>{step.filename}</small>}
      {job.state === "review" && (
        <details className="action-preview" open={!compact}>
          <summary>{t("Review content", "核对内容")}</summary>
          {application && step ? (
            <ApplicationPreview step={step} t={t} />
          ) : (
            <pre tabIndex={0}>{job.request.content}</pre>
          )}
          {computer && job.request.allowed_origins?.length ? (
            <small>
              {t("Allowed sites: ", "允许访问：")}
              {job.request.allowed_origins.join(", ")}
            </small>
          ) : null}
        </details>
      )}
      {job.state === "unknown" && (
        <p>
          {t(
            "Check the existing result before continuing.",
            "请先核验已有结果。",
          )}
        </p>
      )}
      {job.cancel_requested && job.state === "succeeded" && (
        <p>
          {computer
            ? t(
                "Earlier browser steps remain; cancellation does not undo them.",
                "先前的浏览器操作仍保留，取消不会撤销它们。",
              )
            : t(
                "The file had already been saved. Cancelling did not remove it.",
                "文件已经保存，取消没有删除它。",
              )}
        </p>
      )}
      {job.state === "expired" && (
        <p>
          {t(
            "This request expired before it ran. Ask Alice to prepare it again.",
            "请求已到期，尚未执行。可以让 Alice 重新准备。",
          )}
        </p>
      )}
      {!!job.error &&
        !["expired", "cancelled", "owner_takeover"].includes(job.state) && (
          <p className="error-message">
            {errorText(new ApiError(job.error), t)}
          </p>
        )}
      {job.state !== "succeeded" && readBackCopy(job.result?.reason) && (
        <p>{t(...readBackCopy(job.result?.reason)!)}</p>
      )}

      <div className="workspace-inline-actions">
        {computer &&
          job.request.engine !== "managed" &&
          job.result?.verified &&
          onContinue && (
            <button
              type="button"
              className="secondary"
              disabled={!fresh || busy}
              onClick={onContinue}
            >
              {t("Continue from this page", "从这个页面继续")}
            </button>
          )}
        {computer &&
          job.state === "owner_takeover" &&
          job.result?.takeover_available && (
            <button
              type="button"
              className="primary"
              disabled={busy || !fresh}
              onClick={() =>
                onAction(
                  job.result?.phase === "held" ? "hand_back" : "takeover",
                )
              }
            >
              {job.result?.phase === "held"
                ? t("Hand back", "交还给 Alice")
                : t("Take over", "我来接手")}
            </button>
          )}
        {job.state === "review" && (
          <button
            className="primary"
            disabled={
              busy ||
              !available ||
              (application && !step) ||
              !reviewAvailable(job, Date.now(), fresh)
            }
            onClick={() => onAction("approve")}
          >
            {t("Allow once", "允许这一次")}
          </button>
        )}
        {jobCancellable(job) && (
          <button
            className="secondary"
            disabled={cancelling}
            onClick={() => onAction("cancel")}
          >
            {job.state === "review"
              ? t("Not now", "暂不允许")
              : t("Stop action", "停止操作")}
          </button>
        )}
        {job.state === "unknown" && (
          <button
            className="primary"
            disabled={busy || !fresh || !available}
            onClick={() => onAction("reconcile")}
          >
            {t("Check result", "核验结果")}
          </button>
        )}
      </div>
      {computer &&
        job.request.engine !== "managed" &&
        !(
          job.state === "owner_takeover" &&
          job.result?.phase === "held" &&
          job.result?.takeover_available
        ) &&
        (job.result?.verified ||
          [
            "running",
            "verifying",
            "succeeded",
            "unknown",
            "owner_takeover",
          ].includes(job.state)) && (
          <ComputerScreen
            key={job.id}
            jobId={job.id}
            refresh={refreshToken ?? Date.parse(job.updated_at)}
            t={t}
          />
        )}
      {computer &&
        job.result?.verified &&
        (job.result.readback?.quote ? (
          <><CommerceQuote quote={job.result.readback.quote} t={t} />
            {connector && job.result.readback.quote.offer && onBuyFlight && <button type="button" className="secondary" disabled={busy || !fresh} onClick={()=>onBuyFlight(job.id)}>{t("Prepare purchase", "准备购买这张机票")}</button>}</>
        ) : (
          job.result.readback?.report && (lookupIssue ? (
            <details className="computer-use-report">
              <summary>{t("Browser report", "浏览报告")}</summary>
              <p>{job.result.readback.report}</p>
            </details>
          ) : (
            <section
              className="computer-use-report"
              aria-label={t("Research result", "查找结果")}
            >
              <p>{job.result.readback.report}</p>
            </section>
          ))
        ))}
      {application &&
        step &&
        job.state === "succeeded" &&
        job.result?.verified && (
          <div className="workspace-inline-actions">
            <ExportLink
              path={`/computer/jobs/${job.id}/artifact`}
              filename={step.filename}
              onError={setExportError}
            >
              {t("Download", "下载")}
            </ExportLink>
          </div>
        )}
      {!!exportError && (
        <p className="error-message" role="alert">
          {errorText(exportError, t)}
        </p>
      )}
      <details className="action-details">
        <summary>{t("Details", "详情")}</summary>
        {recoveryCopy(job) && <p>{t(...recoveryCopy(job)!)}</p>}
        {job.authorization && (
          <small className="action-authority">
            {job.authorization.mode === "full"
              ? t(
                  "Authorized by your full-access setting",
                  "已根据你的完整权限设置授权",
                )
              : t("Allowed once by you", "由你允许这一次")}
          </small>
        )}

        {job.state !== "review" && (
          <pre tabIndex={0}>{job.request.content}</pre>
        )}
        <p>
          {application && step
            ? step.filename
            : `${job.request.artifact_id}.${computer ? "json" : "txt"}`}
        </p>
        {job.result?.verified && (
          <>
            <p>
              {job.result.bytes} {t("bytes", "字节")}
            </p>
            <code>SHA256 {job.result.sha256}</code>
          </>
        )}
        {job.state === "review" && (
          <p>
            {t("Valid until ", "有效至 ")}
            {new Date(job.expires_at).toLocaleTimeString()}
          </p>
        )}
        {job.task_id && (
          <p>
            {t(
              "Linked to this task. The task's completion is recorded separately.",
              "已关联此事务；事务完成状态单独记录。",
            )}
          </p>
        )}
        {job.state === "succeeded" && writing && (
          <button
            className="text-button"
            disabled={busy || !fresh || !available}
            onClick={() => onAction("verify")}
          >
            {t("Check the file again", "再次核验文件")}
          </button>
        )}
      </details>
    </article>
  );
}
