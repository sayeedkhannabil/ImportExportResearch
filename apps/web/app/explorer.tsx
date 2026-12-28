import { Evidence } from './evidence'
import { useState } from 'react'
import { Bookmark, Plus, RotateCcw, X } from 'lucide-react'
import { Button } from '../components/ui/button'
import {
  Grid,
  Select,
  Input,
  Pages,
  Tabs,
  money,
  show,
  title,
  num,
  pct,
  clean,
  Row,
  goods,
  hfce,
  models,
  constraints,
} from './common'
import Chart from './chart'

function Start({ year, first, q, set }: any) {
  return (
    <Select
      label="From year"
      items={Array.from({ length: year - first + 1 }, (_, i) => year - i)}
      value={q.start || first}
      onChange={(start: string) => set({ start })}
    />
  )
}
function ScoreDetail({ row }: any) {
  if (!row?.details) return null
  return (
    <section className="panel pad stack">
      <h2>Research scores · {row.confidence}</h2>
      <p>
        Scores use available evidence only. Each contribution below uses the full profile weights.
        Unknown inputs reduce coverage. Add research to assess commercial fit.
      </p>
      {Object.entries(row.details).map(([name, s]: any) => (
        <details key={name}>
          <summary>
            {name} · {s.score ?? 'Unknown'} {s.score != null && '/ 100'} · {s.coverage}% weight
            covered
          </summary>
          <div className="fields">
            {Object.entries(s.contributions).map(([k, v]: any) => (
              <div className="chip" key={k}>
                {k} · {v == null ? 'Unknown' : num(v) + ' pts'}
              </div>
            ))}
          </div>
        </details>
      ))}
    </section>
  )
}
export function Profile({ prefs, settings }: any) {
  return (
    <>
      <div className="fields">
        <Select
          label="Business model"
          value={prefs.model}
          items={models}
          onChange={(model: string) => settings({ model })}
        />
        {['floor', 'budget'].map((k) => (
          <Input
            key={k}
            type="number"
            min={0}
            label={k === 'floor' ? 'Min. capital · CAD' : 'Max. capital · CAD'}
            value={prefs[k]}
            onChange={(v: string) => settings({ [k]: Number(v) })}
          />
        ))}
      </div>
      <div className="fields">
        {Object.entries(constraints).map(([k, opts]: any) => (
          <div key={k}>
            <b>{title(k)}</b>
            {opts.map((opt: string) => {
              const a = prefs.constraints[k]
              return (
                <label key={opt} className="check">
                  <input
                    type="checkbox"
                    checked={a.includes(opt)}
                    onChange={() =>
                      settings({
                        constraints: {
                          ...prefs.constraints,
                          [k]: a.includes(opt) ? a.filter((x: string) => x !== opt) : [...a, opt],
                        },
                      })
                    }
                  />
                  {opt}
                </label>
              )
            })}
          </div>
        ))}
      </div>
    </>
  )
}
function Product(ctx: any) {
  const { q, set, data: d, edit, meta, region, go, records } = ctx
  const r = d.rows[0],
    note = records.find((e: Row) => e.region === region && e.payload.product === q.product)?.payload
  return (
    <>
      <section className="panel pad stack">
        <div className="panelhead">
          <h2>{clean(q.product)}</h2>
          <Button variant="default" onClick={() => edit(q.product)}>
            <Bookmark size={15} />
            {note ? 'Edit research' : 'Save product'}
          </Button>
          <Button onClick={() => go('comparison', { selections: JSON.stringify([q.product]) })}>
            Compare
          </Button>
        </div>
        <div className="fields">
          <Select
            search
            label="SUPC product"
            value={q.product}
            items={meta.products}
            onChange={(product: string) => set({ product })}
          />
          <Start {...ctx} />
        </div>
        <p>
          {q.product.match(/\[.*\]/)?.[0]} ·{' '}
          {r ? 'SUPC era starting ' + r.vintage : 'No published observation'} · {region} · {d.year}.
          Product history stops at classification breaks.
        </p>
      </section>
      {r && (
        <>
          <div className="kpis">
            {['imports', 'exports', 'production', 'dependency'].map((k) => (
              <div className="panel kpi" key={k}>
                <span>{title(k)}</span>
                <strong>{show(k, r[k])}</strong>
                <p>{k === 'dependency' ? 'Share of domestic demand' : 'Basic prices · CAD'}</p>
              </div>
            ))}
          </div>
          <Chart
            name="Comparable annual values"
            rows={d.trend}
            keys={['imports', 'exports', 'production']}
            source={d.sources[0]}
          />
          <section className="panel">
            <div className="panelhead">
              <h2>Trade and supply</h2>
            </div>
            <Grid
              exact
              rows={[r]}
              cols={[
                'international_imports',
                'domestic_imports',
                'international_exports',
                'domestic_exports',
                'balance',
                'import_growth',
                'export_growth',
                'availability',
                'supply_available',
              ]}
            />
            <p className="foot">
              Calculated availability excludes inventory adjustments. Domestic demand includes
              intermediate inputs and final use.
            </p>
          </section>
          <section className="panel">
            <div className="panelhead">
              <h2>Household and industrial use</h2>
            </div>
            <Grid
              rows={[r]}
              cols={['household_use', 'industrial_use', 'production_growth']}
              exact
            />
            <p className="foot">
              Use is valued at purchaser prices. Household use sums reported household entries for
              this SUPC good. Capacity is reported for national industries only.
              {d.cpi
                ? ' Household CPI context · ' +
                  d.cpi.category +
                  ' · ' +
                  pct(d.cpi.growth) +
                  ' annual average change · ' +
                  d.cpi.series[1].base +
                  ' · ' +
                  d.cpi.series[1].vector +
                  '. Trade values remain nominal.'
                : ' No matching complete consumer price series.'}
            </p>
            <div className="row pad">
              {d.cpi && (
                <Button
                  onClick={() =>
                    go('prices', { category: d.cpi.category, year: d.year, start: d.year - 1 })
                  }
                >
                  Inspect CPI
                </Button>
              )}
              <Button onClick={() => go('indicators', { feed: 'capacity' }, 'Canada')}>
                Industry capacity
              </Button>
              <Button onClick={() => go('indicators', { feed: 'inputs' })}>Imported inputs</Button>
            </div>
            <details className="pad">
              <summary>Producing industries and users</summary>
              <Grid
                rows={d.industries}
                cols={['industry', 'side', 'valuation', 'amount', 'vector']}
                exact
              />
            </details>
          </section>
          {region !== 'Canada' && (
            <section className="panel">
              <div className="panelhead">
                <h2>Supplying provinces and territories</h2>
                <span>
                  HHI {num(r.hhi)} · {pct(r.coverage)} coverage
                </span>
              </div>
              <Grid rows={d.suppliers} cols={['origin', 'amount', 'vector']} exact />
            </section>
          )}
          <ScoreDetail row={r} />
        </>
      )}
      <section className="panel pad stack">
        <h2>Commercial validation</h2>
        <p>
          Hypothesis · Could a local supplier serve a specific customer segment at a viable margin?
          Verify repeat orders, delivered quotes, competitors, distribution channels and regulatory
          barriers. Trade values do not measure revenue.
        </p>
        {note && (
          <>
            <p>
              {note.stage} · {note.notes}
            </p>
            <p>{note.validation}</p>
            <Evidence rows={note.observations} />
          </>
        )}
        <div className="row">
          <Button onClick={() => edit(q.product)}>Record evidence</Button>
          <Button onClick={() => go('costs')}>Model unit economics</Button>
        </div>
      </section>
    </>
  )
}
function Compare({ q, set, data, region, meta, bookmark, edit }: any) {
  const selections: string[] = JSON.parse(q.selections || '[]'),
    geo = selections.length ? meta.regions.includes(selections[0]) : !!q.product
  const opts = geo ? meta.regions : meta.products
  function change(a: string[]) {
    set({ selections: JSON.stringify(a) })
  }
  return (
    <>
      <section className="panel pad stack">
        <div className="panelhead">
          <h2>{selections.length} of 5 selected</h2>
          <Tabs
            value={geo ? 'regions' : 'products'}
            items={[
              ['products', 'Products'],
              ['regions', 'Regions'],
            ]}
            onChange={(v: string) =>
              set({
                product: v === 'regions' ? meta.products[0] : undefined,
                selections: v === 'regions' ? JSON.stringify([region]) : '[]',
              })
            }
          />
        </div>
        {geo && (
          <Select
            label="Compare this product"
            search
            value={q.product}
            items={meta.products}
            onChange={(product: string) => set({ product })}
          />
        )}
        {selections.length < 5 && (
          <Select
            key={selections.join()}
            search
            label={geo ? 'Add a region' : 'Add a product'}
            value=""
            items={opts.filter((i: string) => !selections.includes(i))}
            onChange={(i: string) => change([...selections, i])}
          />
        )}
        <div className="row">
          {selections.map((i) => (
            <Button key={i} onClick={() => change(selections.filter((s) => s !== i))}>
              {clean(i)}
              <X size={14} />
            </Button>
          ))}
        </div>
        <div>
          <Button disabled={!selections.length} onClick={bookmark}>
            <Bookmark size={15} />
            Save comparison
          </Button>
        </div>
      </section>
      {selections.length > 0 && (
        <section className="panel">
          <div className="tablewrap">
            <table>
              <thead>
                <tr>
                  <th>Indicator</th>
                  {selections.map((i) => (
                    <th key={i} style={{ whiteSpace: 'normal', minWidth: 155 }}>
                      {clean(i)}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {[
                  'supply_available',
                  'household_use',
                  'imports',
                  'exports',
                  'production',
                  'demand_growth',
                  'dependency',
                  'hhi',
                  'coverage',
                  'capital',
                  'economic',
                  'commercial',
                  'evidence',
                  'stage',
                  'confidence',
                ].map((k) => (
                  <tr key={k}>
                    <td>{title(k)}</td>
                    {selections.map((i) => (
                      <td key={i}>
                        {show(
                          k,
                          data.rows.find((r: Row) => r[geo ? 'region' : 'product'] === i)?.[k],
                          true,
                        )}
                      </td>
                    ))}
                  </tr>
                ))}
                <tr>
                  <td>Evidence</td>
                  {selections.map((i) => (
                    <td key={i}>
                      <Button onClick={() => edit(geo ? q.product : i, geo ? i : region)}>
                        Research
                      </Button>
                    </td>
                  ))}
                </tr>
              </tbody>
            </table>
          </div>
          <p className="foot">
            Domestic demand and dependency use the provincial supply identity. Unknown observations
            remain blank. Scores are relative to each region’s goods.
          </p>
        </section>
      )}
    </>
  )
}
export function Explorer(ctx: any) {
  const { data: d, view: v, q, go, set, meta, region, year, edit, bookmark, settings, prefs } = ctx
  const [mode, choose] = useState('sankey')
  if (v === 'indicators') return <Indicators {...ctx} />
  if (v === 'product') return <Product {...ctx} />
  if (v === 'comparison') return <Compare {...ctx} />
  const domestic = v === 'domestic',
    customs = v === 'customs',
    cons = v === 'consumption',
    prices = v === 'prices',
    opp = v === 'opportunities',
    prod = v === 'production',
    reg = v === 'regions',
    products = v === 'products'
  const rows = d.rows,
    metric = d.metric,
    s = d.summary,
    source = d.sources[0]
  const origins = q.origins?.split('|') || [],
    current = q.product || goods
  const metrics = [
    'imports',
    'exports',
    'international_imports',
    'international_exports',
    ...(region === 'Canada' && !reg ? [] : ['domestic_imports', 'domestic_exports']),
    'balance',
  ]
  const cols = domestic
    ? ['origin', 'product', 'amount', 'growth', 'share', 'hhi', 'coverage']
    : customs
      ? ['partner', 'amount', 'growth', 'share', 'first', 'last']
      : prices
        ? ['period', 'category', 'amount', 'base', 'growth', 'vector']
        : cons
          ? ['category', 'amount', 'per_capita', d.growth_key, 'share', 'flag']
          : reg
            ? [
                'region',
                metric,
                'imports',
                'exports',
                'balance',
                'total_output',
                'population',
                'spending',
                'per_capita',
              ]
            : opp
              ? [
                  'product',
                  'economic',
                  'commercial',
                  'evidence',
                  'confidence',
                  'capital',
                  'supply_available',
                  'demand_growth',
                  'dependency',
                  'stage',
                ]
              : prod
                ? [
                    'product',
                    'production',
                    'production_growth',
                    'industrial_use',
                    'household_use',
                    'imports',
                    'exports',
                  ]
                : [
                    'product',
                    metric,
                    d.growth_key,
                    'international_imports',
                    'domestic_imports',
                    'exports',
                    'balance',
                    'dependency',
                    'quality',
                  ]
  const open = (r: Row) =>
    reg
      ? go('overview', {}, r.region)
      : cons
        ? set({ category: r.category })
        : customs
          ? set({ partner: r.partner })
          : domestic
            ? set({ origins: r.origin, product: r.product, detail: false, search: '' })
            : go('product', { product: r.product })
  const checkbox = (k: string, label: string) => (
    <label className="check">
      <input type="checkbox" checked={!!q[k]} onChange={() => set({ [k]: !q[k] })} />
      {label}
    </label>
  )
  const names = Array.from(new Set(cols.filter(Boolean)))
  const matrix = meta.regions.slice(1)
  const trend = domestic
    ? Array.from(new Set(d.trend.map((r: Row) => r.year))).map((y) => ({
        year: y,
        ...Object.fromEntries(
          d.trend.filter((r: Row) => r.year === y).map((r: Row) => [r.origin, r.amount]),
        ),
      }))
    : d.trend
  return (
    <>
      {region === 'Canada' && opp && (
        <p className="notice">
          Canadian domestic demand sums published domestic use for all 13 jurisdictions only where
          complete. National dependency is unavailable.
        </p>
      )}
      <section className="panel pad stack">
        <div className="panelhead">
          <h2>{reg ? 'Regional rankings' : opp ? 'Candidate filters' : 'Filters'}</h2>
          <Button variant="ghost" onClick={() => go(v)}>
            <RotateCcw size={14} />
            Reset
          </Button>
          <Button onClick={bookmark}>
            <Bookmark size={14} />
            Save search
          </Button>
        </div>
        {opp && (
          <details>
            <summary>
              {prefs.model} · {money(prefs.floor, true)}–{money(prefs.budget, true)} · Edit
              constraints
            </summary>
            <div className="stack">
              <Profile {...ctx} />
              <Input
                label="Exclude product name fragments · separate with |"
                value={ctx.excluded}
                onChange={(exclude: string) => set({ exclude })}
              />
              <p>
                This editable screening assumption removes selected labels from the home-based
                search. Clear the field to include all goods.
              </p>
            </div>
          </details>
        )}
        <div className="fields">
          {(domestic || cons || prices || customs) && <Start {...ctx} />}
          {(reg || products) && (
            <Select
              label="Trade measure"
              items={metrics.map((i) => [i, title(i)])}
              value={metric}
              onChange={(metric: string) => set({ metric, sort: '' })}
            />
          )}
          {domestic && !q.detail && (
            <Select
              search
              label="Product"
              items={[goods, ...meta.products]}
              value={current}
              onChange={(product: string) => set({ product })}
            />
          )}
          {customs && (
            <>
              <Select
                label="Direction"
                items={['Import', 'Domestic export', ...(region === 'Canada' ? ['Re-export'] : [])]}
                value={q.direction || 'Import'}
                onChange={(direction: string) => set({ direction })}
              />
              <Select
                search
                label="NAPCS category"
                value={q.commodity || 'Total of all merchandise'}
                items={meta.commodities}
                onChange={(commodity: string) => set({ commodity })}
              />
              <Select
                label="Partner"
                items={[['', 'Rank partners'], ...meta.partners]}
                value={q.partner || ''}
                onChange={(partner: string) => set({ partner })}
              />
              <Select
                label="Reference month"
                value={q.month || 0}
                items={[
                  [0, 'Available months'],
                  ...Array.from({ length: 12 }, (_, i) => [
                    i + 1,
                    new Date(2020, i, 1).toLocaleString('en', { month: 'long' }),
                  ]),
                ]}
                onChange={(month: string) => set({ month })}
              />
            </>
          )}
          {(cons || prices) && (
            <Select
              search
              label="Trend category"
              value={q.category || (prices ? 'All-items' : hfce)}
              items={prices ? meta.indexes : meta.categories}
              onChange={(category: string) => set({ category })}
            />
          )}
          {cons && (
            <Select
              label="Price basis"
              items={['Current prices', '2017 constant prices']}
              value={q.basis || 'Current prices'}
              onChange={(basis: string) => set({ basis })}
            />
          )}
          {!prices && (
            <Input
              label="Search results"
              placeholder={domestic ? 'clothing | textile' : 'Filter by name'}
              value={q.search}
              onChange={(search: string) => set({ search })}
            />
          )}
          {!prices &&
            !reg &&
            ['minimum', 'maximum', ...(d.growth_key ? ['growth'] : [])].map((k) => (
              <Input
                key={k}
                label={k === 'growth' ? 'Min. YoY %' : title(k) + ' CAD'}
                type="number"
                placeholder="Any"
                value={q[k]}
                onChange={(n: string) => set({ [k]: n || undefined })}
              />
            ))}
          {(products || prod || opp) && (
            <Select
              label="Rank by"
              value={q.sort || ''}
              items={[
                ['', opp ? 'Economic score' : title(metric)],
                ...(d.growth_key ? [['growth', 'Annual growth']] : []),
                ...(opp
                  ? [
                      ['commercial', 'Commercial score'],
                      ['evidence', 'Evidence score'],
                      ['supply_available', 'Domestic demand'],
                    ]
                  : []),
              ]}
              onChange={(sort: string) => set({ sort, ascending: false })}
            />
          )}
        </div>
        {domestic && (
          <>
            <div className="row">
              <b>Origins</b>
              {meta.regions
                .slice(1)
                .filter((x: string) => x !== region)
                .map((x: string) => (
                  <button
                    key={x}
                    aria-pressed={origins.includes(x)}
                    className="chip"
                    onClick={() =>
                      set({
                        origins: (origins.includes(x)
                          ? origins.filter((a: string) => a !== x)
                          : [...origins, x]
                        ).join('|'),
                      })
                    }
                  >
                    {x}
                  </button>
                ))}
              <button className="link" onClick={() => set({ origins: '' })}>
                All
              </button>
            </div>
            <div className="row">
              {checkbox('detail', 'Search individual products')}
              <Button
                onClick={() =>
                  set({
                    origins: 'Ontario|Quebec|Alberta',
                    search: 'clothing|textile',
                    detail: true,
                    sort: 'amount',
                    ascending: false,
                  })
                }
              >
                Clothing and textiles · ON, QC, AB
              </Button>
            </div>
          </>
        )}
        {cons && (
          <div className="row">
            {checkbox('detail', 'Include subcategories and totals')}
            {checkbox('capita', 'Per person')}
            <p>Parent categories overlap their components. Shares use current prices only.</p>
          </div>
        )}
        {(opp || products || prod) && (
          <div className="row">
            {checkbox('partial', 'Include incomplete observations')}
            {opp && checkbox('known', 'Require documented fit')}
            {opp && ctx.excluded && (
              <button className="link" onClick={() => set({ exclude: '' })}>
                Remove {ctx.excluded.split('|').filter(Boolean).length} name exclusions
              </button>
            )}
            <p>
              {opp
                ? 'Unknown fit stays provisional. Open a product for contributions and evidence.'
                : 'Product growth is unavailable across SUPC breaks, including 2022.'}
            </p>
          </div>
        )}
        {customs && (
          <p>
            Clearance location can differ from consumption. Ranked partner groups include “Other
            countries”. HS codes, quantities and unit values are unavailable. Re-exports are
            national only.
          </p>
        )}
      </section>
      {reg && (
        <div className="two">
          <Chart
            rows={rows}
            kind="map"
            x="region"
            source={source}
            keys={[metric]}
            name={title(metric) + ' · ' + year}
            onPick={(r: string) => go('overview', {}, r)}
            height={335}
          />
          <Chart
            rows={rows}
            kind="bar"
            keys={[metric]}
            x="region"
            source={source}
            name="Provincial and territorial ranking"
            height={315}
          />
        </div>
      )}
      {domestic && !q.detail && rows.length > 0 && (
        <>
          <div className="two">
            <Chart
              name={'To ' + region}
              kind={mode}
              keys={['amount']}
              x="origin"
              rows={rows}
              source={source}
              height={350}
              actions={
                <Tabs
                  items={[
                    ['sankey', 'Sankey'],
                    ['flow', 'Map'],
                  ]}
                  value={mode}
                  onChange={choose}
                />
              }
            />
            <Chart
              name="Origin trends"
              keys={rows.slice(0, 5).map((r: Row) => r.origin)}
              rows={trend}
              source={source}
              height={310}
            />
          </div>
          <details className="panel pad">
            <summary>Origin–destination matrix · all destinations · {year}</summary>
            <Grid
              exact
              cols={['origin', ...matrix]}
              rows={matrix
                .filter((o: string) => !origins.length || origins.includes(o))
                .map((origin: string) => ({
                  origin,
                  ...Object.fromEntries(
                    d.matrix
                      .filter((r: Row) => r.origin === origin)
                      .map((r: Row) => [r.destination, r.amount]),
                  ),
                }))}
            />
          </details>
        </>
      )}
      {cons && (
        <div className="kpis">
          {[metric, d.growth_key, 'share', 'population'].map((k) => (
            <div key={k} className="panel kpi">
              <span>
                {title(k)} · {year}
              </span>
              <strong>{show(k, s[k])}</strong>
              <p>{q.category || hfce}</p>
            </div>
          ))}
        </div>
      )}
      {customs && s.amount != null && (
        <p className="notice">
          All countries · {s.first} to {s.last} · {money(s.amount, true)} · Reported partner HHI{' '}
          {num(s.hhi)} · Coverage {pct(s.coverage)}
        </p>
      )}
      {(prices || cons || customs) && (
        <Chart
          name={
            customs
              ? (q.partner || 'All countries') + ' · monthly customs'
              : q.category || (prices ? 'All-items' : hfce)
          }
          x={cons ? 'year' : 'period'}
          rows={d.trend}
          keys={[metric]}
          price={prices}
          source={cons && q.category === 'Goods' ? d.sources[1] : source}
        />
      )}
      {customs && (
        <details className="panel pad">
          <summary>Seasonality · monthly values by year</summary>
          <Grid
            exact
            cols={[
              'year',
              ...Array.from({ length: 12 }, (_, i) => 'M' + String(i + 1).padStart(2, '0')),
            ]}
            rows={Array.from(new Set(d.trend.map((r: Row) => r.year)))
              .reverse()
              .map((y) => ({
                year: y,
                ...Object.fromEntries(
                  d.trend
                    .filter((r: Row) => r.year === y)
                    .map((r: Row) => ['M' + r.period.slice(-2), r.amount]),
                ),
              }))}
          />
        </details>
      )}
      {prod && (
        <Chart
          name="All-industry output · goods and services"
          keys={['total_output']}
          rows={d.trend}
          source={d.sources[1]}
        />
      )}
      <section className="panel">
        <div className="panelhead">
          <h2>
            {opp
              ? 'Research candidates'
              : domestic
                ? 'Shipments into ' + region
                : cons
                  ? 'Spending categories'
                  : customs
                    ? 'Trading partners'
                    : reg
                      ? 'Regional comparison'
                      : prices
                        ? 'Published index values'
                        : 'Ranked products'}
          </h2>
          <span className="tag">
            {prices ? 'Index' : opp ? 'Provisional · 0–100' : 'CAD'} · {year}
          </span>
        </div>
        <Grid
          rows={rows}
          cols={names}
          open={prices ? undefined : open}
          price={prices}
          sort={(k: string) => set({ sort: k, ascending: q.sort === k ? !q.ascending : false })}
        />
        <Pages data={d} q={q} set={set} />
        {domestic && (
          <p className="foot">
            Shares use published imports. HHI uses all observed origins on a 0–1 scale. Coverage
            compares reported routes with published imports. No local use is included.
          </p>
        )}
        {opp && (
          <p className="foot">
            Economic scores are calculated relative to regional products. High domestic
            concentration favours import substitution. Other models favour supplier diversity.
            Commercial ratings require your evidence.
          </p>
        )}
      </section>
    </>
  )
}
function Indicators(ctx: any) {
  const { meta, data: d, region, q, set, go, bookmark } = ctx,
    feed = q.feed || 'retail',
    t = meta.tables[feed],
    price = feed.startsWith('counts') || ['business', 'capacity', 'freight'].includes(feed)
  const labels: Row = {
    retail: 'Retail sales',
    wholesale: 'Wholesale sales',
    manufacturing: 'Manufacturing sales',
    income: 'Household income',
    gdp: 'GDP by industry',
    freight: 'Truck freight prices',
    business: 'Openings and closures',
    capacity: 'Manufacturing capacity utilization',
    inputs: 'Imported inputs by industry',
    ...Object.fromEntries(
      Object.keys(meta.tables)
        .filter((k) => k.startsWith('counts'))
        .sort((a, b) => meta.tables[b].first.localeCompare(meta.tables[a].first))
        .map((k) => [k, 'Employer counts · ' + meta.tables[k].edition]),
    ),
  }
  const changed = (id: string) => {
    const r = meta.tables[id].regions
    go(
      'indicators',
      { feed: id },
      r.includes(region) ? region : r.includes('Manitoba') ? 'Manitoba' : r[0],
    )
  }
  const series =
    feed === 'manufacturing'
      ? d.trend.filter(
          (r: Row) =>
            r.year >=
            (d.year >= 2023
              ? 2023
              : d.year >= 2022
                ? 2022
                : d.year >= 2009
                  ? 2009
                  : d.year >= 2004
                    ? 2004
                    : 1992),
        )
      : d.trend
  return (
    <>
      <section className="panel pad stack">
        <div className="panelhead">
          <h2>{labels[feed]}</h2>
          <Button onClick={bookmark}>
            <Bookmark size={15} />
            Save search
          </Button>
        </div>
        <div className="fields">
          <Select
            label="Data source"
            value={feed}
            items={Object.entries(labels).filter(([id]) => meta.tables[id])}
            onChange={changed}
          />
          <Select
            search
            label="Series"
            items={t.options}
            value={q.category || t.default}
            onChange={(category: string) => set({ category })}
          />
          {t.measures.length > 0 && (
            <Select
              label="Measure"
              items={t.measures}
              value={
                q.measure ||
                meta.defaults[feed] ||
                (feed.startsWith('counts') ? meta.defaults.counts : t.measures[0])
              }
              onChange={(measure: string) => set({ measure })}
            />
          )}
          <Start {...ctx} />
        </div>
        <p>
          {t.title} · {t.frequency} · {region} · {t.first} – {t.latest}.{' '}
          {feed === 'manufacturing'
            ? 'The trend is limited to the current classification and revision period.'
            : feed.startsWith('counts')
              ? 'NAICS ' +
                t.naics +
                ' · ' +
                (t.same_dimensions
                  ? 'Same category and size labels as June 2026.'
                  : 'Category or size coverage differs from June 2026.') +
                ' Half-year codes represent June or December. Statistics Canada cautions against longitudinal comparisons.'
              : feed === 'inputs'
                ? 'All countries, summary industries. Imported inputs differ from the value embodied in exports. Provincial series begin in 2013.'
                : feed === 'capacity'
                  ? 'Canada only. Percent of manufacturing capacity used. Growth is a relative change.'
                  : feed === 'retail'
                    ? 'Unadjusted sales. E-commerce is only published for selected series.'
                    : feed === 'freight'
                      ? 'Canada only. An index does not measure shipping cost per order.'
                      : ''}
        </p>
        <p>
          Suppression and unavailable observations appear as —. Source flags include x for
          confidentiality, F for unreliable values and E for caution.
        </p>
      </section>
      <Chart
        name={(q.category || t.default) + ' · ' + (d.summary.unit || 'Source units')}
        rows={series}
        x="period"
        keys={['amount']}
        source={t.url}
        price={price}
        kind={feed.startsWith('counts') ? 'bar' : 'line'}
      />
      <section className="panel">
        <div className="panelhead">
          <h2>Published observations</h2>
        </div>
        <Grid
          exact
          price={price}
          rows={d.rows}
          cols={['period', 'category', 'measure', 'amount', 'unit', 'growth', 'flag', 'vector']}
          sort={(k: string) => set({ sort: k, ascending: q.sort === k ? !q.ascending : false })}
        />
        <Pages data={d} q={q} set={set} />
      </section>
    </>
  )
}
