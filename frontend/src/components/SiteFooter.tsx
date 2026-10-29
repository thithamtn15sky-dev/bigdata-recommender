export default function SiteFooter({ note }: { note?: string }) {
  return (
    <footer className="site-foot">
      <span className="site-foot-main">
        <b>Đồ án Big Data</b>
        <span className="sep">·</span>
        <span>GVHD: Ngô Dương Hà</span>
        <span className="sep">·</span>
        <span>Nhóm SV thực hiện: Lê Thị Thắm - Phạm Bá Cường</span>
      </span>
      <span>Khoa Công nghệ Thông tin, Trường Đại học Công Thương TP.HCM</span>
      {note && <span className="site-foot-note">{note}</span>}
    </footer>
  )
}
