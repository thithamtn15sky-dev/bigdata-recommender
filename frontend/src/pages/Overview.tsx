import { Link, useNavigate } from 'react-router-dom'
import type { DataOps, Health, Overview } from '../api'
import { Async, CountUp, Icon, Kpi, fmtInt, fmtNum, fmtPct, useApi } from '../components/ui'

const DEMO_USER = 'A3HFQE02MDPC6I'

export default function OverviewPage() {
  const nav = useNavigate()
  const ov = useApi<Overview>('/overview')
  const ops = useApi<DataOps>('/data-ops')
  const health = useApi<Health>('/health')

  return (
    <div className="page">
      <section className="hero">
        <div className="glow a" />
        <div className="glow b" />
        <div className="hero-inner">
          <div className="hero-left">
            <span className="pill-live"><span className="dot live" style={{ background: 'var(--primary)' }} /> Hệ thống gợi ý sản phẩm</span>
            <h1 className="h-hero">
              Gợi ý sản phẩm điện thoại
              <br />
              <span className="gradient-text">&amp; phụ kiện bằng Apache Mahout</span>
            </h1>
            <p className="body-lg">
              Từ hơn một triệu lượt đánh giá trên Amazon, RecoLens tìm các sản phẩm thường được quan tâm cùng nhau (CCO + LLR) và
              gợi ý cho từng người dùng dựa trên lịch sử của họ.
            </p>
            <div className="hero-cta">
              <button className="btn" onClick={() => nav(`/admin/recommendations?user=${DEMO_USER}&k=10`)}>
                <Icon name="auto_awesome" /> Bắt đầu demo gợi ý <Icon name="arrow_forward" className="arrow" />
              </button>
              <Link to="/admin/products" className="btn soft"><Icon name="search" /> Khám phá sản phẩm</Link>
            </div>
          </div>
          <div className="hero-art">
            <span className="badge b-primary" style={{ alignSelf: 'flex-start' }}><Icon name="filter_alt" /> Dữ liệu sau tiền xử lý</span>
            <Async state={ops} height={170}>
              {(d) => {
                const steps = d.static.pipeline.filter((s) => ['raw', 'dedup', 'kcore'].includes(s.key))
                const max = steps[0].output
                const label: Record<string, string> = { raw: 'Dữ liệu gốc', dedup: 'Khử trùng lặp', kcore: 'Lọc 5-core' }
                return (
                  <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
                    {steps.map((s, i) => (
                      <div key={s.key} style={{ display: 'flex', flexDirection: 'column', gap: 4 }}>
                        <div className="label-md" style={{ display: 'flex', justifyContent: 'space-between' }}>
                          <span>{label[s.key]}</span><span className="num">{fmtInt(s.output)}</span>
                        </div>
                        <div className="track" style={{ height: 10 }}>
                          <div className="fill" style={{ width: `${Math.max(2, (s.output / max) * 100)}%`, animationDelay: `${0.2 + i * 0.12}s` }} />
                        </div>
                      </div>
                    ))}
                    <span className="label-sm muted">Lượt đánh giá còn lại sau từng bước</span>
                  </div>
                )
              }}
            </Async>
          </div>
        </div>
      </section>

      <Async state={ov} height={150}>
        {(o) => (
          <div className="grid g4 stagger">
            <Kpi label="Người dùng" icon="group" big value={<CountUp value={o.users} />}
              foot={<span className="label-sm muted">mỗi người ≥ 5 lượt đánh giá</span>} />
            <Kpi label="Sản phẩm" icon="inventory_2" tone="tertiary" big value={<CountUp value={o.products} />}
              foot={<span className="label-sm muted">{fmtInt(o.products_with_metadata)} có tên và thông tin</span>} />
            <Kpi label="Lượt đánh giá" icon="reviews" tone="secondary" big value={<CountUp value={o.ratings} />}
              foot={<span className="label-sm muted">{o.date_min.slice(0, 4)}–{o.date_max.slice(0, 4)} · trung bình {fmtNum(o.average_rating, 2)}★</span>} />
            <Kpi label="Độ phủ gợi ý" icon="verified" big
              value={<CountUp value={o.recommendation_coverage.user_coverage * 100} format={(n) => `${fmtNum(n, n < 100 && n >= 99.95 ? 2 : 1)}%`} />}
              foot={<span className="label-sm muted" title={o.recommendation_coverage.definition}>
                {fmtInt(o.recommendation_coverage.users_with_recs)}/{fmtInt(o.recommendation_coverage.eligible_users)} người dùng được kiểm thử nhận gợi ý
              </span>} />
          </div>
        )}
      </Async>

      <div className="grid g3 stagger">
        <section className="card xl pad" style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
          <div className="card-title"><Icon name="monitor_heart" /><h2 className="h-sm">Tình trạng dịch vụ</h2></div>
          <Async state={health} height={120}>
            {(h) => (
              <div style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
                <div className="list-row"><span className="l">API</span><span className="badge b-tertiary"><span className="dot live" /> hoạt động</span></div>
                <div className="list-row"><span className="l">Mô hình Mahout</span>
                  <span className={`badge ${h.live.recommender.loaded ? 'b-tertiary' : 'b-error'}`}>{h.live.recommender.loaded ? 'đã nạp' : 'chưa nạp'}</span></div>
                <div className="list-row"><span className="l">Tự kiểm tra gợi ý</span>
                  <span className="v num">{h.live.recommender.self_check?.top10_set_match ?? '—'}/{h.live.recommender.self_check?.users ?? '—'} khớp</span></div>
                <div className="list-row"><span className="l">HDFS</span>
                  <span className={`badge ${h.live.hdfs.reachable ? 'b-tertiary' : 'b-warn'}`}>{h.live.hdfs.reachable ? 'kết nối được' : 'không kết nối'}</span></div>
              </div>
            )}
          </Async>
          <Link to="/admin/health" className="btn soft sm" style={{ marginTop: 'auto' }}>Xem chi tiết <Icon name="arrow_forward" className="arrow" /></Link>
        </section>

        <section className="card xl pad" style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
          <div className="card-title"><Icon name="hub" /><h2 className="h-sm">Mô hình đang phục vụ</h2></div>
          <Async state={ov} height={120}>
            {(o) => (
              <div style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
                <div className="list-row"><span className="l">Thuật toán</span><span className="v">{o.model.name}</span></div>
                <div className="list-row"><span className="l">Nền tảng</span><span className="v">{o.model.engine}</span></div>
                <div className="list-row"><span className="l">Sản phẩm có láng giềng</span><span className="v num">{fmtInt(o.service.indicator_items)}</span></div>
                <div className="list-row"><span className="l">Cặp liên kết LLR</span><span className="v num">{fmtInt(o.service.indicator_nnz)}</span></div>
              </div>
            )}
          </Async>
          <Link to="/admin/quality" className="btn soft sm" style={{ marginTop: 'auto' }}>Chất lượng gợi ý <Icon name="arrow_forward" className="arrow" /></Link>
        </section>

        <section className="card xl pad objective accent" style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
          <div className="card-title"><Icon name="route" /><h2 className="h-sm">Luồng demo gợi ý</h2></div>
          <ol className="body-sm" style={{ margin: 0, paddingLeft: 18, lineHeight: 1.9 }}>
            <li>Chọn người dùng và xem lịch sử đánh giá</li>
            <li>Tạo danh sách Top-K bằng CCO-LLR</li>
            <li>Xem vì sao từng sản phẩm được gợi ý</li>
            <li>Đối chiếu chất lượng với các baseline</li>
          </ol>
          <Link to={`/admin/users?user=${DEMO_USER}`} className="btn sm" style={{ marginTop: 'auto' }}>
            Mở hồ sơ người dùng mẫu <Icon name="arrow_forward" className="arrow" />
          </Link>
        </section>
      </div>

      <Async state={ov} height={40}>
        {(o) => (
          <div className="status-bar">
            <span style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
              <Icon name="info" />
              <span>Độ phủ gợi ý = {fmtPct(o.recommendation_coverage.user_coverage, 1)} người dùng trong tập kiểm thử nhận được ít nhất một gợi ý (split theo thời gian của từng người dùng).</span>
            </span>
          </div>
        )}
      </Async>
    </div>
  )
}
