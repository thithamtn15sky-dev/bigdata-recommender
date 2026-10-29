import { useEffect, useRef, useState } from 'react'
import type { Page, UserSummary } from '../api'
import { ErrorBox, Icon, Skeleton, fmtInt, fmtNum, useApi, useDebounced } from './ui'

export default function UserPicker({ value, onChange, label = 'Người dùng' }: { value: string; onChange: (id: string) => void; label?: string }) {
  const [text, setText] = useState(value)
  const [open, setOpen] = useState(false)
  const box = useRef<HTMLDivElement>(null)
  const q = useDebounced(text.trim(), 250)
  const showTop = !q || q === value
  const users = useApi<Page<UserSummary>>(open ? `/users?limit=12&sort=ratings${showTop ? '' : `&search=${encodeURIComponent(q)}`}` : null)

  useEffect(() => setText(value), [value])
  useEffect(() => {
    const close = (e: MouseEvent) => box.current && !box.current.contains(e.target as Node) && setOpen(false)
    document.addEventListener('mousedown', close)
    return () => document.removeEventListener('mousedown', close)
  }, [])

  const pick = (id: string) => {
    setText(id)
    setOpen(false)
    onChange(id)
  }

  return (
    <div className="field combo combo-field" ref={box}>
      <label htmlFor="user-input">
        <span>{label}</span>
        <span className="primary-text label-sm">gõ để tìm</span>
      </label>
      <div className="input-wrap">
        <Icon name="person_search" />
        <input
          id="user-input"
          className="input mono"
          placeholder="Mã người dùng, vd A3HFQE02MDPC6I"
          value={text}
          autoComplete="off"
          onFocus={() => setOpen(true)}
          onChange={(e) => {
            setText(e.target.value)
            setOpen(true)
          }}
          onKeyDown={(e) => {
            if (e.key === 'Enter' && text.trim()) pick(text.trim())
            if (e.key === 'Escape') setOpen(false)
          }}
        />
      </div>
      {open && (
        <div className="combo-list">
          {users.error && <ErrorBox message={users.error} />}
          {!users.data && !users.error && <Skeleton height={120} />}
          {users.data?.items.length === 0 && <div className="state">Không có người dùng nào khớp “{q}”.</div>}
          {users.data?.items.map((u) => (
            <button key={u.user_id} className={`combo-item ${u.user_id === value ? 'hl' : ''}`} onClick={() => pick(u.user_id)}>
              <span className="mono" style={{ fontWeight: 600 }}>{u.user_id}</span>
              <span className="label-sm muted num">{u.n_ratings} đánh giá</span>
              <span className="label-sm num">★ {fmtNum(u.avg_rating, 2)}</span>
            </button>
          ))}
          {users.data && (
            <div className="combo-foot">
              <span>{showTop ? 'Người dùng có nhiều đánh giá nhất' : `${fmtInt(users.data.total)} kết quả`}</span>
              <span>{fmtInt(users.data.total)} người dùng</span>
            </div>
          )}
        </div>
      )}
    </div>
  )
}
