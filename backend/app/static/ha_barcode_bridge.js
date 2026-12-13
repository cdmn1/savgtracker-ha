// Runs in the top-level Home Assistant frontend, not the SAVG Tracker
// Ingress iframe. Native barcode results are delivered to window.externalBus
// as messages whose type is bar_code/scan_result or bar_code/aborted.
// The Companion scanner deliberately stays open after a result; the frontend
// must send bar_code/close once it has received the barcode.
(() => {
  if (window.__savgTrackerBarcodeBridgeReady) return;
  window.__savgTrackerBarcodeBridgeReady = true;

  let requestingFrame = null;
  let nextMessageId = 0;
  const allocateMessageId = () => {
    // Android deserializes external-bus message IDs as a signed 32-bit Int.
    // Date.now() is a 13-digit number and causes the native app to reject the
    // entire message before it can open the scanner or return a scan result.
    nextMessageId = nextMessageId >= 2147483647 ? 1 : nextMessageId + 1;
    return nextMessageId;
  };

  const originalExternalBus = window.externalBus;

  const closeNativeScanner = () => {
    try {
      const message = { id: allocateMessageId(), type: "bar_code/close" };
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
          const resultType = message.command || messageType;
          requestingFrame.postMessage({
            type: "savgtracker-native-barcode-result",
            command: resultType,
            payload: message.payload || {}
          }, window.location.origin);
          requestingFrame = null;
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
      id: allocateMessageId(),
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
