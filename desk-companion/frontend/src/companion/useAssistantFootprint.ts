import { useLayoutEffect, useRef } from "react";

/** Keep the phone agenda above the actual conversation, including long captions. */
export function useAssistantFootprint(enabled: boolean) {
  const panel = useRef<HTMLDivElement>(null);
  useLayoutEffect(() => {
    if (!enabled || !panel.current) return;
    const element = panel.current;
    const home = element.closest<HTMLElement>(".alice-home");
    if (!home) return;
    const transcript = element.querySelector<HTMLElement>(".assistant-conversation");
    let fieldHeight = 0;
    const measure = () => {
      const rect = element.getBoundingClientRect();
      if (!rect.height) return;
      const field = element.querySelector<HTMLTextAreaElement>(".assistant-composer textarea");
      if (field && field.clientHeight < fieldHeight && field === document.activeElement &&
          field.selectionStart === field.value.length)
        field.scrollTop = field.scrollHeight;
      fieldHeight = field?.clientHeight ?? 0;
      // Compact captions are absolutely positioned above the typing panel.
      // They grow independently when speech, a notice or a long reply arrives.
      const caption = transcript?.getBoundingClientRect();
      const top = caption?.height ? Math.min(rect.top, caption.top) : rect.top;
      home.style.setProperty(
        "--alice-conversation-space",
        `${Math.ceil(home.getBoundingClientRect().bottom - top + 10)}px`,
      );
    };
    measure();
    const observer = new ResizeObserver(measure);
    observer.observe(element);
    if (transcript) observer.observe(transcript);
    return () => {
      observer.disconnect();
      home.style.removeProperty("--alice-conversation-space");
    };
  }, [enabled]);
  return panel;
}
