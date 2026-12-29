(function () {
  const surface = new URLSearchParams(location.search).get("surface");
  const manifest = surface === "phone" ? "/manifest-phone.webmanifest" :
    surface === "device" ? "/manifest-device.webmanifest" : "/manifest.webmanifest";
  if (surface === "phone") {
    document.querySelector("meta[name=apple-mobile-web-app-title]")?.setAttribute("content", "Alice");
    document.querySelector("meta[name=theme-color]")?.setAttribute("content", "#121f2b");
  }
  document.write('<link rel="manifest" href="' + manifest + '">');
  // A hashed entry module can fail before React has a chance to mount.
  // Keep fragment-based sharing links intact on a user-initiated retry.
  document.addEventListener?.("DOMContentLoaded", () => {
    document.getElementById("alice-retry")?.addEventListener("click", (event) => {
      event.preventDefault();
      location.reload();
    });
  }, { once: true });
  if ("serviceWorker" in navigator) {
    window.addEventListener("load", function () {
      navigator.serviceWorker.register("/sw.js").then(async () => {
        const worker = await navigator.serviceWorker.ready;
        const shareLanguage = () => worker.active?.postMessage({
          type: "notification-language", language: localStorage.getItem("desk.language") === "zh" ? "zh" : "en",
        });
        shareLanguage();
        new MutationObserver(shareLanguage).observe(document.documentElement, {attributes:true, attributeFilter:["lang"]});
      }).catch(() => {});
    });
  }
})();
