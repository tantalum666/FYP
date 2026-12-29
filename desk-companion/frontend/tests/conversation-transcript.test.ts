import assert from "node:assert/strict";
import test from "node:test";
import {
  appendLiveTranscript,
  asksApprovalStatus,
  latestAssistantReply,
  placeCardAtReply,
  withSavedTurns,
  type ConversationTurn,
} from "../src/workspace/conversationTranscript.ts";

test("the home preview survives saving the latest answer but never surfaces an older private turn", () => {
  const local: ConversationTurn = { role: "assistant", id: "earlier", body: "Previous day" };
  const reply: ConversationTurn = { role: "assistant", id: "new", body: "Fresh answer" };
  const current = [local, reply];
  const combined = withSavedTurns([reply], current);
  assert.equal(latestAssistantReply(combined, current), reply.body);
  assert.equal(latestAssistantReply(combined, []), "");
  assert.equal(latestAssistantReply(combined, [local]), "");
});

test("restoring Shopify after a flight request never moves the old offer below the trip", () => {
  const history: ConversationTurn[] = [
    { id: "q", role: "user", body: "查两件白色 XL T 恤" },
    { id: "catalogue", role: "assistant", body: "有五个选项", at: "2026-12-12T09:45:00Z" },
    { id: "flight", role: "user", body: "31号回来" },
    { id: "reply", role: "assistant", body: "已收到行程" },
  ];
  const restored = withSavedTurns(history, [{
    id: "catalogue", role: "assistant", body: "", commerceChat: "original",
    catalogHandle: {token:"token"} as ConversationTurn["catalogHandle"],
  }]);
  assert.deepEqual(restored.map(t => t.id), history.map(t => t.id));
  assert.equal(restored[1].body, "有五个选项");
  assert.equal(restored[1].catalogHandle?.token, "token");
  assert.equal(restored[1].commerceChat, "original");
  assert.equal(restored[1].at, history[1].at);
});

test("a local purchase-history action cannot push the next payable basket out of focus", () => {
  const saved: ConversationTurn[] = [
    { id: "early", role: "assistant", body: "早先的报价" },
    { id: "request", role: "user", body: "一件白色 XL T 恤" },
    { id: "result", role: "assistant", body: "历史报价" },
  ];
  const current: ConversationTurn[] = [
    { id: 1, role: "user", body: "查看购买记录" },
    { id: 2, role: "assistant", body: "已打开购买记录" },
    saved[1],
    { ...saved[2], orderKey: "shop/basket", body: "当前报价" },
  ];
  const result = withSavedTurns(saved, current);
  assert.deepEqual(result.map(t => t.id), ["early", 1, 2, "request", "result"]);
  assert.equal(result.at(-1)?.orderKey, "shop/basket");
  assert.equal(result.at(-1)?.body, "当前报价");
  const later: ConversationTurn = { id: 3, role: "user", body: "改成两件" };
  assert.deepEqual(withSavedTurns(saved, [...current, later]), [...result, later]);
});

test("a late flight review belongs to its original spoken question", () => {
  let turns: ConversationTurn[] = [];
  for (const [caption_group, role, text] of [
    [1, "user", "广州飞温哥华"],
    [2, "user", "我想订广州的酒店"],
    [2, "assistant", "哪天入住？"],
    [3, "user", "我想买个 U 盘"],
    [3, "assistant", "你想要多大的容量？"],
  ] as const)
    turns = appendLiveTranscript(turns, "voice-test", { caption_group, role, text });
  const anchor = {
    id: "voice:voice-test:1:assistant", voiceSession: "voice-test", voiceGroup: 1,
    at: new Date().toISOString(),
  };
  let placed = placeCardAtReply(turns, anchor);
  assert.equal(placed.turns[1], placed.reply);
  assert.equal(latestAssistantReply(placed.turns), "你想要多大的容量？");
  turns = appendLiveTranscript(turns, "voice-test",
    { caption_group: 1, role: "assistant", text: "这是广州飞温哥华的价格" });
  placed = placeCardAtReply(turns, anchor);
  assert.equal(placed.reply?.body, "这是广州飞温哥华的价格");
  assert.equal(placed.turns[1], placed.reply);
  assert.equal(placed.turns.length, turns.length);
});

