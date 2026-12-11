async function request(path, options = {}) {
  const isFormData = options.body instanceof FormData;
  const headers = isFormData
    ? { ...(options.headers || {}) }
    : { "Content-Type": "application/json", ...(options.headers || {}) };

  const res = await fetch(path, { ...options, headers });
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
  listImports: () => request("/api/imports"),
  uploadImport: (file) => {
    const body = new FormData();
    body.append("file", file);
    return request("/api/imports", { method: "POST", body });
  },
  deleteImport: (filename) =>
    request(`/api/imports/${encodeURIComponent(filename)}`, { method: "DELETE" }),
  semanticStatus: () => request("/api/semantic/status"),
  semanticSync: () => request("/api/semantic/sync", { method: "POST" }),
  semanticSearch: ({ q, status, company, limit }) => {
    const params = new URLSearchParams({ q });
    if (limit) params.set("limit", String(limit));
    if (status && status !== "all") params.set("status", status);
    if (company && company.trim()) params.set("company", company.trim());
    return request(`/api/semantic/search?${params.toString()}`);
  },
  listCompanies: () => request("/api/companies"),
  updateCompanySummary: (companyName, summary) =>
    request(`/api/companies/${encodeURIComponent(companyName)}`, {
      method: "PUT",
      body: JSON.stringify({ summary }),
    }),
};
