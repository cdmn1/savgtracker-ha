// Runs in the top-level Home Assistant frontend, not the SAVG Tracker
// Ingress iframe. Versioned installation is important: the HA parent page can
// outlive an add-on update, so a simple "ready" flag would leave stale bridge
// code active after the app has been upgraded.
(() => {
  const BRIDGE_VERSION = "0.1.40";
  const previous = window.__savgTrackerBarcodeBridge;
  if (previous?.version === BRIDGE_VERSION) return;
  if (previous?.messageHandler) {
    window.removeEventListener("message", previous.messageHandler);
  }
  if (previous?.wrappedExternalBus && window.externalBus === previous.wrappedExternalBus) {
    window.externalBus = previous.originalExternalBus;
  }

  let requestingFrame = null;
  let nextMessageId = 0;
  const allocateMessageId = () => {
    nextMessageId = nextMessageId >= 2147483647 ? 1 : nextMessageId + 1;
    return nextMessageId;
  };

  const originalExternalBus = previous?.originalExternalBus || window.externalBus;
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

  const wrappedExternalBus = typeof originalExternalBus === "function"
    ? function (rawMessage) {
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
      }
    : originalExternalBus;

  if (typeof originalExternalBus === "function") window.externalBus = wrappedExternalBus;

  const messageHandler = (event) => {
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
  };
  window.addEventListener("message", messageHandler);

  window.__savgTrackerBarcodeBridge = {
    version: BRIDGE_VERSION,
    messageHandler,
    originalExternalBus,
    wrappedExternalBus
  };
  window.__savgTrackerBarcodeBridgeVersion = BRIDGE_VERSION;
  window.__savgTrackerBarcodeBridgeReady = true;
})();
