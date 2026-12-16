let active = false;

const veiled = (node: HTMLElement) => node.getAttribute("aria-hidden") === "true";

function sync(node: HTMLElement) {
  const next = veiled(node);
  if (node.inert !== next) node.inert = next;
}

function scan(root: ParentNode) {
  for (const node of root.querySelectorAll<HTMLElement>("[data-veil]")) sync(node);
}

function enable() {
  if (active) return;
  active = true;
  scan(document);
  new MutationObserver((records) => {
    for (const record of records) {
      if (record.type === "attributes") {
        const node = record.target as HTMLElement;
        if (node.hasAttribute("data-veil")) sync(node);
        continue;
      }
      for (const added of record.addedNodes) {
        if (!(added instanceof HTMLElement)) continue;
        if (added.hasAttribute("data-veil")) sync(added);
        scan(added);
      }
    }
  }).observe(document.body, { subtree: true, childList: true, attributes: true, attributeFilter: ["aria-hidden"] });
}

addEventListener(
  "keydown",
  (event) => {
    if (event.key === "Tab") enable();
  },
  { capture: true },
);
