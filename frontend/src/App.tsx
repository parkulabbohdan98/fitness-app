import { lazy, Suspense } from "react";
import { Link, NavLink, Route, Routes } from "react-router-dom";

import { USE_MOCKS } from "./api";
import HistoryPage from "./pages/HistoryPage";
import HomePage from "./pages/HomePage";
import NotFoundPage from "./pages/NotFoundPage";
import ReviewPage from "./pages/ReviewPage";
import StatusPage from "./pages/StatusPage";
import UploadPage from "./pages/UploadPage";

// MediaPipe важкий — вантажимо його лише на сторінці живого режиму
const LivePage = lazy(() => import("./features/live/LivePage"));

export default function App() {
  return (
    <div className="app">
      <header className="app-header">
        <Link to="/" className="app-logo">
          Workout Tracker
        </Link>
        {USE_MOCKS && <span className="badge">демо-дані</span>}
        <nav className="app-nav">
          <NavLink to="/history">Історія</NavLink>
        </nav>
      </header>
      <main className="app-main">
        <Routes>
          <Route path="/" element={<HomePage />} />
          <Route path="/upload" element={<UploadPage />} />
          <Route
            path="/live"
            element={
              <Suspense fallback={<p className="muted">Завантаження…</p>}>
                <LivePage />
              </Suspense>
            }
          />
          <Route path="/analyses/:id" element={<StatusPage />} />
          <Route path="/history" element={<HistoryPage />} />
          <Route path="/review/:id" element={<ReviewPage />} />
          <Route path="*" element={<NotFoundPage />} />
        </Routes>
      </main>
    </div>
  );
}
