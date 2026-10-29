import { useEffect, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import type { Recommendations, UserDetail, UserHistory } from '../api'
import UserPicker from '../components/UserPicker'
import { ProductCard, ProductDrawer } from '../components/product'
import { Async, CardTitle, Empty, ErrorBox, Icon, PageHead, ProductImage, Skeleton, fmtInt, fmtNum, useApi } from '../components/ui'

const K_OPTIONS = [5, 10, 20]

function short(s: string | null, id: string, n = 42) {
  if (!s) return id
  return s.length > n ? `${s.slice(0, n)}…` : s
}

export default function RecommendationsPage() {
  const [params, setParams] = useSearchParams()
  const user = params.get('user') ?? ''
  const k = K_OPTIONS.includes(Number(params.get('k'))) ? Number(params.get('k')) : 10
  const item = params.get('item')
  const [draftUser, setDraftUser] = useState(user)
  const [draftK, setDraftK] = useState(k)
  useEffect(() => setDraftUser(user), [user])
  useEffect(() => setDraftK(k), [k])

  const set = (patch: Record<string, string | null>) => {
    const next = new URLSearchParams(params)
    Object.entries(patch).forEach(([key, v]) => (v ? next.set(key, v) : next.delete(key)))
    setParams(next)
  }
  const run = (u = draftUser, kk = draftK) => u && set({ user: u, k: String(kk), item: null })

  const enc = encodeURIComponent(user)
  const profile = useApi<UserDetail>(user ? `/users/${enc}` : null)
  const recs = useApi<Recommendations>(user ? `/recommendations/${enc}?k=${k}` : null)
  const hist = useApi<UserHistory>(user ? `/users/${enc}/history?split=train&limit=6` : null)
  const hits = recs.data?.items.filter((x) => x.in_test_set).length ?? 0

  return (
    <div className="page">
      <PageHead tag="Khám phá" meta="Apache Mahout · CCO + LLR" title="Gợi ý cá nhân">
        Chọn một người dùng để xem các sản phẩm được đề xuất từ lịch sử đánh giá của họ, kèm lý do vì sao mỗi sản phẩm được gợi ý.
      </PageHead>

      <section className="card xl filter-bar">
        <div className="filter-row">
          <div className="filter-controls">
            <UserPicker value={draftUser} onChange={(id) => { setDraftUser(id); run(id, draftK) }} />
            <div className="field" style={{ width: 140 }}>
              <label htmlFor="k">Số gợi ý</label>
              <div className="input-wrap">
                <Icon name="format_list_numbered" />
                <select id="k" className="select" value={draftK} onChange={(e) => { const kk = Number(e.target.value); setDraftK(kk); if (user) run(user, kk) }}>
                  {K_OPTIONS.map((o) => <option key={o} value={o}>Top {o}</option>)}
                </select>
              </div>
            </div>
            <button className="btn" style={{ height: 44 }} disabled={!draftUser} onClick={() => run()}>
              <Icon name="auto_awesome" /> Tạo gợi ý
            </button>
          </div>
          {profile.data && (
            <div className="profile-quick" key={user}>
              <span className="icon-tile lg" style={{ background: 'var(--sc-highest)' }}><Icon name="person" /></span>
              <div style={{ display: 'flex', flexDirection: 'column' }}>
                <span className="label-md mono" style={{ fontSize: 12 }}>{profile.data.user_id}</span>
                <span className="body-sm num">
                  {profile.data.n_ratings} đánh giá · TB {fmtNum(profile.data.avg_rating, 2)}★ · {profile.data.first_date.slice(0, 4)}–{profile.data.last_date.slice(0, 4)}
                </span>
                <Link to={`/admin/users?user=${enc}`} className="label-sm primary-text" style={{ fontWeight: 600 }}>Xem hồ sơ →</Link>
              </div>
            </div>
          )}
        </div>
      </section>

      {!user && (
        <div className="card xl">
          <Empty icon="person_search" title="Chọn một người dùng để bắt đầu">
            Bấm vào ô “Người dùng” để xem những người có nhiều đánh giá nhất, hoặc gõ một phần mã người dùng.
          </Empty>
        </div>
      )}
      {user && (profile.error || recs.error) && <ErrorBox message={profile.error ?? recs.error ?? ''} />}

      {user && !recs.error && (
        <>
          {recs.data ? (
            <div className="statline stagger" key={`${user}-${k}`}>
              <div className="mini-kpi"><span className="l">Nguồn gợi ý</span><span className="v">{recs.data.source === 'cco_llr' ? 'CCO-LLR' : 'Phổ biến'}</span></div>
              <div className="mini-kpi"><span className="l">Lịch sử dùng để tính</span><span className="v num">{recs.data.history_size} sản phẩm</span></div>
              <div className="mini-kpi"><span className="l">Đã loại (đã đánh giá)</span><span className="v num">{recs.data.excluded_items}</span></div>
              <div className="mini-kpi"><span className="l">Đánh giá sau này</span><span className={`v num ${hits ? 'tertiary-text' : ''}`}>{hits}/{recs.data.k}</span></div>
              <div className="mini-kpi"><span className="l">Thời gian tính</span><span className="v num">{fmtNum(recs.data.latency_ms, 2)} ms</span></div>
            </div>
          ) : <Skeleton height={64} />}

          {recs.data?.source === 'popularity_fallback' && (
            <div className="error-box" style={{ background: '#fdf0d5', color: '#7a5200' }}>
              <Icon name="info" />
              <span>Người dùng này không có lịch sử đủ để tính CCO-LLR, nên danh sách bên dưới là <b>sản phẩm phổ biến nhất</b> (đã loại sản phẩm họ từng đánh giá) — không phải gợi ý cá nhân hoá.</span>
            </div>
          )}

          <section className="card xl pad">
            <CardTitle
              icon="auto_awesome"
              title={`Top ${k} sản phẩm được gợi ý`}
              sub="Bấm vào một sản phẩm để xem chi tiết và các sản phẩm liên quan."
              right={<span className="badge b-tertiary"><span className="dot" /> viền xanh = người dùng thật sự đánh giá sau này</span>}
            />
            {!recs.data && <Skeleton height={420} />}
            {recs.data && recs.data.items.length === 0 && <Empty icon="inbox" title="Không có gợi ý" />}
            {recs.data && recs.data.items.length > 0 && (
              <div className="pgrid stagger" key={`${user}-${k}`}>
                {recs.data.items.map((r) => (
                  <ProductCard
                    key={r.item_id}
                    p={r}
                    highlight={r.in_test_set}
                    onOpen={(id) => set({ item: id })}
                    top={<span className="prank">#{r.rank}</span>}
                    badge={r.in_test_set ? <span className="phit">✓ đánh giá sau này</span> : undefined}
                  >
                    {r.because.length > 0 && (
                      <div className="because">
                        Vì đã đánh giá: <b>{short(r.because[0].title, r.because[0].item_id)}</b>
                        {r.because.length > 1 && ` và ${r.because.length - 1} sản phẩm khác`}
                      </div>
                    )}
                    <div className="pscore">
                      <span>{recs.data!.source === 'cco_llr' ? 'Điểm LLR' : 'Lượt đánh giá'}</span>
                      <b className="num">{recs.data!.source === 'cco_llr' ? fmtNum(r.score, 1) : fmtInt(r.score)}</b>
                    </div>
                  </ProductCard>
                ))}
              </div>
            )}
          </section>

          <div className="grid g2">
            <details className="card xl collapse solid" open>
              <summary><span className="card-title"><Icon name="calculate" /> Cách tính điểm CCO-LLR</span><Icon name="expand_more" className="chev" /></summary>
              <div className="body explain">
                <p style={{ marginTop: 0 }}>
                  Mahout xây ma trận <b>indicator</b>: với mỗi sản phẩm, giữ 100 sản phẩm có liên kết đồng xuất hiện mạnh nhất, đo bằng
                  <b> log-likelihood ratio (LLR)</b> — kiểm định xem hai sản phẩm xuất hiện cùng nhau có phải do ngẫu nhiên hay không.
                </p>
                <p>Điểm của một sản phẩm <code>i</code> cho người dùng <code>u</code>:</p>
                <p><code>score(u, i) = Σ LLR(j, i)</code> với mọi sản phẩm <code>j</code> trong lịch sử của <code>u</code>.</p>
                <p style={{ marginBottom: 0 }}>
                  Sản phẩm người dùng đã đánh giá bị loại. Điểm là tổng LLR, <b>không phải số sao dự đoán</b>. Mô hình học sự đồng
                  xuất hiện, không học người dùng thích hay không thích.
                </p>
              </div>
            </details>

            <section className="card xl pad solid">
              <CardTitle icon="history" title="Lịch sử dùng để tính" sub="6 sản phẩm gần nhất trong phần lịch sử mô hình được thấy (train)"
                right={<Link to={`/admin/users?user=${enc}`} className="btn soft sm">Toàn bộ lịch sử</Link>} />
              <Async state={hist} height={240}>
                {(h) => h.items.length === 0 ? <Empty icon="history" title="Chưa có lịch sử" /> : (
                  <div style={{ display: 'flex', flexDirection: 'column', gap: 4 }}>
                    {h.items.map((it) => (
                      <div className="rel-row" key={it.item_id} onClick={() => set({ item: it.item_id })}>
                        <div className="thumb pimg"><ProductImage src={it.image_url} /></div>
                        <div style={{ minWidth: 0 }}>
                          <div className={`ptitle ${it.title ? '' : 'asin'}`} style={{ minHeight: 0 }}>{it.title ?? it.item_id}</div>
                          <span className="label-sm muted">{it.date}</span>
                        </div>
                        <span className={`rating-chip r${Math.round(it.rating)}`}>{fmtNum(it.rating, 0)}<Icon name="star" fill /></span>
                      </div>
                    ))}
                  </div>
                )}
              </Async>
            </section>
          </div>
        </>
      )}

      {item && <ProductDrawer itemId={item} onClose={() => set({ item: null })} onOpen={(id) => set({ item: id })} />}
    </div>
  )
}
