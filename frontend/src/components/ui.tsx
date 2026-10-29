import { useEffect, useRef, useState, type ReactNode } from 'react'
import { api } from '../api'

export function useApi<T>(path: string | null) {
  const [data, setData] = useState<T | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [loading, setLoading] = useState(false)

  useEffect(() => {
    if (!path) return
    const ctl = new AbortController()
    setLoading(true)
    setError(null)
    api<T>(path, ctl.signal)
      .then((d) => setData(d))
      .catch((e: Error) => {
        if (e.name !== 'AbortError') setError(e.message)
      })
      .finally(() => {
        if (!ctl.signal.aborted) setLoading(false)
      })
    return () => ctl.abort()
  }, [path])

  return { data, error, loading }
}

export const fmtInt = (n: number) => Math.round(n).toLocaleString('vi-VN')
export const fmtNum = (x: number, digits = 4) =>
  x.toLocaleString('vi-VN', { minimumFractionDigits: digits, maximumFractionDigits: digits })
export const fmtPct = (x: number, digits = 1) => `${fmtNum(x * 100, digits)}%`
export const fmtCov = (x: number) => fmtPct(x, x > 0 && x < 0.01 ? 2 : x < 1 && x >= 0.9995 ? 2 : 1)
export const fmtGB = (bytes: number | null | undefined) => (bytes == null ? '—' : `${fmtNum(bytes / 1024 ** 3, 1)} GB`)
export const fmtDuration = (s: number) => {
  if (s < 60) return `${fmtNum(s, 0)} giây`
  const m = Math.floor(s / 60)
  if (m < 60) return `${m} phút ${Math.round(s % 60)} giây`
  return `${Math.floor(m / 60)} giờ ${m % 60} phút`
}
export const fmtTime = (iso: string) =>
  new Date(iso).toLocaleString('vi-VN', { hour: '2-digit', minute: '2-digit', second: '2-digit', day: '2-digit', month: '2-digit', year: 'numeric' })

export function useDebounced<T>(value: T, ms = 300) {
  const [v, setV] = useState(value)
  useEffect(() => {
    const t = setTimeout(() => setV(value), ms)
    return () => clearTimeout(t)
  }, [value, ms])
  return v
}

const reduceMotion = () => typeof window !== 'undefined' && window.matchMedia?.('(prefers-reduced-motion: reduce)').matches

export function CountUp({ value, format = fmtInt, duration = 1100 }: { value: number; format?: (n: number) => string; duration?: number }) {
  const [shown, setShown] = useState(reduceMotion() ? value : 0)
  const raf = useRef(0)
  useEffect(() => {
    if (reduceMotion()) {
      setShown(value)
      return
    }
    const start = performance.now()
    const tick = (t: number) => {
      const p = Math.min(1, (t - start) / duration)
      const eased = 1 - Math.pow(1 - p, 3)
      setShown(p === 1 ? value : value * eased)
      if (p < 1) raf.current = requestAnimationFrame(tick)
    }
    raf.current = requestAnimationFrame(tick)
    return () => cancelAnimationFrame(raf.current)
  }, [value, duration])
  return <span className="num">{format(shown)}</span>
}

export const Icon = ({ name, fill = false, className = '' }: { name: string; fill?: boolean; className?: string }) => (
  <span className={`msym ${fill ? 'fill' : ''} ${className}`} aria-hidden="true">
    {name}
  </span>
)

export function PageHead({ tag, meta, title, children, right }: { tag: string; meta?: ReactNode; title: ReactNode; children?: ReactNode; right?: ReactNode }) {
  return (
    <div className="page-head">
      <div className="left">
        <div className="meta">
          <span className="eyebrow-pill">{tag}</span>
          {meta && <span className="label-sm muted">{meta}</span>}
        </div>
        <h1 className="h-lg">{title}</h1>
        {children && <p className="body-sm" style={{ fontSize: 13, lineHeight: '20px' }}>{children}</p>}
      </div>
      {right}
    </div>
  )
}

export function CardTitle({ icon, title, sub, right }: { icon?: string; title: ReactNode; sub?: ReactNode; right?: ReactNode }) {
  return (
    <div className="card-head">
      <div>
        <div className="card-title">
          {icon && <Icon name={icon} />}
          <h2 className="h-sm">{title}</h2>
        </div>
        {sub && <p className="body-sm" style={{ marginTop: 2 }}>{sub}</p>}
      </div>
      {right}
    </div>
  )
}

export function Kpi({ label, icon, tone = '', value, big = false, foot }: { label: string; icon: string; tone?: string; value: ReactNode; big?: boolean; foot?: ReactNode }) {
  return (
    <div className="card lift kpi">
      <div className="kpi-top">
        <span className="kpi-label">{label}</span>
        <span className={`icon-tile ${tone}`}>
          <Icon name={icon} />
        </span>
      </div>
      <div className={`kpi-value ${big ? 'xl' : ''}`}>{value}</div>
      {foot && <div className="kpi-foot">{foot}</div>}
    </div>
  )
}

export function Skeleton({ height = 120 }: { height?: number }) {
  return <div className="skeleton" style={{ height }} />
}

export function ErrorBox({ message }: { message: string }) {
  return (
    <div className="error-box">
      <Icon name="error" />
      <span>{message}</span>
    </div>
  )
}

export function Async<T>({ state, children, height }: { state: { data: T | null; error: string | null }; children: (d: T) => ReactNode; height?: number }) {
  if (state.error) return <ErrorBox message={state.error} />
  if (!state.data) return <Skeleton height={height} />
  return <>{children(state.data)}</>
}

export function ChartTooltip({ active, payload, label, format }: {
  active?: boolean
  payload?: { name?: string; value?: number; color?: string }[]
  label?: string | number
  format?: (v: number) => string
}) {
  if (!active || !payload?.length) return null
  return (
    <div className="tooltip">
      <b>{label}</b>
      {payload.map((p, i) => (
        <div key={i}>
          {p.name}: {format ? format(p.value ?? 0) : p.value}
        </div>
      ))}
    </div>
  )
}

export function ProductImage({ src, alt = '' }: { src: string | null; alt?: string }) {
  const [failed, setFailed] = useState(false)
  if (!src || failed)
    return (
      <div className="pimg-empty">
        <Icon name="image_not_supported" />
        <span>Không có ảnh</span>
      </div>
    )
  return <img src={src} alt={alt} loading="lazy" referrerPolicy="no-referrer" onError={() => setFailed(true)} />
}

export function Empty({ icon = 'inbox', title, children }: { icon?: string; title: string; children?: ReactNode }) {
  return (
    <div className="empty">
      <span className="icon-tile lg"><Icon name={icon} /></span>
      <b>{title}</b>
      {children && <span className="body-sm">{children}</span>}
    </div>
  )
}

export function Stars({ value }: { value: number | null }) {
  if (value == null) return <span className="muted">—</span>
  return (
    <span className="stars-inline num">
      <Icon name="star" fill /> {fmtNum(value, 2)}
    </span>
  )
}

export function SourceTag({ live, at }: { live: boolean; at?: string }) {
  return live ? (
    <span className="badge b-tertiary"><span className="dot live" /> Số đo trực tiếp{at ? ` · ${fmtTime(at)}` : ''}</span>
  ) : (
    <span className="badge b-neutral"><Icon name="description" /> Thông tin cấu hình</span>
  )
}
