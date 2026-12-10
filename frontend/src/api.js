async function request(path, options = {}) {
  const res = await fetch(path, {
    headers: { "Content-Type": "application/json", ...(options.headers || {}) },
    ...options,
  });
  if (!res.ok) {
    const detail = await res.json().catch(() => ({}));
    throw new Error(detail.detail || `Request failed (${res.status})`);
  }
  if (res.status === 204) return null;
  return res.json();
}

export const api = {
  health: () => request("/api/health"),
  stats: () => request("/api/stats"),
  listApplications: () => request("/api/applications"),
  createApplication: (payload) =>
    request("/api/applications", { method: "POST", body: JSON.stringify(payload) }),
  updateApplication: (id, payload) =>
    request(`/api/applications/${id}`, { method: "PATCH", body: JSON.stringify(payload) }),
  deleteApplication: (id) =>
    request(`/api/applications/${id}`, { method: "DELETE" }),
  parsePosting: (rawText) =>
    request("/api/agent/parse", { method: "POST", body: JSON.stringify({ raw_text: rawText }) }),
};
