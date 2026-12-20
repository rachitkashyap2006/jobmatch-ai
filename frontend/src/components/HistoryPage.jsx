import { useMemo, useState } from "react";
import { formatDateTime, scoreTone } from "../utils/storage.js";
import { IconHistory, IconSearch, IconTrash } from "./Icons.jsx";

export default function HistoryPage({
  history,
  onOpenEntry,
  onDeleteEntry,
  onClearAll,
  onNavigate,
}) {
  const [query, setQuery] = useState("");
  const [typeFilter, setTypeFilter] = useState("all");
  const [sortBy, setSortBy] = useState("newest");
  const [confirmClear, setConfirmClear] = useState(false);

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    const list = history.filter((item) => {
      if (typeFilter !== "all" && item.type !== typeFilter) return false;
      if (!q) return true;
      return (
        item.fileName.toLowerCase().includes(q) ||
        (item.label || "").toLowerCase().includes(q)
      );
    });

    if (sortBy === "score-desc") {
      return [...list].sort((a, b) => b.overallScore - a.overallScore);
    }
    if (sortBy === "score-asc") {
      return [...list].sort((a, b) => a.overallScore - b.overallScore);
    }
    return list;
  }, [history, query, typeFilter, sortBy]);

  return (
    <div className="section-stack">
      <div className="page-header">
        <div>
          <h1 className="page-title">Analysis History</h1>
          <p className="page-subtitle">
            Review, compare, and reopen your previous analyses.
          </p>
        </div>
        {history.length > 0 && (
          <div className="page-header-actions">
            {confirmClear ? (
              <>
                <button
                  type="button"
                  className="btn btn-secondary btn-sm"
                  onClick={() => setConfirmClear(false)}
                >
                  Cancel
                </button>
                <button
                  type="button"
                  className="btn btn-danger-outline btn-sm"
                  onClick={() => {
                    onClearAll();
                    setConfirmClear(false);
                  }}
                >
                  Confirm clear
                </button>
              </>
            ) : (
              <button
                type="button"
                className="btn btn-danger-outline btn-sm"
                onClick={() => setConfirmClear(true)}
              >
                <IconTrash size={14} />
                <span>Clear history</span>
              </button>
            )}
          </div>
        )}
      </div>

      <section className="card">
        <div className="card-header" style={{ flexWrap: "wrap" }}>
          <div className="input-with-icon" style={{ width: 260, maxWidth: "100%" }}>
            <IconSearch size={14} />
            <input
              type="text"
              className="input"
              placeholder="Search filename or target..."
              value={query}
              onChange={(e) => setQuery(e.target.value)}
            />
          </div>

          <div className="filter-controls">
            <div className="segmented" role="group" aria-label="Filter analysis type">
              {[
                { id: "all", label: "All" },
                { id: "match", label: "JD Match" },
                { id: "jobs", label: "Job Match" },
              ].map((opt) => (
                <button
                  key={opt.id}
                  type="button"
                  className={typeFilter === opt.id ? "active" : ""}
                  onClick={() => setTypeFilter(opt.id)}
                >
                  {opt.label}
                </button>
              ))}
            </div>

            <select
              className="select"
              style={{ width: 150 }}
              value={sortBy}
              onChange={(e) => setSortBy(e.target.value)}
              aria-label="Sort analyses"
            >
              <option value="newest">Newest first</option>
              <option value="score-desc">Highest score</option>
              <option value="score-asc">Lowest score</option>
            </select>
          </div>
        </div>

        {history.length === 0 ? (
          <div className="empty-state">
            <div className="empty-icon">
              <IconHistory size={20} />
            </div>
            <div className="empty-title">No saved analyses</div>
            <p className="empty-desc">
              Once you run a job description analysis or job matching scan, results will be logged
              here for quick comparison.
            </p>
            <div className="empty-actions">
              <button
                type="button"
                className="btn btn-primary"
                onClick={() => onNavigate("analyze")}
              >
                Analyze a resume
              </button>
            </div>
          </div>
        ) : filtered.length === 0 ? (
          <div className="empty-state compact">
            <div className="empty-title">No matching records</div>
            <p className="empty-desc">Try adjusting your search or filter criteria.</p>
          </div>
        ) : (
          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Resume</th>
                  <th>Analysis target</th>
                  <th>Type</th>
                  <th>Score</th>
                  <th>Skill match</th>
                  <th>Date</th>
                  <th style={{ textAlign: "right" }}>Actions</th>
                </tr>
              </thead>
              <tbody>
                {filtered.map((entry) => (
                  <tr key={entry.id}>
                    <td>
                      <div className="table-primary">{entry.fileName}</div>
                      <div className="table-sub">
                        {entry.skillsIdentified.length} skills identified
                      </div>
                    </td>
                    <td style={{ maxWidth: 260 }}>
                      <div
                        style={{
                          overflow: "hidden",
                          textOverflow: "ellipsis",
                          whiteSpace: "nowrap",
                        }}
                        title={entry.label}
                      >
                        {entry.label}
                      </div>
                      <div className="table-sub">
                        {entry.matchedCount} matched · {entry.missingCount} missing
                      </div>
                    </td>
                    <td>
                      <span className="badge badge-neutral">
                        {entry.type === "match"
                          ? "JD Match"
                          : entry.sourceMode === "live"
                          ? "Live Jobs"
                          : "Catalog Jobs"}
                      </span>
                    </td>
                    <td>
                      <span className={`badge badge-${scoreTone(entry.overallScore)} tabular-nums`}>
                        {entry.overallScore}%
                      </span>
                    </td>
                    <td className="tabular-nums" style={{ color: "var(--text-secondary)" }}>
                      {entry.skillMatchScore}%
                    </td>
                    <td style={{ color: "var(--text-secondary)", whiteSpace: "nowrap" }}>
                      {formatDateTime(entry.timestamp)}
                    </td>
                    <td>
                      <div className="table-actions">
                        <button
                          type="button"
                          className="btn btn-secondary btn-sm"
                          onClick={() => onOpenEntry(entry)}
                        >
                          Open
                        </button>
                        <button
                          type="button"
                          className="btn btn-danger-ghost btn-sm"
                          onClick={() => onDeleteEntry(entry.id)}
                          aria-label={`Delete analysis for ${entry.fileName}`}
                        >
                          <IconTrash size={14} />
                        </button>
                      </div>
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

