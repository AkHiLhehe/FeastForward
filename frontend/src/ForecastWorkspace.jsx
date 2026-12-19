import React, { useEffect, useState } from 'react';
import EventPlanner from './EventPlanner.jsx';
import './forecast.css';
const fmt = n => Number(n).toLocaleString();
const day = s => new Date(s + 'T12:00:00').toLocaleDateString([], { weekday: 'short', month: 'short', day: 'numeric' });
const short = s => s.slice(5).replace('-', '/');
const modelLabel = { rolling_mean: 'Trailing 28-day mean', weekday_mean: 'Weekday mean with shrinkage' };

function ForecastChart({ data }) {
  const rows = [...data.history.slice(-14).map(r => ({ ...r, type: 'actual' })), ...data.forecast.map(r => ({ ...r, type: 'forecast' }))];
  const max = Math.max(1, ...rows.map(r => r.upper ?? r.servings));
  if (!rows.length) return <div className="empty"><strong>No completed-day history</strong><p>Published listings will appear here after the day ends.</p></div>;
  return <div className="forecastChartFrame"><div className="forecastLegend"><span><i className="actualSwatch" />Historical listings</span><span><i className="predictionSwatch" />Forecast</span><span><i className="rangeSwatch" />Validation error band</span></div>
    <div className="chartScroller"><div className="forecastChart" role="img" aria-label="Daily posted servings in the last fourteen days and seven day forecast. Values are listed below.">
      <div className="axisValues">{[1, .75, .5, .25, 0].map(v => <span key={v}>{Math.round(max * v)}</span>)}</div>
      <div className="chartBody" style={{ gridTemplateColumns: `repeat(${rows.length},minmax(26px,1fr))` }}>
        {rows.map((r, i) => <div className={'chartColumn ' + (r.type === 'forecast' ? 'futureColumn' : '')} key={r.date}>
          <div className="columnPlot" title={`${day(r.date)}: ${r.servings} servings${r.type === 'forecast' ? ` (range ${r.lower}–${r.upper})` : ''}`}>
            {r.type === 'forecast' && <div className="forecastRange" style={{ bottom: `${r.lower / max * 100}%`, height: `${Math.max(1, (r.upper - r.lower) / max * 100)}%` }} />}
            <div className={'forecastBar ' + r.type} style={{ height: `${Math.max(0, r.servings / max * 100)}%` }} />
          </div><span className="chartLabel">{i % 2 === 0 || i === rows.length - 1 ? short(r.date) : ''}</span></div>)}
      </div>
    </div></div>
    <p className="small muted">Daily totals, India time. Forecast includes today as a full calendar day; today's incomplete observations are not used in training.</p>
  </div>;
}

