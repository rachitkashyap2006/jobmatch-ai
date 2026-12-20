import { useEffect, useRef, useState } from "react";
import { IconFileText, IconMenu, IconPlus, IconSettings } from "./Icons.jsx";

const PAGE_TITLES = {
  overview: "Overview",
  analyze: "Analyze Resume",
  jobs: "Job Matching",
  history: "Analysis History",
  settings: "Settings",
};

export default function Topbar({
  activePage,
  resume,
  health,
  onOpenMobileMenu,
  onNavigate,
  saveHistory,
}) {
  const [menuOpen, setMenuOpen] = useState(false);
  const menuRef = useRef(null);

  useEffect(() => {
    if (!menuOpen) return;
    function onDocClick(event) {
      if (menuRef.current && !menuRef.current.contains(event.target)) {
        setMenuOpen(false);
      }
    }
    document.addEventListener("mousedown", onDocClick);
    return () => document.removeEventListener("mousedown", onDocClick);
  }, [menuOpen]);

  const statusText =
    health.status === "online"
      ? "Online"
      : health.status === "offline"
      ? "Offline"
      : "Connecting";

  return (
    <header className="topbar">
      <div className="topbar-left">
        <button
          type="button"
          className="mobile-menu-btn"
          onClick={onOpenMobileMenu}
          aria-label="Open navigation menu"
        >
          <IconMenu size={18} />
        </button>
        <div className="topbar-breadcrumb">
          <span className="topbar-parent">HireLens</span>
          <span className="topbar-sep">/</span>
          <span className="topbar-title">{PAGE_TITLES[activePage] || "Overview"}</span>
        </div>
      </div>

      <div className="topbar-right">
        {resume && (
          <div className="resume-chip" title={`Loaded resume: ${resume.name}`}>
            <IconFileText size={13} />
            <span className="resume-chip-name">{resume.name}</span>
          </div>
        )}

        <div className="status-chip" aria-label={`Service status: ${statusText}`}>
          <span className={`status-dot ${health.status}`} />
          <span>{statusText}</span>
        </div>

        {activePage !== "analyze" && (
          <button
            type="button"
            className="btn btn-primary btn-sm"
            onClick={() => onNavigate("analyze")}
          >
            <IconPlus size={14} />
            <span>Analyze</span>
          </button>
        )}

        <div className="profile-menu-wrap" ref={menuRef}>
          <button
            type="button"
            className="profile-btn"
            onClick={() => setMenuOpen((prev) => !prev)}
            aria-expanded={menuOpen}
            aria-haspopup="menu"
          >
            <span className="avatar-circle">HL</span>
            <span className="profile-label">Workspace</span>
          </button>
          {menuOpen && (
            <div className="profile-popover" role="menu">
              <div className="popover-head">
                <div className="popover-title">Local Workspace</div>
                <div className="popover-sub">
                  {saveHistory ? "History saved in this browser" : "History saving is paused"}
                </div>
              </div>
              <button
                type="button"
                className="popover-action"
                onClick={() => {
                  setMenuOpen(false);
                  onNavigate("settings");
                }}
              >
                <IconSettings size={14} />
                <span>Settings</span>
              </button>
            </div>
          )}
        </div>
      </div>
    </header>
  );
}

