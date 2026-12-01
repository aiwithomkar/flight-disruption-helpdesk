import React, { useEffect, useState } from 'react';
import { createRoot } from 'react-dom/client';
import { CalendarDays, ChevronDown, PlaneTakeoff } from 'lucide-react';
import '@fontsource-variable/dm-sans/wght.css';
import { Assistant } from './Desk';
import { AgentOverview, DepartureBoard, PolicyLibrary, RouteBanner } from './Workspace';
import './style.css';

const formatDay = day => new Intl.DateTimeFormat('en-GB', { day: 'numeric', month: 'short', year: 'numeric', timeZone: 'UTC' }).format(new Date(day + 'T00:00:00Z'));
const currentPage = () => window.location.hash === '#policies' ? 'policies' : 'workspace';

function Header({ page }) {
  return <header><div className="header-inner">
    <a className="brand" href="#workspace"><span><PlaneTakeoff aria-hidden="true" /></span>Flightdesk</a>
    <nav aria-label="Main navigation">{[['workspace', 'Workspace'], ['policies', 'Policy library']].map(([id, label]) =>
      <a href={'#' + id} key={id} aria-current={page === id ? 'page' : undefined}>{label}</a>)}</nav>
  </div></header>;
}

function App() {
  const [page, setPage] = useState(currentPage);
  const [day, setDay] = useState('2027-01-12');
  const [snapshot, setSnapshot] = useState(null);
  const [error, setError] = useState(false);
  const [reload, setReload] = useState(0);
  useEffect(() => {
    const navigate = () => setPage(currentPage());
    window.addEventListener('hashchange', navigate);
    return () => window.removeEventListener('hashchange', navigate);
  }, []);
  useEffect(() => {
    const controller = new AbortController();
    async function load() {
      try {
        const response = await fetch('/api/workspace?date=' + day, { signal: controller.signal });
        if (!response.ok) throw new Error();
        const data = await response.json();
        setSnapshot({ ...data, day });
      } catch {
        if (!controller.signal.aborted) setError(true);
      }
    }
    load();
    return () => controller.abort();
  }, [day, reload]);
  const ready = snapshot?.day === day;
  const policies = page === 'policies';
  return <><Header page={page} /><main>
    <div className="page-heading">
      <div><h1>{policies ? 'Policy library' : 'Flight workspace'}</h1>
        <p className="subline">{policies ? 'Traveler policies available by 07:05 IST on your selected date.' : 'Departure reports and travel support for Delhi to Mumbai.'}</p></div>
      <label className="date-select"><CalendarDays size={19} /><select aria-label="Report date" value={day} onChange={event => { setError(false); setDay(event.target.value); }}>
        {(snapshot?.dates || [day]).map(date => <option key={date} value={date}>{formatDay(date)}</option>)}</select><ChevronDown size={16} /></label>
    </div>
    <div hidden={policies}><RouteBanner /></div>
    {error ? <p className="load-status" role="alert">Could not load the flight notes. <button onClick={() => { setError(false); setReload(value => value + 1); }}>Try again</button></p>
      : !ready ? <p className="load-status" role="status">Loading flight notes…</p>
      : <>
        <div className="work-area" hidden={policies}><DepartureBoard flights={snapshot.flights} /><Assistant key={day} day={day} flights={snapshot.flights} /></div>
        {policies && <PolicyLibrary policies={snapshot.policies} />}
      </>}
    {!policies && <AgentOverview />}
  </main></>;
}

createRoot(document.getElementById('root')).render(<App />);
