# Hệ thống gợi ý sản phẩm điện tử với Apache Mahout

Đồ án môn Nhập môn Big Data — GVHD: Ngô Dương Hà
Nhóm SV thực hiện: Lê Thị Thắm (2001230907) · Phạm Bá Cường (2001230072)
Khoa Công nghệ Thông tin, Trường Đại học Công Thương TP.HCM

- Dữ liệu: Amazon Reviews 2018, nhóm Cell Phones & Accessories. Sau khi khử trùng lặp và lọc 5-core còn 1.109.521 đánh giá, 154.813 người dùng và 47.607 sản phẩm.
- Mô hình: Apache Mahout 14.1 (CCO + LLR) chạy trên Spark, dữ liệu lưu trên HDFS.
- Ứng dụng: backend FastAPI và frontend React, gồm cửa hàng demo và trang quản trị.

## 1. Yêu cầu cài đặt

| Phần mềm | Phiên bản |
|---|---|
| Docker Desktop | 4.x (bật trước khi chạy cụm) |
| Python | 3.10 trở lên |
| Node.js | 20 trở lên |
| make | có sẵn trên macOS / Linux |

## 2. Cấu trúc thư mục

```
bigdata-recommender/
├── data/                       raw/ dữ liệu gốc · processed/ dataset 5-core · artifacts/ kết quả mô hình
├── docker/                     Dockerfile, cấu hình Hadoop/Spark, image Mahout
├── docker-compose.yml          cụm HDFS + Spark 3.5
├── docker-compose.mahout.yml   cụm Spark 2.4.5 + Mahout 14.1
├── src/preprocessing/          tiền xử lý PySpark: khử trùng lặp → 5-core
├── src/mahout/                 chia train/test, job Scala CCO-LLR, đánh giá
├── src/als/                    mô hình ALS dùng để so sánh
├── scripts/                    script tiện ích
├── results/                    kết quả thực nghiệm
├── backend/                    FastAPI
└── frontend/                   React + Vite
```

## 3. Chạy nhanh web demo (dùng kết quả có sẵn)

Kết quả mô hình đã có sẵn trong `data/artifacts/`, nên chỉ cần bật backend và frontend.

**Backend** (cửa sổ terminal thứ nhất):

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --port 8000
```

**Frontend** (cửa sổ terminal thứ hai):

```bash
cd frontend
npm install
npm run dev
```

Mở trình duyệt tại http://localhost:5173

- **Đăng nhập:** nhập mã người dùng, không cần mật khẩu (ví dụ `AOGT3P3I1E0Z6`), hoặc bấm một tài khoản demo có sẵn.
- **Trang chủ:** mục "Gợi ý cho bạn" hiện các sản phẩm được gợi ý.
- **Trang sản phẩm:** hiện các sản phẩm thường được đánh giá cùng nhau, kèm điểm LLR.
- **Trang quản trị:** bấm "Vào trang quản trị" để xem dashboard dữ liệu, chất lượng mô hình và hạ tầng.

Nếu backend chạy ở cổng khác cổng 8000, chỉ định cổng đó khi chạy frontend:

```bash
VITE_API_URL=http://localhost:8002 npm run dev
```

Trang quản trị chỉ báo HDFS và Spark "đang chạy" khi cụm Docker ở mục 4 đã được bật.

## 4. Chạy lại toàn bộ pipeline Big Data

Gõ `make help` để xem toàn bộ lệnh.

**Bước 1 — Dựng và bật cụm HDFS + Spark**

```bash
make build
make up
make hdfs-put
make verify
```

| Giao diện | Địa chỉ |
|---|---|
| HDFS NameNode | http://localhost:9870 |
| Spark Master | http://localhost:8080 |

**Bước 2 — Tiền xử lý dữ liệu**

Lệnh này đi theo thứ tự raw → khử trùng lặp → 5-core lặp, và ghi kết quả ra `data/processed/Cell_Phones_5core.csv`:

```bash
make preprocess
```

**Bước 3 — Dựng cụm Mahout**

Cần file `apache-mahout-distribution-14.1.tar.gz`. Đặt file này trong thư mục `../Claude/mahout-demo/docker`, hoặc chỉ định thư mục chứa nó qua biến `MAHOUT_TARBALL_DIR`:

```bash
make mahout-build MAHOUT_TARBALL_DIR=/duong/dan/thu/muc/chua/tarball
make mahout-up
```

Giao diện Spark Master của cụm Mahout: http://localhost:8180

**Bước 4 — Chia train/test và nạp lên HDFS**

```bash
make mahout-splits
```

**Bước 5 — Chạy mô hình và đánh giá**

Cách 1, chạy cả quy trình: chọn tham số trên tập validation, sau đó chạy split chính `per_user` và split `global`.

```bash
make mahout-experiment
```

Cách 2, chạy một lần với tham số tự chọn, gồm hai lệnh nối tiếp:

```bash
make mahout-cco SPLIT=per_user SIGNAL=all K=50
```

```bash
make mahout-eval SPLIT=per_user SIGNAL=all K=50
```

Kết quả được ghi vào `results/mahout/` và `data/artifacts/mahout/`, backend đọc trực tiếp từ hai thư mục này.

**Bước 6 — Tắt cụm**

```bash
make mahout-down
```

```bash
make down
```

Lưu ý: `make clean` dừng cụm và xoá luôn dữ liệu trên HDFS.

## 5. Kiểm thử backend

```bash
cd backend && .venv/bin/python -m pytest -q
```
