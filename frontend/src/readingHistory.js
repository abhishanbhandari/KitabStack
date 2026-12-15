function historyKey() {
  try {
    const payload = localStorage.getItem("access").split(".")[1];
    const { user_id: id } = JSON.parse(atob(payload.replaceAll("-", "+").replaceAll("_", "/")));
    if (id) return `recentBooks:${id}`;
  } catch {
    return "recentBooks:guest";
  }
  return "recentBooks:guest";
}

export function readHistory() {
  try {
    const items = JSON.parse(localStorage.getItem(historyKey()) || "[]");
    return Array.isArray(items) ? items : [];
  } catch {
    return [];
  }
}

export function saveHistory(items) {
  localStorage.setItem(historyKey(), JSON.stringify(items));
}
