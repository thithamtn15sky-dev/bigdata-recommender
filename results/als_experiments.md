# Thí nghiệm ALS — so sánh cách chia dữ liệu và siêu tham số

Mọi cấu hình đều đã giới hạn dự đoán về khoảng hợp lệ [1, 5].

## Cách chia 1 — cắt theo mốc thời gian chung (global time-based)

train 888.060 · test 164.025 · trung vị lịch sử train của user test: **4 đánh giá**
**Baseline** (luôn đoán 4,220): RMSE **1,2783** · MAE **1,0126**

| rank | regParam | RMSE | MAE |
|---:|---:|---:|---:|
| 3 | 0,3 | 1,5224 | 1,1809 |
| 3 | 0,5 | **1,4679** | 1,1836 |
| 3 | 1,0 | 1,6108 | 1,4083 |
| 5 | 0,3 | 1,5185 | 1,2068 |
| 5 | 0,5 | 1,4723 | 1,1975 |
| 5 | 1,0 | 1,6103 | 1,4080 |
| 10 | 0,3 | 1,5262 | 1,2393 |
| 10 | 0,5 | 1,4793 | 1,2121 |
| 10 | 1,0 | 1,6117 | 1,4094 |

## Cách chia 2 — 20 % đánh giá cuối của mỗi người dùng

train 834.816 · test 273.658 · trung vị lịch sử train của user test: **4 đánh giá**
**Baseline** (luôn đoán 4,221): RMSE **1,2528** · MAE **0,9922**

| rank | regParam | RMSE | MAE |
|---:|---:|---:|---:|
| 3 | 0,3 | 1,3930 | 1,0892 |
| 3 | 0,5 | **1,3395** | 1,1096 |
| 3 | 1,0 | 1,5322 | 1,3733 |
| 5 | 0,3 | 1,3830 | 1,1037 |
| 5 | 0,5 | 1,3458 | 1,1221 |
| 5 | 1,0 | 1,5325 | 1,3737 |
| 10 | 0,3 | 1,3679 | 1,1146 |
| 10 | 0,5 | 1,3494 | 1,1322 |
| 10 | 1,0 | 1,5331 | 1,3743 |

## Nhận xét

1. **Không cấu hình nào vượt được baseline.** Tốt nhất là rank=3, regParam=0,5 —
   RMSE 1,4679 (global) và 1,3395 (per-user), so với baseline 1,2783 và 1,2528.
2. **Nguyên nhân: dữ liệu quá thưa ở mức người dùng.** Trung vị chỉ 4 đánh giá
   trong tập huấn luyện cho mỗi người dùng của tập test. Ngay cả rank=3 cũng là
   học 3 tham số từ 4 quan sát.
3. **rank càng lớn càng tệ** ở cách chia global — dấu hiệu quá khớp điển hình.
4. **regParam=1,0 trở lên gây thiếu khớp**: mô hình bị kéo về gần 0, dự đoán lệch.
5. Cách chia per-user cho kết quả tốt hơn global vì mỗi người dùng đều có mặt
   trong cả hai tập, nhưng khoảng cách với baseline vẫn chưa bù được.

## Hệ quả

Spark MLlib ALS **không có thành phần bias** (trung bình chung, độ lệch của
người dùng, độ lệch của sản phẩm). Trên tập dữ liệu lệch mạnh về 5 sao, phần
lớn tín hiệu dự đoán nằm ở chính các bias đó — đây là lý do kỹ thuật khiến ALS
thuần thua một dự đoán hằng số.
