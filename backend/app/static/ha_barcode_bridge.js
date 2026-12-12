// Runs in the top-level Home Assistant frontend, not the SAVG Tracker
// Ingress iframe. Native barcode results are delivered to window.externalBus
// as messages whose type is bar_code/scan_result or bar_code/aborted.
// The Companion scanner deliberately stays open after a result; the frontend
// must send bar_code/close once it has received the barcode.
(() => {
  if (window.__savgTrackerBarcodeBridgeReady) return;
  window.__savgTrackerBarcodeBridgeReady = true;

  let requestingFrame = null;
  const originalExternalBus = window.externalBus;

  const closeNativeScanner = () => {
    try {
      // External-bus messages require an id as well as a type. Without it,\n      // the Android Companion app ignores the close request.\n      const message = { id: Date.now(), type: "bar_code/close" };
      if (window.externalAppV2?.postMessage) {
        window.externalAppV2.postMessage(JSON.stringify({ type: "externalBus", payload: message }));
      } else if (window.externalApp?.externalBus) {
        window.externalApp.externalBus(JSON.stringify(message));
      }
    } catch (_error) {
      // The result is still delivered to SAVG Tracker if closing is unavailable.
    }
  };

  if (typeof originalExternalBus === "function") {
    window.externalBus = function (rawMessage) {
      let message = rawMessage;
      try {
        if (typeof rawMessage === "string") message = JSON.parse(rawMessage);
        const messageType = message?.type;
        if ((messageType === "bar_code/scan_result" || messageType === "bar_code/aborted" ||
             message?.command === "bar_code/scan_result" || message?.command === "bar_code/aborted") &&
            requestingFrame) {
          // Android Companion sends `{ type: "command", command: "bar_code/scan_result" }`.
          // Prefer the command field; `type` is only the envelope discriminator.
          const resultType = message.command || messageType;
          requestingFrame.postMessage({
            type: "savgtracker-native-barcode-result",
            command: resultType,
            payload: message.payload || {}
          }, window.location.origin);
          requestingFrame = null;
          // Home Assistant intentionally keeps its native scanner open after
          // detection so callers can decide whether to continue scanning.
          // SAVG Tracker handles one barcode per scan, so close it immediately.
          if (resultType === "bar_code/scan_result") closeNativeScanner();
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
      id: Date.now(),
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
