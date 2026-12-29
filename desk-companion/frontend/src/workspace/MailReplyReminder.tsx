import { useEffect, useState } from "react";
import { request } from "../api";
import type { Translate } from "../types";
import { useWorkspace } from "./WorkspaceContext";
import { usePrivateMutation } from "./personal/usePrivateMutation";
import { MutationFeedback } from "./personal/MutationFeedback";
import "./mail-followups.css";

export const LOCAL_REPLY_DRAFT =
  "Thanks for the update. I'll review the details and get back to you.";

export interface MailReplyDraft {
  id: string;
  body: string;
  summary: string;
  fingerprint: string;
  expires_at: string;
  send: false;
}

export interface MailReplyReminder {
  id: string;
  task_id: string;
  task_title: string;
  fingerprint: string;
  observation_revision: number;
  summary: string;
  message_ids: string[];
  source_label: string;
  sender?: string;
  live_mailbox: false;
  count: number;
  draft_state: "none" | "pending" | "saved";
  draft: MailReplyDraft | null;
}

export function reminderIsLocal(reminder: MailReplyReminder) {
  return reminder.source_label.startsWith("Local mail sample");
}

export function MailReplyReminderCard({
  reminder,
  t,
  drafting,
  draftText,
  original,
  note,
  busy,
  onRead,
  onReread,
  onStartDraft,
  onDraftText,
  onReview,
  onDismiss,
  onDecide,
}: {
  reminder: MailReplyReminder;
  t: Translate;
  drafting: boolean;
  draftText: string;
  original: string;
  note: string;
  busy: boolean;
  onRead: () => void;
  onReread: () => void;
  onStartDraft: () => void;
  onDraftText: (value: string) => void;
  onReview: () => void;
  onDismiss: () => void;
  onDecide: (action: "confirm" | "cancel") => void;
}) {
  const messageId = reminder.message_ids[reminder.message_ids.length - 1];
  const count = reminder.count;
  return (
    <article
      className="assistant-action-card mail-reply-reminder"
      aria-label={t("Followed email reminder", "跟进邮件提醒")}
    >
      <span className="workspace-eyebrow">
        {t(
          count === 1 ? "One new reply" : `${count} new replies`,
          `${count} 封新回复`,
        )}
        {reminder.sender && (
          <span>
            {" "}
            · {t("Latest from ", "最近一封来自 ")}
            {reminder.sender}
          </span>
        )}
      </span>
      <h3>{reminder.task_title}</h3>
      <small>
        {reminderIsLocal(reminder)
          ? t(reminder.source_label, "本地邮件样本，未连接真实邮箱")
          : t(reminder.source_label, "已连接的邮箱")}
      </small>
      {!!note && <p role="status">{note}</p>}
      {!!original && (
        <blockquote>
          <small>
            {t(
              "Original message. Not saved as a memory.",
              "邮件原文。不会存成记忆。",
            )}
          </small>
          <p>{original}</p>
        </blockquote>
      )}
      {reminder.draft?.send === false && (
        <div>
          <p>
            {t(
              "Review this draft. Saving it does not send the email.",
              "请核对这份草稿。保存不会发送邮件。",
            )}
          </p>
          <p>
            <strong>{reminder.draft.summary}</strong>
          </p>
          <blockquote>{reminder.draft.body}</blockquote>
          <div className="workspace-inline-actions">
            <button
              className="primary"
              disabled={busy}
              onClick={() => onDecide("confirm")}
            >
              {t("Save draft", "保存草稿")}
            </button>
            <button
              className="secondary"
              disabled={busy}
              onClick={() => onDecide("cancel")}
            >
              {t("Discard draft", "放弃草稿")}
            </button>
          </div>
        </div>
      )}
      {reminder.draft_state === "saved" && !reminder.draft && (
        <p>{t("Draft saved. Nothing was sent.", "草稿已保存。没有发送。")}</p>
      )}
      {drafting && !reminder.draft && (
        <label>
          {t("Reply draft", "回复草稿")}
          <textarea
            value={draftText}
            disabled={busy}
            maxLength={2000}
            onChange={(event) => onDraftText(event.target.value)}
          />
        </label>
      )}
      <div className="workspace-inline-actions">
        <button
          className="secondary"
          disabled={busy || !messageId}
          onClick={onRead}
        >
          {t("Read the message", "阅读原文")}
        </button>
        <button className="secondary" disabled={busy} onClick={onReread}>
          {t("Check again", "再次核对")}
        </button>
        {!drafting && !reminder.draft && reminder.draft_state !== "saved" && (
          <button className="primary" disabled={busy} onClick={onStartDraft}>
            {t("Draft a reply", "拟一封回复")}
          </button>
        )}
        {drafting && !reminder.draft && (
          <button
            className="primary"
            disabled={busy || !draftText.trim()}
            onClick={onReview}
          >
            {t("Review draft", "核对草稿")}
          </button>
        )}
        <button className="text-button" disabled={busy} onClick={onDismiss}>
          {drafting ? t("Discard edits", "放弃编辑") : t("Not now", "暂时不用")}
        </button>
      </div>
    </article>
  );
}

