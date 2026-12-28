import { useState } from 'react'
import {
  ArrowDownLeft,
  ArrowUpRight,
  Scale,
  ShoppingBag,
  ArrowRight,
  Users,
  Factory,
  Wallet,
  Boxes,
} from 'lucide-react'
import { money, num, pct, Change, Tabs, Grid, clean, Row, title } from './common'
import Chart from './chart'
export function Overview({ data: d, go, set, q, region, first, year }: any) {
  const [series, choose] = useState('trade')
  const s = d.summary,
    canada = region === 'Canada',
    metric = d.metric
  const keys =
    series === 'trade'
      ? ['imports', 'exports']
      : series === 'balance'
        ? ['balance']
        : ['international_balance', 'domestic_balance']
  const max = d.rows[0]?.[metric] || 1
  if (!s.year) return <div className="panel empty">No published totals for this selection.</div>
  return (
    <>
      <div className="kpis">
        {[
          [
            'imports',
            canada ? 'International imports' : 'Total imports',
            ArrowDownLeft,
            'import_growth',
            'teal',
          ],
          [
            'exports',
            canada ? 'International exports' : 'Total exports',
            ArrowUpRight,
            'export_growth',
            'violet',
          ],
          ['balance', 'Trade balance', Scale, null, 'amber'],
          ['spending', 'Household spending', ShoppingBag, 'spending_growth', 'blue'],
        ].map(([key, label, Icon, growth, tone]: any) => (
          <section className="panel kpi" key={key}>
            <div className="khead">
              <span className={'badge ' + tone}>
                <Icon size={17} />
              </span>
              {label}
            </div>
            <strong title={money(s[key], true)}>{money(s[key])}</strong>
            <div>
              {growth ? (
                <>
                  <Change value={s[growth]} /> vs. {d.year - 1}
                </>
              ) : s.balance == null ? (
                'Unknown'
              ) : s.balance < 0 ? (
                'Trade deficit'
              ) : s.balance > 0 ? (
                'Trade surplus'
              ) : (
                'Balanced trade'
              )}
            </div>
          </section>
        ))}
      </div>
      <div className="dashboard">
        <Chart
          name="Trade trends"
          height={256}
          rows={d.trend}
          keys={keys}
          source={d.sources[0]}
          actions={
            <Tabs
              value={series}
              onChange={choose}
              items={[
                ['trade', 'Flows'],
                ['balance', 'Balance'],
                ...(canada ? [] : [['channels', 'Channels']]),
              ]}
            />
          }
        />
        <section className="panel ranking">
          <div className="panelhead">
            <h2>Top {metric}</h2>
            <Tabs
              value={metric}
              items={[
                ['imports', 'Imports'],
                ['exports', 'Exports'],
              ]}
              onChange={(metric: string) => set({ metric })}
            />
          </div>
          <div className="ranklist">
            {d.rows.slice(0, 5).map((r: Row, i: number) => (
              <button
                key={r.product}
                onClick={() => go('product', { product: r.product })}
                title={r.product}
              >
                <span className="index">{String(i + 1).padStart(2, '0')}</span>
                <span className="ranklabel">{clean(r.product)}</span>
                <b>{money(r[metric])}</b>
                <span className="track">
                  <i
                    style={{
                      width: (100 * r[metric]) / max + '%',
                      background: metric === 'exports' ? '#7564d8' : undefined,
                    }}
                  />
                </span>
              </button>
            ))}
          </div>
          <button className="link all" onClick={() => go('products', { metric })}>
            Explore all products <ArrowRight size={15} />
          </button>
        </section>
      </div>
      {canada && d.regional && (
        <div className="two">
          <Chart
            name="International imports by region"
            rows={d.regional}
            kind="map"
            x="region"
            keys={['international_imports']}
            height={360}
            source={d.sources[0]}
            onPick={(r: string) => go('overview', {}, r)}
          />
          <Chart
            name="International balances"
            rows={d.regional}
            x="region"
            kind="bar"
            keys={['international_balance']}
            height={325}
            source={d.sources[0]}
          />
        </div>
      )}
      <section className="panel">
        <div className="panelhead">
          <h2>Goods trade by channel</h2>
          <span className="tag">Basic prices · {d.year}</span>
        </div>
        <Grid
          exact
          rows={[
            {
              channel: 'International',
              imports: s.international_imports,
              exports: s.international_exports,
              balance: s.international_balance,
            },
            ...(canada
              ? []
              : [
                  {
                    channel: 'Interprovincial',
                    imports: s.domestic_imports,
                    exports: s.domestic_exports,
                    balance: s.domestic_balance,
                  },
                  {
                    channel: 'Combined',
                    imports: s.imports,
                    exports: s.exports,
                    balance: s.balance,
                  },
                ]),
          ]}
          cols={['channel', 'imports', 'exports', 'balance']}
        />
        <p className="foot">
          Calculated from published goods totals.{' '}
          {canada
            ? 'Domestic routes are excluded from the national balance.'
            : 'Combined figures include both international and interprovincial flows.'}{' '}
          <a href={d.sources[0]} target="_blank">
            12-10-0101-01 ↗
          </a>
        </p>
      </section>
      <div className="kpis">
        {[
          ['population', 'July 1 population', Users],
          ['per_capita', 'Spending per person', Wallet],
          ['goods_spending', 'Household goods', Boxes],
          ['total_output', 'All-industry output', Factory],
        ].map(([k, label, Icon]: any) => (
          <section className="panel kpi" key={k}>
            <div className="khead">
              <Icon size={16} />
              {label}
            </div>
            <strong>{k === 'population' ? num(s[k]) : money(s[k])}</strong>
            <div>
              {d.year} · {k === 'total_output' ? 'All products' : 'Annual'}
            </div>
          </section>
        ))}
      </div>
      <section className="panel pad">
        <div className="panelhead">
          <h2>Annualized {metric} growth</h2>
          <label className="picker">
            From
            <select
              aria-label="Trend start"
              value={q.start || first}
              onChange={(e) => set({ start: Number(e.target.value) })}
            >
              {Array.from({ length: year - first + 1 }, (_, i) => (
                <option key={i}>{i + first}</option>
              ))}
            </select>
          </label>
          <b>{pct(d.cagr)} CAGR</b>
        </div>
        <p>
          Calculated over complete annual observations through {year}. Select a start year to update
          the trade chart.
        </p>
      </section>
      <Chart
        name={'Largest ' + metric + ' by product'}
        rows={d.rows.slice(0, 18).filter((r: Row) => r[metric] > 0)}
        keys={[metric]}
        x="product"
        kind="tree"
        source={d.sources[0]}
      />
      <section className="panel">
        <div className="panelhead">
          <h2>Fastest-growing {metric}</h2>
          <span className="tag">Comparable products · YoY</span>
        </div>
        <Grid
          rows={[...d.rows]
            .filter((r: Row) => r[d.growth_key] != null)
            .sort((a, b) => b[d.growth_key] - a[d.growth_key])
            .slice(0, 5)}
          cols={['product', metric, d.growth_key]}
          open={(r: Row) => go('product', { product: r.product })}
        />
      </section>
    </>
  )
}
