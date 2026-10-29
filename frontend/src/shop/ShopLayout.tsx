import { useEffect, useState, type FormEvent } from 'react'
import { Link, NavLink, Outlet, useLocation, useNavigate, useSearchParams } from 'react-router-dom'
import type { CategoryCount } from '../api'
import SiteFooter from '../components/SiteFooter'
import { Icon, useApi } from '../components/ui'
import { logout, useSession } from '../session'
import { catLabel } from './components'
import './shop.css'

const SKIP = new Set(['Accessories', 'Cases, Holsters & Sleeves'])

export default function ShopLayout() {
  const session = useSession()
  const nav = useNavigate()
  const loc = useLocation()
  const [params] = useSearchParams()
  const [q, setQ] = useState(params.get('q') ?? '')
  const [menu, setMenu] = useState(false)
  const cats = useApi<CategoryCount[]>('/products/categories?limit=16')
  const userId = session?.role === 'user' ? session.userId : ''

  useEffect(() => {
    setMenu(false)
    window.scrollTo(0, 0)
  }, [loc.pathname])
  useEffect(() => setQ(params.get('q') ?? ''), [params])

  const search = (e: FormEvent) => {
    e.preventDefault()
    const s = q.trim()
    nav(s ? `/shop/products?q=${encodeURIComponent(s)}` : '/shop/products')
  }
  const signOut = () => {
    logout()
    nav('/login')
  }
  const activeCat = loc.pathname === '/shop/products' ? params.get('category') : null

  return (
    <div className="shop">
      <header className="shead">
        <div className="shead-inner">
          <Link to="/shop" className="slogo">
            <img src="/logo.png" alt="" />
            <span>RecoLens <b>Shop</b></span>
          </Link>
          <form className="ssearch" onSubmit={search} role="search">
            <Icon name="search" />
            <input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Tìm ốp lưng, sạc Anker, tai nghe…" aria-label="Tìm sản phẩm" />
            <button type="submit" className="btn sm">Tìm</button>
          </form>
          <div className="suser">
            <button className="suser-btn" onClick={() => setMenu((m) => !m)} aria-expanded={menu}>
              <span className="avatar"><Icon name="person" /></span>
              <span className="suser-id">
                <span className="label-sm muted">Xin chào</span>
                <span className="mono">{userId}</span>
              </span>
              <Icon name="expand_more" />
            </button>
            {menu && (
              <div className="suser-menu" onMouseLeave={() => setMenu(false)}>
                <Link to="/shop/history"><Icon name="history" /> Lịch sử đánh giá của tôi</Link>
                <button onClick={signOut}><Icon name="logout" /> Đăng xuất</button>
              </div>
            )}
          </div>
        </div>
        <nav className="scats" aria-label="Danh mục">
          <div className="scats-inner">
            <NavLink to="/shop" end><Icon name="home" /> Trang chủ</NavLink>
            <Link to="/shop/products" className={loc.pathname === '/shop/products' && !activeCat ? 'active' : ''}>Tất cả sản phẩm</Link>
            {cats.data?.filter((c) => !SKIP.has(c.category)).slice(0, 8).map((c) => (
              <Link key={c.category} to={`/shop/products?category=${encodeURIComponent(c.category)}`}
                className={activeCat === c.category ? 'active' : ''}>
                {catLabel(c.category)}
              </Link>
            ))}
          </div>
        </nav>
      </header>

      <main className="smain">
        <Outlet key={loc.pathname} />
      </main>

      <SiteFooter note="Cửa hàng demo học thuật: không bán hàng, không có giỏ hàng. Dữ liệu Amazon Reviews 2018 · Cell Phones & Accessories; giá lấy nguyên từ metadata (USD, năm 2018)." />
    </div>
  )
}
