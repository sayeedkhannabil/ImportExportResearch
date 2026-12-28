'use client'
import { useEffect, useState } from 'react'
import {
  BookOpen,
  ChartColumn,
  Activity,
  LayoutDashboard,
  Map,
  MapPin,
  Globe2,
  Truck,
  ShoppingBasket,
  Factory,
  Boxes,
  ScanSearch,
  Columns3,
  Calculator,
  Bookmark,
  Database,
  Settings,
  Sun,
  Moon,
  Menu,
  ChevronRight,
  CalendarDays,
  ArrowLeft,
  TrendingUp,
  PanelLeftClose,
  PanelLeftOpen,
  X,
} from 'lucide-react'
import { Row, request, Csv, goods, hfce, models, baseConstraints } from './common'
import { Button } from '../components/ui/button'
import { Overview } from './overview'
import { Customs } from './customs'
import { Explorer } from './explorer'
import { Workspace, Notebook, Costs, SettingsPanel, Management, Assistant } from './workspace'
const nav: any[] = [
  ['Explore'],
  ['overview', 'Overview', LayoutDashboard],
  ['canada', 'Canada', Map],
  ['regions', 'Provinces', MapPin],
  ['Markets'],
  ['customs', 'International Trade', Globe2],
  ['hs', 'HS Trade & Tariffs', ScanSearch],
  ['domestic', 'Domestic Trade', Truck],
  ['consumption', 'Consumption', ShoppingBasket],
  ['production', 'Production', Factory],
  ['prices', 'Consumer Prices', TrendingUp],
  ['indicators', 'Market Indicators', ChartColumn],
  ['products', 'Product Explorer', Boxes],
  ['Research'],
  ['opportunities', 'Opportunity Finder', ScanSearch],
  ['comparison', 'Comparison', Columns3],
  ['costs', 'Unit Economics', Calculator],
  ['research', 'Research Workspace', Bookmark],
  ['assistant', 'Research Assistant', BookOpen],
  ['System'],
  ['quality', 'Data Management', Database],
  ['settings', 'Settings', Settings],
]
const init = {
  view: 'overview',
  region: 'Manitoba',
  q: {},
  prefs: { budget: 10000, floor: 2000, model: models[0], constraints: baseConstraints },
  dark: false,
}
export default function App() {
  const [state, put] = useState<Row>(init),
    [ready, load] = useState(false),
    [meta, M] = useState<Row>(),
    [data, D] = useState<Row>(),
    [error, fail] = useState(''),
    [busy, B] = useState(false),
    [records, R] = useState<Row[]>([]),
    [note, N] = useState<Row>(),
    [rev, reload] = useState(0),
    [menu, toggle] = useState(false),
    [small, collapse] = useState(false),
    [toast, T] = useState('')
  const { view, region, q, prefs, dark } = state
  function update(change: Row) {
    put((s) => ({ ...s, ...change }))
  }
  function set(patch: Row) {
    put((s) => ({ ...s, q: { ...s.q, page: 1, ...patch } }))
  }
  const settings = (patch: Row) => update({ prefs: { ...prefs, ...patch } })
  useEffect(() => {
    try {
      put({ ...init, ...JSON.parse(localStorage.getItem('northline') || '{}') })
    } catch {}
    load(true)
    window.onpopstate = (e) => {
      if (e.state?.view) put(e.state)
    }
    return () => {
      window.onpopstate = null
    }
  }, [])
  useEffect(() => {
    if (ready) {
      localStorage.setItem('northline', JSON.stringify(state))
      window.history.replaceState(state, '', location.href)
    }
  }, [state, ready])
  useEffect(() => {
    if (!toast) return
    const t = setTimeout(() => T(''), 3200)
    return () => clearTimeout(t)
  }, [toast])
  useEffect(() => {
    request('meta')
      .then(M)
      .catch((e) => fail(e.message))
    request('research')
      .then(R)
      .catch((e) => fail(e.message))
  }, [rev])
  const active = view === 'canada' ? 'overview' : view,
    local = ['settings', 'research', 'costs', 'assistant', 'hs'].includes(view)
  const table =
    meta?.tables[
      view === 'indicators'
        ? q.feed || 'retail'
        : (
            {
              consumption: 'households',
              prices: 'cpi',
              customs: 'customs',
              production: 'supply',
            } as Row
          )[view] || 'trade'
    ]
  const year = Number(q.year || table?.latest.slice(0, 4)),
    first = Number(table?.first.slice(0, 4)),
    last = Number(table?.latest.slice(0, 4))
  const geo =
    view === 'canada'
      ? 'Canada'
      : view === 'indicators' && table && !table.regions.includes(region)
        ? table.regions.includes('Manitoba')
          ? 'Manitoba'
          : table.regions[0]
        : region
  const params: any = {
    view: active,
    region: geo,
    year,
    limit: active === 'overview' ? 500 : 50,
    ...q,
  }
  if (['opportunities', 'product', 'comparison'].includes(view))
    Object.assign(params, {
      ...prefs,
      weights: prefs.weights ? JSON.stringify(prefs.weights) : '',
      constraints: JSON.stringify(prefs.constraints),
    })
  if (
    view === 'opportunities' &&
    q.exclude === undefined &&
    prefs.constraints.home.length === 1 &&
    prefs.constraints.home[0] === 'Home-based'
  )
    params.exclude =
      'vehicle|truck|aircraft|fuel|diesel|gasoline|petroleum|crude oil|natural gas|electricity|pharmaceutical|machinery|locomotive|trailer|tobacco|cannabis|firearm|ammunition|livestock|fertilizer'
  if (view === 'prices' && !q.category) params.category = 'All-items'
  const query = new URLSearchParams(
    Object.entries(params).filter(([_, v]) => v != null && v !== '') as any,
  ).toString()
  useEffect(() => {
    if (!meta || !ready) return
    fail('')
    if (local) {
      B(false)
      return
    }
    let cancel = false
    B(true)
    const timer = setTimeout(
      () =>
        request('explore?' + query)
          .then((d) => {
            if (!cancel) D({ ...d, view })
          })
          .catch((e) => {
            if (!cancel) fail(e.message)
          })
          .finally(() => {
            if (!cancel) B(false)
          }),
      100,
    )
    return () => {
      cancel = true
      clearTimeout(timer)
    }
  }, [query, meta, ready, local, rev, view])
  function go(target: string, patch: Row = {}, place?: string) {
    const to =
      place ||
      (target === 'domestic' && geo === 'Canada'
        ? 'Manitoba'
        : target === 'overview' && view === 'canada'
          ? region
          : geo)
    const carry =
      table &&
      [
        'overview',
        'regions',
        'products',
        'product',
        'opportunities',
        'comparison',
        'production',
        'domestic',
        'canada',
        'quality',
      ].includes(target) &&
      year >= Number(meta?.tables.trade.first) &&
      year <= Number(meta?.tables.trade.latest)
        ? { year }
        : {}
    const next: Row = {
      ...state,
      view: target,
      region: target === 'canada' ? region : to,
      q: { ...carry, ...patch },
    }
    if (target === 'product') next.q = { ...next.q, product: patch.product || q.product }
    window.history.pushState(next, '', '#' + target)
    toggle(false)
    if (target !== view) D(undefined)
    put(next)
    window.scrollTo(0, 0)
  }
  async function save(entry: Row) {
    const saved = await request('research', entry)
    R([saved, ...records.filter((r) => r.id !== saved.id)])
    T('Saved to Research Workspace')
    N(undefined)
    reload((v) => v + 1)
  }
  function edit(product: string, place = geo) {
    N(
      records.find(
        (r) => r.kind === 'Product' && r.payload.product === product && r.region === place,
      ) || {
        kind: 'Product',
        title: product,
        region: place,
        payload: {
          product,
          year,
          snapshot: meta?.version,
          stage: 'Discovered',
          model: prefs.model,
        },
      },
    )
  }
  async function bookmark() {
    try {
      await save({
        title:
          (view === 'comparison'
            ? 'Comparison'
            : nav.find((n) => n[0] === view)?.[1] || 'Product') +
          ' · ' +
          geo +
          ' · ' +
          year +
          (q.search ? ' · ' + q.search : ''),
        kind: view === 'comparison' ? 'Comparison' : 'Search',
        region: geo,
        payload: { view, q: { ...q, year }, prefs, snapshot: meta?.version },
      })
    } catch (e: any) {
      fail(e.message)
    }
  }
  const label = view === 'product' ? 'Product detail' : nav.find((n) => n[0] === view)?.[1]
  const ctx = {
    data,
    meta,
    go,
    set,
    q,
    region: geo,
    view,
    year,
    first,
    last,
    records,
    save,
    edit,
    N,
    prefs,
    excluded: params.exclude || '',
    settings,
    reload,
    update,
    bookmark,
    T,
    fail,
  }
  return (
    <div
      className={'shell ' + (small ? 'small ' : '') + (menu ? 'mobile ' : '')}
      data-theme={dark ? 'dark' : 'light'}
    >
      {menu && (
        <button className="shade" aria-label="Close navigation" onClick={() => toggle(false)} />
      )}
      <aside>
        <div className="brand">
          <svg width="34" height="34" viewBox="0 0 38 38" fill="none">
            <path d="M3 29 16 6l5 9-8 14h-10Z" fill="#54d7bd" />
            <path d="M18 29 26 15l9 14H18Z" fill="#e0fbef" />
            <path fill="#56d9bb" d="m29 1 1.6 5.4L36 8l-5.4 1.6L29 15l-1.6-5.4L22 8l5.4-1.6Z" />
          </svg>
          <span>Northline</span>
          <button className="mob" onClick={() => toggle(false)}>
            <X />
          </button>
        </div>
        <nav>
          {nav.map(([id, text, Icon]) =>
            Icon ? (
              <button
                key={id}
                title={text}
                aria-label={text}
                className={view === id || (view === 'product' && id === 'products') ? 'active' : ''}
                onClick={() => go(id)}
              >
                <Icon size={17} />
                <span>{text}</span>
              </button>
            ) : (
              <h3 key={id}>{id}</h3>
            ),
          )}
        </nav>
        <div className="sidefoot">
          <Activity size={16} />
          <span>
            Canadian economic
            <br />
            intelligence
          </span>
        </div>
      </aside>
      <main>
        <header>
          <button aria-label="Toggle menu" className="mob icon" onClick={() => toggle(true)}>
            <Menu size={20} />
          </button>
          <button
            className="desktop icon"
            aria-label="Collapse sidebar"
            onClick={() => collapse(!small)}
          >
            {small ? <PanelLeftOpen size={18} /> : <PanelLeftClose size={18} />}
          </button>
          <span className="crumb">
            Workspace <ChevronRight size={13} />
          </span>
          <b>{label}</b>
          <div className="spacer" />
          <span className="connection">
            <i /> {meta ? 'Local data' : 'Connecting'}
          </span>
          <button
            aria-label="Switch theme"
            className="icon"
            onClick={() => update({ dark: !dark })}
          >
            {dark ? <Sun size={18} /> : <Moon size={18} />}
          </button>
        </header>
        <div className="content">
          <div className="heading">
            <div>
              {view === 'product' && (
                <button className="link" onClick={() => history.back()}>
                  <ArrowLeft size={14} />
                  Back
                </button>
              )}
              <h1>{active === 'overview' ? geo + ' overview' : label}</h1>
              <p>
                {active === 'overview'
                  ? 'Annual goods trade and household spending in Canadian dollars.'
                  : (
                      {
                        hs: 'Monthly merchandise at detailed Canadian tariff and export codes.',
                        customs:
                          'Monthly customs values by clearance province and principal trading partner.',
                        domestic:
                          'Interprovincial shipments by origin and destination, excluding local use.',
                        opportunities:
                          'Screen research hypotheses. Imports alone do not establish unmet demand.',
                        production: 'Domestic industry output at basic prices, by SUPC product.',
                        consumption: 'Annual household final consumption, including services.',
                        products: 'Rank SUPC goods by trade value or comparable annual growth.',
                        regions: 'Compare all ten provinces and three territories.',
                        quality: 'Source releases, refresh history and reconciliation.',
                        research: 'Reopen saved products, searches, comparisons and calculations.',
                        costs: 'Estimate a single order sold over one period.',
                        indicators:
                          'Explore published series without combining industries, measures or valuation bases.',
                        prices: 'Monthly, unadjusted indexes. Base periods vary by series.',
                        comparison:
                          'Compare up to five products or jurisdictions within one reference year.',
                        settings:
                          'Set the research profile and score weights stored in this browser.',
                      } as Row
                    )[view]}
              </p>
            </div>
            {!local && meta && (
              <div className="controls">
                <label className="picker">
                  <MapPin size={16} />
                  <select
                    aria-label="Geography"
                    value={geo}
                    onChange={(e) =>
                      view === 'canada'
                        ? go('overview', {}, e.target.value)
                        : put((s) => ({
                            ...s,
                            region: e.target.value,
                            q: {
                              ...q,
                              page: 1,
                              origins: undefined,
                              direction: q.direction === 'Re-export' ? undefined : q.direction,
                              metric: q.metric?.startsWith('domestic') ? undefined : q.metric,
                              sort: undefined,
                            },
                          }))
                    }
                  >
                    {(view === 'indicators' ? table.regions : meta.regions).map((i: string) => (
                      <option key={i} disabled={view === 'domestic' && i === 'Canada'}>
                        {i}
                      </option>
                    ))}
                  </select>
                </label>
                <label className="picker">
                  <CalendarDays size={16} />
                  <select
                    aria-label="Reference year"
                    value={year}
                    onChange={(e) => set({ year: +e.target.value, start: undefined })}
                  >
                    {Array.from({ length: last - first + 1 }, (_, i) => (
                      <option key={i}>{last - i}</option>
                    ))}
                  </select>
                </label>
                {
                  <Button asChild variant="default">
                    <a download href={'/api/export?' + query}>
                      <svg
                        width="16"
                        height="16"
                        viewBox="0 0 24 24"
                        fill="none"
                        stroke="currentColor"
                        strokeWidth="2"
                      >
                        <path d="M12 3v12m-5-5 5 5 5-5M4 15v5h16v-5" />
                      </svg>
                      Export CSV
                    </a>
                  </Button>
                }
              </div>
            )}
          </div>
          {error && (
            <div role="alert" className="error">
              {error}{' '}
              <Button
                onClick={() => {
                  fail('')
                  reload((v) => v + 1)
                }}
              >
                Retry
              </Button>{' '}
              <Button
                onClick={() => {
                  put(init)
                  fail('')
                }}
              >
                Reset filters
              </Button>
            </div>
          )}
          {!meta || !ready || (!local && (!data || data.view !== view)) ? (
            <div className="panel empty">
              {error ? 'Check the API and dataset status.' : 'Loading official observations…'}
            </div>
          ) : (
            <div key={view + dark} className={'stack ' + (busy ? 'busy' : '')} aria-busy={busy}>
              {!local &&
                data?.warnings.map((msg: string) => (
                  <p key={msg} className="notice">
                    {msg}
                  </p>
                ))}
              {active === 'overview' ? (
                <Overview {...ctx} />
              ) : view === 'hs' ? (
                <Customs {...ctx} />
              ) : view === 'assistant' ? (
                <Assistant {...ctx} />
              ) : view === 'settings' ? (
                <SettingsPanel {...ctx} />
              ) : view === 'costs' ? (
                <Costs {...ctx} />
              ) : view === 'research' ? (
                <Workspace {...ctx} />
              ) : view === 'quality' ? (
                <Management {...ctx} />
              ) : (
                <Explorer {...ctx} />
              )}
              {!local && data && (
                <footer>
                  <b>Statistics Canada</b>{' '}
                  {data.sources.map((url: string) => (
                    <a key={url} target="_blank" href={url}>
                      {url
                        .split('=')
                        .pop()
                        ?.replace(/(\d\d)(\d\d)(\d{4})(\d\d)/, '$1-$2-$3-$4')}{' '}
                      ↗
                    </a>
                  ))}
                  <span>— Unknown or not applicable</span>
                  <small>{data.attribution}</small>
                </footer>
              )}
            </div>
          )}
        </div>
      </main>
      {note && <Notebook {...ctx} entry={note} />}{' '}
      {toast && (
        <div role="status" className="toast">
          {toast}
        </div>
      )}
    </div>
  )
}
