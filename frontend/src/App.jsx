import { useCallback, useEffect, useState } from "react";
import "./App.css";
import { checkHealth } from "./api.js";
import AnalyzePage from "./components/AnalyzePage.jsx";
import HistoryPage from "./components/HistoryPage.jsx";
import JobMatchingPage from "./components/JobMatchingPage.jsx";
import OverviewPage from "./components/OverviewPage.jsx";
import SettingsPage from "./components/SettingsPage.jsx";
import Sidebar from "./components/Sidebar.jsx";
import Topbar from "./components/Topbar.jsx";
import {
  clearStoredHistory,
  createJobHistoryEntry,
  createMatchHistoryEntry,
  formatDateTime,
  loadHistory,
  loadSettings,
  persistHistory,
  saveSettings,
} from "./utils/storage.js";

const VALID_PAGES = new Set(["overview", "analyze", "jobs", "history", "settings"]);

function pageFromHash() {
  const raw = window.location.hash.replace(/^#\/?/, "").toLowerCase();
  return VALID_PAGES.has(raw) ? raw : "overview";
}

export default function App() {
  const [activePage, setActivePage] = useState(pageFromHash);
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  const [settings, setSettings] = useState(loadSettings);
  const [history, setHistory] = useState(loadHistory);

  const [resume, setResume] = useState(null);
  const [jobDescription, setJobDescription] = useState("");
  const [matchResult, setMatchResult] = useState(null);
  const [matchSourceLabel, setMatchSourceLabel] = useState("");
  const [jobResult, setJobResult] = useState(null);
  const [jobSourceLabel, setJobSourceLabel] = useState("");

  const [health, setHealth] = useState({ status: "checking", jobsLoaded: null });

  const refreshHealth = useCallback(async () => {
    setHealth((prev) => ({ ...prev, status: "checking" }));
    try {
      const data = await checkHealth();
      setHealth({
        status: data?.status === "ok" ? "online" : "offline",
        jobsLoaded: data?.jobs_loaded ?? 0,
      });
    } catch {
      setHealth({ status: "offline", jobsLoaded: null });
    }
  }, []);

  useEffect(() => {
    let active = true;
    checkHealth()
      .then((data) => {
        if (!active) return;
        setHealth({
          status: data?.status === "ok" ? "online" : "offline",
          jobsLoaded: data?.jobs_loaded ?? 0,
        });
      })
      .catch(() => {
        if (!active) return;
        setHealth({ status: "offline", jobsLoaded: null });
      });
    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    function onHashChange() {
      setActivePage(pageFromHash());
    }
    window.addEventListener("hashchange", onHashChange);
    return () => window.removeEventListener("hashchange", onHashChange);
  }, []);

  function navigate(page) {
    const target = VALID_PAGES.has(page) ? page : "overview";
    setActivePage(target);
    if (window.location.hash !== `#${target}`) {
      window.location.hash = target;
    }
    window.scrollTo({ top: 0, behavior: "instant" });
  }

  function updateSettings(next) {
    setSettings(next);
    saveSettings(next);
  }

  function changeLanguage(newLanguage) {
    updateSettings({ ...settings, videoLanguage: newLanguage });
  }

  function handleSelectResume(file) {
    setResume(file);
    setMatchResult(null);
    setMatchSourceLabel("");
    setJobResult(null);
    setJobSourceLabel("");
  }

  function handleRemoveResume() {
    setResume(null);
    setMatchResult(null);
    setMatchSourceLabel("");
    setJobResult(null);
    setJobSourceLabel("");
  }

  function pushHistory(entry) {
    if (!settings.saveHistory) return;
    setHistory((prev) => {
      const next = [entry, ...prev].slice(0, 30);
      persistHistory(next);
      return next;
    });
  }

  function handleMatchResult(data, meta) {
    setMatchResult(data);
    setMatchSourceLabel("");
    const entry = createMatchHistoryEntry({
      fileName: meta.fileName,
      fileSize: meta.fileSize,
      jobDescription: meta.jobDescription,
      result: data,
    });
    pushHistory(entry);
  }

  function handleJobResult(data, meta) {
    setJobResult(data);
    setJobSourceLabel("");
    const entry = createJobHistoryEntry({
      fileName: meta.fileName,
      fileSize: meta.fileSize,
      result: data,
    });
    pushHistory(entry);
  }

  function handleOpenHistoryEntry(entry) {
    const when = formatDateTime(entry.timestamp);
    if (entry.type === "match") {
      setMatchResult(entry.result);
      if (entry.jobDescription) setJobDescription(entry.jobDescription);
      setMatchSourceLabel(`Viewing saved analysis for ${entry.fileName} from ${when}.`);
      navigate("analyze");
    } else {
      setJobResult(entry.result);
      setJobSourceLabel(`Viewing saved job matches for ${entry.fileName} from ${when}.`);
      navigate("jobs");
    }
  }

  function handleDeleteHistoryEntry(id) {
    setHistory((prev) => {
      const next = prev.filter((item) => item.id !== id);
      persistHistory(next);
      return next;
    });
  }

  function handleClearHistory() {
    setHistory([]);
    clearStoredHistory();
  }

  return (
    <div className="app-shell">
      <Sidebar
        activePage={activePage}
        onNavigate={navigate}
        historyCount={history.length}
        open={mobileMenuOpen}
        onClose={() => setMobileMenuOpen(false)}
      />

      <div className="app-main">
        <Topbar
          activePage={activePage}
          resume={resume}
          health={health}
          onOpenMobileMenu={() => setMobileMenuOpen(true)}
          onNavigate={navigate}
          saveHistory={settings.saveHistory}
        />

        <main className="page-content">
          {activePage === "overview" && (
            <OverviewPage
              history={history}
              resume={resume}
              onSelectResume={handleSelectResume}
              onRemoveResume={handleRemoveResume}
              onNavigate={navigate}
              onOpenHistoryEntry={handleOpenHistoryEntry}
            />
          )}

          {activePage === "analyze" && (
            <AnalyzePage
              resume={resume}
              onSelectResume={handleSelectResume}
              onRemoveResume={handleRemoveResume}
              jobDescription={jobDescription}
              onJobDescriptionChange={setJobDescription}
              result={matchResult}
              resultSourceLabel={matchSourceLabel}
              onResult={handleMatchResult}
              language={settings.videoLanguage}
              onLanguageChange={changeLanguage}
            />
          )}

          {activePage === "jobs" && (
            <JobMatchingPage
              resume={resume}
              onSelectResume={handleSelectResume}
              onRemoveResume={handleRemoveResume}
              result={jobResult}
              resultSourceLabel={jobSourceLabel}
              onResult={handleJobResult}
              language={settings.videoLanguage}
              onLanguageChange={changeLanguage}
            />
          )}

          {activePage === "history" && (
            <HistoryPage
              history={history}
              onOpenEntry={handleOpenHistoryEntry}
              onDeleteEntry={handleDeleteHistoryEntry}
              onClearAll={handleClearHistory}
              onNavigate={navigate}
            />
          )}

          {activePage === "settings" && (
            <SettingsPage
              settings={settings}
              onUpdateSettings={updateSettings}
              health={health}
              onCheckHealth={refreshHealth}
              historyCount={history.length}
              onClearHistory={handleClearHistory}
            />
          )}
        </main>
      </div>
    </div>
  );
}
