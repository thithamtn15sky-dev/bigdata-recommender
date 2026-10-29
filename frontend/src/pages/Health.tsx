import { useEffect, useState } from 'react'
import { CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { api, type Health } from '../api'
import { CardTitle, ChartTooltip, ErrorBox, Icon, Kpi, PageHead, Skeleton, SourceTag, fmtDuration, fmtInt, fmtNum } from '../components/ui'

const POLL_MS = 5000
type Point = { t: string; p50: number; p95: number }

export default function HealthPage() {
  const [data, setData] = useState<Health | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [series, setSeries] = useState<Point[]>([])

  useEffect(() => {
    let ctl = new AbortController()
    const load = () => {
      ctl = new AbortController()
      api<Health>('/health', ctl.signal)
        .then((h) => {
          setData(h)
          setError(null)
          const l = h.live.latency_ms
          if (l) setSeries((s) => [...s, { t: new Date(h.live.measured_at).toLocaleTimeString('vi-VN'), p50: l.p50, p95: l.p95 }].slice(-30))
        })
        .catch((e: Error) => e.name !== 'AbortError' && setError(e.message))
    }
    load()
    const id = setInterval(load, POLL_MS)
    return () => {
      clearInterval(id)
      ctl.abort()
    }
  }, [])

  const l = data?.live
  return (
    <div className="page">
      <PageHead tag="Vận hành" meta={`Tự làm mới mỗi ${POLL_MS / 1000} giây`} title="Sức khỏe hệ thống"
        right={l ? <SourceTag live at={l.measured_at} /> : undefined}>
        Tình trạng API, độ trễ phản hồi, lỗi và trạng thái mô hình — đo trực tiếp trên tiến trình backend đang chạy.
      </PageHead>
      {error && <ErrorBox message={error} />}
      {!data && !error && <Skeleton height={400} />}
      {data && l && (
        <>
          <div className="grid g4 stagger">
            <Kpi label="API" icon="check_circle" tone="tertiary" value={<span className="tertiary-text">Hoạt động</span>}
              foot={<span className="label-sm muted">chạy được {fmtDuration(l.uptime_s)}</span>} />
            <Kpi label="Request đã xử lý" icon="swap_vert" value={<span className="num">{fmtInt(l.requests_total)}</span>}
              foot={<span className={`badge ${l.errors_total ? 'b-error' : 'b-tertiary'}`}>{l.errors_total} lỗi máy chủ</span>} />
            <Kpi label="Độ trễ p50 / p95" icon="speed" tone="secondary"
              value={l.latency_ms ? <span className="num">{fmtNum(l.latency_ms.p50, 1)} / {fmtNum(l.latency_ms.p95, 1)} ms</span> : '—'}
              foot={<span className="label-sm muted">{l.latency_ms ? `${l.latency_ms.samples} request gần nhất · max ${fmtNum(l.latency_ms.max, 1)} ms` : 'chưa có request'}</span>} />
            <Kpi label="HDFS" icon="dns" tone={l.hdfs.reachable ? 'tertiary' : 'error'}
              value={<span className={l.hdfs.reachable ? 'tertiary-text' : 'error-text'}>{l.hdfs.reachable ? 'Kết nối được' : 'Offline'}</span>}
              foot={<span className="label-sm muted">{l.hdfs.reachable ? `JMX ${fmtNum(l.hdfs.latency_ms ?? 0, 1)} ms` : 'cụm có thể đang tắt'}</span>} />
          </div>

          <div className="grid g12">
            <section className="card xl pad solid c8">
              <CardTitle icon="show_chart" title="Độ trễ API trong phiên này" sub="p50 và p95 của tối đa 500 request /api gần nhất, ghi lại mỗi 5 giây khi trang đang mở" />
              {series.length < 2 ? (
                <div className="state">Đang thu thập số đo… (cần ít nhất 2 lần đo)</div>
              ) : (
                <ResponsiveContainer width="100%" height={240}>
                  <LineChart data={series} margin={{ top: 8, right: 12, left: 0, bottom: 0 }}>
                    <CartesianGrid vertical={false} stroke="#dfe7f8" strokeDasharray="3 3" />
                    <XAxis dataKey="t" tickLine={false} axisLine={false} minTickGap={30} />
                    <YAxis tickLine={false} axisLine={false} width={40} unit=" ms" />
                    <Tooltip content={<ChartTooltip format={(v) => `${fmtNum(v, 2)} ms`} />} />
                    <Line type="monotone" dataKey="p50" name="p50" stroke="#8fa8dc" strokeWidth={2} dot={false} isAnimationActive={false} />
                    <Line type="monotone" dataKey="p95" name="p95" stroke="#455e92" strokeWidth={2.5} dot={false} isAnimationActive={false} />
                  </LineChart>
                </ResponsiveContainer>
              )}
            </section>

            <section className="card xl pad solid c4">
              <CardTitle icon="hub" title="Mô hình gợi ý" />
              <div style={{ display: 'flex', flexDirection: 'column', gap: 4 }}>
                <div className="list-row"><span className="l">Trạng thái</span><span className={`badge ${l.recommender.loaded ? 'b-tertiary' : 'b-error'}`}>{l.recommender.loaded ? 'đã nạp' : 'chưa nạp'}</span></div>
                <div className="list-row"><span className="l">Run</span><span className="v mono">{l.recommender.run}</span></div>
                <div className="list-row"><span className="l">Thời gian nạp</span><span className="v num">{fmtNum(l.recommender.load_seconds ?? 0, 2)} giây</span></div>
                <div className="list-row"><span className="l">Sản phẩm / cặp LLR</span><span className="v num">{fmtInt(l.recommender.indicator_items ?? 0)} / {fmtInt(l.recommender.indicator_nnz ?? 0)}</span></div>
                <div className="list-row"><span className="l">Tự kiểm tra top-10</span>
                  <span className={`badge ${l.recommender.self_check?.match_rate === 1 ? 'b-tertiary' : 'b-warn'}`}>
                    {l.recommender.self_check?.top10_set_match}/{l.recommender.self_check?.users} khớp Mahout
                  </span></div>
              </div>
              <p className="body-sm" style={{ marginBottom: 0 }}>Khi khởi động, backend tính lại gợi ý cho {l.recommender.self_check?.users} người dùng cố định và so với danh sách do Mahout ghi ra.</p>
            </section>
          </div>

          <details className="card xl collapse solid">
            <summary><span className="card-title"><Icon name="settings" /> Chi tiết kỹ thuật: Docker, Spark, Mahout</span><Icon name="expand_more" className="chev" /></summary>
            <div className="body" style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
              <SourceTag live={false} />
              <div className="grid g2 gap-sm">
                <div className="inset pad">
                  <b>Cụm chính</b> — tiền xử lý, HDFS
                  <div className="body-sm">Spark {data.static.versions.main_cluster.spark} · Hadoop {data.static.versions.main_cluster.hadoop} · Java {data.static.versions.main_cluster.java}</div>
                </div>
                <div className="inset pad">
                  <b>Cụm Mahout</b> — CCO + LLR
                  <div className="body-sm">Mahout {data.static.versions.mahout_cluster.mahout} · Spark {data.static.versions.mahout_cluster.spark} · Scala {data.static.versions.mahout_cluster.scala} · Java {data.static.versions.mahout_cluster.java}</div>
                </div>
              </div>
              <div className="explain">{data.static.why_two_spark_clusters}</div>
              <div className="scroll-x">
                <table>
                  <thead><tr><th>Dịch vụ Docker</th><th>Vai trò</th><th className="r">Giới hạn RAM</th><th className="r">RAM đỉnh khi chạy thí nghiệm</th></tr></thead>
                  <tbody>
                    {[...data.static.main_cluster_services.map((s) => ({ c: s.container, role: s.role, mem: s.mem_limit })),
                      ...data.static.mahout_cluster_services.map((s) => ({ c: s.container, role: `Mahout · ${s.service}`, mem: s.mem_limit }))].map((s) => (
                      <tr key={s.c ?? s.role}>
                        <td className="mono">{s.c}</td>
                        <td>{s.role}</td>
                        <td className="r">{s.mem ?? '—'}</td>
                        <td className="r num">{s.c && data.static.resource_samples.peak_mib?.[s.c] != null ? `${fmtInt(data.static.resource_samples.peak_mib[s.c])} MiB` : '—'}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              {data.static.resource_samples.available && (
                <p className="body-sm" style={{ margin: 0 }}>RAM đỉnh {data.static.resource_samples.note} ({data.static.resource_samples.source}).</p>
              )}
            </div>
          </details>
        </>
      )}
    </div>
  )
}
