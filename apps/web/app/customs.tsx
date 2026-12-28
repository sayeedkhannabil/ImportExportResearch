import { useEffect, useState } from 'react'
import { Button } from '../components/ui/button'
import { Row, request, Csv, Input, Select, Grid, Pages, num, money } from './common'
import Chart from './chart'

function Tariff({ t, code }: { t: Row; code: string }) {
  const [origin, O] = useState(''),
    [treatment, T] = useState(''),
    [on, D] = useState(t.checked),
    [confirmed, C] = useState(false),
    [result, R] = useState<Row>(),
    [error, E] = useState('')
  const [item, I] = useState(code)
  const update = (fn: any) => (v: string) => {
    fn(v)
    R(undefined)
    E('')
  }
  return (
    <section className="panel pad stack">
      <div className="panelhead">
        <h2>Canadian tariff schedule · {t.edition}</h2>
        <a className="link" target="_blank" href={t.sources[0].url}>
          CBSA ↗
        </a>
      </div>
      <p>
        Schedule checked from {t.start} through {t.checked}. Confirm origin using documentation and
        check the applicable rules of origin. Partner country alone cannot establish eligibility.
        Special duties and taxes require separate review.
      </p>
      <form
        className="stack"
        onSubmit={async (e) => {
          e.preventDefault()
          R(undefined)
          E('')
          try {
            R(
              await request(
                'tariff?' +
                  new URLSearchParams({
                    code: item,
                    origin,
                    treatment,
                    on,
                    documented: String(confirmed),
                  }),
              ),
            )
          } catch (e: any) {
            E(e.message)
          }
        }}
      >
        <div className="fields">
          <Input
            label="Canadian item · 8 or 10 digits"
            required
            pattern="[0-9]{8}([0-9]{2})?"
            value={item}
            onChange={update(I)}
          />
          <Select
            label="Documented origin"
            value={origin}
            items={[['', 'Choose country'], ...Object.keys(t.origins).sort()]}
            onChange={update((v: string) => {
              O(v)
              T('')
              C(false)
            })}
          />
          <Select
            label="Treatment"
            value={treatment}
            items={[['', 'Select treatment'], ...(t.origins[origin]?.eligible || [])]}
            onChange={update(T)}
          />
          <Input
            label="Entry date"
            type="date"
            required
            min={t.start}
            max={t.checked}
            value={on}
            onChange={update(D)}
          />
        </div>
        <label className="check">
          <input
            type="checkbox"
            checked={confirmed}
            onChange={(e) => {
              C(e.target.checked)
              R(undefined)
            }}
          />
          I checked the origin documents and treatment requirements.
        </label>
        <div>
          <Button disabled={!confirmed || !origin || !treatment}>Look up rate</Button>
        </div>
      </form>
      {error && <p role="alert">{error}</p>}
      {result && (
        <div className="notice">
          <b>
            {result.treatment} · {result.rate} · effective {result.effective}
          </b>{' '}
          · {result.code} · {result.description} {result.suffix} {result.footnote}
        </div>
      )}
      <div className="row">
        <a className="link" href={t.sources[1].url}>
          Tariff workbook ↗
        </a>
        <a className="link" href={t.sources[2].url}>
          Country treatments ↗
        </a>
      </div>
    </section>
  )
}
export function Customs({ q, region, set, go }: any) {
  const [m, M] = useState<Row>(),
    [d, D] = useState<Row>(),
    [error, E] = useState('')
  useEffect(() => {
    request('hs/menu')
      .then(M)
      .catch((e) => E(e.message))
  }, [])
  const flow = q.flow || 'Imp',
    year = q.year || m?.years[0],
    part = m?.partitions[year + '-' + flow],
    place = flow === 'Tot_Exp' ? 'Canada' : q.region || region
  const query = new URLSearchParams(
    Object.entries({ ...q, flow, year, region: place }).filter(
      ([_, v]) => v != null && v !== '',
    ) as any,
  ).toString()
  useEffect(() => {
    if (!part) return
    let active = true
    D(undefined)
    E('')
    const timer = setTimeout(
      () =>
        request('hs?' + query)
          .then((data) => {
            if (active) D(data)
          })
          .catch((e) => {
            if (active) E(e.message)
          }),
      180,
    )
    return () => {
      active = false
      clearTimeout(timer)
    }
  }, [query, part])
  if (!part) return <p className="notice">{error || 'Loading customs releases…'}</p>
  const reset = (patch: Row) => go('hs', { flow, year, ...patch }, place)
  const input = (key: string, label: string, type = 'text', props = {}) => (
    <Input
      {...props}
      label={label}
      type={type}
      value={q[key]}
      onChange={(v: string) => set({ [key]: v })}
    />
  )
  return (
    <>
      <section className="panel pad stack">
        <div className="panelhead">
          <h2>
            {flow === 'Imp' ? 'HS10' : 'HS8'} · {m.flows[flow]}
          </h2>
          <Csv url={'hs.csv?' + query} />
        </div>
        <div className="fields">
          <Select
            label="Flow"
            value={flow}
            items={Object.entries(m.flows)}
            onChange={(flow: string) => reset({ flow })}
          />
          <Select
            label="Customs geography"
            disabled={flow === 'Tot_Exp'}
            value={place}
            items={Array.from(new Set(['Canada', ...part.regions]))}
            onChange={(region: string) => set({ region })}
          />
          <Select
            label="Customs year"
            value={year}
            items={m.years}
            onChange={(year: string) => reset({ year })}
          />
          <Select
            label="Month"
            value={q.month || 0}
            items={[
              [0, 'All available'],
              ...Array.from({ length: Number(part.latest.slice(-2)) }, (_, i) => i + 1),
            ]}
            onChange={(month: string) => set({ month })}
          />
          {input('hs', 'HS code or prefix', 'text', {
            maxLength: flow === 'Imp' ? 10 : 8,
            inputMode: 'numeric',
          })}
          {input('search', 'Product description')}
          <Select
            label="Partner country"
            search
            items={['All partners', ...part.partners]}
            value={q.partner || 'All partners'}
            onChange={(v: string) => set({ partner: v === 'All partners' ? '' : v })}
          />
          <Select
            label="Reported unit"
            value={q.unit || ''}
            items={[['', 'All units'], ...part.units]}
            onChange={(unit: string) => set({ unit, min_qty: '', max_qty: '' })}
          />
          {input('minimum', 'Minimum CAD', 'number')}
          {input('maximum', 'Maximum CAD', 'number')}
          {input('min_qty', 'Minimum quantity', 'number', {
            min: 0,
            disabled: !q.unit || q.unit === 'N/A',
          })}
          {input('max_qty', 'Maximum quantity', 'number', {
            min: 0,
            disabled: !q.unit || q.unit === 'N/A',
          })}
        </div>
        <p>
          {flow === 'Imp'
            ? 'Imports use province of clearance. This may differ from final consumption.'
            : flow === 'Tot_Exp'
              ? 'Total exports include re-exports and are only available nationally.'
              : 'Domestic exports use province of origin and exclude re-exports.'}{' '}
          Select a physical unit for quantity limits. Limits apply per month, detailed code, partner
          and unit across the selected geography.
        </p>
        <p>
          <a className="link" href={part.url}>
            Statistics Canada CIMT ↗
          </a>{' '}
          · {part.first} – {part.latest} · {num(part.rows)} source rows · {num(part.unmatched)}{' '}
          metadata exceptions · {part.published}
        </p>
      </section>
      {error ? (
        <p role="alert" className="error">
          {error}
        </p>
      ) : !d ? (
        <p>Reading customs observations…</p>
      ) : (
        <>
          <section className="panel">
            <div className="panelhead">
              <h2>
                {place} · {money(d.amount, true)} CAD
              </h2>
              <span>{num(d.total)} observations</span>
            </div>
            <Grid
              exact
              rows={d.rows}
              cols={[
                'hs',
                'description',
                'period',
                'partner',
                'amount',
                'quantity',
                'unit',
                'unit_value',
                'valid_from',
                'valid_to',
              ]}
            />
            <Pages data={d} q={{ ...q, limit: 50 }} set={set} />
            <p className="foot">
              Calculated CAD per reported unit requires a dated unit match and positive quantities
              on every component. A dash means insufficient evidence. 999912 marks an open validity
              interval. Unit values are customs averages.
            </p>
          </section>
          {d.total > 0 && (
            <>
              <Chart
                name="Monthly customs value · CAD"
                x="period"
                keys={['amount']}
                rows={d.trend}
                source={part.url}
              />
              <Chart
                name="Largest partners · CAD"
                x="partner"
                keys={['amount']}
                rows={d.partners}
                source={part.url}
                kind="bar"
              />
            </>
          )}
        </>
      )}
      {m.tariff.origins && (
        <Tariff key={flow + q.hs} t={m.tariff} code={flow === 'Imp' ? q.hs || '' : ''} />
      )}
    </>
  )
}
