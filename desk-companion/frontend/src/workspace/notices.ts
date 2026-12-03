/** Browser notification payload. The desk does not contact a push service. */

export interface DeskNotice {
  id: string;
  created_at?: string;
  read?: boolean;
  kind?: string;
  state: string;
  title_en: string;
  title_zh: string;
  body_en: string;
  body_zh: string;
  reason_en: string;
  reason_zh: string;
  /** Present on task follow-up receipts so Inbox can open the cited task. */
  task_id?: string;
  current_agenda?: { body_en:string; body_zh:string; as_of:string; next_task:{id:string;title:string}|null };
  push: { title: string; body: string; tag: string };
}

export interface NotificationPreview {
  title: string;
  body: string;
  body_zh: string;
  tag: string;
}

export function showBrowserNotice(
  preview: NotificationPreview | null,
  language: "en" | "zh",
  notifier:
    | {
        permission: string;
        show: (title: string, options: { body: string; tag: string }) => void;
      }
    | undefined,
): boolean {
  if (
    !notifier ||
    notifier.permission !== "granted" ||
    !preview
  )
    return false;
  notifier.show(preview.title, {body: language === "zh" ? preview.body_zh : preview.body, tag: preview.tag});
  return true;
}

export function openNotices(notices: DeskNotice[]): DeskNotice[] {
  const seen = new Set<string>();
  return notices.filter((notice) => {
    if (notice.state !== "open" || seen.has(notice.id)) return false;
    seen.add(notice.id);
    return true;
  });
}


/** Both lists are newest first. Filling a vacated page slot is not a new delivery. */
export function newlyArrived(previous: DeskNotice[] | null, current: DeskNotice[]): DeskNotice[] {
  if (previous === null) return [];
  if (previous.length === 0) return current;
  const known = new Set(previous.map(item => item.id));
  const overlap = current.findIndex(item => known.has(item.id));
  if (overlap >= 0) return current.slice(0, overlap).filter(item =>
    !item.created_at || !previous[0].created_at || Date.parse(item.created_at) >= Date.parse(previous[0].created_at)
  );
  const lastTime = Date.parse(previous[0].created_at ?? "");
  return current.filter(item => Date.parse(item.created_at ?? "") > lastTime);
}
