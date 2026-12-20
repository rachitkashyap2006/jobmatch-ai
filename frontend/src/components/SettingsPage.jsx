import { IconRefresh, IconShield, IconTrash } from "./Icons.jsx";

export default function SettingsPage({
  settings,
  onUpdateSettings,
  health,
  onCheckHealth,
  historyCount,
  onClearHistory,
}) {
  return (
    <div className="section-stack">
      <div className="page-header">
        <div>
          <h1 className="page-title">Settings</h1>
          <p className="page-subtitle">
            Manage your learning language, history, and privacy preferences.
          </p>
        </div>
      </div>

      {/* Preferences */}
      <section className="card">
        <div className="card-header">
          <h2 className="card-title">Preferences</h2>
        </div>

        <div className="setting-row">
          <div>
            <div className="setting-label">Course video language</div>
            <div className="setting-desc">
              Default language for recommended YouTube courses.
            </div>
          </div>
          <div className="segmented" role="group" aria-label="Default video language">
            <button
              type="button"
              className={settings.videoLanguage === "english" ? "active" : ""}
              onClick={() => onUpdateSettings({ ...settings, videoLanguage: "english" })}
            >
              English
            </button>
            <button
              type="button"
              className={settings.videoLanguage === "hindi" ? "active" : ""}
              onClick={() => onUpdateSettings({ ...settings, videoLanguage: "hindi" })}
            >
              Hindi
            </button>
          </div>
        </div>

        <div className="setting-row">
          <div>
            <div className="setting-label">Save analysis history</div>
            <div className="setting-desc">
              Keep your recent scores and reports in this browser. Your resume file is never saved.
            </div>
          </div>
          <button
            type="button"
            role="switch"
            aria-checked={settings.saveHistory}
            className={`toggle ${settings.saveHistory ? "on" : ""}`}
            onClick={() =>
              onUpdateSettings({ ...settings, saveHistory: !settings.saveHistory })
            }
          >
            <span className="toggle-thumb" />
          </button>
        </div>
      </section>

      {/* Service Status */}
      <section className="card">
        <div className="card-header">
          <h2 className="card-title">Service status</h2>
          <button
            type="button"
            className="btn btn-secondary btn-sm"
            onClick={onCheckHealth}
            disabled={health.status === "checking"}
          >
            <IconRefresh size={14} />
            <span>Refresh</span>
          </button>
        </div>

        <div className="setting-row">
          <div>
            <div className="setting-label">Resume analyzer</div>
            <div className="setting-desc">Connection to the analysis service.</div>
          </div>
          <span
            className={`badge ${
              health.status === "online"
                ? "badge-success"
                : health.status === "offline"
                ? "badge-error"
                : "badge-warning"
            }`}
          >
            <span className={`status-dot ${health.status}`} />
            {health.status === "online"
              ? "Online"
              : health.status === "offline"
              ? "Offline"
              : "Connecting"}
          </span>
        </div>
      </section>

      {/* Data & Privacy */}
      <section className="card">
        <div className="card-header">
          <h2 className="card-title">Data &amp; privacy</h2>
        </div>

        <div className="setting-row">
          <div>
            <div className="setting-label">Saved analyses</div>
            <div className="setting-desc tabular-nums">
              {historyCount} {historyCount === 1 ? "report" : "reports"} stored in this browser.
            </div>
          </div>
          <button
            type="button"
            className="btn btn-danger-outline btn-sm"
            onClick={onClearHistory}
            disabled={historyCount === 0}
          >
            <IconTrash size={14} />
            <span>Clear history</span>
          </button>
        </div>

        <div className="setting-row">
          <div style={{ display: "flex", gap: 10, alignItems: "flex-start" }}>
            <IconShield size={16} style={{ color: "var(--success)", marginTop: 2, flexShrink: 0 }} />
            <div>
              <div className="setting-label">Privacy</div>
              <div className="setting-desc">
                Your resume PDF is only read while generating your report and is never stored on
                the server.
              </div>
            </div>
          </div>
        </div>
      </section>
    </div>
  );
}
