import React, { useEffect, useState } from "react";
import { api } from "./api";

const STATUSES = ["saved", "applied", "interviewing", "offer", "rejected", "withdrawn"];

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

export default function App() {
  const [health, setHealth] = useState(null);
  const [stats, setStats] = useState(null);
  const [apps, setApps] = useState([]);
  const [form, setForm] = useState(EMPTY_FORM);
  const [rawPosting, setRawPosting] = useState("");
  const [parsing, setParsing] = useState(false);
  const [error, setError] = useState("");

  async function refresh() {
    try {
      const [h, s, list] = await Promise.all([
        api.health(),
        api.stats(),
        api.listApplications(),
      ]);
      setHealth(h);
      setStats(s);
      setApps(list);
      setError("");
    } catch (err) {
      setError(err.message);
    }
  }

  useEffect(() => {
    refresh();
  }, []);

  async function handleParse() {
    if (rawPosting.trim().length < 10) return;
    setParsing(true);
    setError("");
    try {
      const parsed = await api.parsePosting(rawPosting);
      setForm((prev) => ({
        ...prev,
        company: parsed.company || prev.company,
        role: parsed.role || prev.role,
        location: parsed.location || prev.location,
        work_mode: parsed.work_mode || prev.work_mode,
        salary_range: parsed.salary_range || prev.salary_range,
        source: parsed.source || prev.source,
        notes: parsed.notes || prev.notes,
      }));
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
      await api.createApplication(form);
      setForm(EMPTY_FORM);
      setRawPosting("");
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
      await refresh();
    } catch (err) {
      setError(err.message);
    }
  }

  return (
    <div className="container">
      <header className="header">
        <div>
          <h1>AI Job Scanner</h1>
          <p className="subtitle">Local-first job application tracker</p>
        </div>
        {health && (
          <div className="runtime-pill" title={health.csv_path}>
            <span>Mode: <strong>{health.runtime_mode}</strong></span>
            <span>CSV: <code>{health.csv_path}</code></span>
          </div>
        )}
      </header>

      {error && <div className="error-banner">{error}</div>}

      {stats && (
        <section className="stats-grid">
          <div className="stat-card">
            <span className="stat-label">Total</span>
            <strong className="stat-value">{stats.total}</strong>
          </div>
          <div className="stat-card">
            <span className="stat-label">Last 7 Days</span>
            <strong className="stat-value">{stats.recent_7_days}</strong>
          </div>
          <div className="stat-card">
            <span className="stat-label">Interviewing</span>
            <strong className="stat-value">{stats.by_status.interviewing || 0}</strong>
          </div>
          <div className="stat-card">
            <span className="stat-label">Offers</span>
            <strong className="stat-value">{stats.by_status.offer || 0}</strong>
          </div>
        </section>
      )}

      {health?.ai_enabled && (
        <section className="panel">
          <h2>AI Quick Fill</h2>
          <textarea
            rows={4}
            placeholder="Paste a job posting here and let Gemini extract company, role, location, salary, and notes..."
            value={rawPosting}
            onChange={(e) => setRawPosting(e.target.value)}
          />
          <button type="button" onClick={handleParse} disabled={parsing || rawPosting.trim().length < 10}>
            {parsing ? "Extracting with Gemini..." : "Extract Fields with AI"}
          </button>
        </section>
      )}

      <section className="panel">
        <h2>Add Application</h2>
        <form className="form-grid" onSubmit={handleSubmit}>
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
            placeholder="Location"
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
      </section>

      <section className="panel">
        <h2>Applications ({apps.length})</h2>
        {apps.length === 0 ? (
          <p className="muted">No applications logged yet.</p>
        ) : (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Company</th>
                  <th>Role</th>
                  <th>Status</th>
                  <th>Date</th>
                  <th>Location</th>
                  <th>Salary</th>
                  <th></th>
                </tr>
              </thead>
              <tbody>
                {apps.map((app) => (
                  <tr key={app.id}>
                    <td>{app.company}</td>
                    <td>
                      {app.job_url ? (
                        <a href={app.job_url} target="_blank" rel="noreferrer">{app.role}</a>
                      ) : (
                        app.role
                      )}
                    </td>
                    <td>
                      <select
                        value={app.status}
                        onChange={(e) => handleStatusChange(app.id, e.target.value)}
                      >
                        {STATUSES.map((s) => (
                          <option key={s} value={s}>{s}</option>
                        ))}
                      </select>
                    </td>
                    <td>{app.date_applied}</td>
                    <td>{[app.location, app.work_mode].filter(Boolean).join(" · ")}</td>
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
    </div>
  );
}
