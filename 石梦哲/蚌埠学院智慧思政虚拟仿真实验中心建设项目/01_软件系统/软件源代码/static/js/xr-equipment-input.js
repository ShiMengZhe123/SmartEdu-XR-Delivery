export const lessonData = id => JSON.parse(document.getElementById(id).textContent);

// Device wrappers can emit this event through their own authenticated page.
// A source is a label for the input path, not proof of a connected device.
export function equipmentInput(root, kind, source, accept) {
  const eventName = "smartedu:equipment-input";
  root.addEventListener(eventName, event => {
    const detail = event.detail;
    if (detail?.kind === kind && typeof detail.source === "string"
        && detail.source.trim() && detail.source.length <= 80) {
      accept(detail.value, detail.source);
    }
  });
  return value => root.dispatchEvent(new CustomEvent(eventName, {detail: {kind, source, value}}));
}
