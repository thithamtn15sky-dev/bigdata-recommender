import type { ReactNode } from 'react'
import { BrowserRouter, Navigate, Route, Routes, useLocation } from 'react-router-dom'
import Layout from './components/Layout'
import DataOpsPage from './pages/DataOps'
import HealthPage from './pages/Health'
import LoginPage from './pages/Login'
import OverviewPage from './pages/Overview'
import ProductsPage from './pages/Products'
import QualityPage from './pages/Quality'
import RecommendationsPage from './pages/Recommendations'
import UsersPage from './pages/Users'
import { useSession } from './session'
import ShopHistory from './shop/ShopHistory'
import ShopHome from './shop/ShopHome'
import ShopLayout from './shop/ShopLayout'
import ShopProduct from './shop/ShopProduct'
import ShopProducts from './shop/ShopProducts'

const LEGACY: Record<string, string> = {
  '/products': '/admin/products',
  '/recommendations': '/admin/recommendations',
  '/users': '/admin/users',
  '/quality': '/admin/quality',
  '/data': '/admin/data',
  '/health': '/admin/health',
  '/dataset': '/admin/data',
  '/pipeline': '/admin/data',
  '/models': '/admin/quality',
  '/topk': '/admin/quality',
  '/demo': '/admin/recommendations',
  '/performance': '/admin/health',
}

function Legacy({ to }: { to: string }) {
  const { search } = useLocation()
  return <Navigate to={`${to}${search}`} replace />
}

function RequireRole({ role, children }: { role: 'user' | 'admin'; children: ReactNode }) {
  const session = useSession()
  if (session?.role !== role) return <Navigate to="/login" replace />
  return <>{children}</>
}

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/" element={<Navigate to="/login" replace />} />
        <Route path="/login" element={<LoginPage />} />

        <Route path="/shop" element={<RequireRole role="user"><ShopLayout /></RequireRole>}>
          <Route index element={<ShopHome />} />
          <Route path="products" element={<ShopProducts />} />
          <Route path="p/:itemId" element={<ShopProduct />} />
          <Route path="history" element={<ShopHistory />} />
          <Route path="*" element={<Navigate to="/shop" replace />} />
        </Route>

        <Route path="/admin" element={<RequireRole role="admin"><Layout /></RequireRole>}>
          <Route index element={<OverviewPage />} />
          <Route path="products" element={<ProductsPage />} />
          <Route path="recommendations" element={<RecommendationsPage />} />
          <Route path="users" element={<UsersPage />} />
          <Route path="quality" element={<QualityPage />} />
          <Route path="data" element={<DataOpsPage />} />
          <Route path="health" element={<HealthPage />} />
          <Route path="*" element={<Navigate to="/admin" replace />} />
        </Route>

        {Object.entries(LEGACY).map(([from, to]) => (
          <Route key={from} path={from} element={<Legacy to={to} />} />
        ))}
        <Route path="*" element={<Navigate to="/login" replace />} />
      </Routes>
    </BrowserRouter>
  )
}
