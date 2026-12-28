import { Evidence, Crosswalk } from './evidence'
import { useEffect, useState, useRef } from 'react'
import { Save, Trash2, RefreshCw, X, ExternalLink, Bookmark } from 'lucide-react'
import { Button } from '../components/ui/button'
import { Profile } from './explorer'
import {
  Row,
  Select,
  Input,
  Tabs,
  Grid,
  Pages,
  Csv,
  request,
  show,
  num,
  money,
  clean,
  title,
  models,
  constraints,
} from './common'
const stages = [
  'Discovered',
  'Researching',
  'Commercial validation',
  'Supplier investigation',
  'Customer validation',
  'Ready for experiment',
  'Rejected',
  'Archived',
]
export function Notebook({ entry, save, N, meta }: any) {
  const [p, P] = useState<Row>(entry.payload),
    [error, E] = useState(''),
    dialog = useRef<HTMLDialogElement>(null)
  useEffect(() => {
    dialog.current?.showModal()
  }, [])
  const change = (k: string, v: any) => P((old) => ({ ...old, [k]: v }))
  async function submit(e: any) {
    e.preventDefault()
    try {
      await save({ ...entry, payload: p })
    } catch (e: any) {
      E(e.message)
    }
  }
  return (
    <dialog ref={dialog} onCancel={() => N(undefined)} aria-label="Product research">
      <form className="stack" onSubmit={submit}>
        <div className="panelhead">
          <h2>{clean(p.product)}</h2>
          <button type="button" aria-label="Close" onClick={() => N(undefined)}>
            <X size={18} />
          </button>
        </div>
        <p>
          {entry.region} · {p.product} · Researcher evidence
        </p>
        <div className="fields">
          <Select
            label="Stage"
            items={stages}
            value={p.stage}
            onChange={(v: string) => change('stage', v)}
          />
          <Select
            label="Business model"
            value={p.model}
            items={models}
            onChange={(v: string) => change('model', v)}
          />
          <Input
            type="number"
            min={0}
            step=".01"
            label="Startup capital · CAD"
            value={p.capital}
            onChange={(v: string) => change('capital', v === '' ? null : Number(v))}
          />
        </div>
        <label className="check">
          <input type="checkbox" checked={!!p.watch} onChange={() => change('watch', !p.watch)} />
          Add to watchlist
        </label>
        <label className="field">
          <span>Research notes</span>
          <textarea
            placeholder="Customer segments, barriers, open questions…"
            value={p.notes || ''}
            onChange={(e) => change('notes', e.target.value)}
          />
        </label>
        <div className="fields">
          {Object.entries({
            link: 'Evidence URL',
            quote: 'Supplier quotation',
            competitor: 'Competitor price and source',
            validation: 'Customer validation',
            fit: 'Classification fit evidence',
            assumptions: 'Market assumptions',
          }).map(([k, label]) => (
            <Input
              key={k}
              label={label}
              type={k === 'link' ? 'url' : 'text'}
              value={p[k]}
              onChange={(v: string) => change(k, v)}
            />
          ))}
        </div>
        <Evidence rows={p.observations} change={(rows) => change('observations', rows)} />
        <details>
          <summary>Business constraints</summary>
          <div className="fields">
            {Object.entries(constraints).map(([k, opts]: any) => (
              <Select
                key={k}
                label={title(k)}
                items={[['', 'Unknown'], ...opts]}
                value={p[k] || ''}
                onChange={(v: string) => change(k, v)}
              />
            ))}
          </div>
        </details>
        <details>
          <summary>Commercial feasibility ratings</summary>
          <p>
            Estimated · Enter 0–100 for each factor you have researched. Higher scores indicate a
            better fit. Document your basis in the notes. Capital fit uses the budget automatically.
          </p>
          <div className="fields">
            {Object.keys(meta.weights.Commercial)
              .filter((k) => k !== 'Capital fit')
              .map((k) => (
                <Input
                  key={k}
                  label={k}
                  type="number"
                  step="any"
                  min={0}
                  max={100}
                  value={p.ratings?.[k]}
                  placeholder="Unknown"
                  onChange={(v: string) => change('ratings', { ...p.ratings, [k]: v })}
                />
              ))}
          </div>
        </details>
        {error && <div className="error">{error}</div>}
        <div className="row">
          <Button variant="default" type="submit">
            <Save size={15} />
            Save research
          </Button>
          <Button type="button" onClick={() => N(undefined)}>
            Cancel
          </Button>
        </div>
      </form>
    </dialog>
  )
}
export function Workspace({ records, go, N, update, reload, fail }: any) {
  const [filter, F] = useState('All'),
    [search, S] = useState(''),
    [stage, stageSet] = useState('')
  const visible = records.filter(
    (r: Row) =>
      (filter === 'All' || filter === r.kind || (filter === 'Watchlist' && r.payload.watch)) &&
      (!stage || r.payload.stage === stage) &&
      JSON.stringify(r).toLowerCase().includes(search.toLowerCase()),
  )
  async function remove(r: Row) {
    if (!confirm('Delete ' + r.title + '?')) return
    try {
      await request('research/' + r.id, undefined, 'DELETE')
      reload((v: number) => v + 1)
    } catch (e: any) {
      fail(e.message)
    }
  }
  function reopen(r: Row) {
    if (r.kind === 'Product') N(r)
    else if (r.kind === 'Scenario') go('costs', { scenarioId: r.id }, r.region)
    else {
      go(r.payload.view, r.payload.q, r.region)
      if (r.payload.prefs) update({ prefs: r.payload.prefs })
    }
  }
  return (
    <>
      <section className="panel pad stack">
        <div className="panelhead">
          <h2>Saved research</h2>
          <Csv url="evidence.csv" label="Export evidence" />
          <Csv url="research.csv" label="Export workspace" />
        </div>
        <Tabs
          items={['All', 'Watchlist', 'Product', 'Search', 'Comparison', 'Scenario'].map((i) => [
            i,
            i,
          ])}
          value={filter}
          onChange={F}
        />
        <div className="fields">
          <Input label="Search workspace" value={search} onChange={S} />
          <Select
            label="Stage"
            items={[['', 'All stages'], ...stages]}
            value={stage}
            onChange={stageSet}
          />
        </div>
      </section>
      {!visible.length && (
        <div className="panel empty">
          No matching research.{' '}
          <button className="link" style={{ margin: '12px auto' }} onClick={() => go('products')}>
            Explore products
          </button>
        </div>
      )}
      {visible.map((r: Row) => (
        <section key={r.id} className="panel pad stack">
          <div className="panelhead">
            <span className="tag">{r.kind}</span>
            <h2>{r.title}</h2>
            <button className="icon" aria-label={'Delete ' + r.title} onClick={() => remove(r)}>
              <Trash2 size={16} />
            </button>
          </div>
          <p>
            {r.region} · {r.payload.stage || r.payload.scenario || r.kind} ·{' '}
            {new Date(r.updated).toLocaleDateString('en-CA')}
          </p>
          {r.payload.notes && (
            <p style={{ whiteSpace: 'pre-wrap', overflowWrap: 'anywhere' }}>{r.payload.notes}</p>
          )}
          <div className="row">
            <Button onClick={() => reopen(r)}>Reopen</Button>
            {r.kind === 'Product' && (
              <Button onClick={() => go('product', { product: r.payload.product }, r.region)}>
                Product detail
              </Button>
            )}
            {/^https?:\/\//i.test(r.payload.link) && (
              <a className="link" rel="noreferrer" target="_blank" href={r.payload.link}>
                Evidence <ExternalLink size={14} />
              </a>
            )}
          </div>
        </section>
      ))}
    </>
  )
}
const groups: Row = {
  'Order and currency': {
    purchase: 'Purchase / unit · foreign',
    exchange: 'Exchange rate',
    quantity: 'Quantity',
    moq: 'Minimum order quantity',
  },
  'Per order · CAD': {
    freight: 'International freight',
    duty: 'Duty amount',
    brokerage: 'Brokerage',
    taxes: 'Non-recoverable taxes',
    domestic: 'Domestic freight',
  },
  'Per unit sold · CAD': {
    sale: 'Sale price',
    packaging: 'Packaging',
    processing: 'Processing fees',
    marketing: 'Marketing / acquisition',
    returns: 'Expected refund %',
  },
  'Per period · CAD': { storage: 'Storage', fixed: 'Other fixed expenses' },
}
const scenarios = ['Pessimistic', 'Realistic', 'Optimistic']
export function Costs({ save, records, q, region, T }: any) {
  const entry = records.find((r: Row) => r.id === q.scenarioId)
  const [all, A] = useState<Row>(entry?.payload.scenarios || {}),
    [scenario, S] = useState(entry?.payload.scenario || 'Realistic'),
    [error, E] = useState(''),
    [name, L] = useState(entry?.title || '')
  const cur = all[scenario] || {},
    fields = cur.fields || { exchange: '1', direction: 'CAD per foreign', moq: '1' },
    result = cur.result
  const lanes = records
    .filter((r: Row) => r.kind === 'Product' && r.region === region)
    .flatMap((r: Row) => r.payload.observations || [])
    .filter(
      (o: Row) =>
        o.kind === 'Freight' &&
        o.checked &&
        o.currency === 'CAD' &&
        o.expires >= new Date().toLocaleDateString('en-CA'),
    )
  function change(k: string, v: string) {
    A({ ...all, [scenario]: { fields: { ...fields, [k]: v } } })
  }
  async function calc(e: any) {
    e.preventDefault()
    E('')
    try {
      const result = await request(
        'calculate',
        Object.fromEntries(Object.entries(fields).filter(([_, x]) => x !== '')),
      )
      A({ ...all, [scenario]: { fields, result } })
    } catch (e: any) {
      E(e.message)
    }
  }
  async function persist() {
    try {
      await save({
        id: entry?.id,
        kind: 'Scenario',
        title: name || 'Order · ' + region + ' · ' + scenario,
        region,
        payload: { scenarios: all, scenario },
      })
    } catch (e: any) {
      E(e.message)
    }
  }
  return (
    <>
      <section className="panel pad stack">
        <div className="panelhead">
          <h2>Order assumptions</h2>
          <Tabs value={scenario} items={scenarios.map((i) => [i, i])} onChange={S} />
        </div>
        <p>
          Estimated · Each scenario uses your inputs. Blank optional costs count as zero. Enter each
          cost once. One order sells in one period. Refunds reduce revenue without recovering costs.
        </p>
        {lanes.length > 0 && (
          <details>
            <summary>Checked CAD freight quotes · {region}</summary>
            <p>
              Confirm the lane, shipment size and included charges before replacing an order cost.
            </p>
            {lanes.map((o: Row) => (
              <div key={o.id} className="stack">
                <p>
                  {o.party} · {o.origin} → {o.destination} · {o.quantity} {o.unit} ·{' '}
                  {money(o.amount, true)} · {o.terms} · {o.reference}
                </p>
                <div className="row">
                  <Button onClick={() => change('freight', o.amount)}>
                    Use as international freight
                  </Button>
                  <Button onClick={() => change('domestic', o.amount)}>
                    Use as domestic freight
                  </Button>
                </div>
              </div>
            ))}
          </details>
        )}
        <form onSubmit={calc} className="stack">
          <Select
            label="Exchange direction"
            items={['CAD per foreign', 'Foreign per CAD']}
            value={fields.direction}
            onChange={(v: string) => change('direction', v)}
          />
          {Object.entries(groups).map(([name, items]: any) => (
            <section key={name}>
              <h3 className="mb-3">{name}</h3>
              <div className="fields">
                {Object.entries(items).map(([k, label]) => (
                  <Input
                    key={k}
                    type="number"
                    step={['quantity', 'moq'].includes(k) ? 1 : 'any'}
                    max={k === 'returns' ? 100 : undefined}
                    min={k === 'quantity' ? 1 : 0}
                    label={label}
                    required={['purchase', 'exchange', 'quantity', 'sale'].includes(k)}
                    value={fields[k]}
                    placeholder={['purchase', 'quantity', 'sale'].includes(k) ? 'Required' : '0'}
                    onChange={(v: string) => change(k, v)}
                  />
                ))}
              </div>
            </section>
          ))}
          <div className="row">
            <Button type="submit" variant="default">
              Calculate
            </Button>
            {scenario !== 'Realistic' && all.Realistic && (
              <Button
                type="button"
                onClick={() => A({ ...all, [scenario]: { fields: { ...all.Realistic.fields } } })}
              >
                Copy realistic inputs
              </Button>
            )}
          </div>
        </form>
        {error && <div className="error">{error}</div>}
      </section>
      {result && (
        <section className="panel pad stack">
          <h2>{scenario} · Estimated results</h2>
          {result.flags.map((f: string) => (
            <p className="error" key={f}>
              {f}
            </p>
          ))}
          <div className="tablewrap">
            <table>
              <thead>
                <tr>
                  <th>Metric</th>
                  {scenarios.map((s) => (
                    <th key={s}>{s}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {Object.keys(result)
                  .filter((k) => k !== 'flags')
                  .map((k) => (
                    <tr key={k}>
                      <td>{title(k)}</td>
                      {scenarios.map((s) => (
                        <td key={s}>
                          {show(
                            k,
                            all[s]?.result?.[k] != null ? Number(all[s].result[k]) : null,
                            true,
                          )}
                        </td>
                      ))}
                    </tr>
                  ))}
              </tbody>
            </table>
          </div>
          <p>
            Investment includes inventory, packaging, marketing and fixed costs. Processing fees
            come out of sales. Break-even holds landed cost per unit constant. Maximum CAC is before
            fixed expenses.
          </p>
          <Input label="Calculation name" value={name} onChange={L} />
          <div>
            <Button onClick={persist}>
              <Save size={15} />
              Save scenarios
            </Button>
          </div>
        </section>
      )}
    </>
  )
}
export function SettingsPanel(ctx: any) {
  const { meta, prefs, settings, T } = ctx
  const [weights, W] = useState<Row>(prefs.weights || meta.weights)
  const sum = (v: Row) => Object.values(v).reduce((a: number, b: any) => a + Number(b), 0)
  const valid = Object.values(weights).every(
    (v: Row) =>
      Math.abs(sum(v) - 100) < 0.000001 && Object.values(v).every((x) => x >= 0 && x <= 100),
  )
  return (
    <>
      <section className="panel pad stack">
        <h2>Physical goods profile</h2>
        <Profile {...ctx} />
        <p>
          Filters persist on this device. An empty constraint group imposes no restriction. Unknown
          inputs remain provisional unless you require documented fit.
        </p>
      </section>
      <section className="panel pad stack">
        <h2>Scoring weights</h2>
        <p>
          Each group must total 100%. Missing factors reduce coverage. Scores use only observed
          weights.
        </p>
        {Object.entries(weights).map(([group, v]: any) => (
          <section key={group}>
            <h3 className="mb-3">
              {group} · {num(sum(v))}%
            </h3>
            <div className="fields">
              {Object.entries(v).map(([k, n]) => (
                <Input
                  key={k}
                  type="number"
                  min={0}
                  max={100}
                  label={k}
                  value={n}
                  onChange={(x: string) => W({ ...weights, [group]: { ...v, [k]: Number(x) } })}
                />
              ))}
            </div>
          </section>
        ))}
        <div className="row">
          <Button
            variant="default"
            disabled={!valid}
            onClick={() => {
              settings({ weights })
              T('Score weights saved')
            }}
          >
            Save weights
          </Button>
          <Button onClick={() => W(meta.weights)}>Restore defaults</Button>
        </div>
      </section>
    </>
  )
}
export function Management({ data, meta, year, region, reload, fail, q, set }: any) {
  const [status, S] = useState<Row>({}),
    [waiting, B] = useState(false)
  useEffect(() => {
    let closed = false
    async function poll() {
      try {
        const x = await request('status')
        if (closed) return
        S(x)
        if (x.version !== meta.version) reload((n: number) => n + 1)
      } catch (e: any) {
        fail(e.message)
      }
    }
    poll()
    const timer = setInterval(poll, 2500)
    return () => {
      closed = true
      clearInterval(timer)
    }
  }, [meta])
  async function refresh() {
    B(true)
    try {
      await request('refresh', {})
      S({ ...status, run: { status: 'running' } })
    } catch (e: any) {
      fail(e.message)
    } finally {
      B(false)
    }
  }
  const run = status.run || {},
    monitor = status.monitor || {},
    heartbeat = status.heartbeat || {},
    replay = status.replay || {}
  return (
    <>
      <section className="panel pad stack">
        <div className="panelhead">
          <h2>Statistics Canada releases</h2>
          <Button
            variant="default"
            disabled={waiting || run.status === 'running' || monitor.status === 'running'}
            onClick={refresh}
          >
            <RefreshCw size={15} />
            Refresh data
          </Button>
        </div>
        <p>
          Latest refresh · {run.status}{' '}
          {run.status === 'running' ? run.step : run.end && new Date(run.end).toLocaleString()}{' '}
          {run.changed === false && ' · No changes'}
        </p>
        <p>
          Release monitor ·{' '}
          {heartbeat.at && Date.now() - Date.parse(heartbeat.at) < 180000
            ? 'Active · every ' + heartbeat.interval + ' hours'
            : 'No recent heartbeat'}{' '}
          · {monitor.status || 'No complete check'}{' '}
          {monitor.status === 'running' ? monitor.step : monitor.end}{' '}
        </p>
        {Object.entries(monitor.errors || {}).map(([feed, error]) => (
          <p className="error" key={feed}>
            {feed} · {String(error)}
          </p>
        ))}
        {replay.file && (
          <div className="row">
            <a className="link" href={replay.url}>
              Archived capacity releases ↗
            </a>
            <span>
              {replay.previous} – {replay.latest} · {replay.rows} changes through {replay.through}
            </span>
            <Csv url={'revisions/' + replay.file} label="Download replay" />
          </div>
        )}
        {run.error && (
          <div className="error">
            {run.error} · Check network and source metadata, then retry. The previous snapshot stays
            active.
          </div>
        )}
        <div className="tablewrap">
          <table>
            <thead>
              <tr>
                {['Source', 'Coverage', 'Release', 'Rows loaded', 'Missing', 'SHA-256'].map((x) => (
                  <th key={x}>{x}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {Object.values(meta.tables).map((t: any) => (
                <tr key={t.id}>
                  <td>
                    <a className="link" href={t.url} target="_blank">
                      {t.title} ↗
                    </a>
                  </td>
                  <td>
                    {t.first} – {t.latest}
                  </td>
                  <td>{t.published}</td>
                  <td>{num(t.rows)}</td>
                  <td>{num(t.missing)}</td>
                  <td title={t.sha256}>{t.sha256.slice(0, 12)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <details>
          <summary>Refresh history and revisions</summary>
          {status.history?.map((r: Row) => (
            <p style={{ overflowWrap: 'anywhere' }} key={r.start}>
              {r.start} · {r.status} · {r.step} ·{' '}
              {r.error ||
                Object.entries(r.revisions)
                  .map(([k, n]) => k + ' ' + n + ' revised rows')
                  .join(', ') ||
                'No recorded revisions'}
              {Object.entries(r.ledgers || {}).map(([k, f]) => (
                <a className="link" key={k} href={'/api/revisions/' + f}>
                  {' '}
                  {k} revisions ↓
                </a>
              ))}
            </p>
          ))}
        </details>
      </section>
      <Crosswalk key={region} region={region} />
      <section className="panel">
        <div className="panelhead">
          <h2>
            Goods reconciliation · {region} through {year}
          </h2>
        </div>
        <p className="foot">
          Published less reported MPG, ENE and IMG goods. Every nonzero gap remains unallocated.
          Check missing routes, excluded classifications and rounding. SUPC breaks occur in 2013,
          2014 and 2022.
        </p>
        <Grid
          exact
          rows={data.rows}
          cols={['year', 'flow', 'published', 'selected', 'residual', 'gap_pct']}
        />
        <Pages data={data} q={q} set={set} />
      </section>
    </>
  )
}
export function Assistant({ go, region }: any) {
  const [text, Q] = useState(''),
    [result, A] = useState<Row>(),
    [busy, B] = useState(false),
    [error, E] = useState('')
  async function ask(question: string) {
    Q(question)
    B(true)
    E('')
    try {
      A(await request('lookup?' + new URLSearchParams({ region, question }).toString()))
    } catch (e: any) {
      E(e.message)
    } finally {
      B(false)
    }
  }
  return (
    <>
      <section className="panel pad stack">
        <h2>Ask about a published value</h2>
        <p>
          Local search matches trade, output or household spending questions to official series.
          Check the suggested labels before using a result. No remote model or personal notes are
          used. An optional local model may rank category matches. Values always come from the
          selected data release.
        </p>
        <form
          className="stack"
          onSubmit={(e) => {
            e.preventDefault()
            ask(text)
          }}
        >
          <Input
            label="Research question"
            value={text}
            onChange={Q}
            minLength={3}
            maxLength={240}
            required
            placeholder={'What was the trade balance in ' + region + '?'}
          />
          <div className="row">
            <Button variant="default" disabled={busy}>
              {busy ? 'Looking up evidence…' : 'Find evidence'}
            </Button>
            {[
              'What was the trade balance in ' + region + '?',
              'How much did households spend on clothing?',
              'What were wheat exports?',
            ].map((x) => (
              <button type="button" disabled={busy} className="chip" key={x} onClick={() => ask(x)}>
                {x}
              </button>
            ))}
          </div>
        </form>
      </section>
      {error && <div className="error">{error}</div>}
      {result && !result.answers.length && (
        <div className="panel empty">
          Unknown. Try a trade measure, output or household spending with a product or category.
        </div>
      )}
      {result?.mode && <p>{result.mode}</p>}
      {result?.answers.map((r: Row) => (
        <section key={r.label} className="panel pad stack">
          <div className="panelhead">
            <h2>{r.label}</h2>
            <span className="tag">{r.confidence}</span>
          </div>
          <h3>
            {title(r.metric)} · {r.region} · {r.year} · {money(r.value, true)}
          </h3>
          <details>
            <summary>
              Inspect {r.citations.length} source observations · {r.snapshot.slice(0, 12)}
            </summary>
            {r.citations.map((c: Row) => (
              <p key={c.vector}>
                <a className="link" href={c.source} target="_blank">
                  {c.vector} ↗
                </a>{' '}
                · {c.period} · {c.coordinate} · {num(c.amount)} {c.unit} {c.flag}
              </p>
            ))}
          </details>
          <div className="row">
            <a className="link" target="_blank" href={r.source}>
              Statistics Canada ↗
            </a>
            {r.value != null && (
              <Button
                onClick={() =>
                  go(
                    r.view,
                    {
                      year: r.year,
                      ...(r.view === 'product'
                        ? { product: r.label }
                        : r.view === 'consumption'
                          ? { category: r.label }
                          : {}),
                    },
                    r.region,
                  )
                }
              >
                Inspect series
              </Button>
            )}
          </div>
        </section>
      ))}
    </>
  )
}