export function MailReplyReminders({
  t,
  taskId,
}: {
  t: Translate;
  taskId?: string;
}) {
  const { data, offline, stale } = useWorkspace();
  const authorized =
    data?.principal.kind === "owner" && !!data.personal_context_visible;
  const visible = authorized && !offline && !stale;
  const [rows, setRows] = useState<MailReplyReminder[]>([]);
  useEffect(() => {
    if (!authorized) {
      setRows([]);
      return;
    }
    if (!visible) return;
    let generation = 0;
    const load = () => {
      const requestId = ++generation;
      const query = taskId ? `?task_id=${encodeURIComponent(taskId)}` : "";
      void request<{ reminders: MailReplyReminder[] }>(
        `/mail-followups/reminders${query}`,
      )
        .then((reply) => {
          if (requestId === generation) setRows(reply.reminders);
        })
        .catch(() => {
          if (requestId === generation) setRows([]);
        });
    };
    load();
    window.addEventListener("desk:mail-reply", load);
    return () => {
      generation++;
      window.removeEventListener("desk:mail-reply", load);
    };
  }, [authorized, visible, taskId, data?.tasks.revision]);
  if (!authorized || !rows.length) return null;
  return (
    <div className="mail-reply-reminders" hidden={!visible}>
      {rows
        .filter((row) => !taskId || row.task_id === taskId)
        .map((reminder) => (
          <ThreadReply
            key={`${reminder.id}/${reminder.fingerprint}`}
            reminder={reminder}
            t={t}
          />
        ))}
    </div>
  );
}

/** A different reply, even on the same task, must start with an empty editor
 * and no prior message body. Keep unrelated drafts mounted independently. */
function ThreadReply({
  reminder,
  t,
}: {
  reminder: MailReplyReminder;
  t: Translate;
}) {
  const [draftText, setDraftText] = useState<string | null>(null);
  const [original, setOriginal] = useState("");
  const [note, setNote] = useState("");
  const mutation = usePrivateMutation();
  function changed() {
    window.dispatchEvent(new Event("desk:mail-reply"));
  }
  return (
    <>
      <MailReplyReminderCard
        reminder={reminder}
        t={t}
        drafting={draftText !== null && reminder.draft_state === "none"}
        draftText={draftText ?? ""}
        original={original}
        note={note}
        busy={mutation.busy || mutation.pending}
        onRead={() => {
          const messageId =
            reminder.message_ids[reminder.message_ids.length - 1];
          setOriginal("");
          setNote("");
          void mutation.run<{
            read_state?: string;
            message_id?: string;
            message?: { id?: string; body?: string; subject?: string };
            error?: string;
          }>(
            `/mail-followups/${reminder.id}/reads`,
            { message_id: messageId },
            (result) => {
              if (
                result.read_state === "read" &&
                result.message_id === messageId &&
                result.message?.id === messageId
              ) {
                setOriginal(
                  result.message.body || result.message.subject || "",
                );
                setNote(
                  t(
                    "Opened the original message. It was not saved as a memory, and nothing was sent.",
                    "已打开原文，未发送邮件。",
                  ),
                );
              } else {
                setNote(
                  t(
                    "The message could not be read. That is not a confirmed new reply, and nothing was sent.",
                    "暂时读不到这封原信，请重新核对。未发送邮件。",
                  ),
                );
              }
            },
          );
        }}
        onReread={() => {
          void mutation.run<{ state?: string; sent?: boolean }>(
            `/mail-followups/${reminder.id}/reread`,
            {},
            (result) => {
              const failed =
                result.state === "failed" || result.state === "unavailable";
              const unknown = result.state === "unknown";
              if (failed || unknown) setOriginal("");
              setNote(
                unknown
                  ? t(
                      "An earlier send is unknown. Checking again did not send it.",
                      "早前的发送结果不明。再次核对没有发送。",
                    )
                  : failed
                    ? t(
                        "The check failed. That is not a confirmed new reply, and nothing was sent.",
                        "核对没有成功。这不是一次已确认的新回复，也没有发送。",
                      )
                    : t(
                        "The same reply is still on this task. Nothing was sent.",
                        "同一封回复仍在这件事务上。没有发送。",
                      ),
              );
            },
          );
        }}
        onStartDraft={() => {
          setDraftText(
            t(
              LOCAL_REPLY_DRAFT,
              "谢谢你的更新。我先核对一下细节，稍后再回复你。",
            ),
          );
        }}
        onDraftText={setDraftText}
        onReview={() => {
          if (!draftText?.trim()) return;
          const messageId =
            reminder.message_ids[reminder.message_ids.length - 1];
          void mutation.run(
            `/mail-followups/${reminder.id}/reply-drafts`,
            {
              message_id: messageId,
              fingerprint: reminder.fingerprint,
              observation_revision: reminder.observation_revision,
              summary: reminder.summary,
              body: draftText,
            },
            () => {
              setDraftText(null);
              changed();
            },
          );
        }}
        onDismiss={() => {
          if (draftText !== null) {
            setDraftText(null);
            return;
          }
          void mutation.run(
            `/mail-followups/${reminder.id}/acknowledge`,
            { observed_revision: reminder.observation_revision },
            () => changed(),
          );
        }}
        onDecide={(action) => {
          if (!reminder.draft) return;
          void mutation.run<{ sent?: boolean }>(
            `/assistant/proposals/${reminder.draft.id}/decisions`,
            { action },
            (result) => {
              setNote(
                action === "cancel"
                  ? t(
                      "Draft discarded. Nothing was sent.",
                      "草稿已放弃。没有发送。",
                    )
                  : result.sent
                    ? t(
                        "The result did not stay unsent. Check the task before trying again.",
                        "结果没有保持为未发送。请先查看事务。",
                      )
                    : "",
              );
              changed();
            },
          );
        }}
      />
      <MutationFeedback mutation={mutation} t={t} />
    </>
  );
}

