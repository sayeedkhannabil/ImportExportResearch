import { useState, useEffect, useId } from 'react'
import {
  ArrowDownRight,
  ArrowUpRight,
  ArrowLeft,
  ArrowRight,
  ChevronDown,
  Download,
} from 'lucide-react'
import { Button } from '../components/ui/button'
export type Row = Record<string, any>
export const money = (n: any, exact = false) =>
  n == null
    ? '—'
    : (Number(n) < 0 ? '−' : '') +
      '$' +
      Math.abs(Number(n)).toLocaleString('en-CA', {
        notation: exact ? 'standard' : 'compact',
        minimumFractionDigits: exact ? 0 : 2,
        maximumFractionDigits: 2,
      })
export const num = (n: any) =>
  n == null ? '—' : Number(n).toLocaleString('en-CA', { maximumFractionDigits: 2 })
export const pct = (n: any) => (n == null ? '—' : num(n) + '%')
export const clean = (s: string) => s?.replace(/ \[.*?\]$/, '')
export const title = (s: string) =>
  (
    ({
      hs: 'HS code',
      unit_value: 'CAD / unit',
      hhi: 'HHI',
      roi: 'ROI',
      growth: 'YoY',
      import_growth: 'Import YoY',
      export_growth: 'Export YoY',
      supply_available: 'Domestic demand',
      household_use: 'Household use',
      spending: 'Household spending',
      capita_growth: 'Per capita YoY',
      per_capita: 'Per person',
      dependency: 'Dependency',
      coverage: 'Coverage',
      availability: 'Apparent availability',
      quality: 'Data quality',
      production: 'Output',
      total_output: 'All-industry output',
      economic: 'Economic',
      commercial: 'Commercial',
      evidence: 'Evidence',
      gap_pct: 'Gap %',
      vintage: 'SUPC era',
      max_acquisition: 'Maximum CAC',
      landed_unit: 'Landed unit cost',
      break_even: 'Break-even units',
      investment: 'Total investment',
      contribution_unit: 'Contribution / unit',
    }) as Row
  )[s] || s.replaceAll('_', ' ').replace(/^./, (c) => c.toUpperCase())
