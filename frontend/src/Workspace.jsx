import React from 'react';
import { ArrowRight, Flower2 } from 'lucide-react';

const carrierMarks = { CJ411: 'CJ', KW615: 'KW', MG207: 'M' };
function CarrierMark({ flight }) {
  return <span className={'carrier-mark mark-' + flight} aria-hidden="true">
    {flight === 'MG207' && <Flower2 size={12} />}{carrierMarks[flight]}
  </span>;
}

export function RouteBanner() {
  return <section className="route" aria-label="Route overview, Delhi to Mumbai">
    <div className="route-copy">
      <span className="route-label">Route overview</span>
      <div className="airports">
        <div><strong>DEL</strong><span>Delhi</span></div>
        <ArrowRight aria-hidden="true" />
        <div><strong>BOM</strong><span>Mumbai</span></div>
      </div>
      <p>Fictional flight week · 11–17 Jan 2027</p>
    </div>
  </section>;
}

export function DepartureBoard({ flights }) {
  return <section className="board" aria-labelledby="board-title">
    <h2 id="board-title">Departure board</h2>
    <p className="subline">06:00 IST report</p>
    <table>
      <thead><tr><th>Carrier</th><th className="flight-col">Flight</th><th>Sched<span className="long">uled (IST)</span></th><th>Est<span className="long">imated (IST)</span></th><th>Status</th></tr></thead>
      <tbody>{flights.map(row => <tr key={row.id}>
        <td><div className="carrier"><CarrierMark flight={row.flight} /><div>{row.airline}<span className="mobile-code">{row.flight}</span></div></div></td>
        <td className="flight-col">{row.flight}</td><td>{row.scheduled_departure}</td><td>{row.estimated_departure || '—'}</td>
        <td><span className={'status ' + row.status}>{row.status}</span></td>
      </tr>)}</tbody>
    </table>
  </section>;
}

const titles = { fare_rule: 'Economy fare rule', waiver: 'Winter fog waiver', cancellation_policy: 'Cancellation policy' };

export function AgentOverview() {
  return <section className="agent-overview" aria-labelledby="overview-title">
    <h2 id="overview-title">How Flightdesk works</h2>
    <div className="overview-columns">
      <div>
        <h3>The traveler’s problem</h3>
        <p>“My flight is delayed. Can I move it to tomorrow without paying a change fee?” The departure board shows the delay. The answer depends on the ticket’s issue date and the airline’s latest waiver.</p>
      </div>
      <div>
        <h3>How the agent resolves it</h3>
        <p>The agent finds the rules for the original flight, checks the ticket against the waiver, and cites the applicable note. If a second search still turns up too little evidence, it flags the question for desk review.</p>
      </div>
    </div>
    <dl className="overview-facts">
      <dt>Demo data</dt>
      <dd>29 fictional notes across three airlines and seven days, including 21 departure reports, fare rules, waiver revisions, cancellation policies, and a staff procedure.</dd>
      <dt>Technology</dt>
      <dd>React displays the reports. The Python agent uses OpenAI embeddings to search a local Qdrant database and verifies each supporting quote against the retrieved note.</dd>
    </dl>
  </section>;
}

export function PolicyLibrary({ policies }) {
  return <div className="policy-list">{policies.map(note => <article key={note.id}>
    <CarrierMark flight={note.flight} />
    <div><div className="policy-meta">{note.airline} · {note.flight}</div>
      <h2>{titles[note.kind]}</h2><p>{note.text}</p>
      <small>Source · {note.id}</small>
    </div>
  </article>)}</div>;
}
