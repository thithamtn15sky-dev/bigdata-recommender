import { useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import type { Page, UserDetail, UserHistory, UserSummary } from '../api'
import UserPicker from '../components/UserPicker'
import { ProductDrawer } from '../components/product'
import { Async, Empty, Icon, PageHead, ProductImage, Skeleton, fmtInt, fmtNum, useApi, useDebounced } from '../components/ui'

const SPLITS = [
  { key: 'all', label: 'Tất cả' },
  { key: 'train', label: 'Train (mô hình thấy)' },
  { key: 'test', label: 'Test (bị ẩn)' },
] as const

function UserList({ onPick }: { onPick: (id: string) => void }) {
  const [text, setText] = useState('')
  const [page, setPage] = useState(1)
  const q = useDebounced(text.trim(), 250)
  const qs = new URLSearchParams({ page: String(page), limit: '12', sort: 'ratings' })
  if (q) qs.set('search', q)
  const res = useApi<Page<UserSummary>>(`/users?${qs}`)
  const pages = res.data ? Math.max(1, Math.ceil(res.data.total / 12)) : 1
  return (
    <section className="card table-card">
      <div className="table-head">
        <div className="card-title"><Icon name="group" /><h2 className="h-sm">Danh sách người dùng</h2></div>
        <div className="input-wrap" style={{ width: 280, maxWidth: '100%' }}>
          <Icon name="search" />
          <input className="input" placeholder="Lọc theo mã người dùng" value={text} onChange={(e) => { setText(e.target.value); setPage(1) }} />
        </div>
      </div>
      {!res.data ? <Skeleton height={300} /> : res.data.items.length === 0 ? <Empty icon="search_off" title="Không có người dùng phù hợp" /> : (
        <div className="scroll-x">
          <table>
            <thead><tr><th style={{ paddingLeft: 20 }}>Mã người dùng</th><th className="r">Số đánh giá</th><th className="r">Điểm TB</th><th /></tr></thead>
            <tbody className="rows-in" key={`${q}-${page}`}>
              {res.data.items.map((u) => (
                <tr key={u.user_id} style={{ cursor: 'pointer' }} onClick={() => onPick(u.user_id)}>
                  <td className="mono" style={{ paddingLeft: 20, fontWeight: 600 }}>{u.user_id}</td>
                  <td className="r num">{fmtInt(u.n_ratings)}</td>
                  <td className="r num">{fmtNum(u.avg_rating, 2)}★</td>
                  <td className="r"><span className="primary-text label-md">Xem hồ sơ →</span></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {res.data && (
        <div className="table-foot" style={{ justifyContent: 'space-between' }}>
          <span className="num">{fmtInt(res.data.total)} người dùng · sắp theo số đánh giá</span>
          <span style={{ display: 'flex', gap: 6, alignItems: 'center' }}>
            <button className="btn soft sm" disabled={page <= 1} onClick={() => setPage(page - 1)}><Icon name="chevron_left" /></button>
            <span className="num">{page}/{fmtInt(pages)}</span>
            <button className="btn soft sm" disabled={page >= pages} onClick={() => setPage(page + 1)}><Icon name="chevron_right" /></button>
          </span>
        </div>
      )}
    </section>
  )
}

function Profile({ userId, onOpenItem }: { userId: string; onOpenItem: (id: string) => void }) {
  const [split, setSplit] = useState<'all' | 'train' | 'test'>('all')
  const [limit, setLimit] = useState(20)
  const enc = encodeURIComponent(userId)
  const u = useApi<UserDetail>(`/users/${enc}`)
  const h = useApi<UserHistory>(`/users/${enc}/history?split=${split}&limit=${limit}`)

  return (
    <Async state={u} height={360}>
      {(d) => {
        const max = Math.max(1, ...d.rating_distribution.map((r) => r.count))
        return (
          <>
            <section className="card xl pad" style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 16, flexWrap: 'wrap' }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: 14 }}>
                <span className="icon-tile lg"><Icon name="person" /></span>
                <div>
                  <div className="h-md mono">{d.user_id}</div>
                  <span className="body-sm">Hoạt động {d.first_date} → {d.last_date}</span>
                </div>
              </div>
              <Link to={`/admin/recommendations?user=${enc}&k=10`} className="btn"><Icon name="auto_awesome" /> Xem gợi ý cho người này</Link>
            </section>

            <div className="grid g12">
              <div className="c4" style={{ display: 'flex', flexDirection: 'column', gap: 20 }}>
                <div className="statline">
                  <div className="mini-kpi"><span className="l">Lượt đánh giá</span><span className="v num">{fmtInt(d.n_ratings)}</span></div>
                  <div className="mini-kpi"><span className="l">Điểm trung bình</span><span className="v num">{fmtNum(d.avg_rating, 2)}★</span></div>
                  <div className="mini-kpi"><span className="l">Train / test</span><span className="v num">{d.n_train} / {d.n_test}</span></div>
                </div>
                <section className="card pad solid">
                  <h3 className="h-sm" style={{ marginBottom: 10 }}>Phân bố đánh giá</h3>
                  {[...d.rating_distribution].reverse().map((r, i) => (
                    <div className="distbar" key={r.rating} style={{ marginBottom: 6 }}>
                      <span className="num">{r.rating}★</span>
                      <div className="track"><div className="fill" style={{ width: `${(r.count / max) * 100}%`, animationDelay: `${i * 0.05}s` }} /></div>
                      <span className="num r muted">{r.count}</span>
                    </div>
                  ))}
                  <p className="body-sm" style={{ marginBottom: 0 }}>
                    <b>Test</b> = khoảng 20% đánh giá gần nhất của người dùng, bị ẩn khi huấn luyện và dùng để kiểm tra gợi ý.
                  </p>
                </section>
              </div>

              <section className="card table-card c8">
                <div className="table-head">
                  <div className="card-title"><Icon name="history" /><h2 className="h-sm">Lịch sử đánh giá</h2></div>
                  <div className="seg">
                    {SPLITS.map((s) => (
                      <button key={s.key} className={split === s.key ? 'on' : ''} onClick={() => { setSplit(s.key); setLimit(20) }}>{s.label}</button>
                    ))}
                  </div>
                </div>
                {!h.data ? <Skeleton height={320} /> : h.data.items.length === 0 ? <Empty icon="history" title="Không có đánh giá trong nhóm này" /> : (
                  <div className="scroll-x">
                    <table className="fixed" style={{ minWidth: 520 }}>
                      <thead><tr><th style={{ paddingLeft: 20 }}>Sản phẩm</th><th style={{ width: 80 }}>Đánh giá</th><th style={{ width: 104 }}>Ngày</th><th style={{ width: 80 }}>Nhóm</th></tr></thead>
                      <tbody className="rows-in" key={`${split}`}>
                        {h.data.items.map((it) => (
                          <tr key={it.item_id} style={{ cursor: 'pointer' }} onClick={() => onOpenItem(it.item_id)}>
                            <td style={{ paddingLeft: 20 }}>
                              <div className="prod-cell">
                                <div className="thumb pimg"><ProductImage src={it.image_url} /></div>
                                <div className="t">
                                  <span className="title strong" title={it.title ?? ''}>{it.title ?? it.item_id}</span>
                                  <span className="label-sm muted mono">{it.item_id}{it.brand ? ` · ${it.brand}` : ''}</span>
                                </div>
                              </div>
                            </td>
                            <td><span className={`rating-chip r${Math.round(it.rating)}`}>{fmtNum(it.rating, 0)}<Icon name="star" fill /></span></td>
                            <td className="mono label-md variant">{it.date}</td>
                            <td><span className={`badge ${it.split === 'test' ? 'b-warn' : 'b-neutral'}`}>{it.split}</span></td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
                {h.data && h.data.returned < h.data.total && (
                  <div className="table-foot" style={{ justifyContent: 'space-between' }}>
                    <span>Hiển thị {h.data.returned}/{h.data.total} · mới nhất trước</span>
                    <button className="btn soft sm" disabled={limit >= 200} onClick={() => setLimit(Math.min(200, limit + 40))}>Xem thêm</button>
                  </div>
                )}
              </section>
            </div>
          </>
        )
      }}
    </Async>
  )
}

export default function UsersPage() {
  const [params, setParams] = useSearchParams()
  const user = params.get('user') ?? ''
  const item = params.get('item')
  const set = (patch: Record<string, string | null>) => {
    const next = new URLSearchParams(params)
    Object.entries(patch).forEach(([k, v]) => (v ? next.set(k, v) : next.delete(k)))
    setParams(next)
  }

  return (
    <div className="page">
      <PageHead tag="Khám phá" meta="Lịch sử chia theo thời gian: train / test" title="Người dùng"
        right={user ? <button className="btn soft" onClick={() => set({ user: null })}><Icon name="arrow_back" /> Danh sách</button> : undefined}>
        Tìm người dùng, xem số lượt đánh giá và toàn bộ sản phẩm họ từng đánh giá, rồi mở thẳng danh sách gợi ý của họ.
      </PageHead>
      <section className="card xl toolbar">
        <UserPicker value={user} onChange={(id) => set({ user: id })} label="Tìm người dùng" />
      </section>
      {user ? <Profile key={user} userId={user} onOpenItem={(id) => set({ item: id })} /> : <UserList onPick={(id) => set({ user: id })} />}
      {item && <ProductDrawer itemId={item} onClose={() => set({ item: null })} onOpen={(id) => set({ item: id })} />}
    </div>
  )
}
