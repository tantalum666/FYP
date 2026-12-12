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
  const lastScrollTop = useRef(0);

  useLayoutEffect(() => {
    const node = viewport.current;
    if (!node || !content.current) return;
    const follow = () => {
      if (!followLatest.current || !node.clientHeight) return;
      const latest = content.current?.lastElementChild;
      const list = latest?.querySelector<HTMLElement>('[data-quote-list="true"]');
      let top = node.scrollHeight;
      if (latest && list) {
        const boundary = node.getBoundingClientRect().top;
        // Read a long comparison from its heading, not half-way through the
        // last item. A selected offer or payment result still follows the end.
        const start = Math.max(latest.getBoundingClientRect().top, list.getBoundingClientRect().top - 96);
        top = Math.min(top, node.scrollTop + start - boundary - 6);
      }
      node.scrollTo({ top, behavior: "instant" });
      lastScrollTop.current = node.scrollTop;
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
      onScroll={({ currentTarget: node }) => {
        if (!node.clientHeight) return;
        if (node.scrollHeight - node.scrollTop - node.clientHeight <= 2)
          followLatest.current = true;
        else if (Math.abs(node.scrollTop - lastScrollTop.current) > 1)
          followLatest.current = false;
        lastScrollTop.current = node.scrollTop;
      }}
    >
      <div className="assistant-transcript-content" ref={content}>
        {children}
      </div>
    </div>
  );
}
