import { useEffect, type ReactNode } from 'react'
import type { Product, ProductDetail } from '../api'
import { Async, Icon, ProductImage, Stars, fmtInt, fmtNum, useApi } from './ui'

export function ProductCard({ p, onOpen, top, badge, children, highlight = false }: {
  p: Product
  onOpen?: (id: string) => void
  top?: ReactNode
  badge?: ReactNode
  children?: ReactNode
  highlight?: boolean
}) {
  return (
    <button className={`pcard ${highlight ? 'hit' : ''}`} onClick={() => onOpen?.(p.item_id)} title={p.title ?? p.item_id}>
      {top}
      {badge}
      <div className="pimg">
        <ProductImage src={p.image_url} alt={p.title ?? p.item_id} />
      </div>
      <div className={`ptitle ${p.title ? '' : 'asin'}`}>{p.title ?? p.item_id}</div>
      <div className="pmeta">
        <span className="pbrand">{p.brand ?? 'Không rõ thương hiệu'}</span>
        {p.price && <span className="price">{p.price}</span>}
      </div>
      {children ?? (
        <div className="pmeta">
          <Stars value={p.avg_rating} />
          <span className="num">{fmtInt(p.n_ratings)} đánh giá</span>
        </div>
      )}
    </button>
  )
}

export function ProductDrawer({ itemId, onClose, onOpen }: { itemId: string; onClose: () => void; onOpen: (id: string) => void }) {
  const d = useApi<ProductDetail>(`/products/${encodeURIComponent(itemId)}`)
  useEffect(() => {
    const esc = (e: KeyboardEvent) => e.key === 'Escape' && onClose()
    window.addEventListener('keydown', esc)
    return () => window.removeEventListener('keydown', esc)
  }, [onClose])

  return (
    <>
      <div className="drawer-scrim" onClick={onClose} />
      <aside className="drawer" role="dialog" aria-label="Chi tiết sản phẩm">
        <div className="drawer-head">
          <span className="eyebrow-pill">Chi tiết sản phẩm</span>
          <button className="icon-btn" aria-label="Đóng" onClick={onClose}><Icon name="close" /></button>
        </div>
        <Async state={d} height={480}>
          {(p) => {
            const max = Math.max(1, ...p.rating_distribution.map((r) => r.count))
            return (
              <>
                <div style={{ display: 'grid', gridTemplateColumns: '160px 1fr', gap: 16 }}>
                  <div className="pimg"><ProductImage src={p.image_url} alt={p.title ?? p.item_id} /></div>
                  <div style={{ display: 'flex', flexDirection: 'column', gap: 6, minWidth: 0 }}>
                    <h2 className="h-sm" style={{ lineHeight: 1.4 }}>{p.title ?? 'Chưa có tên trong metadata'}</h2>
                    <span className="mono label-md muted">{p.item_id}</span>
                    <span className="body-sm">{p.brand ?? 'Không rõ thương hiệu'}{p.category ? ` · ${p.category}` : ''}</span>
                    {p.price && <b>{p.price}</b>}
                    <span style={{ display: 'flex', gap: 10, alignItems: 'center' }}>
                      <Stars value={p.avg_rating} /> <span className="body-sm num">{fmtInt(p.n_ratings)} đánh giá</span>
                    </span>
                  </div>
                </div>

                <section className="card pad solid">
                  <h3 className="h-sm" style={{ marginBottom: 10 }}>Phân bố đánh giá</h3>
                  <div style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
                    {[...p.rating_distribution].reverse().map((r, i) => (
                      <div className="distbar" key={r.rating}>
                        <span className="num">{r.rating}★</span>
                        <div className="track"><div className="fill" style={{ width: `${(r.count / max) * 100}%`, animationDelay: `${i * 0.05}s` }} /></div>
                        <span className="num r muted">{fmtInt(r.count)}</span>
                      </div>
                    ))}
                  </div>
                </section>

                <section className="card pad solid">
                  <h3 className="h-sm">Sản phẩm liên quan (LLR)</h3>
                  <p className="body-sm" style={{ margin: '2px 0 10px' }}>
                    Các sản phẩm có liên kết đồng xuất hiện mạnh nhất theo Mahout, xếp theo điểm LLR.
                  </p>
                  {p.related.length === 0 ? (
                    <span className="body-sm">Sản phẩm này không có trong ma trận indicator.</span>
                  ) : (
                    p.related.map((r) => (
                      <div className="rel-row" key={r.item_id} onClick={() => onOpen(r.item_id)}>
                        <div className="thumb pimg"><ProductImage src={r.image_url} /></div>
                        <div style={{ minWidth: 0 }}>
                          <div className={`ptitle ${r.title ? '' : 'asin'}`} style={{ minHeight: 0 }}>{r.title ?? r.item_id}</div>
                          <span className="label-sm muted">{r.brand ?? '—'}</span>
                        </div>
                        <span className="badge b-primary num">LLR {fmtNum(r.llr, 1)}</span>
                      </div>
                    ))
                  )}
                </section>
              </>
            )
          }}
        </Async>
      </aside>
    </>
  )
}
