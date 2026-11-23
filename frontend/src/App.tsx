import { lazy, Suspense } from "react";
import { Route, Routes, useLocation } from "react-router-dom";

import { USE_MOCKS } from "./api";
import { Spinner, Tag } from "./components/ui";
import { TabBar } from "./components/ui/layout";
import ExercisePage from "./pages/ExercisePage";
import HistoryPage from "./pages/HistoryPage";
import HomePage from "./pages/HomePage";
import NotFoundPage from "./pages/NotFoundPage";
import ReviewPage from "./pages/ReviewPage";
import StatusPage from "./pages/StatusPage";
import UploadPage from "./pages/UploadPage";

// MediaPipe важкий — вантажимо його лише на сторінці живого режиму
const LivePage = lazy(() => import("./features/live/LivePage"));

/** Таб-бар — лише на розділах верхнього рівня. */
const TAB_PATHS = new Set(["/", "/history"]);

export default function App() {
  const { pathname } = useLocation();

  return (
    <div className="desk">
      <aside className="desk-caption">
        <span className="eyebrow">Workout Tracker</span>
        <h2>Створено для телефона</h2>
        <p>Постав телефон збоку на підлогу — камера порахує повторення й підкаже, що виправити. На комп'ютері це той самий застосунок у вікні телефона.</p>
        {USE_MOCKS && (
          <span>
            <Tag tone="warn">демо-дані</Tag>
          </span>
        )}
      </aside>
      <div className="app">
        <main className="app-screen">
          <Routes>
            <Route path="/" element={<HomePage />} />
            <Route path="/exercise/:exercise" element={<ExercisePage />} />
            <Route path="/upload" element={<UploadPage />} />
            <Route
              path="/live"
              element={
                <Suspense fallback={<div className="page-center"><Spinner /></div>}>
                  <LivePage />
                </Suspense>
              }
            />
            <Route path="/analyses/:id" element={<StatusPage />} />
            <Route path="/history" element={<HistoryPage />} />
            <Route path="/review/:id" element={<ReviewPage />} />
            <Route path="*" element={<NotFoundPage />} />
          </Routes>
          {TAB_PATHS.has(pathname) && <TabBar />}
        </main>
      </div>
    </div>
  );
}
