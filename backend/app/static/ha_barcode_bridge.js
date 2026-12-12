// Runs in the top-level Home Assistant frontend, not the SAVG Tracker
// Ingress iframe. This is required because the Companion app only accepts
// native external-bus commands from the main WebView frame.
(() => {
  if (window.__savgTrackerBarcodeBridgeReady) return;
  window.__savgTrackerBarcodeBridgeReady = true;

  let requestingFrame = null;
  const originalExternalBus = window.externalBus;

  if (typeof originalExternalBus === "function") {
    window.externalBus = function (rawMessage) {
      let message = rawMessage;
      try {
        if (typeof rawMessage === "string") message = JSON.parse(rawMessage);
        if (message?.type === "command" &&
            (message.command === "bar_code/scan_result" || message.command === "bar_code/aborted") &&
            requestingFrame) {
          requestingFrame.postMessage({
            type: "savgtracker-native-barcode-result",
            command: message.command,
            payload: message.payload || {}
          }, window.location.origin);
          requestingFrame = null;
        }
      } catch (_error) {
        // Preserve the Home Assistant external-bus handler for all messages.
      }
      return originalExternalBus.apply(this, arguments);
    };
  }

  window.addEventListener("message", (event) => {
    if (event.origin !== window.location.origin ||
        event.data?.type !== "savgtracker-native-barcode-request") return;

    const frame = event.source;
    if (!frame || typeof frame.postMessage !== "function") return;
    requestingFrame = frame;

    const message = {
      type: "bar_code/scan",
      payload: {
        title: "Scan game barcode",
        description: "Point your phone at the EAN or UPC barcode on the game.",
        alternative_option_label: "Cancel"
      }
    };

    try {
      if (window.externalAppV2?.postMessage) {
        window.externalAppV2.postMessage(JSON.stringify({ type: "externalBus", payload: message }));
      } else if (window.externalApp?.externalBus) {
        window.externalApp.externalBus(JSON.stringify(message));
      } else {
        requestingFrame.postMessage({
          type: "savgtracker-native-barcode-result",
          command: "unavailable",
          message: "This Home Assistant Companion app does not expose a native barcode scanner."
        }, window.location.origin);
        requestingFrame = null;
      }
    } catch (_error) {
      requestingFrame.postMessage({
        type: "savgtracker-native-barcode-result",
        command: "unavailable",
        message: "Home Assistant could not start its native barcode scanner."
      }, window.location.origin);
      requestingFrame = null;
    }
  });
})();
