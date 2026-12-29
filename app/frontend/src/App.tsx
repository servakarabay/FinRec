import { BookOpen, Building2, ChartNoAxesColumn, FilePlus2, HeartPulse, LayoutGrid, Scale, Search, SlidersHorizontal, Target, Waypoints } from "lucide-react";
import { lazy, Suspense, useCallback, useEffect, useState } from "react";
import { Link, Navigate, NavLink, Route, Routes, useLocation, useNavigate, useParams, useSearchParams } from "react-router-dom";
import { CompanySearch } from "./components/CompanySearch";
import { ScoreGuide } from "./components/ScoreGuide";
import { Level, Loading, Notice } from "./components/ui";
import { useStore, useSubject, type Subject } from "./subject";

const page = <K extends string>(load: () => Promise<Record<K, React.ComponentType<{ s: Subject }>>>, k: K) => lazy(async () => ({ default: (await load())[k] }));
const Overview = lazy(async () => ({ default: (await import("./pages/Overview")).Overview }));
const Explorer = lazy(async () => ({ default: (await import("./pages/Explorer")).Explorer }));
const NewCompany = lazy(async () => ({ default: (await import("./pages/NewCompany")).NewCompanyPage }));
const Graph = lazy(async () => ({ default: (await import("./pages/Graph")).GraphPage }));
const SECTIONS: Record<string, { label: string; icon: typeof Search; view: React.LazyExoticComponent<React.ComponentType<{ s: Subject }>> }> = {
  profile: { label: "Financial Profile", icon: Building2, view: page(() => import("./pages/Profile"), "Profile") },
  health: { label: "Health & Recommendations", icon: HeartPulse, view: page(() => import("./pages/Health"), "Health") },
  peers: { label: "Peer Benchmarking", icon: Scale, view: page(() => import("./pages/Peers"), "Peers") },
  simulator: { label: "What-if Simulator", icon: SlidersHorizontal, view: page(() => import("./pages/Simulator"), "Simulator") },
  optimization: { label: "Financial Optimization", icon: Target, view: page(() => import("./pages/Optimization"), "Optimization") },
};
const SOURCE: Record<string, string> = {
  kap_official: "KAP sector", kap_official_via_member_id: "KAP sector", kap_business_description: "from KAP business description",
  inferred_from_company_name: "sector estimated from the name", user_input: "entered by you", statement_type: "from statement type",
  company_name_rule: "from company name", unknown: "",
};

function Sidebar() {
  const { last } = useStore();
  const loc = useLocation();
  const here = loc.pathname.match(/^\/company\/([^/]+)/)?.[1];
  const id = here ?? last?.id, year = here ? new URLSearchParams(loc.search).get("year") : last?.year;
  const to = (s: string) => (id ? `/company/${id}/${s}${id !== "new" && year ? `?year=${year}` : ""}` : `/select/${s}`);
  return (
    <nav className="sidebar" aria-label="Main">
      <Link to="/" className="brand" aria-label="FinRec overview">FinRec<i>.</i><small>Financial Intelligence &amp;<br />Strategy Recommendations</small></Link>
      <h6>Market</h6>
      <NavLink to="/" end><LayoutGrid size={17} />Overview</NavLink>
      <NavLink to="/companies"><ChartNoAxesColumn size={17} />Company Explorer</NavLink>
      <NavLink to="/new"><FilePlus2 size={17} />New Company Analysis</NavLink>
      <NavLink to="/graph"><Waypoints size={17} />Knowledge Graph</NavLink>
      <h6>Company</h6>
      {id && last && last.id === id && <div className="nav-company" title={last.name}>{last.name}</div>}
      {Object.entries(SECTIONS).map(([k, v]) => {
        const on = new RegExp(`^/(company/[^/]+|select)/${k}$`).test(loc.pathname);
        return <Link key={k} to={to(k)} className={on ? "active" : ""} aria-current={on ? "page" : undefined}><v.icon size={17} />{v.label}</Link>;
      })}
      <footer>FinRec Engine v4.0<br />Data: KAP statements 2020–2025</footer>
    </nav>
  );
}