export default function ForecastWorkspace({ call }) {
  const [source, setSource] = useState('live'), [data, setData] = useState(null), [loading, setLoading] = useState(true), [error, setError] = useState(''), [reload, setReload] = useState(0), [showHistory, setShowHistory] = useState(false);
  const [activeTab, setActiveTab] = useState('event');
  useEffect(() => { let active = true; setLoading(true); setData(null); setError(''); call('/analytics/forecast?source=' + source).then(result => { if (active) setData(result) }).catch(e => { if (active) setError(e.message || 'Unable to load forecast') }).finally(() => { if (active) setLoading(false) }); return () => { active = false } }, [source, reload, call]);
  const forecastReady = data?.status === 'forecast_ready';
  const peak = forecastReady ? data.forecast.reduce((best, r) => r.servings > best.servings ? r : best) : null;
  const e = data?.evaluation;
  return <section className="forecastWorkspace">
    <div className="planningTabs" role="tablist" aria-label="Planning sections">
      <button
        type="button"
        role="tab"
        aria-selected={activeTab === 'event'}
        className={activeTab === 'event' ? 'active' : ''}
        onClick={() => setActiveTab('event')}
      >
        Event Planning
      </button>

      <button
        type="button"
        role="tab"
        aria-selected={activeTab === 'history'}
        className={activeTab === 'history' ? 'active' : ''}
        onClick={() => setActiveTab('history')}
      >
        History &amp; Model
      </button>
    </div>

    {activeTab === 'event' ? (
      <EventPlanner />
    ) : (
      <>

        <div className="panel forecastIntro"><div><h2>Plan tomorrow's food rescue today</h2><p className="muted">A seven-day forecast of the servings your organisation is likely to list, using completed calendar days in your own posting history.</p></div><div className="forecastControls"><div className="forecastSource" aria-label="Forecast data source"><button className={source === 'live' ? 'current' : ''} onClick={() => setSource('live')} aria-pressed={source === 'live'}>My history</button><button className={source === 'demo' ? 'current' : ''} onClick={() => setSource('demo')} aria-pressed={source === 'demo'}>Simulated demo</button></div><button className="secondary" onClick={() => setReload(v => v + 1)} disabled={loading}>↻ Refresh</button></div></div>
        {source === 'demo' && <div className="demoBanner" role="status"><strong>Simulated demonstration</strong><span>70 days of synthetic listings. These are not actual donations or measured model performance on your organisation. No records are written.</span></div>}
        {loading ? <div className="empty"><strong>Calculating forecast…</strong></div> : error ? <div className="alert error" role="alert">{error}</div> : data && <>
          <div className="forecastKpis"><article className="panel forecastKpi"><span>History covered</span><strong>{data.history_days}<small> days</small></strong><p>{data.active_days} days with listings</p></article><article className="panel forecastKpi"><span>Historical posted servings</span><strong>{fmt(data.listed_servings)}</strong><p>{data.history_complete ? 'Completed calendar days' : 'Partial records only'}</p></article><article className="panel forecastKpi emphasis"><span>Next seven days · estimate</span><strong>{forecastReady ? fmt(data.total_forecast) : '—'}</strong><p>{forecastReady ? 'Posted servings, not confirmed donations' : 'Insufficient history'}</p></article></div>
          {!forecastReady && <section className="panel forecastEmpty"><h2>Build more history to unlock forecasts</h2><p>{data.reason}</p><div className="historyProgress"><div><span>Completed days</span><strong>{data.history_days} / {data.minimum_history_days}</strong></div><div className="historyTrack"><div style={{ width: Math.min(100, data.history_days / data.minimum_history_days * 100) + '%' }} /></div><div><span>Days with listings</span><strong>{data.active_days} / {data.minimum_active_days}</strong></div><div className="historyTrack"><div style={{ width: Math.min(100, data.active_days / data.minimum_active_days * 100) + '%' }} /></div></div><p className="small muted">Today: {fmt(data.today_posted_servings)} servings posted so far. Today's data will be included after the day ends.</p>{source === 'live' && <button className="primary" onClick={() => setSource('demo')}>Try the simulated forecast →</button>}</section>}
          <section className="panel forecastChartPanel"><div className="forecastSectionHead"><div><h2>Daily listing volume</h2><p className="small muted">Latest 14 historical days{forecastReady ? ' + 7 forecast days' : ''}</p></div>{forecastReady && <span className="forecastTag">{data.model.label}</span>}</div><ForecastChart data={data} /><button className="secondary" onClick={() => setShowHistory(v => !v)}>{showHistory ? 'Hide historical records' : 'Show historical records'}</button>{showHistory && <div className="forecastTableScroll"><table className="forecastTable"><thead><tr><th>Date</th><th>Listings</th><th>Servings</th></tr></thead><tbody>{data.history.slice().reverse().map(r => <tr key={r.date}><td>{day(r.date)}</td><td>{fmt(r.listings)}</td><td>{fmt(r.servings)}</td></tr>)}</tbody></table></div>}</section>
          {forecastReady && <><div className="forecastInsights"><section className="panel peakCard"><span className="overline">Planning insight</span><h2>{day(peak.date)}</h2><strong>{fmt(peak.servings)} <small>servings estimated</small></strong><p>Highest forecast day. Consider coordinating potential collection capacity in advance; do not create a donation until surplus is confirmed.</p></section><section className="panel"><span className="overline">Held-out evaluation</span><h2>{e.holdout_mae} <small>servings MAE</small></h2><p className="muted">Average absolute daily error on the last seven completed days, excluded from model selection.</p><p>Baseline error: <strong>{e.baseline_holdout_mae}</strong> servings/day.</p><p className="small muted">{e.holdout_mae > e.baseline_holdout_mae ? 'Selected model was worse than the baseline on the held-out week. Treat forecasts cautiously.' : e.holdout_mae < e.baseline_holdout_mae ? 'Selected model beat the baseline on this held-out week only.' : 'Selected model matched the baseline on this held-out week.'}</p></section></div>
            <section className="panel"><h2>Seven-day outlook</h2><div className="forecastTableScroll"><table className="forecastTable"><thead><tr><th>Day</th><th>Estimated servings</th><th>Descriptive error band</th></tr></thead><tbody>{data.forecast.map(r => <tr key={r.date}><td>{day(r.date)}</td><td><strong>{fmt(r.servings)}</strong></td><td>{fmt(r.lower)} – {fmt(r.upper)}</td></tr>)}</tbody></table></div><p className="small muted">The band uses the 80th percentile of absolute validation errors, not a calibrated probability or guaranteed interval.</p></section>
            <section className="panel"><h2>How the model was selected</h2><p>Rolling-origin validation uses {e.validation_windows} non-overlapping seven-day validation windows ({e.validation_days} days), with each prediction made from earlier data only. The final seven days are held out for evaluation; the selected model is then refit on the full history.</p><div className="forecastTableScroll"><table className="forecastTable"><thead><tr><th>Candidate</th><th>Validation MAE</th><th>Selection</th></tr></thead><tbody>{Object.entries(e.validation_mae).map(([m, mae]) => <tr key={m}><td>{modelLabel[m]}</td><td>{mae}</td><td>{m === data.model.id ? <span className="forecastTag">Selected</span> : 'Candidate'}</td></tr>)}</tbody></table></div><p className="small muted">This is a statistical time-series model, not a Bedrock prediction. No posting on a day counts as zero listed servings, not zero real surplus. Seasonality, holidays, unusual events and unreported food may affect actual totals.</p></section></>}
        </>}
      </>
    )}
  </section>
}
