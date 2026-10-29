import { useState } from 'react'
import type { DataOps } from '../api'
import { Async, CardTitle, Icon, PageHead, SourceTag, fmtDuration, fmtGB, fmtInt, fmtNum, fmtTime, useApi } from '../components/ui'

const SPLIT_LABEL: Record<string, string> = {
  per_user: 'Chính — theo thời gian của từng người dùng',
  per_user_val: 'Validation — chọn tham số',
  global: 'Độ bền — mốc thời gian chung',
}
const STEP_PURPOSE: Record<string, string> = {
  raw: 'Bản chỉ gồm rating của Amazon Reviews 2018 — Cell Phones and Accessories.',
  dedup: 'Mỗi cặp (người dùng, sản phẩm) chỉ giữ bản ghi có thời điểm mới nhất.',
  conflict: 'Cặp trùng cả thời điểm nhưng khác rating: quy tắc cố định giữ rating cao hơn.',
  kcore: 'Lặp lại đến khi mọi người dùng và sản phẩm còn lại đều có ít nhất 5 đánh giá.',
  final: 'Dataset chính thức dùng cho mọi thí nghiệm.',
  hdfs: 'Lưu dạng Parquet trên HDFS để Spark đọc trực tiếp.',
}
const STEP_LABEL: Record<string, string> = {
  raw: 'Dữ liệu gốc', dedup: 'Khử trùng lặp', conflict: 'Xử lý xung đột', kcore: 'Lọc 5-core lặp', final: 'Dataset chính thức', hdfs: 'Lưu trên HDFS',
}

