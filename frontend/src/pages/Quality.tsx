import { useState } from 'react'
import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import type { ModelMetrics, Quality } from '../api'
import { Async, CardTitle, ChartTooltip, Icon, PageHead, fmtCov, fmtInt, fmtNum, fmtPct, useApi } from '../components/ui'

const COLORS: Record<string, string> = { cco_llr: '#455e92', cooc_count: '#8fa8dc', popularity: '#c3cbdc' }
const SIGNAL: Record<string, string> = { all: 'mọi rating', positive: 'rating ≥ 4' }

function ModelTable({ models, at, highlight = true }: { models: ModelMetrics[]; at: 5 | 10; highlight?: boolean }) {
  return (
    <div className="scroll-x">
      <table>
        <thead>
          <tr>
            <th style={{ paddingLeft: 20 }}>Mô hình</th>
            <th>Loại</th>
            <th className="r">Precision@{at}</th>
            <th className="r">Recall@{at}</th>
            {at === 10 && <th className="r">MAP@10</th>}
            {at === 10 && <th className="r">NDCG@10</th>}
            <th className="r">User coverage</th>
            {at === 10 && <th className="r" style={{ paddingRight: 20 }}>Catalog coverage@10</th>}
          </tr>
        </thead>
        <tbody className="rows-in">
          {models.map((m) => (
            <tr key={m.name} className={highlight && m.kind === 'mahout' ? 'featured' : ''}>
              <td style={{ paddingLeft: 20 }}>
                <span style={{ display: 'flex', alignItems: 'center', gap: 8, fontWeight: 600 }}>
                  <span className="dot" style={{ background: COLORS[m.name] }} />{m.label}
                </span>
              </td>
              <td><span className={`badge ${m.kind === 'mahout' ? 'b-solid' : 'b-neutral'}`}>{m.kind === 'mahout' ? 'Apache Mahout' : 'baseline'}</span></td>
              <td className="r mono">{fmtNum(at === 5 ? m.precision_at_5 : m.precision_at_10, 5)}</td>
              <td className="r mono">{fmtNum(at === 5 ? m.recall_at_5 : m.recall_at_10, 4)}</td>
              {at === 10 && <td className="r mono">{fmtNum(m.map_at_10, 4)}</td>}
              {at === 10 && <td className="r mono">{fmtNum(m.ndcg_at_10, 4)}</td>}
              <td className="r mono">{fmtCov(m.user_coverage)}</td>
              {at === 10 && <td className="r mono" style={{ paddingRight: 20 }}>{fmtCov(m.catalog_coverage_at_10)} <span className="muted">({fmtInt(m.distinct_items_at_10)})</span></td>}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

export default function QualityPage() {
  const q = useApi<Quality>('/quality')
  const [at, setAt] = useState<5 | 10>(10)

  return (
    <div className="page">
      <PageHead tag="Phân tích" meta="results/mahout/summary.json" title="Chất lượng gợi ý"
        right={<div className="seg">{([5, 10] as const).map((k) => <button key={k} className={at === k ? 'on' : ''} onClick={() => setAt(k)}>@{k}</button>)}</div>}>
        Đánh giá Top-K trên dữ liệu đã ẩn theo thời gian. Sản phẩm “phù hợp” là sản phẩm người dùng đánh giá từ 4★ trở lên trong giai đoạn kiểm thử.
      </PageHead>

      <Async state={q} height={500}>
        {(d) => {
          const chart = [
            { metric: `Precision@10 ×10`, ...Object.fromEntries(d.models.map((m) => [m.label, m.precision_at_10 * 10])) },
            { metric: 'Recall@10', ...Object.fromEntries(d.models.map((m) => [m.label, m.recall_at_10])) },
            { metric: 'NDCG@10', ...Object.fromEntries(d.models.map((m) => [m.label, m.ndcg_at_10])) },
            { metric: 'MAP@10', ...Object.fromEntries(d.models.map((m) => [m.label, m.map_at_10])) },
          ]
          const cco = d.models.find((m) => m.name === 'cco_llr')!
          const cnt = d.models.find((m) => m.name === 'cooc_count')!
          const gc = d.robustness_global.models.find((m) => m.name === 'cco_llr')
          const gn = d.robustness_global.models.find((m) => m.name === 'cooc_count')
          return (
            <>
              <div className="split-banner">
                <strong>SPLIT CHÍNH</strong>
                <span>
                  Theo thời gian trong từng người dùng (80% đánh giá cũ → train, 20% mới → test) · {fmtInt(d.primary_split.eligible_users ?? 0)} người dùng
                  hợp lệ · chọn trước khi chạy thí nghiệm
                </span>
              </div>

              <section className="card table-card">
                <div className="table-head">
                  <div className="card-title"><Icon name="leaderboard" /><h2 className="h-sm">Kết quả quan sát trên split chính</h2></div>
                  <span className="badge b-secondary">CCO-LLR · mọi rating · k = {d.selection.selected.k}</span>
                </div>
                <ModelTable models={d.models} at={at} />
                <div className="table-foot">
                  <Icon name="info" />
                  <span>
                    CCO-LLR cao hơn đếm thô {fmtPct(cco.ndcg_at_10 / cnt.ndcg_at_10 - 1, 0)} NDCG@10 và mở rộng độ phủ danh mục từ{' '}
                    {fmtPct(cnt.catalog_coverage_at_10, 1)} lên {fmtPct(cco.catalog_coverage_at_10, 1)}. Không có RMSE/MAE: {d.not_applicable.rmse_mae}
                  </span>
                </div>
              </section>

              <div className="grid g12">
                <section className="card xl pad solid c8">
                  <CardTitle icon="bar_chart" title="So sánh với các baseline" sub="Cùng split, cùng tập người dùng, cùng quy tắc loại sản phẩm đã xem. Precision@10 nhân 10 để dễ đọc." />
                  <ResponsiveContainer width="100%" height={290}>
                    <BarChart data={chart} margin={{ top: 8, right: 8, left: 0, bottom: 0 }} barGap={4}>
                      <CartesianGrid vertical={false} stroke="#dfe7f8" strokeDasharray="3 3" />
                      <XAxis dataKey="metric" tickLine={false} axisLine={false} />
                      <YAxis tickLine={false} axisLine={false} width={44} tickFormatter={(v: number) => fmtNum(v, 2)} />
                      <Tooltip cursor={{ fill: 'rgba(69,94,146,0.05)' }} content={<ChartTooltip format={(v) => fmtNum(v, 4)} />} />
                      <Legend iconType="circle" wrapperStyle={{ fontSize: 12 }} />
                      {d.models.map((m, i) => (
                        <Bar key={m.name} dataKey={m.label} fill={COLORS[m.name]} radius={[6, 6, 0, 0]} animationBegin={i * 120} animationDuration={900} />
                      ))}
                    </BarChart>
                  </ResponsiveContainer>
                </section>

                <section className="card xl pad solid c4">
                  <CardTitle icon="menu_book" title="Định nghĩa" />
                  <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }} className="body-sm">
                    <div className="inset pad"><b style={{ color: 'var(--on-surface)' }}>User coverage</b> — có bao nhiêu người dùng nhận được gợi ý?<br />{d.definitions.user_coverage}</div>
                    <div className="inset pad"><b style={{ color: 'var(--on-surface)' }}>Catalog coverage</b> — danh sách gợi ý trải trên bao nhiêu sản phẩm?<br />{d.definitions.catalog_coverage}</div>
                    <div><b style={{ color: 'var(--on-surface)' }}>Precision@K</b>: {d.definitions.precision_at_k}</div>
                    <div><b style={{ color: 'var(--on-surface)' }}>Recall@K</b>: {d.definitions.recall_at_k}</div>
                    <div><b style={{ color: 'var(--on-surface)' }}>Người dùng hợp lệ</b>: {d.definitions.eligible_user}</div>
                  </div>
                </section>
              </div>

              <section className="card table-card">
                <div className="table-head">
                  <div className="card-title"><Icon name="tune" /><h2 className="h-sm">Chọn tham số trên tập validation</h2></div>
                  <span className="badge b-neutral">Tiêu chí: NDCG@10 của CCO-LLR · không dùng tập test</span>
                </div>
                <div className="scroll-x">
                  <table>
                    <thead><tr><th style={{ paddingLeft: 20 }}>Tín hiệu</th><th className="r">k</th><th className="r">Precision@10</th><th className="r">Recall@10</th><th className="r">NDCG@10</th><th className="r" style={{ paddingRight: 20 }}>Catalog cov@10</th></tr></thead>
                    <tbody className="rows-in">
                      {d.validation_grid.map((g) => {
                        const chosen = g.signal === d.selection.selected.signal && g.k === d.selection.selected.k
                        return (
                          <tr key={g.run} className={chosen ? 'featured' : ''}>
                            <td style={{ paddingLeft: 20 }}>{SIGNAL[g.signal]} {chosen && <span className="badge b-solid" style={{ marginLeft: 6 }}>được chọn</span>}</td>
                            <td className="r num">{g.k}</td>
                            <td className="r mono">{fmtNum(g.precision_at_10, 5)}</td>
                            <td className="r mono">{fmtNum(g.recall_at_10, 4)}</td>
                            <td className="r mono">{fmtNum(g.ndcg_at_10, 4)}</td>
                            <td className="r mono" style={{ paddingRight: 20 }}>{fmtCov(g.catalog_coverage_at_10)}</td>
                          </tr>
                        )
                      })}
                    </tbody>
                  </table>
                </div>
                <div className="table-foot">
                  <Icon name="info" />
                  <span>Dùng mọi rating làm tín hiệu tốt hơn chỉ dùng rating ≥ 4. Chênh lệch giữa k = 20/50/100 rất nhỏ, cùng cỡ dao động giữa các lần chạy — k = 100 không khác biệt có ý nghĩa so với k = 50.</span>
                </div>
              </section>

              <section className="card table-card">
                <div className="table-head">
                  <div className="card-title"><Icon name="shield" /><h2 className="h-sm">Kiểm tra độ bền — split theo mốc thời gian chung</h2></div>
                  <span className="badge b-warn">train: đánh giá đến hết 2016-10-16 · {fmtInt(d.robustness_global.eligible_users ?? 0)} người dùng hợp lệ</span>
                </div>
                <ModelTable models={d.robustness_global.models} at={at} highlight={false} />
                <div className="table-foot" style={{ alignItems: 'flex-start' }}>
                  <Icon name="warning" />
                  <span>
                    Ở thiết lập này đếm thô cao hơn CCO-LLR
                    {gc && gn ? ` (NDCG@10 ${fmtNum(gn.ndcg_at_10, 4)} so với ${fmtNum(gc.ndcg_at_10, 4)})` : ''}. Hiệu quả của LLR phụ thuộc cách chia
                    dữ liệu và phân bố tương tác; kết quả được giữ nguyên và không có cơ sở để kết luận LLR luôn tốt hơn.
                  </span>
                </div>
              </section>

              {d.mllib_reference && (
                <details className="card xl collapse solid">
                  <summary>
                    <span className="card-title"><Icon name="history_edu" /> Thí nghiệm trước (Spark MLlib) — tham chiếu, không so trực tiếp</span>
                    <Icon name="expand_more" className="chev" />
                  </summary>
                  <div className="body">
                    <p className="body-sm" style={{ marginTop: 0 }}>{d.mllib_reference.note}</p>
                    <div className="scroll-x">
                      <table>
                        <thead><tr><th>Mô hình MLlib</th><th className="r">Precision@10</th><th className="r">Recall@10</th><th className="r">Catalog coverage</th></tr></thead>
                        <tbody>
                          {Object.entries(d.mllib_reference.models).map(([name, m]) => (
                            <tr key={name}><td>{name}</td><td className="r mono">{fmtNum(m.precision_at_10, 6)}</td><td className="r mono">{fmtNum(m.recall_at_10, 6)}</td><td className="r mono">{fmtCov(m.catalog_coverage)}</td></tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  </div>
                </details>
              )}
            </>
          )
        }}
      </Async>
    </div>
  )
}
