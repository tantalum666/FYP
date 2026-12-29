import { useLayoutEffect, useRef, type ReactNode, type RefObject } from "react";

export function ConversationScroll({
  children,
  followLatest,
}: {
  children: ReactNode;
  followLatest: RefObject<boolean>;
}) {
  const viewport = useRef<HTMLDivElement>(null);
  const content = useRef<HTMLDivElement>(null);

  useLayoutEffect(() => {
    const node = viewport.current;
    if (!node || !content.current) return;
    const follow = () => {
      if (!followLatest.current || !node.clientHeight) return;
      const latest = content.current?.lastElementChild;
      const list = latest?.querySelector<HTMLElement>('[data-quote-list="true"]');
      const heading = latest?.querySelector<HTMLElement>("[data-read-start]");
      const longReply = latest?.querySelector<HTMLElement>(":scope.assistant-turn.assistant > p:last-child");
      let top = node.scrollHeight;
      if (heading) {
        top = node.scrollTop + heading.getBoundingClientRect().top - node.getBoundingClientRect().top - 8;
      } else if (longReply && longReply.offsetHeight > node.clientHeight - 16 && !list) {
        top = node.scrollTop + longReply.getBoundingClientRect().top - node.getBoundingClientRect().top - 8;
      } else if (latest && list) {
        const boundary = node.getBoundingClientRect().top;
        // Read a long comparison from its heading, not half-way through the
        // last item. A selected offer or payment result still follows the end.
        const plan = latest.querySelector<HTMLElement>(".agenda-plan");
        const start = plan && plan.offsetHeight <= node.clientHeight - 12
          ? Math.max(latest.getBoundingClientRect().top,plan.getBoundingClientRect().bottom-node.clientHeight+12)
          : Math.max(latest.getBoundingClientRect().top, list.getBoundingClientRect().top - 96);
        top = Math.min(top, node.scrollTop + start - boundary - 6);
      }
      node.scrollTo({ top, behavior: "instant" });
    };
    // Captions, job details and fonts can resize after a React commit.
    const observer = new ResizeObserver(follow);
    observer.observe(node);
    observer.observe(content.current);
    follow();
    return () => observer.disconnect();
  }, [followLatest]);

  return (
    <div
      className="assistant-conversation"
      ref={viewport}
      onWheel={({ currentTarget: node, deltaY }) => {
        if (deltaY < 0 || (deltaY > 0 && node.scrollHeight - node.scrollTop > node.clientHeight + 2))
          followLatest.current = false;
      }}
      onTouchMove={() => { followLatest.current = false; }}
      onPointerDown={({ target, currentTarget }) => {
        if (target === currentTarget) followLatest.current = false;
      }}
      onKeyDown={({ key }) => {
        if (["ArrowUp", "ArrowDown", "PageUp", "PageDown", "Home"].includes(key))
          followLatest.current = false;
      }}
      onScroll={({ currentTarget: node }) => {
        if (!node.clientHeight) return;
        // Loading a card, replacing a pending message and browser scroll
        // anchoring can all emit scroll events without reader input.
        if (node.scrollHeight - node.scrollTop - node.clientHeight <= 2)
          followLatest.current = true;
      }}
    >
      <div className="assistant-transcript-content" ref={content}>
        {children}
      </div>
    </div>
  );
}
