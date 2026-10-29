import { Link } from 'react-router-dom'
import type { CategoryCount, Page, Product } from '../api'
import { ErrorBox, Icon, Skeleton, fmtInt, useApi } from '../components/ui'
import { useSession } from '../session'
import { ForYou, Rail, Section, ShopCard, catLabel } from './components'

const TILE_ICONS: Record<string, string> = {
  'Basic Cases': 'smartphone', 'Screen Protectors': 'shield', 'Chargers & Power Adapters': 'power',
  'Accessory Kits': 'inventory_2', Cables: 'cable', 'Batteries & Battery Packs': 'battery_charging_full',
  'Unlocked Cell Phones': 'phone_iphone', 'Car Accessories': 'directions_car', 'Cell Phones': 'phone_android',
  Holsters: 'work', 'Replacement Parts': 'build', 'Flip Cases': 'menu_book',
}

export default function ShopHome() {
  const session = useSession()
  const userId = session?.role === 'user' ? session.userId : ''
  const popular = useApi<Page<Product>>('/products?limit=12&has_image=true')
  const latest = useApi<Page<Product>>('/products?limit=10&page=2&has_image=true')
  const cats = useApi<CategoryCount[]>('/products/categories?limit=16')

  return (
    <div className="spage">
      <section className="swelcome">
        <div>
          <span className="label-md">Chào mừng trở lại</span>
          <h1>Xin chào, <span className="mono">{userId}</span></h1>
        </div>
        <Link to="/shop/history" className="btn ghost"><Icon name="history" /> Lịch sử đánh giá</Link>
      </section>

      <Section icon="auto_awesome" title="Gợi ý cho bạn">
        <ForYou userId={userId} />
      </Section>

      <Section icon="category" title="Mua sắm theo danh mục">
        {cats.error && <ErrorBox message={cats.error} />}
        {!cats.data && !cats.error && <Skeleton height={90} />}
        <div className="stiles">
          {cats.data?.filter((c) => TILE_ICONS[c.category]).slice(0, 8).map((c) => (
            <Link key={c.category} className="stile" to={`/shop/products?category=${encodeURIComponent(c.category)}`}>
              <span className="icon-tile lg"><Icon name={TILE_ICONS[c.category]} /></span>
              <b>{catLabel(c.category)}</b>
              <span className="label-sm muted num">{fmtInt(c.count)} sản phẩm</span>
            </Link>
          ))}
        </div>
      </Section>

      <Section icon="local_fire_department" title="Được đánh giá nhiều nhất"
        sub="Sắp theo số lượt đánh giá trong dữ liệu."
        right={<Link to="/shop/products" className="btn soft sm">Xem tất cả <Icon name="arrow_forward" className="arrow" /></Link>}>
        {popular.error && <ErrorBox message={popular.error} />}
        {!popular.data && !popular.error && <Skeleton height={300} />}
        {popular.data && <Rail>{popular.data.items.map((p) => <ShopCard key={p.item_id} p={p} />)}</Rail>}
      </Section>

      <Section icon="storefront" title="Khám phá thêm">
        {latest.error && <ErrorBox message={latest.error} />}
        {!latest.data && !latest.error && <Skeleton height={300} />}
        {latest.data && <div className="sgrid">{latest.data.items.map((p) => <ShopCard key={p.item_id} p={p} />)}</div>}
      </Section>
    </div>
  )
}
