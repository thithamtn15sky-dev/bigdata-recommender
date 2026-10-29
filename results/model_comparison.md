# Bảng kết quả so sánh mô hình

Mọi mô hình chạy trên **cùng một cách chia dữ liệu**, mọi dự đoán đều được cắt
về khoảng hợp lệ [1, 5]. Không dùng `randomSplit` ở bất kỳ đâu.

## Cấu hình chung

| Mục | Giá trị |
|---|---|
| Dataset | `Cell_Phones_5core.parquet` — 1.109.521 ratings · 154.813 users · 47.607 items |
| ALS | rank = 3 · regParam = 0,5 · maxIter = 10 · seed = 42 |
| Shrinkage của bias | λ_user = λ_item = 10 (giá trị thông dụng, **không** tinh chỉnh trên tập test) |
| Top-K | K = 10 · ứng viên sinh ra 50 rồi loại sản phẩm đã đánh giá ở train |
| Sản phẩm "đúng gu" | rating ≥ 4 trong tập test |
| Cỡ mẫu đo xếp hạng | ~20.000 người dùng (lấy mẫu seed = 42) |

---

## A. KẾT QUẢ CHÍNH — per-user time-based split

Trong mỗi người dùng: sắp xếp theo thời gian, 80 % đánh giá cũ → train, 20 % mới → test.

| Mục | Giá trị |
|---|---|
| Train / Test (thô) | 834.816 / 274.705 |
| Test đánh giá được | 272.522 |
| Cold-start bị loại | 2.183 dòng (**0,8 %**) — **0 người dùng mới**, 354 sản phẩm mới |
| Người dùng trong test | 154.269 (toàn bộ người dùng đều có mặt ở train) |
| Trung vị lịch sử train / user test | **4 đánh giá** |

| Mô hình | RMSE | MAE | Precision@10 | Recall@10 | Catalog coverage | Thời gian huấn luyện |
|---|---:|---:|---:|---:|---:|---:|
| Global Mean | 1,2620 | 0,9970 | — ¹ | — ¹ | — | 3,6 s |
| **Bias-only** | **1,1842** | **0,8889** | 0,000217 | 0,001523 | 0,03 % | 9,5 s |
| Plain ALS | 1,3641 | 1,1273 | 0,000023 | 0,000234 | 0,37 % | 11,9 s |
| Bias + ALS residual | 1,1913 | 0,8905 | 0,000187 | 0,001240 | 0,64 % | 14,4 s |
| Implicit ALS ² | — ³ | — ³ | **0,002690** | **0,017555** | 0,77 % | 17 s |

¹ Global Mean cho mọi sản phẩm cùng một điểm nên không tạo được thứ hạng.
² Thí nghiệm bổ sung, không phải mô hình chính — cấu hình tốt nhất: mọi tương tác = 1,0 · alpha = 40 · rank = 10 · regParam = 0,1.
³ Implicit ALS học tín hiệu tương tác chứ không học số sao, nên RMSE/MAE không có ý nghĩa.

---

## B. THÍ NGHIỆM PHỤ — global time-based split

Một mốc thời gian chung cho toàn bộ dữ liệu, dùng để đo ảnh hưởng của cold-start.

| Mục | Giá trị |
|---|---|
| Mốc cắt | timestamp 1.476.576.000 — **2016-10-16** |
| Train / Test (thô) | 888.060 / 221.461 |
| Test đánh giá được | 164.025 |
| Cold-start bị loại | 57.436 dòng (**25,9 %**) — **7.396 người dùng mới**, 896 sản phẩm mới |
| Người dùng trong test | 69.784 |
| Trung vị lịch sử train / user test | 4 đánh giá |

| Mô hình | RMSE | MAE | Precision@10 | Recall@10 | Catalog coverage | Thời gian huấn luyện |
|---|---:|---:|---:|---:|---:|---:|
| Global Mean | 1,2783 | 1,0126 | — | — | — | 1,5 s |
| **Bias-only** | **1,2239** | **0,9156** | 0,000238 | 0,000973 | 0,03 % | 6,3 s |
| Plain ALS | 1,4679 | 1,1836 | 0,000093 | 0,000504 | 0,37 % | 13,1 s |
| Bias + ALS residual | 1,2322 | 0,9186 | 0,000209 | 0,000816 | 0,56 % | 17,6 s |

