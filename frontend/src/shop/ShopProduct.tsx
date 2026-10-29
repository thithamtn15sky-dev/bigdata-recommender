import { Link, useParams } from 'react-router-dom'
import type { ProductDetail, UserHistory } from '../api'
import { Async, Empty, Icon, ProductImage, fmtInt, fmtNum, useApi } from '../components/ui'
import { useSession } from '../session'
import { ForYou, Price, Rail, Rating, Section, ShopCard, catLabel } from './components'

export default function ShopProduct() {
  const { itemId = '' } = useParams()
  const session = useSession()
  const userId = session?.role === 'user' ? session.userId : ''
  const d = useApi<ProductDetail>(`/products/${encodeURIComponent(itemId)}`)
  const hist = useApi<UserHistory>(`/users/${encodeURIComponent(userId)}/history?limit=200`)
  const mine = hist.data?.items.find((h) => h.item_id === itemId)

  return (
    <div className="spage">
      {d.error?.startsWith('Product not found') ? (
        <Empty icon="search_off" title="Không tìm thấy sản phẩm">
          Mã <span className="mono">{itemId}</span> không có trong 47.607 sản phẩm của bộ dữ liệu. <Link to="/shop/products" className="primary-text">Xem danh sách sản phẩm</Link>
        </Empty>
      ) : (
      <Async state={d} height={420}>
        {(p) => {
          const total = p.rating_distribution.reduce((a, r) => a + r.count, 0) || 1
          return (
            <>
              <nav className="scrumb" aria-label="Đường dẫn">
                <Link to="/shop">Trang chủ</Link>
                <Icon name="chevron_right" />
                {p.categories.length > 1
                  ? <Link to={`/shop/products?category=${encodeURIComponent(p.categories[p.categories.length - 1])}`}>{catLabel(p.categories[p.categories.length - 1])}</Link>
                  : <Link to="/shop/products">Sản phẩm</Link>}
                <Icon name="chevron_right" />
                <span className="mono">{p.item_id}</span>
              </nav>

              <section className="sdetail">
                <div className="pimg sdetail-img"><ProductImage src={p.image_url} alt={p.title ?? p.item_id} /></div>
                <div className="sdetail-info">
                  <span className="sbrand">{p.brand ?? 'Không rõ thương hiệu'}</span>
                  <h1>{p.title ?? 'Sản phẩm chưa có tên trong metadata'}</h1>
                  <div className="sdetail-meta">
                    <Rating p={p} />
                    <span className="label-sm muted">ASIN <span className="mono">{p.item_id}</span></span>
                    {p.category && <span className="badge b-neutral">{catLabel(p.category)}</span>}
                  </div>
                  <div className="sdetail-price">
                    <Price value={p.price} />
                    <span className="label-sm muted">{p.price ? 'Giá niêm yết trên Amazon năm 2018 (USD)' : 'Metadata không có giá cho sản phẩm này'}</span>
                  </div>
                  {mine && (
                    <div className="snote ok">
                      <Icon name="check_circle" /> Bạn đã đánh giá sản phẩm này {fmtNum(mine.rating, 0)}★ ngày {mine.date}
                      {mine.split === 'test' ? ' (đánh giá này thuộc tập kiểm thử, mô hình không nhìn thấy khi huấn luyện).' : '.'}
                    </div>
                  )}
                  <div className="sdist">
                    <b>Phân bố {fmtInt(p.n_ratings)} lượt đánh giá</b>
                    {[...p.rating_distribution].reverse().map((r) => (
                      <div className="distbar" key={r.rating}>
                        <span className="num">{r.rating}★</span>
                        <div className="track"><div className="fill" style={{ width: `${(r.count / total) * 100}%` }} /></div>
                        <span className="num r muted">{fmtInt(r.count)}</span>
                      </div>
                    ))}
                  </div>
                </div>
              </section>

              <Section icon="hub" title="Sản phẩm thường được đánh giá cùng nhau">
                {p.related.length === 0
                  ? <div className="snote"><Icon name="info" /> Sản phẩm này không có liên kết nào trong ma trận indicator.</div>
                  : (
                    <Rail>
                      {p.related.map((r) => (
                        <ShopCard key={r.item_id} p={r}>
                          <span className="sllr num">LLR {fmtNum(r.llr, 1)}</span>
                        </ShopCard>
                      ))}
                    </Rail>
                  )}
              </Section>
            </>
          )
        }}
      </Async>
      )}

      <Section icon="auto_awesome" title="Gợi ý dành cho bạn">
        <ForYou userId={userId} exclude={itemId} />
      </Section>
    </div>
  )
}
