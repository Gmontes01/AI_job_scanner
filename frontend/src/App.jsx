import React, { useEffect, useMemo, useRef, useState } from "react";
import { api } from "./api";
import { MAX_COSINE_SIMILARITY, MIN_COSINE_SIMILARITY } from "./semanticConfig";

function computeSemanticFit(score) {
  const span = MAX_COSINE_SIMILARITY - MIN_COSINE_SIMILARITY;
  if (span <= 0) return 0;
  return Math.max(0, Math.min(1, (score - MIN_COSINE_SIMILARITY) / span));
}

function fitBarStyle(fit) {
  const clamped = Math.max(0, Math.min(1, fit));
  const heightPx = Math.round(5 + clamped * 31);
  const topHue = Math.round(clamped * 135);
  const bottomHue = Math.max(0, topHue - 28);
  return {
    height: `${heightPx}px`,
    background: `linear-gradient(to top, hsl(${bottomHue}, 84%, 44%), hsl(${topHue}, 84%, 52%))`,
  };
}

const STATUSES = ["saved", "applied", "interviewing", "offer", "rejected", "withdrawn"];

const STATUS_RANK = {
  offer: 0,
  interviewing: 1,
  applied: 2,
  saved: 3,
  withdrawn: 4,
  rejected: 5,
};

const TABS = [
  { id: "applied", label: "Applied Jobs" },
  { id: "unapplied", label: "Top Unapplied Jobs" },
  { id: "profile", label: "Your Profile" },
  { id: "settings", label: "Settings" },
];

const EMPTY_FORM = {
  company: "",
  role: "",
  status: "applied",
  date_applied: new Date().toISOString().slice(0, 10),
  location: "",
  work_mode: "",
  salary_range: "",
  job_url: "",
  source: "",
  notes: "",
};

