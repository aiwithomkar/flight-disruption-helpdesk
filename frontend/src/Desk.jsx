import React, { useEffect, useRef, useState } from 'react';
import { ChevronRight, RotateCcw, SendHorizontal, Sparkles } from 'lucide-react';

export function Assistant({ day, flights }) {
  const [turns, setTurns] = useState([]);
  const [draft, setDraft] = useState('');
  const [pending, setPending] = useState('');
  const [error, setError] = useState('');
  const request = useRef(null);
  const log = useRef(null);
  const composer = useRef(null);

  useEffect(() => () => request.current?.abort(), []);
  useEffect(() => {
    if (log.current) log.current.scrollTop = log.current.scrollHeight;
  }, [turns, pending, error]);

  async function ask(value) {
    const question = value.trim();
    if (!question || request.current) return;
    const controller = new AbortController();
    request.current = controller;
    setError('');
    setPending(question);
    setDraft('');
    try {
      const response = await fetch('/api/ask', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ date: day, question, previous: turns.slice(-6).map(turn => turn.question) }),
        signal: controller.signal
      });
      const result = await response.json();
      if (!response.ok) throw new Error(result.error || 'The assistant is unavailable.');
      setTurns(previous => [...previous, { question, ...result }]);
    } catch (failure) {
      if (controller.signal.aborted) return;
      setError(failure.message || 'The assistant is unavailable.');
      setDraft(question);
    } finally {
      request.current = null;
      if (!controller.signal.aborted) {
        setPending('');
        composer.current?.focus();
      }
    }
  }

  const suggestions = [
    'What is the latest report for CJ411?',
    flights.some(flight => flight.flight === 'MG207' && flight.status === 'cancelled')
      ? 'Can I rebook my cancelled MG207 ticket?'
      : 'What is the change fee for Marigold economy?'
  ];
  return <aside className="assistant" aria-labelledby="ask-title">
    <div className="assistant-heading">
      <Sparkles aria-hidden="true" className="sparkles" />
      <h2 id="ask-title">Ask Flightdesk</h2>
      {turns.length > 0 && <button type="button" className="icon-button reset" disabled={!!pending} aria-label="New conversation" title="New conversation" onClick={() => { setTurns([]); setDraft(''); setError(''); composer.current?.focus(); }}><RotateCcw size={17} /></button>}
    </div>
    {!turns.length && !pending && <>
      <p className="assistant-intro">Ask about delays, fare rules, or a change to your ticket.</p>
      <div className="suggestions">{suggestions.map(question => <button key={question} onClick={() => ask(question)}>{question}<ChevronRight size={17} /></button>)}</div>
    </>}
    {(turns.length > 0 || pending) && <div className="conversation" ref={log} role="log" aria-label="Conversation">
      {turns.map((turn, index) => <div className="turn" key={index}>
        <p className="question">{turn.question}</p>
        {turn.mode === "local-search" && <small>Offline note lookup</small>}
        <p className="answer">{turn.answer}</p>
        {turn.source && <details className="source"><summary>Source · {turn.source.id}</summary><p>{turn.source.text}</p></details>}
        {turn.review && <small>A travel desk review is advised.</small>}
      </div>)}
      {pending && <div className="turn"><p className="question">{pending}</p><p className="thinking">Checking the flight notes…</p></div>}
    </div>}
    {error && <p className="error" role="alert">{error}</p>}
    <form className="composer" onSubmit={event => { event.preventDefault(); ask(draft); }}>
      <input aria-label="Your question for Flightdesk" ref={composer} maxLength={4096} readOnly={!!pending} value={draft} onChange={event => setDraft(event.target.value)} placeholder={turns.length ? 'Ask a follow-up…' : 'Ask Flightdesk a question…'} />
      <button aria-label="Send question" disabled={!draft.trim() || !!pending}><SendHorizontal size={20} /></button>
    </form>
  </aside>;
}