---

## C. Chi tiết thí nghiệm implicit ALS

Cùng cách chia per-user time-based. 17.026 người dùng trong mẫu có ít nhất một
sản phẩm đúng gu ở test.

| Cách định nghĩa tín hiệu | alpha | Precision@10 | Recall@10 | Số lần trúng | Catalog coverage |
|---|---:|---:|---:|---:|---:|
| mọi tương tác = 1,0 | 1 | 0,002326 | 0,015400 | 396 | 0,21 % |
| **mọi tương tác = 1,0** | **40** | **0,002690** | **0,017555** | **458** | 0,77 % |
| rating làm confidence | 1 | 0,002637 | 0,017041 | 449 | 0,34 % |
| chỉ rating ≥ 4 = 1,0 | 40 | 0,002602 | 0,017257 | 443 | 0,78 % |

---

## D. Đọc kết quả

**1. Giả thuyết "ALS thua vì thiếu bias" — đúng một nửa.**

Phần đúng: bias thật sự mang tín hiệu. Bias-only hạ RMSE từ 1,2620 xuống
**1,1842** (−6,2 %) và MAE từ 0,9970 xuống **0,8889** (−10,8 %) so với Global
Mean. Kết quả lặp lại ở cả hai cách chia.

Phần sai: **gắn ALS vào sau bias không cải thiện được gì**. Bias + ALS residual
cho RMSE 1,1913 — *kém hơn* Bias-only (1,1842). Cùng hiện tượng ở split phụ
(1,2322 so với 1,2239). Nói cách khác, phần tương tác giữa người dùng và sản
phẩm mà ALS học được **không bổ sung thông tin gì** ngoài những gì bias đã
nắm; nó chỉ thêm nhiễu.

**2. Plain ALS kém hơn cả một hằng số.** RMSE 1,3641 so với 1,2620 của Global
Mean. Đây không phải lỗi cài đặt: đã kiểm tra bằng lưới 18 cấu hình rank ×
regParam × cách chia, không cấu hình nào vượt được baseline.

**3. Nguyên nhân chung: dữ liệu quá thưa ở mức người dùng.** Trung vị chỉ **4
đánh giá** trong train cho mỗi người dùng của tập test. Mô hình nhân tố tiềm ẩn
cần nhiều quan sát hơn thế để ước lượng được vector đặc trưng đáng tin cậy.
Với 4 điểm dữ liệu, ngay cả rank = 3 cũng là quá nhiều tham số.

**4. Precision@10 thấp không phải do cài đặt sai.** Sau khi rà soát lại toàn bộ
khâu sinh Top-K — loại sản phẩm đã đánh giá ở train, định nghĩa "đúng gu" là
rating ≥ 4 ở test, xếp hạng theo điểm dự đoán trên các sản phẩm chưa thấy — chỉ
số vẫn rất thấp với mọi mô hình explicit. Nhưng khi chuyển sang **implicit ALS,
Precision@10 tăng 12,4 lần** (0,000217 → 0,002690) và Recall@10 tăng 11,5 lần.
Điều này cho thấy vấn đề nằm ở **mục tiêu tối ưu**: explicit ALS học để đoán
đúng số sao, không học để xếp hạng.

**5. Cold-start: hai cách chia cho hai bức tranh rất khác nhau.** Global split
loại mất **25,9 %** tập test (7.396 người dùng chưa từng xuất hiện trước mốc
cắt). Per-user split chỉ mất **0,8 %** và không mất người dùng nào. Đây là lý
do kỹ thuật để chọn per-user làm kết quả chính — nhưng cũng cần nói rõ: global
split phản ánh sát hơn tình huống triển khai thật, khi hệ thống luôn phải đối
mặt với người dùng mới.

**6. Catalog coverage cho thấy giới hạn của Bias-only.** Mô hình tốt nhất về
RMSE lại chỉ gợi ý quanh **0,03 %** danh mục — tức là đưa gần như cùng một danh
sách sản phẩm cho mọi người dùng, vì thứ hạng chỉ do b_item quyết định. Đây
không phải gợi ý cá nhân hoá. Implicit ALS phủ 0,77 % danh mục, gấp 25 lần.
Nếu chỉ nhìn RMSE thì sẽ bỏ sót khác biệt quan trọng này.
