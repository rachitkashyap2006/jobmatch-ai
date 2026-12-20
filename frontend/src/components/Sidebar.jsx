import {
  HireLensMark,
  IconBriefcase,
  IconFileSearch,
  IconHistory,
  IconLayoutGrid,
  IconSettings,
  IconShield,
  IconX,
} from "./Icons.jsx";

const PRIMARY_NAV = [
  { id: "overview", label: "Overview", icon: IconLayoutGrid },
  { id: "analyze", label: "Analyze Resume", icon: IconFileSearch },
  { id: "jobs", label: "Job Matching", icon: IconBriefcase },
  { id: "history", label: "Analysis History", icon: IconHistory },
];

const SYSTEM_NAV = [{ id: "settings", label: "Settings", icon: IconSettings }];

export default function Sidebar({ activePage, onNavigate, historyCount, open, onClose }) {
  function handleNav(id) {
    onNavigate(id);
    onClose();
  }

  return (
    <>
      <div
        className={`sidebar-backdrop ${open ? "open" : ""}`}
        onClick={onClose}
        aria-hidden="true"
      />
      <aside className={`sidebar ${open ? "open" : ""}`} aria-label="Primary navigation">
        <div className="sidebar-brand">
          <button
            type="button"
            className="brand-mark"
            onClick={() => handleNav("overview")}
          >
            <span className="brand-icon">
              <HireLensMark size={18} />
            </span>
            <span>
              HireLens
              <span className="brand-sub">Resume Intelligence</span>
            </span>
          </button>
          <button
            type="button"
            className="sidebar-close"
            onClick={onClose}
            aria-label="Close navigation menu"
          >
            <IconX size={16} />
          </button>
        </div>

        <nav className="sidebar-nav">
          <div>
            <div className="nav-group-label">Workspace</div>
            <ul className="nav-list">
              {PRIMARY_NAV.map((item) => {
                const Icon = item.icon;
                const isActive = activePage === item.id;
                return (
                  <li key={item.id}>
                    <button
                      type="button"
                      className={`nav-item ${isActive ? "active" : ""}`}
                      onClick={() => handleNav(item.id)}
                      aria-current={isActive ? "page" : undefined}
                    >
                      <span className="nav-item-icon">
                        <Icon size={16} />
                      </span>
                      <span>{item.label}</span>
                      {item.id === "history" && historyCount > 0 && (
                        <span className="nav-item-badge tabular-nums">{historyCount}</span>
                      )}
                    </button>
                  </li>
                );
              })}
            </ul>
          </div>

          <div>
            <div className="nav-group-label">System</div>
            <ul className="nav-list">
              {SYSTEM_NAV.map((item) => {
                const Icon = item.icon;
                const isActive = activePage === item.id;
                return (
                  <li key={item.id}>
                    <button
                      type="button"
                      className={`nav-item ${isActive ? "active" : ""}`}
                      onClick={() => handleNav(item.id)}
                      aria-current={isActive ? "page" : undefined}
                    >
                      <span className="nav-item-icon">
                        <Icon size={16} />
                      </span>
                      <span>{item.label}</span>
                    </button>
                  </li>
                );
              })}
            </ul>
          </div>
        </nav>

        <div className="sidebar-footer">
          <div className="privacy-card">
            <div className="privacy-card-title">
              <IconShield size={14} />
              <span>Private by default</span>
            </div>
            <p>Uploaded resumes are never stored on the server.</p>
          </div>
        </div>
      </aside>
    </>
  );
}

