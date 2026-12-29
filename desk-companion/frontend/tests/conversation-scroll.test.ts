import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { createRequire } from "node:module";
import test from "node:test";
import ts from "typescript";

// Reproduce the conversation's two renders (brief reply, then tall list)
// and Chrome's intervening scroll event without a wheel or touch gesture.
function conversation() {
  const source = readFileSync(new URL("../src/workspace/ConversationScroll.tsx", import.meta.url), "utf8");
  const compiled = ts.transpileModule(source, {
    compilerOptions: { jsx: ts.JsxEmit.ReactJSX, module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022 },
  });
  const require = createRequire(import.meta.url);
  let start: () => () => void;
  let resize: () => void;
  let list = false;
  let longAnswer = false;
  let disconnected = false;
  const exports: Record<string, any> = {};
  const react = {
    useRef: (current: unknown) => ({ current }),
    useLayoutEffect: (callback: typeof start) => { start = callback; },
  };
  class Observer {
    constructor(callback: typeof resize) { resize = callback; }
    observe() {}
    disconnect() { disconnected = true; }
  }
  new Function("exports", "require", "ResizeObserver", compiled.outputText)(
    exports, (name: string) => name === "react" ? react : require(name), Observer,
  );
  const following = { current: true };
  const { props } = exports.ConversationScroll({ children: [], followLatest: following });
  const box = {
    scrollTop: 0, clientHeight: 400, scrollHeight: 1700,
    getBoundingClientRect: () => ({ top: 190 }),
    scrollTo({ top }: { top: number }) {
      this.scrollTop = Math.max(0, Math.min(this.scrollHeight - this.clientHeight, top));
    },
  };
  const reply = {
    getBoundingClientRect: () => ({ top: 190 + 1500 - box.scrollTop }),
    querySelector: (selector: string) => {
      if (list && selector.includes("data-quote-list"))
        return { getBoundingClientRect: () => ({ top: 190 + 1560 - box.scrollTop }) };
      if (longAnswer && selector.includes("p:last-child"))
        return { offsetHeight: 830, getBoundingClientRect: () => ({ top: 190 + 1520 - box.scrollTop }) };
      return null;
    },
  };
  props.ref.current = box;
  props.children.props.ref.current = { lastElementChild: reply };
  const stop = start!();
  return {
    box, props, following, resize: () => resize!(), setList: (visible: boolean) => { list = visible; },
    showAnswer: () => { longAnswer = true; },
    stop: () => { stop(); assert.ok(disconnected); },
  };
}

test("a long final reply starts on its first line and does not pull back a reader", () => {
  const { box, props, resize, showAnswer, stop } = conversation();
  box.scrollHeight = 2360;
  showAnswer();
  resize();
  assert.equal(box.scrollTop, 1512);
  props.onWheel({ currentTarget: box, deltaY: 85 });
  box.scrollTop += 85;
  resize();
  assert.equal(box.scrollTop, 1597);
  stop();
});

test("the first item stays visible when a delayed quote replaces a short reply", () => {
  const { box, props, setList, resize, stop } = conversation();
  assert.equal(box.scrollTop, 1300);
  box.scrollHeight = 2310;
  box.scrollTop -= 85;
  props.onScroll({ currentTarget: box });
  setList(true);
  resize();
  assert.ok(box.scrollTop <= 1500 && box.scrollTop + box.clientHeight >= 1750);
  setList(false);
  resize();
  assert.equal(box.scrollTop, 1910);
  stop();
});

test("a reader inspecting a past quote keeps their place until returning to the end", () => {
  const { box, props, following, setList, resize, stop } = conversation();
  props.onWheel?.({ currentTarget: box, deltaY: -450 });
  box.scrollTop = 850;
  props.onScroll({ currentTarget: box });
  setList(true);
  box.scrollHeight += 620;
  resize();
  assert.equal(box.scrollTop, 850);
  box.scrollTop = box.scrollHeight - box.clientHeight;
  props.onScroll({ currentTarget: box });
  assert.ok(following.current);
  props.onTouchMove?.();
  box.scrollTop -= 200;
  props.onScroll({ currentTarget: box });
  resize();
  assert.equal(box.scrollTop, 1720);
  stop();
});
