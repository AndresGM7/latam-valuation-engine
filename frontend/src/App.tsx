/**
 * App shell. Top-level layout: header + <Outlet/> routed between
 * the wizard (steps 1-10) and the dedicated /results page (step 11).
 */

import {
  Route,
  Routes,
  Link,
  Navigate,
  useLocation,
  useNavigate,
} from "react-router-dom";
import { useEffect } from "react";

import { CanvasWizard } from "./components/CanvasWizard";
import { ResultsStep } from "./components/steps/ResultsStep";
import { WizardProvider } from "./lib/wizardStore";

const REPO_URL = "https://github.com/AndresGM7/latam-valuation-engine";

const STEP_PATH: Record<number, string> = {
  1: "/welcome",
  2: "/segments",
  3: "/value-prop",
  4: "/channels",
  5: "/relationships",
  6: "/revenue",
  7: "/key-blocks",
  8: "/costs",
  9: "/experiments",
  10: "/review",
};

function WizardRoute() {
  const location = useLocation();
  const navigate = useNavigate();

  // Map pathname to current step
  const matched = Object.entries(STEP_PATH).find(
    ([, path]) => path === location.pathname,
  );
  const current = matched ? Number(matched[0]) : 1;

  return (
    <CanvasWizard
      step={current}
      onStepChange={(step) => navigate(STEP_PATH[step] || "/welcome")}
    />
  );
}

export default function App() {
  // Ensure top of page on every route change
  useEffect(() => {
    window.scrollTo({ top: 0, behavior: "instant" as ScrollBehavior });
  });

  return (
    <WizardProvider>
      <div className="flex min-h-screen flex-col print:min-h-0">
        <header className="mx-auto w-[min(1180px,100%-32px)] print:hidden">
          <div className="flex flex-wrap items-baseline gap-x-6 gap-y-2 border-b border-navy-100 pb-4 pt-5">
            <Link to="/welcome" className="mr-auto text-lg font-semibold tracking-[-0.005em] no-underline hover:text-navy-900">
              Lienzo financiero
            </Link>
            <nav className="flex items-baseline gap-5 font-mono text-xs text-navy-600">
              <Link to="/review" className="hover:text-navy-900">
                revisión
              </Link>
              <a href={REPO_URL} target="_blank" rel="noreferrer" className="hover:text-navy-900">
                código ↗
              </a>
            </nav>
          </div>
        </header>
        <main className="mx-auto w-[min(1180px,100%-32px)] flex-1 py-8 md:py-10 print:w-full print:max-w-none print:p-0">
          <Routes>
            <Route path="/" element={<Navigate to="/welcome" replace />} />
            <Route path="/welcome" element={<WizardRoute />} />
            <Route path="/segments" element={<WizardRoute />} />
            <Route path="/value-prop" element={<WizardRoute />} />
            <Route path="/channels" element={<WizardRoute />} />
            <Route path="/relationships" element={<WizardRoute />} />
            <Route path="/revenue" element={<WizardRoute />} />
            <Route path="/key-blocks" element={<WizardRoute />} />
            <Route path="/costs" element={<WizardRoute />} />
            {/* The financial plan used to be a step of its own; its questions now live in their blocks. */}
            <Route path="/plan" element={<Navigate to="/costs" replace />} />
            <Route path="/experiments" element={<WizardRoute />} />
            <Route path="/review" element={<WizardRoute />} />
            <Route path="/results" element={<ResultsStep />} />
            <Route path="*" element={<Navigate to="/welcome" replace />} />
          </Routes>
        </main>
        <footer className="mx-auto w-[min(1180px,100%-32px)] print:hidden">
          <div className="flex flex-wrap items-baseline justify-between gap-x-6 gap-y-2 border-t border-navy-100 py-5 font-mono text-2xs text-navy-500">
            <span>Una estimación con tus supuestos, no un avalúo.</span>
            <span>
              Lienzo adaptado del Business Model Canvas de Alexander Osterwalder e Yves Pigneur (<a href="https://www.strategyzer.com/" target="_blank" rel="noreferrer" className="underline decoration-navy-300 underline-offset-2 hover:text-navy-900">strategyzer.com</a>), modificado y sin respaldo de sus autores,{" "}
              <a href="https://creativecommons.org/licenses/by-sa/3.0/" target="_blank" rel="noreferrer" className="underline decoration-navy-300 underline-offset-2 hover:text-navy-900">
                CC BY-SA 3.0
              </a>{" "}
              ·{" "}
              <a href={REPO_URL} target="_blank" rel="noreferrer" className="underline decoration-navy-300 underline-offset-2 hover:text-navy-900">
                latam-valuation-engine
              </a>
            </span>
          </div>
        </footer>
      </div>
    </WizardProvider>
  );
}
