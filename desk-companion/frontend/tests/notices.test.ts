import assert from "node:assert/strict";
import test from "node:test";
import {
  openNotices,
  newlyArrived,
  showBrowserNotice,
  type DeskNotice,
} from "../src/workspace/notices.ts";

const notice = (state: DeskNotice["state"]): DeskNotice => ({
  id: "morning_brief-2026-10-02",
  state,
  title_en: "Morning briefing",
  title_zh: "早晨简报",
  body_en: "1 open task.",
  body_zh: "1 件事务。",
  reason_en: "Quiet hours are not in effect.",
  reason_zh: "当前不在安静时段。",
  push: { title: "Morning briefing", body: "1 open task.", tag: "morning_brief-2026-10-02" },
});

test("an open page can show one browser notification and skip duplicates", () => {
  const preview = {title: "Alice", body: "One reminder", body_zh: "一条提醒", tag: "opaque"};
  const shown: string[] = [];
  const notifier = {
    permission: "granted",
    show(title: string, options: { body: string; tag: string }) {
      shown.push(title + ":" + options.body + ":" + options.tag);
    },
  };
  assert.equal(showBrowserNotice(preview, "zh", notifier), true);
  assert.deepEqual(shown, ["Alice:一条提醒:opaque"]);
  assert.equal(
    showBrowserNotice(preview, "en", { permission: "default", show: notifier.show }),
    false,
  );
  assert.equal(showBrowserNotice(null, "en", notifier), false);
  assert.equal(openNotices([notice("open"), notice("open"), notice("dismissed")]).length, 1);
});



test("opening the inbox and filling an old page slot do not replay desktop notifications", () => {
  const item = (id: string, day: number) => ({ ...notice("open"), id, created_at: new Date(2026, 10, day).toISOString() });
  const old = [item("b", 3), item("c", 2)];
  assert.deepEqual(newlyArrived(null, old), []);
  assert.deepEqual(newlyArrived(old, [old[1], item("older", 1)]), []);
  assert.deepEqual(newlyArrived(old, [item("older", 1)]), []);
  assert.deepEqual(newlyArrived(old, [item("a", 4), ...old]).map(i => i.id), ["a"]);
});