function formatBytes(bytes) {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

export default function App() {
  const [activeTab, setActiveTab] = useState("home");
  const [health, setHealth] = useState(null);
  const [stats, setStats] = useState(null);
  const [apps, setApps] = useState([]);
  const [imports, setImports] = useState([]);
  const [semanticInfo, setSemanticInfo] = useState(null);
  const [companies, setCompanies] = useState([]);
  const [companyDrafts, setCompanyDrafts] = useState({});
  const [savingCompany, setSavingCompany] = useState("");
  const [companyFilterSettings, setCompanyFilterSettings] = useState("");

  const [form, setForm] = useState(EMPTY_FORM);
  const [showAddForm, setShowAddForm] = useState(false);
  const [rawPosting, setRawPosting] = useState("");
  const [parsing, setParsing] = useState(false);
  const [selectedFile, setSelectedFile] = useState(null);
  const [uploading, setUploading] = useState(false);
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");

  // Interactive dashboard filters & sorting
  const [companyQuery, setCompanyQuery] = useState("");
  const [showNonMatches, setShowNonMatches] = useState(false);
  const [statusFilter, setStatusFilter] = useState("all");
  const [sortBy, setSortBy] = useState("date_applied");
  const [sortDir, setSortDir] = useState("desc");

  // Semantic search state
  const [semanticQuery, setSemanticQuery] = useState("");
  const [semanticHits, setSemanticHits] = useState(null);
  const [searchingSemantic, setSearchingSemantic] = useState(false);
  const [syncingSemantic, setSyncingSemantic] = useState(false);

  const fileInputRef = useRef(null);

  async function refresh() {
    try {
      const [h, s, list, staged, semStatus, companyList] = await Promise.all([
        api.health(),
        api.stats(),
        api.listApplications(),
        api.listImports(),
        api.semanticStatus().catch(() => null),
        api.listCompanies().catch(() => []),
      ]);
      setHealth(h);
      setStats(s);
      setApps(list);
      setImports(staged);
      setSemanticInfo(semStatus);
      setCompanies(companyList);
      setCompanyDrafts((prev) => {
        const next = { ...prev };
        for (const c of companyList) {
          if (!(c.company_name in next)) {
            next[c.company_name] = c.summary || "";
          }
        }
        return next;
      });
      setError("");
    } catch (err) {
      setError(err.message);
    }
  }

  useEffect(() => {
    refresh();
  }, []);

  const filteredApps = useMemo(() => {
    const query = companyQuery.trim().toLowerCase();
    const statusMatched = apps.filter(
      (app) => statusFilter === "all" || app.status === statusFilter
    );

    const dir = sortDir === "asc" ? 1 : -1;
    const sortList = (items) =>
      [...items].sort((a, b) => {
        if (sortBy === "status") {
          const diff = (STATUS_RANK[a.status] ?? 99) - (STATUS_RANK[b.status] ?? 99);
          if (diff !== 0) return diff * dir;
          return b.date_applied.localeCompare(a.date_applied);
        }
        if (sortBy === "company") {
          const diff = a.company.localeCompare(b.company, undefined, { sensitivity: "base" });
          if (diff !== 0) return diff * dir;
          return b.date_applied.localeCompare(a.date_applied);
        }
        const dateDiff = a.date_applied.localeCompare(b.date_applied);
        if (dateDiff !== 0) return dateDiff * dir;
        return a.company.localeCompare(b.company, undefined, { sensitivity: "base" });
      });

    if (!query) {
      return sortList(statusMatched).map((app) => ({
        app,
        score: null,
        fit: null,
        fitTitle: "",
      }));
    }

    const matches = [];
    const nonMatches = [];
    for (const app of statusMatched) {
      if (app.company.toLowerCase().includes(query)) {
        matches.push(app);
      } else if (showNonMatches) {
        nonMatches.push(app);
      }
    }

    return [
      ...sortList(matches).map((app) => ({
        app,
        score: null,
        fit: 1.0,
        fitTitle: "Company match: Yes",
      })),
      ...sortList(nonMatches).map((app) => ({
        app,
        score: null,
        fit: 0.0,
        fitTitle: "Company match: No",
      })),
    ];
  }, [apps, companyQuery, showNonMatches, statusFilter, sortBy, sortDir]);

  const displayedRows = useMemo(() => {
    let rows;
    if (semanticHits !== null) {
      rows = semanticHits.map((hit) => {
        const search_fit = computeSemanticFit(hit.score);
        return {
          app: hit.application,
          score: hit.score,
          search_fit,
          fitTitle: `search_fit: ${(search_fit * 100).toFixed(1)}% (cosine: ${hit.score.toFixed(3)})`,
        };
      });
    } else {
      rows = filteredApps.map((item) => ({
        ...item,
        search_fit: item.fit,
      }));
    }

    if (sortBy === "search_fit" && rows.some((r) => r.search_fit !== null)) {
      const dir = sortDir === "asc" ? 1 : -1;
      return [...rows].sort(
        (a, b) => ((a.search_fit ?? -1) - (b.search_fit ?? -1)) * dir
      );
    }
    return rows;
  }, [semanticHits, filteredApps, sortBy, sortDir]);

  const hasFitBar = semanticHits !== null || companyQuery.trim().length > 0;

  const visibleCompanies = useMemo(() => {
    const q = companyFilterSettings.trim().toLowerCase();
    if (!q) return companies;
    return companies.filter((c) => c.company_name.toLowerCase().includes(q));
  }, [companies, companyFilterSettings]);

  function toggleSort(column) {
    if (column !== "search_fit") {
      setSemanticHits(null);
    }
    if (sortBy === column) {
      setSortDir((prev) => (prev === "desc" ? "asc" : "desc"));
    } else {
      setSortBy(column);
      setSortDir("desc");
    }
  }

  function sortIndicator(column) {
    if (semanticHits !== null && column !== "search_fit") return "";
    if (sortBy !== column) return " ↕";
    return sortDir === "asc" ? " ▲" : " ▼";
  }

  async function handleSemanticSearch(e) {
    e.preventDefault();
    if (!semanticQuery.trim()) {
      setSemanticHits(null);
      return;
    }
    setSearchingSemantic(true);
    setError("");
    setNotice("");
    try {
      const hits = await api.semanticSearch({
        q: semanticQuery,
        status: statusFilter,
        company: companyQuery,
      });
      setSemanticHits(hits);
      setSortBy("search_fit");
      setSortDir("desc");
      const updatedStatus = await api.semanticStatus().catch(() => null);
      if (updatedStatus) setSemanticInfo(updatedStatus);
    } catch (err) {
      setError(err.message);
    } finally {
      setSearchingSemantic(false);
    }
  }

  async function handleSemanticSync() {
    setSyncingSemantic(true);
    setError("");
    setNotice("");
    try {
      const res = await api.semanticSync();
      setNotice(
        `Semantic index synced (${res.embedded} embedded, ${res.skipped} unchanged, ${res.total_indexed} total).`
      );
      await refresh();
    } catch (err) {
      setError(err.message);
    } finally {
      setSyncingSemantic(false);
    }
  }

  async function handleSaveCompanySummary(companyName) {
    setSavingCompany(companyName);
    setError("");
    setNotice("");
    try {
      const summary = companyDrafts[companyName] ?? "";
      await api.updateCompanySummary(companyName, summary);
      setNotice(`Saved summary for "${companyName}".`);
      await refresh();
    } catch (err) {
      setError(err.message);
    } finally {
      setSavingCompany("");
    }
  }

  async function handleParse() {
    if (rawPosting.trim().length < 10) return;
    setParsing(true);
    setError("");
    try:
      const parsed = await api.parsePosting(rawPosting);
      const parsedLocation = Array.isArray(parsed.location)
        ? parsed.location.join("; ")
        : parsed.location || "";
      setForm((prev) => ({
        ...prev,
        company: parsed.company || prev.company,
        role: parsed.role || prev.role,
        location: parsedLocation || prev.location,
        work_mode: parsed.work_mode || prev.work_mode,
        salary_range: parsed.salary_range || prev.salary_range,
        source: parsed.source || prev.source,
        notes: parsed.notes || prev.notes,
      }));
      setShowAddForm(true);
    } catch (err) {
      setError(err.message);
    } finally {
      setParsing(false);
    }
  }

  async function handleSubmit(e) {
    e.preventDefault();
    setError("");
    try {
      const locations = form.location
        .split(";")
        .map((s) => s.trim())
        .filter(Boolean);
      await api.createApplication({
        ...form,
        location: locations,
      });
      setForm(EMPTY_FORM);
      setRawPosting("");
      setShowAddForm(false);
      setSemanticHits(null);
      await refresh();
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleStatusChange(id, status) {
    try {
      await api.updateApplication(id, { status });
      await refresh();
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleDelete(id) {
    try {
      await api.deleteApplication(id);
      if (semanticHits !== null) {
        setSemanticHits((prev) => prev.filter((h) => h.application.id !== id));
      }
      await refresh();
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleUpload(e) {
    e.preventDefault();
    if (!selectedFile) return;
    setUploading(true);
    setError("");
    setNotice("");
    try {
      const saved = await api.uploadImport(selectedFile);
      setSelectedFile(null);
      if (fileInputRef.current) fileInputRef.current.value = "";
      setNotice(`Imported "${saved.filename}" into _imported_job_search_data.`);
      await refresh();
    } catch (err) {
      setError(err.message);
    } finally {
      setUploading(false);
    }
  }

  async function handleDeleteImport(filename) {
    setError("");
    setNotice("");
    try {
      await api.deleteImport(filename);
      await refresh();
    } catch (err) {
      setError(err.message);
    }
  }

  return (
    <div className="app-shell">
      <div className="main-content">
        <header className="header">
          <button
            type="button"
            className="brand-button"
            onClick={() => setActiveTab("home")}
          >
            <h1>AI Job Scanner</h1>
          </button>
        </header>

        {error && <div className="error-banner">{error}</div>}
        {notice && <div className="notice-banner">{notice}</div>}

        {activeTab === "home" && <main className="blank-page" />}

        {activeTab === "applied" && (
          <>
            {stats && (
              <section className="stats-grid">
                <button
                  type="button"
                  className={`stat-card stat-button ${statusFilter === "all" ? "selected" : ""}`}
                  onClick={() => {
                    setStatusFilter("all");
                    setSemanticHits(null);
                  }}
                >
                  <span className="stat-label">Total</span>
                  <strong className="stat-value">{stats.total}</strong>
                </button>
                <div className="stat-card">
                  <span className="stat-label">Last 7 Days</span>
                  <strong className="stat-value">{stats.recent_7_days}</strong>
                </div>
                <button
                  type="button"
                  className={`stat-card stat-button ${statusFilter === "interviewing" ? "selected" : ""}`}
                  onClick={() => {
                    setStatusFilter((prev) => (prev === "interviewing" ? "all" : "interviewing"));
                    setSemanticHits(null);
                  }}
                >
                  <span className="stat-label">Interviewing</span>
                  <strong className="stat-value">{stats.by_status.interviewing || 0}</strong>
                </button>
                <button
                  type="button"
                  className={`stat-card stat-button ${statusFilter === "offer" ? "selected" : ""}`}
                  onClick={() => {
                    setStatusFilter((prev) => (prev === "offer" ? "all" : "offer"));
                    setSemanticHits(null);
                  }}
                >
                  <span className="stat-label">Offers</span>
                  <strong className="stat-value">{stats.by_status.offer || 0}</strong>
                </button>
              </section>
            )}

            {stats && stats.total > 0 && (
              <section className="panel compact-panel">
                <div className="breakdown-header">
                  <span className="stat-label">Pipeline Breakdown</span>
                  <div className="status-chips">
                    <button
                      type="button"
                      className={`chip ${statusFilter === "all" ? "active" : ""}`}
                      onClick={() => {
                        setStatusFilter("all");
                        setSemanticHits(null);
                      }}
                    >
                      All ({stats.total})
                    </button>
                    {STATUSES.map((s) => {
                      const count = stats.by_status[s] || 0;
                      if (count === 0) return null;
                      return (
                        <button
                          key={s}
                          type="button"
                          className={`chip status-${s} ${statusFilter === s ? "active" : ""}`}
                          onClick={() => {
                            setStatusFilter((prev) => (prev === s ? "all" : s));
                            setSemanticHits(null);
                          }}
                        >
                          {s} ({count})
                        </button>
                      );
                    })}
                  </div>
                </div>
                <div className="breakdown-bar" aria-label="Application status distribution">
                  {STATUSES.map((s) => {
                    const count = stats.by_status[s] || 0;
                    if (count === 0) return null;
                    const pct = (count / stats.total) * 100;
                    return (
                      <div
                        key={s}
                        className={`bar-seg status-bg-${s}`}
                        style={{ width: `${pct}%` }}
                        title={`${s}: ${count} (${pct.toFixed(0)}%)`}
                      />
                    );
                  })}
                </div>
              </section>
            )}

            {health?.ai_enabled && (
              <section className="panel">
                <h2>AI Quick Fill</h2>
                <textarea
                  rows={4}
                  placeholder="Paste a job posting here and let AI extract company, role, location, salary, and notes..."
                  value={rawPosting}
                  onChange={(e) => setRawPosting(e.target.value)}
                />
                <button
                  type="button"
                  onClick={handleParse}
                  disabled={parsing || rawPosting.trim().length < 10}
                >
                  {parsing ? "Extracting with AI..." : "Extract Fields with AI"}
                </button>
              </section>
            )}

            <section className="panel">
              <div className="panel-header-row">
                <h2>
                  Applications{" "}
                  <span className="muted-count">
                    ({displayedRows.length}
                    {displayedRows.length !== apps.length ? ` of ${apps.length}` : ""})
                  </span>
                </h2>
                <button
                  type="button"
                  className="primary"
                  onClick={() => setShowAddForm((prev) => !prev)}
                >
                  {showAddForm ? "Close Form" : "+ Add Application"}
                </button>
              </div>

              {showAddForm && (
                <form className="form-grid add-form-box" onSubmit={handleSubmit}>
                  <input
                    required
                    placeholder="Company *"
                    value={form.company}
                    onChange={(e) => setForm({ ...form, company: e.target.value })}
                  />
                  <input
                    required
                    placeholder="Role *"
                    value={form.role}
                    onChange={(e) => setForm({ ...form, role: e.target.value })}
                  />
                  <select
                    value={form.status}
                    onChange={(e) => setForm({ ...form, status: e.target.value })}
                  >
                    {STATUSES.map((s) => (
                      <option key={s} value={s}>{s}</option>
                    ))}
                  </select>
                  <input
                    type="date"
                    value={form.date_applied}
                    onChange={(e) => setForm({ ...form, date_applied: e.target.value })}
                  />
                  <input
                    placeholder="Location(s) (separate cities with ;)"
                    value={form.location}
                    onChange={(e) => setForm({ ...form, location: e.target.value })}
                  />
                  <input
                    placeholder="Work mode (Remote / Hybrid / On-site)"
                    value={form.work_mode}
                    onChange={(e) => setForm({ ...form, work_mode: e.target.value })}
                  />
                  <input
                    placeholder="Salary range"
                    value={form.salary_range}
                    onChange={(e) => setForm({ ...form, salary_range: e.target.value })}
                  />
                  <input
                    placeholder="Job URL"
                    value={form.job_url}
                    onChange={(e) => setForm({ ...form, job_url: e.target.value })}
                  />
                  <input
                    className="span-2"
                    placeholder="Notes"
                    value={form.notes}
                    onChange={(e) => setForm({ ...form, notes: e.target.value })}
                  />
                  <button type="submit" className="primary">Save Application</button>
                </form>
              )}

              <form className="semantic-bar" onSubmit={handleSemanticSearch}>
                <input
                  type="search"
                  placeholder="Semantic role search (e.g. quant trading, ML infrastructure, energy markets)..."
                  value={semanticQuery}
                  onChange={(e) => setSemanticQuery(e.target.value)}
                />
                <button
                  type="submit"
                  className="primary"
                  disabled={searchingSemantic || !semanticQuery.trim()}
                >
                  {searchingSemantic ? "Searching..." : "Semantic Search"}
                </button>
                {semanticHits !== null && (
                  <button
                    type="button"
                    onClick={() => {
                      setSemanticHits(null);
                      setSemanticQuery("");
                    }}
                  >
                    Clear Match
                  </button>
                )}
                <button
                  type="button"
                  onClick={handleSemanticSync}
                  disabled={syncingSemantic}
                  title="Embed new or updated applications into applications_semantic.db"
                >
                  {syncingSemantic
                    ? "Syncing..."
                    : semanticInfo
                      ? `Sync Index (${semanticInfo.indexed_count}/${semanticInfo.total_applications})`
                      : "Sync Index"}
                </button>
              </form>

              <div className="dashboard-toolbar">
                <div className="search-box">
                  <input
                    type="search"
                    placeholder="Filter by company..."
                    value={companyQuery}
                    onChange={(e) => {
                      setCompanyQuery(e.target.value);
                      setSemanticHits(null);
                    }}
                  />
                </div>
                <div className="toolbar-controls">
                  {companyQuery.trim() && semanticHits === null && (
                    <label className="control-group checkbox-group">
                      <input
                        type="checkbox"
                        checked={showNonMatches}
                        onChange={(e) => setShowNonMatches(e.target.checked)}
                      />
                      <span>Show non-matches</span>
                    </label>
                  )}
                  <label className="control-group">
                    <span>Status</span>
                    <select
                      value={statusFilter}
                      onChange={(e) => {
                        setStatusFilter(e.target.value);
                        setSemanticHits(null);
                      }}
                    >
                      <option value="all">All statuses</option>
                      {STATUSES.map((s) => (
                        <option key={s} value={s}>{s}</option>
                      ))}
                    </select>
                  </label>
                  <label className="control-group">
                    <span>Sort by</span>
                    <select
                      value={sortBy}
                      onChange={(e) => {
                        setSortBy(e.target.value);
                        setSortDir("desc");
                        setSemanticHits(null);
                      }}
                    >
                      <option value="date_applied">Date Applied</option>
                      <option value="status">Status</option>
                      <option value="company">Company</option>
                    </select>
                  </label>
                  {(companyQuery || statusFilter !== "all" || semanticHits !== null) && (
                    <button
                      type="button"
                      onClick={() => {
                        setCompanyQuery("");
                        setStatusFilter("all");
                        setSemanticQuery("");
                        setSemanticHits(null);
                      }}
                    >
                      Reset
                    </button>
                  )}
                </div>
              </div>

              {displayedRows.length === 0 ? (
                <p className="muted">
                  {apps.length === 0
                    ? "No applications logged yet."
                    : "No applications match the current search/filter."}
                </p>
              ) : (
                <div className="table-wrap">
                  <table>
                    <thead>
                      <tr>
                        {hasFitBar && (
                          <th className="fit-col-header">
                            <button
                              type="button"
                              className="th-sort"
                              onClick={() => toggleSort("search_fit")}
                            >
                              Search Fit{sortIndicator("search_fit")}
                            </button>
                          </th>
                        )}
                        <th>
                          <button
                            type="button"
                            className="th-sort"
                            onClick={() => toggleSort("company")}
                          >
                            Company{sortIndicator("company")}
                          </button>
                        </th>
                        <th>Role</th>
                        <th>
                          <button
                            type="button"
                            className="th-sort"
                            onClick={() => toggleSort("status")}
                          >
                            Status{sortIndicator("status")}
                          </button>
                        </th>
                        <th>
                          <button
                            type="button"
                            className="th-sort"
                            onClick={() => toggleSort("date_applied")}
                          >
                            Date{sortIndicator("date_applied")}
                          </button>
                        </th>
                        <th>Location</th>
                        <th>Work Mode</th>
                        <th>Salary</th>
                        <th></th>
                      </tr>
                    </thead>
                    <tbody>
                      {displayedRows.map(({ app, search_fit, fitTitle }) => (
                        <tr key={app.id}>
                          {hasFitBar && (
                            <td className="fit-cell nowrap" title={fitTitle}>
                              <div className="search-fit-wrap">
                                <div className="fit-bar-track">
                                  <div
                                    className="fit-bar-fill"
                                    style={fitBarStyle(search_fit ?? 0)}
                                  />
                                </div>
                                <span className="search-fit-value">
                                  {((search_fit ?? 0) * 100).toFixed(0)}%
                                </span>
                              </div>
                            </td>
                          )}
                          <td className="company-cell">{app.company}</td>
                          <td>
                            {app.job_url ? (
                              <a href={app.job_url} target="_blank" rel="noreferrer">{app.role}</a>
                            ) : (
                              app.role
                            )}
                          </td>
                          <td>
                            <select
                              className={`status-select status-border-${app.status}`}
                              value={app.status}
                              onChange={(e) => handleStatusChange(app.id, e.target.value)}
                            >
                              {STATUSES.map((s) => (
                                <option key={s} value={s}>{s}</option>
                              ))}
                            </select>
                          </td>
                          <td className="nowrap">{app.date_applied}</td>
                          <td>
                            {Array.isArray(app.location) && app.location.length > 0 ? (
                              <div className="location-pills">
                                {app.location.map((city) => (
                                  <span key={city} className="location-pill">
                                    {city}
                                  </span>
                                ))}
                              </div>
                            ) : (
                              ""
                            )}
                          </td>
                          <td className="nowrap">{app.work_mode}</td>
                          <td>{app.salary_range}</td>
                          <td>
                            <button
                              type="button"
                              className="danger"
                              onClick={() => handleDelete(app.id)}
                            >
                              Delete
                            </button>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </section>
          </>
        )}

        {activeTab === "unapplied" && <main className="blank-page" />}

        {activeTab === "profile" && <main className="blank-page" />}

        {activeTab === "settings" && (
          <>
            <section className="panel">
              <h2>Import Spreadsheet</h2>
              <p className="muted">
                Upload a local <code>.csv</code> or <code>.xlsx</code> file into{" "}
                <code>_imported_job_search_data</code> so an AI agent can transform it into the
                standardized application format.
              </p>
              <form className="import-form" onSubmit={handleUpload}>
                <input
                  ref={fileInputRef}
                  type="file"
                  accept=".csv,.xlsx"
                  onChange={(e) => setSelectedFile(e.target.files?.[0] || null)}
                />
                <button
                  type="submit"
                  className="primary"
                  disabled={!selectedFile || uploading}
                >
                  {uploading ? "Importing..." : "Import File"}
                </button>
              </form>
            </section>

            <section className="panel">
              <h2>_imported_job_search_data ({imports.length})</h2>
              {imports.length === 0 ? (
                <p className="muted">No files imported yet.</p>
              ) : (
                <div className="table-wrap">
                  <table>
                    <thead>
                      <tr>
                        <th>File</th>
                        <th>Type</th>
                        <th>Size</th>
                        <th>Imported</th>
                        <th></th>
                      </tr>
                    </thead>
                    <tbody>
                      {imports.map((item) => (
                        <tr key={item.filename}>
                          <td>{item.filename}</td>
                          <td><span className="ext-pill">{item.extension}</span></td>
                          <td>{formatBytes(item.size_bytes)}</td>
                          <td>{new Date(item.uploaded_at).toLocaleString()}</td>
                          <td>
                            <button
                              type="button"
                              className="danger"
                              onClick={() => handleDeleteImport(item.filename)}
                            >
                              Remove
                            </button>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </section>

            <section className="panel">
              <div className="panel-header-row">
                <h2>Company Summaries ({companies.length})</h2>
                <input
                  type="search"
                  placeholder="Filter companies..."
                  value={companyFilterSettings}
                  onChange={(e) => setCompanyFilterSettings(e.target.value)}
                />
              </div>
              <p className="muted">
                Add a brief summary for each company to enrich semantic role search embeddings.
              </p>
              {visibleCompanies.length === 0 ? (
                <p className="muted">No companies found.</p>
              ) : (
                <div className="company-summary-list">
                  {visibleCompanies.map((c) => (
                    <div key={c.company_name} className="company-summary-row">
                      <span className="company-cell">{c.company_name}</span>
                      <input
                        placeholder="Short company context (e.g. quantitative hedge fund, AI research lab, grid operator)..."
                        value={companyDrafts[c.company_name] ?? ""}
                        onChange={(e) =>
                          setCompanyDrafts((prev) => ({
                            ...prev,
                            [c.company_name]: e.target.value,
                          }))
                        }
                      />
                      <button
                        type="button"
                        className="primary"
                        disabled={savingCompany === c.company_name}
                        onClick={() => handleSaveCompanySummary(c.company_name)}
                      >
                        {savingCompany === c.company_name ? "Saving..." : "Save"}
                      </button>
                    </div>
                  ))}
                </div>
              )}
            </section>
          </>
        )}
      </div>

      <aside className="sidebar" aria-label="Main navigation">
        <nav className="sidebar-nav">
          {TABS.map((tab) => (
            <button
              key={tab.id}
              type="button"
              className={`sidebar-tab ${activeTab === tab.id ? "active" : ""}`}
              onClick={() => setActiveTab(tab.id)}
            >
              {tab.label}
            </button>
          ))}
        </nav>
      </aside>
    </div>
  );
}