test("a restored review recovers its saved narration or the original time", () => {
  const turns: ConversationTurn[] = [
    { id: "saved-fare", at: "2026-12-07T06:22:00Z", role: "assistant", body: "航班报价" },
    { id: "saved-hotel", at: "2026-12-07T06:23:00Z", role: "user", body: "我想问酒店" },
    { id: "saved-usb", at: "2026-12-07T06:24:00Z", role: "assistant", body: "你要找什么 U 盘？" },
  ];
  const linked = placeCardAtReply(turns, {
    id: "previous-voice-turn", at: "2026-12-07T06:22:00Z", historyId: "saved-fare",
  });
  assert.equal(linked.reply, turns[0]);
  assert.equal(linked.turns, turns);
  const legacy = placeCardAtReply(turns, {
    id: "legacy-quote", at: "2026-12-07T06:22:20Z",
  });
  assert.equal(legacy.turns[1], legacy.reply);
  assert.equal(latestAssistantReply(legacy.turns), "你要找什么 U 盘？");
  assert.equal(placeCardAtReply(turns, undefined).reply, undefined);
  const receipt = placeCardAtReply(turns, undefined, "ticket-from-earlier-client");
  assert.equal(receipt.turns[0], receipt.reply);
  assert.equal(receipt.reply?.at, undefined);
  assert.equal(latestAssistantReply(receipt.turns), "你要找什么 U 盘？");
});

test("two spoken questions remain two exchanges and home shows only the newest answer", () => {
  let turns: ConversationTurn[] = [];
  for (const [caption_group, role, text] of [
    [0, "user", "你能说中文吗？"],
    [0, "assistant", "可以啊，我可以说中文。"],
    [1, "user", "帮我查一下明天的会议。"],
    [1, "assistant", "明天是11月9号，没有安排会议。"],
  ] as const)
    turns = appendLiveTranscript(turns, "session", {
      caption_group,
      role,
      text,
    });
  assert.equal(turns.length, 4);
  assert.equal(latestAssistantReply(turns), "明天是11月9号，没有安排会议。");
  assert.equal(turns[1].body, "可以啊，我可以说中文。");
});
test("delayed older speech updates history without replacing the current response", () => {
  let turns: ConversationTurn[] = [];
  for (const [caption_group, role, text] of [
    [0, "user", "Hi"],
    [0, "assistant", "Hello"],
    [1, "user", "Next question"],
    [1, "assistant", "Current reply"],
  ] as const)
    turns = appendLiveTranscript(turns, "s", { caption_group, role, text });
  turns = appendLiveTranscript(turns, "s", {
    caption_group: 0,
    role: "assistant",
    text: " there.",
  });
  assert.equal(turns[1].body, "Hello there.");
  assert.equal(latestAssistantReply(turns), "Current reply");
  turns = appendLiveTranscript(turns, "s", {
    caption_group: 2,
    role: "user",
    text: "New request",
  });
  assert.equal(latestAssistantReply(turns), "");
});
test("spaces, repeated words and distinct sessions are retained", () => {
  let turns: ConversationTurn[] = [];
  for (const text of ["I", " can", " can", " help."])
    turns = appendLiveTranscript(turns, "one", {
      caption_group: 0,
      role: "assistant",
      text,
    });
  turns = appendLiveTranscript(turns, "two", {
    caption_group: 0,
    role: "assistant",
    text: "Hi again",
  });
  assert.deepEqual(
    turns.map((t) => t.body),
    ["I can can help.", "Hi again"],
  );
});
test("retired fragments do not resurrect messages or displace current history", () => {
  let turns: ConversationTurn[] = [];
  for (let i = 0; i < 50; i++)
    turns = appendLiveTranscript(turns, "s", {
      caption_group: i,
      role: "assistant",
      text: String(i),
    });
  assert.equal(turns.length, 40);
  assert.equal(
    appendLiveTranscript(turns, "s", {
      caption_group: 0,
      role: "user",
      text: "late",
    }),
    turns,
  );
  assert.equal(latestAssistantReply(turns), "49");
});


test("Home shows only the approval headline and ordinary answers retain their own text", () => {
  const turn: ConversationTurn = {
    id: 1, role: "assistant", body: "1 item needs your review.\nPrivate draft details",
    approvalSummary: "1 item needs your review.", kind: "approval_status", approvalTask: "task-a",
  };
  assert.equal(latestAssistantReply([turn]), "1 item needs your review.");
  assert.equal(latestAssistantReply([turn, { id: 2, role: "assistant", body: "Hello" }]), "Hello");
  assert.equal(asksApprovalStatus("现在有什么需要我确认？"), true);
  assert.equal(asksApprovalStatus("Show the original flight options"), false);
});

test("an HKD caption replacement changes just Alice's live amount", () => {
  const first = appendLiveTranscript([], "s", { role: "user", text: "港币三千三百八十九元五角九仙", caption_group: 1 });
  const second = appendLiveTranscript(first, "s", { role: "assistant", text: "Kiwi.com 的报价", caption_group: 1 });
  const corrected = appendLiveTranscript(second, "s", {
    role: "assistant", text: "Kiwi.com 的报价为 HK$3,389.59。", caption_group: 1, caption_replace: true,
  });
  assert.equal(corrected.length, 2);
  assert.equal(corrected[0].body, first[0].body);
  assert.equal(corrected[1].body, "Kiwi.com 的报价为 HK$3,389.59。");
});
