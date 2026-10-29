import type { ReactNode } from 'react'
import { Link } from 'react-router-dom'
import type { Product, RecItem, Recommendations } from '../api'
import { ErrorBox, Icon, ProductImage, Skeleton, fmtInt, fmtNum, useApi } from '../components/ui'

export const CATEGORY_VI: Record<string, string> = {
  'Cases, Holsters & Sleeves': 'Ốp lưng & bao da',
  Accessories: 'Phụ kiện',
  'Basic Cases': 'Ốp lưng',
  'Screen Protectors': 'Miếng dán màn hình',
  'Chargers & Power Adapters': 'Sạc & adapter',
  'Accessory Kits': 'Bộ phụ kiện',
  Cables: 'Cáp',
  'Batteries & Battery Packs': 'Pin & sạc dự phòng',
  'Cell Phones': 'Điện thoại',
  'Unlocked Cell Phones': 'Điện thoại quốc tế',
  'Car Accessories': 'Phụ kiện ô tô',
  Holsters: 'Bao đeo',
  'Replacement Parts': 'Linh kiện thay thế',
  'Flip Cases': 'Bao da gập',
  'Smartwatch Accessories': 'Phụ kiện đồng hồ',
  'Carrier Cell Phones': 'Điện thoại nhà mạng',
  Armbands: 'Băng đeo tay',
  'Battery Charger Cases': 'Ốp kiêm pin',
  'Selfie Sticks & Tripods': 'Gậy selfie & tripod',
  'Mounts & Stands': 'Giá đỡ',
  'Virtual Reality Headsets': 'Kính VR',
  'SIM Cards & Prepaid Minutes': 'SIM & thẻ trả trước',
  'SIM Cards': 'SIM',
}
export const catLabel = (c: string) => CATEGORY_VI[c] ?? c

export const productPath = (id: string) => `/shop/p/${encodeURIComponent(id)}`

export function Price({ value }: { value: string | null }) {
  return value ? <span className="sprice num">{value}</span> : <span className="sprice none">Chưa có giá</span>
}

export function Rating({ p }: { p: Product }) {
  if (p.avg_rating == null) return <span className="label-sm muted">Chưa có đánh giá</span>
  return (
    <span className="srating num">
      <Icon name="star" fill /> {fmtNum(p.avg_rating, 1)} <span className="muted">({fmtInt(p.n_ratings)})</span>
    </span>
  )
}

export function ShopCard({ p, tag, children }: { p: Product; tag?: ReactNode; children?: ReactNode }) {
  return (
    <Link to={productPath(p.item_id)} className="scard" title={p.title ?? p.item_id}>
      {tag}
      <div className="pimg"><ProductImage src={p.image_url} alt={p.title ?? p.item_id} /></div>
      <span className="sbrand">{p.brand ?? 'Không rõ thương hiệu'}</span>
      <span className={`stitle ${p.title ? '' : 'asin'}`}>{p.title ?? p.item_id}</span>
      <Rating p={p} />
      <Price value={p.price} />
      {children}
    </Link>
  )
}

export function BecauseLine({ item }: { item: RecItem }) {
  const b = item.because[0]
  if (!b) return null
  return (
    <span className="sbecause">
      <Icon name="history" />
      <span>Vì bạn đã đánh giá <b>{b.title ?? b.item_id}</b></span>
    </span>
  )
}

export function Section({ title, sub, icon, right, children }: { title: string; sub?: ReactNode; icon: string; right?: ReactNode; children: ReactNode }) {
  return (
    <section className="ssection">
      <div className="ssection-head">
        <div>
          <h2><Icon name={icon} /> {title}</h2>
          {sub && <p className="body-sm">{sub}</p>}
        </div>
        {right}
      </div>
      {children}
    </section>
  )
}

export function Rail({ children }: { children: ReactNode }) {
  return <div className="srail">{children}</div>
}

export function ForYou({ userId, exclude, k = 10 }: { userId: string; exclude?: string; k?: number }) {
  const r = useApi<Recommendations>(`/recommendations/${encodeURIComponent(userId)}?k=${k}`)
  if (r.error) return <ErrorBox message={r.error} />
  if (!r.data) return <Skeleton height={300} />
  const items = r.data.items.filter((it) => it.item_id !== exclude)
  return (
    <>
      {r.data.source === 'popularity_fallback' && (
        <div className="snote"><Icon name="info" /> Chưa đủ lịch sử để tính CCO-LLR cho tài khoản này, đang hiển thị sản phẩm được đánh giá nhiều nhất.</div>
      )}
      <Rail>
        {items.map((it) => (
          <ShopCard key={it.item_id} p={it} tag={<span className="stag">#{it.rank}</span>}>
            <BecauseLine item={it} />
          </ShopCard>
        ))}
      </Rail>
    </>
  )
}
