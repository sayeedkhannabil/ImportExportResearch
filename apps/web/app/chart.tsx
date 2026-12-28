import { useEffect, useRef, useState } from 'react'
import { Table2, ChartNoAxesCombined } from 'lucide-react'
import { Grid, money, clean, num, title } from './common'
const palette = ['#0b9b89', '#7266dc', '#e59b46', '#438bc8', '#c36183', '#76ad5d']
const centers: any = {
  'British Columbia': [-125, 54],
  Alberta: [-115, 55],
  Manitoba: [-98, 55],
  Saskatchewan: [-106, 54],
  Ontario: [-86, 51],
  Quebec: [-71, 53],
  Nunavut: [-93, 67],
  Yukon: [-136, 64],
  'Northwest Territories': [-119, 65],
  'Nova Scotia': [-63, 45],
  'New Brunswick': [-66, 46],
  'Prince Edward Island': [-63, 46],
  'Newfoundland and Labrador': [-59, 53],
}
export default function Chart({
  name,
  rows,
  keys,
  x = 'year',
  kind = 'line',
  height = 255,
  source,
  actions,
  onPick,
  price = false,
}: any) {
  const [inspect, toggle] = useState(false),
    ref = useRef<HTMLDivElement>(null)
  useEffect(() => {
    if (inspect || !rows.length) return
    let closed = false,
      chart: any,
      observer: ResizeObserver | undefined
    async function draw() {
      const ec = await import('echarts')
      if (kind === 'map' || kind === 'flow') {
        const geo = await fetch('/canada.json').then((r) => r.json())
        if (!ec.getMap('Canada')) ec.registerMap('Canada', geo)
      }
      if (closed || !ref.current) return
      chart = ec.init(ref.current, undefined, { renderer: 'svg' })
      const css = getComputedStyle(ref.current),
        text = css.getPropertyValue('--muted'),
        line = css.getPropertyValue('--edge')
      const values = rows.map((r: any) => r[keys[0]]),
        labels = rows.map((r: any) => clean(String(r[x])))
      const fmt = (n: any) => (price ? num(n) : money(n, true))
      const option: any = {
        animation: false,
        color: palette,
        textStyle: { fontFamily: 'Inter Variable, sans-serif', color: text },
        tooltip: { trigger: 'axis', confine: true, valueFormatter: fmt },
        grid: { left: 8, right: 17, top: 20, bottom: 5, containLabel: true },
        xAxis: {
          type: 'category',
          data: labels,
          axisTick: { show: false },
          axisLine: { show: false },
          boundaryGap: kind === 'bar',
          axisLabel: { color: text, margin: 14, hideOverlap: true, fontSize: 11 },
        },
        yAxis: {
          type: 'value',
          splitNumber: 4,
          axisLabel: {
            color: text,
            fontSize: 11,
            formatter: (v: number) => (price ? num(v) : money(v).replace('.00', '')),
          },
          splitLine: { lineStyle: { color: line, type: 'dashed' } },
        },
        series: keys.map((k: string, i: number) => ({
          type: kind === 'bar' ? 'bar' : 'line',
          name: title(k),
          data: rows.map((r: any) => r[k]),
          barMaxWidth: 38,
          smooth: 0.18,
          showSymbol: rows.length < 18,
          symbol: 'circle',
          symbolSize: 6,
          itemStyle: { color: palette[i], borderRadius: [4, 4, 0, 0] },
          lineStyle: { width: 2.6 },
          areaStyle:
            kind === 'line' && i === 0
              ? {
                  color: new ec.graphic.LinearGradient(0, 0, 0, 1, [
                    { offset: 0, color: '#12a99333' },
                    { offset: 1, color: '#12a99301' },
                  ]),
                }
              : undefined,
        })),
      }
      if (['map', 'flow', 'tree', 'sankey'].includes(kind)) {
        delete option.xAxis
        delete option.yAxis
        option.tooltip = { trigger: 'item', confine: true, valueFormatter: fmt }
        const data = labels.map((name: string, i: number) => ({ name, value: values[i] }))
        if (kind === 'tree')
          option.series = [
            {
              type: 'treemap',
              roam: false,
              nodeClick: false,
              breadcrumb: { show: false },
              width: '100%',
              height: '100%',
              data,
              label: { overflow: 'truncate' },
              itemStyle: { borderWidth: 2, borderColor: line, gapWidth: 2 },
            },
          ]
        else if (kind === 'sankey') {
          const links = rows
            .filter((r: any) => r.amount > 0)
            .map((r: any) => ({ source: r.origin, target: r.destination, value: r.amount }))
          option.series = [
            {
              type: 'sankey',
              left: 5,
              right: 8,
              top: 8,
              bottom: 8,
              label: { position: 'inside', color: text, formatter: (p: any) => p.name },
              data: [...new Set(links.flatMap((l: any) => [l.source, l.target]))].map((name) => ({
                name,
                label: { position: name === links[0]?.target ? 'left' : 'right' },
              })),
              links,
              lineStyle: { color: 'gradient', opacity: 0.35 },
            },
          ]
        } else {
          option.geo = {
            map: 'Canada',
            roam: true,
            top: 6,
            bottom: 6,
            left: 12,
            right: 12,
            itemStyle: { areaColor: '#d0e6e3', borderColor: '#ffffff' },
            emphasis: { itemStyle: { areaColor: '#f3bd78' } },
          }
          if (kind === 'map') {
            option.visualMap = {
              show: false,
              min: Math.min(...values),
              max: Math.max(...values),
              inRange: { color: ['#cae8e3', '#037c70'] },
            }
            option.series = [{ type: 'map', geoIndex: 0, data }]
          } else
            option.series = [
              {
                type: 'lines',
                coordinateSystem: 'geo',
                data: rows
                  .filter((r: any) => r.amount > 0)
                  .map((r: any) => ({
                    name: r.origin + ' → ' + r.destination,
                    coords: [centers[r.origin], centers[r.destination]],
                    value: r.amount,
                    lineStyle: { width: 1 + (6 * r.amount) / Math.max(...values) },
                  })),
                symbol: ['circle', 'arrow'],
                symbolSize: [5, 9],
                lineStyle: { curveness: 0.17, opacity: 0.85, color: '#14766c' },
              },
            ]
        }
      }
      chart.setOption(option)
      if (onPick) chart.on('click', (p: any) => onPick(p.name))
      observer = new ResizeObserver(() => chart.resize())
      observer.observe(ref.current)
    }
    draw()
    return () => {
      closed = true
      observer?.disconnect()
      chart?.dispose()
    }
  }, [rows, inspect, kind, keys.join(), x])
  return (
    <section className="panel chart">
      <div className="panelhead">
        <h2>{name}</h2>
        {actions}
        <button
          className="icon"
          title={inspect ? 'Show chart' : 'Inspect data'}
          aria-label={inspect ? 'Show chart' : 'Inspect data'}
          onClick={() => toggle(!inspect)}
        >
          {inspect ? <ChartNoAxesCombined size={17} /> : <Table2 size={17} />}
        </button>
      </div>
      {inspect ? (
        <Grid rows={rows} cols={[x, ...keys]} exact price={price} />
      ) : !rows.length || !rows.some((r: any) => keys.some((k: string) => r[k] != null)) ? (
        <div className="empty">No compatible observations.</div>
      ) : (
        <>
          {!['tree', 'sankey', 'map', 'flow'].includes(kind) && (
            <div className="legend">
              {keys.map((k: string, i: number) => (
                <span key={k}>
                  <i style={{ background: palette[i] }} />
                  {title(k)}
                </span>
              ))}
            </div>
          )}
          <div data-testid="chart" style={{ height }} ref={ref} />
        </>
      )}
      <div className="source">
        <a href={source} target="_blank" rel="noreferrer">
          Statistics Canada ↗
        </a>
        {kind === 'map' || kind === 'flow'
          ? ' · Natural Earth boundaries'
          : price
            ? ' · Source units'
            : ' · CAD'}
      </div>
    </section>
  )
}
