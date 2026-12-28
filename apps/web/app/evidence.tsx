import { useState, useEffect } from 'react'
import { Button } from '../components/ui/button'
import { Row, Input, Csv, Grid, request, title, pct, Select } from './common'

export function Evidence({ rows = [], change }: { rows?: Row[]; change?: (items: Row[]) => void }) {
  return (
    <div className="stack">
      <h3>Evidence history · {rows.length}</h3>
      {change && (
        <>
          <p>
            Record a source or document reference for each observation. Use anonymized interview
            IDs. Checked, unexpired entries count towards evidence coverage. A quote alone cannot
            establish commercial feasibility.
          </p>
          <div className="row">
            {['Supplier', 'Competitor', 'Interview', 'Freight'].map((kind) => (
              <Button
                key={kind}
                type="button"
                onClick={() =>
                  change([
                    {
                      id: crypto.randomUUID(),
                      kind,
                      observed: new Date().toLocaleDateString('en-CA'),
                      ...(kind === 'Interview' ? {} : { currency: 'CAD' }),
                    },
                    ...rows,
                  ])
                }
              >
                Add {kind.toLowerCase()}
              </Button>
            ))}
          </div>
        </>
      )}
      {rows.map((r: Row, i: number) => {
        const set = (k: string, v: any) =>
          change?.(rows.map((x, j) => (i === j ? { ...x, [k]: v === '' ? undefined : v } : x)))
        const field = (k: string, label: string, type = 'text', required = true, extra = {}) => (
          <Input
            label={label}
            type={type}
            value={r[k]}
            onChange={(v: string) => set(k, v)}
            required={required}
            {...extra}
          />
        )
        const freight = r.kind === 'Freight'
        const summary = [
          r.kind,
          r.observed,
          r.party,
          freight ? r.origin + ' → ' + r.destination : '',
          r.amount != null ? r.currency + ' ' + r.amount : '',
          r.expires && r.expires < new Date().toLocaleDateString('en-CA')
            ? 'Expired'
            : r.checked
              ? 'Researcher checked'
              : 'Unchecked',
        ]
          .filter(Boolean)
          .join(' · ')
        return (
          <details key={r.id} className="panel pad" open={change && !r.party ? true : undefined}>
            <summary>{summary}</summary>
            {change ? (
              <div className="stack">
                <div className="fields">
                  {field('observed', 'Observation date', 'date')}
                  {field('party', r.kind === 'Interview' ? 'Participant ID' : 'Organization')}
                  {field('reference', 'Document reference or URL')}
                  {r.kind !== 'Interview' && (
                    <>
                      {field(
                        'amount',
                        freight ? 'Shipment cost' : 'Price per unit',
                        'number',
                        true,
                        { min: 0, step: 'any' },
                      )}
                      {field('currency', 'Currency · ISO code', 'text', true, {
                        pattern: '[A-Z]{3}',
                        maxLength: 3,
                      })}
                      {field('quantity', 'Quoted quantity', 'number', true, { min: 1 })}
                      {field('unit', 'Quantity unit')}
                      {r.kind === 'Supplier' &&
                        field('moq', 'Quoted MOQ', 'number', false, { min: 1 })}
                      {field('expires', 'Valid through', 'date', freight)}
                      {field(
                        'terms',
                        freight ? 'Charges included' : 'Terms / Incoterm',
                        'text',
                        freight,
                      )}
                    </>
                  )}
                  {freight && (
                    <>
                      {field('origin', 'Lane origin')}
                      {field('destination', 'Lane destination')}
                      {field('mode', 'Freight mode')}
                    </>
                  )}
                  {field(
                    'notes',
                    r.kind === 'Interview' ? 'Interview findings' : 'Evidence notes',
                    'text',
                    r.kind === 'Interview',
                  )}
                </div>
                <label className="check">
                  <input
                    type="checkbox"
                    checked={!!r.checked}
                    onChange={(e) => set('checked', e.target.checked)}
                  />
                  I checked this entry against the referenced evidence.
                </label>
                <div>
                  <Button type="button" onClick={() => change(rows.filter((_, j) => i !== j))}>
                    Remove observation
                  </Button>
                </div>
              </div>
            ) : (
              <p>
                {[
                  r.reference,
                  r.quantity && r.quantity + ' ' + r.unit,
                  r.moq && 'MOQ ' + r.moq,
                  r.mode,
                  r.terms,
                  r.expires && 'Through ' + r.expires,
                  r.notes,
                ]
                  .filter(Boolean)
                  .join(' · ')}
              </p>
            )}
          </details>
        )
      })}
    </div>
  )
}

export function Crosswalk({ region }: { region: string }) {
  const [year, Y] = useState('2022'),
    [metric, M] = useState('international_imports'),
    [d, D] = useState<Row>(),
    [err, E] = useState('')
  const query = new URLSearchParams({ year, metric, region }).toString()
  useEffect(() => {
    let active = true
    D(undefined)
    E('')
    request('crosswalk?' + query)
      .then((x) => {
        if (active) D(x)
      })
      .catch((e) => {
        if (active) E(e.message)
      })
    return () => {
      active = false
    }
  }, [query])
  return (
    <section className="panel pad stack">
      <div className="panelhead">
        <h2>SUPC concordance coverage · {region}</h2>
        <Csv url={'crosswalk?csv_export=true&' + query} label="Export coverage" />
      </div>
      <div className="fields">
        <Select
          label="Classification break"
          items={['2022', '2014', '2013']}
          value={year}
          onChange={Y}
        />
        <Select
          label="Mapped measure"
          items={[
            'international_imports',
            'international_exports',
            ...(region === 'Canada' ? [] : ['domestic_imports', 'domestic_exports']),
          ].map((x) => [x, title(x)])}
          value={metric}
          onChange={M}
        />
      </div>
      {err && <p role="alert">{err}</p>}
      {d && (
        <>
          <p>
            {d.mapped} of {d.before} source products mapped · {d.targets} of {d.after} targets
            covered · {pct(d.coverage)} of observed absolute value · {d.matching_labels} unchanged
            labels.
          </p>
          <p className="notice">
            {d.complete
              ? 'Calculated using reviewed weights. Missing cells and invalid bases still suppress growth.'
              : d.stale
                ? 'Revalidation required after source revision.'
                : 'Growth locked. Identical labels alone do not establish comparability. The complete official correspondence and weights are required.'}
          </p>
          <p>
            <a className="link" href={d.url} target="_blank">
              Statistics Canada · note 5 ↗
            </a>{' '}
            {d.source} {d.version}
          </p>
          <details>
            <summary>Inspect boundary years</summary>
            <Grid exact rows={d.rows} cols={['product', 'previous', 'current', 'growth']} />
          </details>
        </>
      )}
    </section>
  )
}