export default function DataOpsPage() {
  const [tick, setTick] = useState(0)
  const d = useApi<DataOps>(`/data-ops${tick ? `?t=${tick}` : ''}`)

  return (
    <div className="page">
      <PageHead tag="Vận hành" meta="results/ · HDFS NameNode" title="Xử lý dữ liệu"
        right={<button className="btn soft" onClick={() => setTick(Date.now())}><Icon name="refresh" /> Làm mới</button>}>
        Nguồn dữ liệu, các bước tiền xử lý, cách chia train/test, các lần chạy Mahout và trạng thái HDFS.
      </PageHead>

      <Async state={d} height={500}>
        {(o) => {
          const h = o.live.hdfs
          return (
            <>
              <section className="card xl pad">
                <CardTitle icon="dns" title="HDFS" sub="Trạng thái NameNode lấy trực tiếp qua JMX" right={<SourceTag live at={h.measured_at} />} />
                {h.reachable ? (
                  <div className="statline">
                    <div className="mini-kpi"><span className="l">Trạng thái</span><span className="v tertiary-text">{h.state}</span></div>
                    <div className="mini-kpi"><span className="l">DataNode hoạt động</span><span className="v num">{h.live_datanodes} <span className="muted" style={{ fontSize: 12 }}>/ chết {h.dead_datanodes}</span></span></div>
                    <div className="mini-kpi"><span className="l">Số file</span><span className="v num">{fmtInt(h.files_total ?? 0)}</span></div>
                    <div className="mini-kpi"><span className="l">Số block</span><span className="v num">{fmtInt(h.blocks_total ?? 0)}</span></div>
                    <div className="mini-kpi"><span className="l">Dung lượng đã dùng</span><span className="v num">{fmtGB(h.capacity_used)} <span className="muted" style={{ fontSize: 12 }}>/ {fmtGB(h.capacity_total)}</span></span></div>
                    <div className="mini-kpi"><span className="l">Độ trễ JMX</span><span className="v num">{fmtNum(h.latency_ms ?? 0, 1)} ms</span></div>
                  </div>
                ) : (
                  <div className="error-box" style={{ background: '#fdf0d5', color: '#7a5200' }}>
                    <Icon name="cloud_off" />
                    <span><b>HDFS không truy cập được</b> lúc {fmtTime(h.measured_at)} — cụm có thể đang tắt (<span className="mono">make mahout-up</span>). Không hiển thị số cũ. <span className="mono">{h.error}</span></span>
                  </div>
                )}
              </section>

              <section className="card xl pad solid">
                <CardTitle icon="alt_route" title="Pipeline tiền xử lý" sub="Đã chạy bằng PySpark trên cụm chính; số liệu từ results/dataset_stats.json" right={<SourceTag live={false} />} />
                <div className="grid g3 gap-sm stagger">
                  {o.static.pipeline.map((s, i) => (
                    <div key={s.key} className="inset pad" style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
                      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                        <span className="badge b-neutral">Bước {i + 1}</span>
                        {s.input != null && s.input > s.output && s.key !== 'conflict' && (
                          <span className="badge b-error num">−{fmtInt(s.input - s.output)}</span>
                        )}
                      </div>
                      <b>{STEP_LABEL[s.key] ?? s.name}</b>
                      <span className="kpi-value num">{s.key === 'conflict' ? `${fmtInt(s.output)} ca` : fmtInt(s.output)}</span>
                      <span className="body-sm">{STEP_PURPOSE[s.key] ?? s.purpose}</span>
                    </div>
                  ))}
                </div>
              </section>

              {o.static.splits && (
                <section className="card table-card">
                  <div className="table-head">
                    <div className="card-title"><Icon name="call_split" /><h2 className="h-sm">Chia train / test (theo thời gian)</h2></div>
                    <SourceTag live={false} />
                  </div>
                  <div className="scroll-x">
                    <table>
                      <thead><tr><th style={{ paddingLeft: 20 }}>Split</th><th className="r">Train</th><th className="r">Test</th><th className="r">Test bỏ (sản phẩm mới)</th><th className="r">Test bỏ (người dùng mới)</th><th className="r" style={{ paddingRight: 20 }}>Người dùng hợp lệ</th></tr></thead>
                      <tbody className="rows-in">
                        {Object.entries(o.static.splits).map(([name, s]) => (
                          <tr key={name} className={name === 'per_user' ? 'featured' : ''}>
                            <td style={{ paddingLeft: 20 }}>
                              <b>{SPLIT_LABEL[name] ?? name}</b>
                              <div className="label-sm muted">{s.cutoff_date ? `train: đánh giá đến hết ${s.cutoff_date}` : 'mỗi người dùng: 80% đánh giá cũ → train'}{s.matches_spark_mllib_split ? ' · khớp 100% split MLlib cũ' : ''}</div>
                            </td>
                            <td className="r num">{fmtInt(s.train_rows)}</td>
                            <td className="r num">{fmtInt(s.test_rows)}</td>
                            <td className="r num">{fmtInt(s.test_rows_cold_item)}</td>
                            <td className="r num">{fmtInt(s.test_rows_cold_user)}</td>
                            <td className="r num" style={{ paddingRight: 20 }}>{fmtInt(s.eligible_users)}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </section>
              )}

              <section className="card table-card">
                <div className="table-head">
                  <div className="card-title"><Icon name="play_circle" /><h2 className="h-sm">Các lần chạy Apache Mahout</h2></div>
                  <span className="label-sm muted">Đang phục vụ: <b className="mono">{o.static.serving_run}</b> · đọc từ results/mahout/runs/*/job_stats.json</span>
                </div>
                <div className="scroll-x">
                  <table>
                    <thead><tr><th style={{ paddingLeft: 20 }}>Run</th><th>Tín hiệu</th><th className="r">k</th><th className="r">Bước CCO</th><th className="r">Toàn job</th><th className="r">Executor</th><th>Spark app</th><th style={{ paddingRight: 20 }}>Hoàn thành</th></tr></thead>
                    <tbody className="rows-in">
                      {o.runs.map((r) => (
                        <tr key={r.run} className={r.run === o.static.serving_run ? 'featured' : ''}>
                          <td className="mono" style={{ paddingLeft: 20, fontWeight: 600 }}>{r.run}</td>
                          <td>{r.signal === 'all' ? 'mọi rating' : 'rating ≥ 4'}</td>
                          <td className="r num">{r.k}</td>
                          <td className="r num">{fmtDuration(r.cco_seconds)}</td>
                          <td className="r num">{fmtDuration(r.total_seconds)}</td>
                          <td className="r num">{r.executors}</td>
                          <td className="mono label-sm muted">{r.app_id}</td>
                          <td className="label-md variant" style={{ paddingRight: 20, whiteSpace: 'nowrap' }}>{fmtTime(r.finished_at)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </section>

              <section className="card xl pad solid">
                <CardTitle icon="folder" title="Đường dẫn trên HDFS" right={<SourceTag live={false} />} />
                <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
                  {Object.entries(o.static.hdfs_paths).map(([k, v]) => (
                    <div key={k} className="list-row"><span className="l">{k}</span><span className="path-box mono">{v}</span></div>
                  ))}
                  <div className="list-row"><span className="l">Danh mục sản phẩm</span>
                    <span className="v num">{fmtInt(o.static.catalog.with_metadata)} có metadata · {fmtInt(o.static.catalog.with_image)} có ảnh · {fmtInt(o.static.catalog.brands)} thương hiệu</span></div>
                </div>
              </section>
            </>
          )
        }}
      </Async>
    </div>
  )
}