function CompanyFrame() {
  const { section = "" } = useParams();
  const [, setQ] = useSearchParams();
  const { subject: s, error, missingNew } = useSubject();
  const def = SECTIONS[section];
  if (!def) return <Navigate to="/" replace />;
  if (missingNew) return <Navigate to="/new" replace />;
  if (error) return <><Notice tone="error">{error}</Notice><Picker section={section} /></>;
  if (!s) return <Loading what="Running the analysis" />;
  const c = s.a.vulnerability.composite, pc = s.a.peer_comparison, ticker = s.timeline?.ticker;
  return (
    <>
      <div className="company-head">
        <div className="who">
          <div className="company-tags">
            {ticker && <b className="ticker">{ticker}</b>}
            {s.isNew && <b className="ticker">{s.example ? "Example with invented figures" : "Entered by you"}</b>}
            <span>{pc.sector_group ?? "Sector unknown"}</span>
            {SOURCE[pc.sector_source] && <span className={pc.sector_source === "inferred_from_company_name" ? "estimated" : "faint"}>{SOURCE[pc.sector_source]}</span>}
          </div>
          <h1>{s.a.company_name}</h1>
        </div>
        <div className="head-score"><small>Overall vulnerability</small><div><b>{c.score === null ? "–" : c.score.toFixed(1)}</b><span>/ 100</span><Level level={c.level} /></div></div>
        {s.isNew ? <Link className="button" to="/new">Edit figures</Link> : (
          <div className="years" role="group" aria-label="Fiscal year">
            {s.years.map((y) => <button key={y} aria-pressed={y === s.year} onClick={() => setQ({ year: String(y) })}>{y}</button>)}
          </div>
        )}
      </div>
      <div className={s.loading ? "stale" : ""}><def.view key={s.key} s={s} /></div>
      <p className="disclaimer">{s.a.disclaimer}</p>
    </>
  );
}

function Picker({ section }: { section: string }) {
  const def = SECTIONS[section];
  if (!def) return <Navigate to="/" replace />;
  return (
    <div className="picker">
      <def.icon size={26} />
      <h1>{def.label}</h1>
      <p>Choose a company to continue.</p>
      <CompanySearch section={section} autoFocus />
      <p>Not in the dataset? <Link to="/new">Enter its figures</Link>, or <Link to="/companies">browse all companies</Link>.</p>
    </div>
  );
}
const Select = () => <Picker section={useParams().section ?? ""} />;

export function App() {
  const [guide, setGuide] = useState(false);
  const [find, setFind] = useState(false);
  const loc = useLocation();
  const go = useNavigate();
  const closeGuide = useCallback(() => setGuide(false), []);
  useEffect(() => {
    const f = (e: KeyboardEvent) => { if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") { e.preventDefault(); setFind(true); } };
    addEventListener("keydown", f);
    return () => removeEventListener("keydown", f);
  }, [go]);
  useEffect(() => { document.querySelector("main")?.scrollTo(0, 0); }, [loc.pathname]);
  const section = loc.pathname.match(/^\/company\/[^/]+\/(\w+)/)?.[1] ?? "profile";
  return (
    <div className="app">
      <Sidebar />
      <div className="column">
        <div className="topbar">
          <button className="find" onClick={() => setFind(true)}><Search size={15} />Find a company<kbd>Ctrl K</kbd></button>
          <button className="ghost" onClick={() => setGuide(true)}><BookOpen size={15} />How to read the scores</button>
        </div>
        <main>
          <Suspense fallback={<Loading />}>
            <Routes>
              <Route path="/" element={<Overview />} />
              <Route path="/companies" element={<Explorer />} />
              <Route path="/new" element={<NewCompany />} />
              <Route path="/graph" element={<Graph />} />
              <Route path="/select/:section" element={<Select />} />
              <Route path="/company/:id/:section" element={<CompanyFrame />} />
              <Route path="*" element={<Navigate to="/" replace />} />
            </Routes>
          </Suspense>
        </main>
      </div>
      {find && <div className="overlay" onClick={() => setFind(false)}><div className="palette" role="dialog" aria-modal="true" aria-label="Find a company" onClick={(e) => e.stopPropagation()}><CompanySearch autoFocus section={section} onDone={() => setFind(false)} /></div></div>}
      {guide && <ScoreGuide onClose={closeGuide} />}
    </div>
  );
}
