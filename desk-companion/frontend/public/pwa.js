(function () {
  const device = new URLSearchParams(location.search).get("surface") === "device";
  const manifest = device ? "/manifest-device.webmanifest" : "/manifest.webmanifest";
  document.write('<link rel="manifest" href="' + manifest + '">');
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
