import { useSearchParams } from 'react-router-dom'
import type { BrandCount, CategoryCount, Page, Product } from '../api'
import { Empty, ErrorBox, Icon, Skeleton, fmtInt, useApi } from '../components/ui'
import { ShopCard, catLabel } from './components'

const LIMIT = 24

export default function ShopProducts() {
  const [params, setParams] = useSearchParams()
  const q = params.get('q') ?? ''
  const brand = params.get('brand') ?? ''
  const category = params.get('category') ?? ''
  const withImage = params.get('img') === '1'
  const page = Number(params.get('page')) || 1

  const update = (patch: Record<string, string | null>) => {
    const next = new URLSearchParams(params)
    Object.entries(patch).forEach(([k, v]) => (v ? next.set(k, v) : next.delete(k)))
    setParams(next)
    window.scrollTo(0, 0)
  }

  const query = new URLSearchParams({ page: String(page), limit: String(LIMIT) })
  if (q) query.set('search', q)
  if (brand) query.set('brand', brand)
  if (category) query.set('category', category)
  if (withImage) query.set('has_image', 'true')
  const res = useApi<Page<Product>>(`/products?${query}`)
  const brands = useApi<BrandCount[]>('/products/brands?limit=60')
  const cats = useApi<CategoryCount[]>('/products/categories?limit=30')
  const pages = res.data ? Math.max(1, Math.ceil(res.data.total / LIMIT)) : 1
  const title = q ? `Kết quả cho “${q}”` : category ? catLabel(category) : 'Tất cả sản phẩm'

  return (
    <div className="spage">
      <div className="slist-head">
        <div>
          <h1>{title}</h1>
          <span className="body-sm">
            {res.data ? <><b className="num">{fmtInt(res.data.total)}</b> sản phẩm · sắp theo số lượt đánh giá</> : 'Đang tải…'}
          </span>
        </div>
        <div className="sfilters">
          <select className="select" aria-label="Danh mục" value={category} onChange={(e) => update({ category: e.target.value || null, page: null })}>
            <option value="">Mọi danh mục</option>
            {cats.data?.map((c) => <option key={c.category} value={c.category}>{catLabel(c.category)} ({fmtInt(c.count)})</option>)}
          </select>
          <select className="select" aria-label="Thương hiệu" value={brand} onChange={(e) => update({ brand: e.target.value || null, page: null })}>
            <option value="">Mọi thương hiệu</option>
            {brands.data?.map((b) => <option key={b.brand} value={b.brand}>{b.brand} ({fmtInt(b.count)})</option>)}
          </select>
          <label className="check">
            <input type="checkbox" checked={withImage} onChange={(e) => update({ img: e.target.checked ? '1' : null, page: null })} />
            Có ảnh
          </label>
          {(q || brand || category || withImage) && (
            <button className="btn soft" onClick={() => setParams({})}><Icon name="filter_alt_off" /> Xoá lọc</button>
          )}
        </div>
      </div>

      {res.error && <ErrorBox message={res.error} />}
      {!res.data && !res.error && <Skeleton height={520} />}
      {res.data && res.data.items.length === 0 && (
        <Empty icon="search_off" title="Không có sản phẩm phù hợp">Thử từ khoá ngắn hơn hoặc bỏ bớt bộ lọc.</Empty>
      )}
      {res.data && res.data.items.length > 0 && (
        <div className="sgrid" style={{ opacity: res.loading ? 0.6 : 1, transition: 'opacity .2s' }}>
          {res.data.items.map((p) => <ShopCard key={p.item_id} p={p} />)}
        </div>
      )}
      {res.data && pages > 1 && (
        <div className="spager">
          <button className="btn soft" disabled={page <= 1} onClick={() => update({ page: String(page - 1) })}><Icon name="chevron_left" /> Trước</button>
          <span className="num">Trang {fmtInt(page)} / {fmtInt(pages)}</span>
          <button className="btn soft" disabled={page >= pages} onClick={() => update({ page: String(page + 1) })}>Sau <Icon name="chevron_right" /></button>
        </div>
      )}
    </div>
  )
}
