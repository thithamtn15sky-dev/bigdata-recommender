import { useEffect, useState } from 'react'
import { Link, NavLink, Outlet, useLocation, useNavigate } from 'react-router-dom'
import type { Health } from '../api'
import { logout } from '../session'
import SiteFooter from './SiteFooter'
import { Icon, useApi } from './ui'

type NavItem = { to: string; label: string; icon: string }
const GROUPS: { label: string; items: NavItem[] }[] = [
  {
    label: 'Khám phá',
    items: [
      { to: '/admin', label: 'Tổng quan', icon: 'dashboard' },
      { to: '/admin/products', label: 'Sản phẩm', icon: 'inventory_2' },
      { to: '/admin/recommendations', label: 'Gợi ý cá nhân', icon: 'auto_awesome' },
      { to: '/admin/users', label: 'Người dùng', icon: 'group' },
    ],
  },
  {
    label: 'Phân tích & vận hành',
    items: [
      { to: '/admin/quality', label: 'Chất lượng gợi ý', icon: 'insights' },
      { to: '/admin/data', label: 'Xử lý dữ liệu', icon: 'database' },
      { to: '/admin/health', label: 'Sức khỏe hệ thống', icon: 'monitor_heart' },
    ],
  },
]

export default function Layout() {
  const [open, setOpen] = useState(false)
  const loc = useLocation()
  const nav = useNavigate()
  const health = useApi<Health>('/health')

  useEffect(() => {
    setOpen(false)
    window.scrollTo(0, 0)
  }, [loc.pathname])

  const apiState = health.error ? 'off' : health.data ? 'live' : 'wait'
  const current = GROUPS.flatMap((g) => g.items).find((n) => (n.to === '/admin' ? loc.pathname === '/admin' : loc.pathname.startsWith(n.to)))

  return (
    <>
      <aside className={`sidebar ${open ? 'open' : ''}`}>
        <div className="brand">
          <img src="/logo.png" alt="" />
          <div>
            <div className="brand-title">RecoLens</div>
            <div className="brand-sub lens">Product Recommendation Platform</div>
          </div>
        </div>
        <div className="nav-wrap">
          {GROUPS.map((g) => (
            <div className="nav-group" key={g.label}>
              <div className="nav-label">{g.label}</div>
              <nav className="nav">
                {g.items.map((n) => (
                  <NavLink key={n.to} to={n.to} end={n.to === '/admin'}>
                    <Icon name={n.icon} />
                    <span>{n.label}</span>
                  </NavLink>
                ))}
              </nav>
            </div>
          ))}
        </div>
        <div className="sidebar-foot">
          <div className="status-pill">
            <span style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
              <span className={`dot ${apiState}`} />
              <span className="label-sm" style={{ fontWeight: 600 }}>
                {apiState === 'live' ? 'API đang hoạt động' : apiState === 'off' ? 'Mất kết nối API' : 'Đang kết nối…'}
              </span>
            </span>
          </div>
          <Link to="/login" className="powered" style={{ background: 'rgba(255,255,255,0.6)' }}>
            <Icon name="storefront" /> Về màn hình đăng nhập / shop
          </Link>
          <div className="powered">
            <Icon name="hub" /> Powered by Apache Mahout · CCO + LLR
          </div>
        </div>
      </aside>
      <div className={`scrim ${open ? 'show' : ''}`} onClick={() => setOpen(false)} />

      <header className="topbar">
        <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
          <button className="menu-btn" aria-label="Mở menu" onClick={() => setOpen(true)}>
            <Icon name="menu" />
          </button>
          <div className="crumbs">
            <span className="ws">RecoLens</span>
            <Icon name="chevron_right" className="sep" />
            <span className="chip">{current?.label ?? 'Amazon Cell Phones & Accessories'}</span>
          </div>
        </div>
        <div className="top-right">
          <div className="top-pill hide-sm">
            <Icon name="dataset" className="tertiary-text" />
            <span>Amazon Reviews 2018 · Cell Phones &amp; Accessories</span>
          </div>
          <div className="top-pill">
            <span className={`dot ${apiState}`} />
            <b>{apiState === 'live' ? 'Dữ liệu thật' : apiState === 'off' ? 'Backend offline' : '…'}</b>
          </div>
          <span className="top-pill hide-md" title="Không có xác thực quản trị — chỉ dùng cho demo">
            <Icon name="admin_panel_settings" /> Quản trị · chế độ demo
          </span>
          <button className="btn soft sm" style={{ whiteSpace: 'nowrap' }} onClick={() => { logout(); nav('/login') }}>
            <Icon name="logout" /> Đăng xuất
          </button>
        </div>
      </header>

      <main className="main">
        <div className="main-pad">
          <div className="shell">
            <Outlet key={loc.pathname} />
          </div>
          <SiteFooter />
        </div>
      </main>
    </>
  )
}