export function LocalMailSample({ t }: { t: Translate }) {
  const { data, offline, stale, refresh } = useWorkspace();
  const visible =
    data?.principal.kind === "owner" &&
    !!data.personal_context_visible &&
    !offline &&
    !stale;
  const [threads, setThreads] = useState<
    { id: string; subject: string; sender: string; followed: boolean }[]
  >([]);
  const [label, setLabel] = useState("");
  const mutation = usePrivateMutation();
  useEffect(() => {
    if (!visible) return;
    let live = true;
    const load = () => {
      void request<{
        label: string;
        threads: {
          id: string;
          subject: string;
          sender: string;
          followed: boolean;
        }[];
      }>("/mail-followups/sample")
        .then((reply) => {
          if (!live) return;
          setLabel(reply.label);
          setThreads(reply.threads);
        })
        .catch(() => {
          if (live) setThreads([]);
        });
    };
    load();
    window.addEventListener("desk:mail-reply", load);
    return () => {
      live = false;
      window.removeEventListener("desk:mail-reply", load);
    };
  }, [visible]);
  if (!visible) return null;
  const followed = threads.some((thread) => thread.followed);
  return (
    <section
      className="mail-reply-sample"
      aria-label={t("Local mail sample", "本地邮件样本")}
    >
      <h3>{t("Local mail sample", "本地邮件样本")}</h3>
      <p>
        {t(
          label || "Local mail sample. Not a live mailbox.",
          "这里使用本地邮件样本，未连接真实邮箱。",
        )}
      </p>
      {threads.map((thread) => (
        <div className="workspace-inline-actions" key={thread.id}>
          <span>
            {thread.sender} · {thread.subject}
            {thread.followed ? t(" · Following", " · 跟进中") : ""}
          </span>
          {!thread.followed && (
            <button
              className="secondary"
              disabled={mutation.busy}
              onClick={() =>
                void mutation.run(
                  "/mail-followups/sample/follow",
                  { thread_id: thread.id },
                  () => {
                    window.dispatchEvent(new Event("desk:mail-reply"));
                    void refresh();
                  },
                )
              }
            >
              {t("Follow", "跟进")}
            </button>
          )}
        </div>
      ))}
      <div className="workspace-inline-actions">
        <button
          className="secondary"
          disabled={mutation.busy || !followed}
          onClick={() =>
            void mutation.run("/mail-followups/sample/replies", {}, () => {
              window.dispatchEvent(new Event("desk:mail-reply"));
              void refresh();
            })
          }
        >
          {t("Simulate a reply", "模拟一封回复")}
        </button>
      </div>
      <MutationFeedback mutation={mutation} t={t} />
    </section>
  );
}
