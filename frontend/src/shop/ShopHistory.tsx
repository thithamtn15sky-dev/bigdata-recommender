import { useState } from 'react'
import type { UserDetail, UserHistory } from '../api'
import { Empty, ErrorBox, Skeleton, fmtInt, fmtNum, useApi } from '../components/ui'
import { useSession } from '../session'
import { ShopCard } from './components'

type Split = 'all' | 'train' | 'test'
const TABS: { key: Split; label: string }[] = [
  { key: 'all', label: 'Tất cả' },
  { key: 'train', label: 'Dùng để huấn luyện' },
  { key: 'test', label: 'Dùng để kiểm thử' },
]

export default function ShopHistory() {
  const session = useSession()
  const userId = session?.role === 'user' ? session.userId : ''
  const [split, setSplit] = useState<Split>('all')
  const me = useApi<UserDetail>(`/users/${encodeURIComponent(userId)}`)
  const h = useApi<UserHistory>(`/users/${encodeURIComponent(userId)}/history?limit=200&split=${split}`)

  return (
    <div className="spage">
      <div className="slist-head">
        <div>
          <h1>Lịch sử đánh giá của tôi</h1>
          <span className="body-sm">
            {me.data
              ? <>{fmtInt(me.data.n_ratings)} đánh giá từ {me.data.first_date} đến {me.data.last_date} · trung bình {fmtNum(me.data.avg_rating, 2)}★</>
              : 'Đang tải…'}
          </span>
        </div>
        <div className="seg" role="tablist">
          {TABS.map((t) => (
            <button key={t.key} role="tab" aria-selected={split === t.key} className={split === t.key ? 'on' : ''} onClick={() => setSplit(t.key)}>
              {t.label}
              {me.data && <span className="num"> ({t.key === 'all' ? me.data.n_ratings : t.key === 'train' ? me.data.n_train : me.data.n_test})</span>}
            </button>
          ))}
        </div>
      </div>
      <p className="snote">
        80% đánh giá cũ nhất của mỗi người dùng được dùng để huấn luyện, 20% mới nhất giữ lại để kiểm thử. Lịch sử chỉ để xem: cửa hàng demo không ghi thêm đánh giá vào dữ liệu.
      </p>

      {h.error && <ErrorBox message={h.error} />}
      {!h.data && !h.error && <Skeleton height={400} />}
      {h.data && h.data.items.length === 0 && <Empty icon="inbox" title="Không có đánh giá nào trong nhóm này" />}
      {h.data && h.data.items.length > 0 && (
        <div className="sgrid" style={{ opacity: h.loading ? 0.6 : 1 }}>
          {h.data.items.map((it) => (
            <ShopCard key={it.item_id} p={it}
              tag={<span className={`stag ${it.split === 'test' ? 'test' : ''}`}>{it.split === 'test' ? 'Kiểm thử' : 'Huấn luyện'}</span>}>
              <span className="sbecause"><span><b>Bạn chấm {fmtNum(it.rating, 0)}★</b> · {it.date}</span></span>
            </ShopCard>
          ))}
        </div>
      )}
      {h.data && h.data.total > h.data.returned && (
        <span className="body-sm muted">Đang hiển thị {fmtInt(h.data.returned)} / {fmtInt(h.data.total)} đánh giá mới nhất.</span>
      )}
    </div>
  )
}
