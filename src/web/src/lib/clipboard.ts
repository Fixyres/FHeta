export async function copy(value: string) {
  try {
    await navigator.clipboard.writeText(value);
  } catch {
    const area = document.createElement("textarea");
    area.value = value;
    area.setAttribute("readonly", "");
    area.className = "fixed top-0 left-0 opacity-0";
    document.body.append(area);
    area.select();
    document.execCommand("copy");
    area.remove();
  }
}