export function Change({ value }: { value: any }) {
  const Icon = value >= 0 ? ArrowUpRight : ArrowDownRight
  return value == null ? (
    <span className="muted" title="Missing observation, invalid base or series break">
      —
    </span>
  ) : (
    <span className={'change ' + (value < 0 ? 'down' : '')}>
      <Icon size={14} />
      {Math.abs(value).toFixed(1)}%
    </span>
  )
}
export function show(k: string, v: any, exact = false): any {
  if (v == null)
    return <span title="Unknown, insufficient coverage or incompatible periods">—</span>
  if (k.includes('growth')) return exact ? pct(v) : <Change value={v} />
  if (
    [
      'dependency',
      'share',
      'coverage',
      'gap_pct',
      'gross_margin',
      'contribution_margin',
      'roi',
    ].includes(k)
  )
    return pct(v)
  if (['year', 'vintage'].includes(k)) return String(v)
  if (k === 'quantity') return num(v)
  if (k === 'unit_value')
    return '$' + Number(v).toLocaleString('en-CA', { maximumFractionDigits: 6 })
  if (k === 'hhi') return Number(v).toFixed(3)
  if (
    [
      'population',
      'suppliers',
      'intensity',
      'months',
      'break_even',
      'commercial',
      'economic',
      'evidence',
    ].includes(k)
  )
    return num(v)
  if (typeof v === 'number') return money(v, exact)
  return String(v)
}
export async function request(path: string, body?: any, method?: string) {
  const res = await fetch('/api/' + path, {
    method: method || (body ? 'POST' : 'GET'),
    headers: { 'Content-Type': 'application/json', 'X-Research': 'local' },
    body: body ? JSON.stringify(body) : undefined,
    cache: 'no-store',
  })
  const data = await res.json().catch(() => null)
  if (!res.ok) {
    const msg = data?.detail
    throw Error(
      typeof msg === 'string'
        ? msg
        : msg?.map?.((x: Row) => x.loc.at(-1) + ' ' + x.msg).join(', ') ||
            'API unavailable. Check the local server.',
    )
  }
  return data
}
export function Select({ label, value, items, onChange, search = false, disabled = false }: any) {
  const id = useId(),
    [term, setTerm] = useState(String(value ?? ''))
  useEffect(() => setTerm(String(value ?? '')), [value])
  const opts = items.map((i: any) => (Array.isArray(i) ? i : [i, i]))
  return (
    <label className="field">
      <span>{label}</span>
      {search ? (
        <>
          <input
            list={id}
            value={term}
            onFocus={(e) => e.target.select()}
            onChange={(e) => {
              setTerm(e.target.value)
              if (items.includes(e.target.value)) onChange(e.target.value)
            }}
            onBlur={() => setTerm(value)}
          />
          <datalist id={id}>
            {items.map((i: string) => (
              <option key={i} value={i} />
            ))}
          </datalist>
        </>
      ) : (
        <span className="select">
          <select
            aria-label={label}
            disabled={disabled}
            value={value}
            onChange={(e) => onChange(e.target.value)}
          >
            {opts.map(([i, name]: any) => (
              <option key={i} value={i}>
                {name}
              </option>
            ))}
          </select>
          <ChevronDown size={14} />
        </span>
      )}
    </label>
  )
}
export function Input({ label, value, onChange, type = 'text', ...props }: any) {
  return (
    <label className="field">
      <span>{label}</span>
      <input
        type={type}
        value={value ?? ''}
        onChange={(e) => onChange(e.target.value)}
        {...props}
      />
    </label>
  )
}
export function Tabs({ items, value, onChange }: any) {
  return (
    <div className="tabs">
      {items.map(([k, s]: any) => (
        <button type="button" key={k} aria-pressed={value === k} onClick={() => onChange(k)}>
          {s}
        </button>
      ))}
    </div>
  )
}
export function Csv({ url, label = 'Export CSV' }: any) {
  return (
    <Button asChild>
      <a download href={'/api/' + url}>
        <Download size={15} />
        {label}
      </a>
    </Button>
  )
}
export function Grid({ rows, cols, open, sort, rank = false, exact = false, price = false }: any) {
  if (!rows?.length)
    return (
      <div className="empty">
        No matching observations. Try another period or broaden your filters.
      </div>
    )
  return (
    <div className="tablewrap">
      <table>
        <thead>
          <tr>
            {rank && <th>#</th>}
            {cols.map((k: string) => (
              <th key={k}>
                {sort ? <button onClick={() => sort(k)}>{title(k)} ↕</button> : title(k)}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((r: Row, i: number) => (
            <tr key={i}>
              {rank && <td className="muted">{i + 1}</td>}
              {cols.map((k: string, j: number) => (
                <td key={k} title={r[k] != null ? String(r[k]) : 'Unavailable or not applicable'}>
                  {j === 0 && open ? (
                    <button className="link" onClick={() => open(r)}>
                      {clean(String(r[k]))}
                    </button>
                  ) : price && k === 'amount' ? (
                    num(r[k])
                  ) : (
                    show(k, r[k], exact)
                  )}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
export function Pages({ data, q, set }: any) {
  const p = Number(q.page || 1),
    size = q.limit || 100
  return (
    <div className="pages">
      <span>
        {num(data.total)} results{' '}
        {data.total > 0 && ' · ' + ((p - 1) * size + 1) + '–' + Math.min(p * size, data.total)}
      </span>
      <Button disabled={p === 1} onClick={() => set({ page: p - 1 })}>
        <ArrowLeft size={14} />
        Previous
      </Button>
      <Button disabled={p * size >= data.total} onClick={() => set({ page: p + 1 })}>
        Next
        <ArrowRight size={14} />
      </Button>
    </div>
  )
}
export const models = [
  'Import substitution',
  'Wholesale',
  'Private label',
  'E-commerce',
  'Local manufacturing',
  'Recurring B2B supplies',
  'International sourcing',
  'Interprovincial distribution',
]
export const constraints: Row = {
  home: ['Home-based', 'Commercial premises'],
  storage: ['Low', 'Moderate', 'High'],
  regulation: ['Low', 'Moderate', 'High'],
  customers: ['B2B', 'B2C'],
  channel: ['Local', 'Online'],
}
export const baseConstraints = Object.fromEntries(
  Object.entries(constraints).map(([k, v]) => [k, v.slice(0, k === 'home' ? 1 : 2)]),
)
export const hfce = 'Household final consumption expenditure'
export const goods = 'Total goods'
