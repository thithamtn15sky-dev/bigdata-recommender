import { useState, type FormEvent } from 'react'
import { useNavigate } from 'react-router-dom'
import { ApiError, api, type Overview, type UserDetail } from '../api'
import SiteFooter from '../components/SiteFooter'
import { Icon, fmtInt, useApi } from '../components/ui'
import { loginAdmin, loginUser, useSession } from '../session'
import '../shop/shop.css'

const DEMO_USERS = ['AOGT3P3I1E0Z6', 'A2P7DIYEPSOJB0', 'A2HOCKOV7WTQ4H', 'A2QDOJFFLFGF18', 'A3HFQE02MDPC6I']

function DemoUser({ id, onPick, busy }: { id: string; onPick: (id: string) => void; busy: boolean }) {
  const u = useApi<UserDetail>(`/users/${id}`)
  return (
    <button type="button" className="demo-user" disabled={busy} onClick={() => onPick(id)}>
      <span className="avatar"><Icon name="person" /></span>
      <span className="mono id">{id}</span>
      <span className="label-sm muted num">{u.data ? `${fmtInt(u.data.n_ratings)} đánh giá` : u.error ? '—' : '…'}</span>
    </button>
  )
}

export default function LoginPage() {
  const nav = useNavigate()
  const session = useSession()
  const [text, setText] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const ov = useApi<Overview>('/overview')
  const o = ov.data

  async function signIn(raw: string) {
    const id = raw.trim()
    if (!id) {
      setError('Hãy nhập mã người dùng.')
      return
    }
    setBusy(true)
    setError(null)
    try {
      await api<UserDetail>(`/users/${encodeURIComponent(id)}`)
      loginUser(id)
      nav('/shop')
    } catch (e) {
      setError(e instanceof ApiError && e.status === 404
        ? `Không tìm thấy người dùng “${id}” trong dữ liệu. Mã phân biệt chữ hoa/thường, ví dụ ${DEMO_USERS[0]}.`
        : (e as Error).message)
    } finally {
      setBusy(false)
    }
  }

  const submit = (e: FormEvent) => {
    e.preventDefault()
    signIn(text)
  }

  return (
    <div className="login-page">
      <section className="login-hero">
        <div className="login-brand">
          <img src="/logo.png" alt="" />
          <span>RecoLens <b>Shop</b></span>
        </div>
        <h1>Điện thoại &amp; phụ kiện,<br />gợi ý theo đúng sở thích của bạn.</h1>
        <p>
          Cửa hàng demo dựng trên {o ? fmtInt(o.ratings) : '…'} lượt đánh giá thật từ Amazon Reviews 2018. Gợi ý được tính sẵn bằng
          Apache Mahout (CCO + LLR) từ lịch sử đánh giá của từng người dùng.
        </p>
        <ul>
          <li><Icon name="inventory_2" /> {o ? fmtInt(o.products) : '…'} sản phẩm</li>
          <li><Icon name="group" /> {o ? fmtInt(o.users) : '…'} người dùng</li>
          <li><Icon name="hub" /> Apache Mahout CCO-LLR</li>
        </ul>
      </section>

      <section className="login-side">
        <form className="card xl pad login-card" onSubmit={submit}>
          <div>
            <h2 className="h-md">Đăng nhập</h2>
            <p className="body-sm">Nhập mã người dùng Amazon trong bộ dữ liệu. Không cần mật khẩu.</p>
          </div>
          <div className="field">
            <label htmlFor="uid">Mã người dùng</label>
            <div className="input-wrap">
              <Icon name="person" />
              <input id="uid" className="input mono" autoFocus autoComplete="off" spellCheck={false}
                placeholder={`Ví dụ ${DEMO_USERS[0]}`} value={text}
                onChange={(e) => { setText(e.target.value); setError(null) }} />
            </div>
          </div>
          {error && <div className="error-box" role="alert"><Icon name="error" /><span>{error}</span></div>}
          <button className="btn" type="submit" disabled={busy}>
            {busy ? 'Đang kiểm tra…' : <>Vào cửa hàng <Icon name="arrow_forward" className="arrow" /></>}
          </button>
          {session?.role === 'user' && (
            <button type="button" className="btn soft" onClick={() => nav('/shop')}>
              Tiếp tục với <span className="mono">{session.userId}</span>
            </button>
          )}

          <div className="demo-users">
            <span className="label-md muted">Tài khoản demo (người dùng thật trong dữ liệu)</span>
            {DEMO_USERS.map((id) => <DemoUser key={id} id={id} busy={busy} onPick={(u) => { setText(u); signIn(u) }} />)}
          </div>
        </form>

        <div className="card xl pad admin-entry">
          <span className="icon-tile lg"><Icon name="admin_panel_settings" /></span>
          <div style={{ flex: 1, minWidth: 0 }}>
            <b>Khu vực quản trị</b>
            <p className="body-sm">Dashboard dữ liệu, chất lượng mô hình và hạ tầng. Chế độ demo: không có xác thực quản trị.</p>
          </div>
          <button type="button" className="btn ghost" onClick={() => { loginAdmin(); nav('/admin') }}>
            Vào trang quản trị
          </button>
        </div>
        <SiteFooter />
      </section>
    </div>
  )
}
