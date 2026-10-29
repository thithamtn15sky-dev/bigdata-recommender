import { useEffect, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import type { BrandCount, Page, Product } from '../api'
import { ProductCard, ProductDrawer } from '../components/product'
import { Empty, ErrorBox, Icon, PageHead, Skeleton, fmtInt, useApi, useDebounced } from '../components/ui'

const LIMIT = 20

export default function ProductsPage() {
  const [params, setParams] = useSearchParams()
  const q = params.get('q') ?? ''
  const brand = params.get('brand') ?? ''
  const withImage = params.get('img') === '1'
  const page = Number(params.get('page')) || 1
  const item = params.get('item')

  const [text, setText] = useState(q)
  const debounced = useDebounced(text, 300)
  const update = (patch: Record<string, string | null>) => {
    const next = new URLSearchParams(params)
    Object.entries(patch).forEach(([k, v]) => (v ? next.set(k, v) : next.delete(k)))
    setParams(next, { replace: true })
  }
  useEffect(() => {
    if (debounced !== q) update({ q: debounced || null, page: null })
  }, [debounced])

  const query = new URLSearchParams({ page: String(page), limit: String(LIMIT) })
  if (q) query.set('search', q)
  if (brand) query.set('brand', brand)
  if (withImage) query.set('has_image', 'true')
  const res = useApi<Page<Product>>(`/products?${query}`)
  const brands = useApi<BrandCount[]>('/products/brands?limit=80')
  const pages = res.data ? Math.max(1, Math.ceil(res.data.total / LIMIT)) : 1

  return (
    <div className="page">
      <PageHead tag="Khám phá" meta="Metadata Amazon chỉ dùng để hiển thị, không phải đầu vào của mô hình" title="Sản phẩm">
        Tra cứu 47.607 sản phẩm trong tập dữ liệu: tìm theo tên hoặc mã ASIN, lọc theo thương hiệu, xem đánh giá và các sản phẩm liên
        quan do Mahout tìm ra.
      </PageHead>

      <section className="card xl toolbar">
        <div className="field grow">
          <label htmlFor="q">Tìm kiếm</label>
          <div className="input-wrap">
            <Icon name="search" />
            <input id="q" className="input" placeholder="Ví dụ: otterbox iphone, anker charger, B00UCZGS6S…" value={text} onChange={(e) => setText(e.target.value)} />
          </div>
        </div>
        <div className="field">
          <label htmlFor="brand">Thương hiệu</label>
          <div className="input-wrap">
            <Icon name="sell" />
            <select id="brand" className="select" value={brand} onChange={(e) => update({ brand: e.target.value || null, page: null })}>
              <option value="">Tất cả thương hiệu</option>
              {brands.data?.map((b) => <option key={b.brand} value={b.brand}>{b.brand} ({fmtInt(b.count)})</option>)}
            </select>
          </div>
        </div>
        <label className="check">
          <input type="checkbox" checked={withImage} onChange={(e) => update({ img: e.target.checked ? '1' : null, page: null })} />
          Chỉ sản phẩm có ảnh
        </label>
        {(q || brand || withImage) && (
          <button className="btn soft" style={{ height: 44 }} onClick={() => { setText(''); setParams({}, { replace: true }) }}>
            <Icon name="filter_alt_off" /> Xoá bộ lọc
          </button>
        )}
      </section>

      <section style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 10, flexWrap: 'wrap' }}>
          <span className="body-sm">
            {res.data ? <>Tìm thấy <b className="num">{fmtInt(res.data.total)}</b> sản phẩm · sắp theo số lượt đánh giá</> : 'Đang tải…'}
          </span>
          {res.data && res.data.total > LIMIT && (
            <span style={{ display: 'flex', gap: 6, alignItems: 'center' }} className="body-sm">
              <button className="btn soft sm" disabled={page <= 1} onClick={() => update({ page: String(page - 1) })}><Icon name="chevron_left" /></button>
              <span className="num">Trang {page}/{fmtInt(pages)}</span>
              <button className="btn soft sm" disabled={page >= pages} onClick={() => update({ page: String(page + 1) })}><Icon name="chevron_right" /></button>
            </span>
          )}
        </div>
        {res.error && <ErrorBox message={res.error} />}
        {!res.data && !res.error && <Skeleton height={420} />}
        {res.data && res.data.items.length === 0 && (
          <div className="card xl"><Empty icon="search_off" title="Không có sản phẩm phù hợp">Thử từ khoá ngắn hơn hoặc bỏ bớt bộ lọc.</Empty></div>
        )}
        {res.data && res.data.items.length > 0 && (
          <div className="pgrid stagger" key={`${q}|${brand}|${withImage}|${page}`} style={{ opacity: res.loading ? 0.6 : 1, transition: 'opacity .2s' }}>
            {res.data.items.map((p) => <ProductCard key={p.item_id} p={p} onOpen={(id) => update({ item: id })} />)}
          </div>
        )}
      </section>

      {item && <ProductDrawer itemId={item} onClose={() => update({ item: null })} onOpen={(id) => update({ item: id })} />}
    </div>
  )
}
