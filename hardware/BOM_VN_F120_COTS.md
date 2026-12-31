# Danh mục vật tư (BOM) — HeatGuard Station v3.4 VN (Bản Việt Nam · Ống uPVC Φ21 Bình Minh/Tiền Phong + Cửa hàng dân dụng VN)

- **Phiên bản**: **v3.4-VN** (Tối ưu 100% cho vật tư dân dụng tại Việt Nam — vừa khít trực tiếp **ống nước nhựa uPVC `Φ21` (`DN15 - 1/2"`, OD `21.0–21.2 mm`) Bình Minh / Tiền Phong** không cần quấn băng keo độn; đồng bộ toàn bộ ốc kết cấu về **"ốc 4 ly (`M4`)"** tiệm kim khí; ốc siết cáp thường `PG16` luồn nguyên đầu cắm USB-C; cút nối dây nhanh `PCT-215`; sơn đen nhám `ATM A212`; keo Silicon trung tính `Apollo A500`; bậc đỡ chống lọt cho mạch `GY-BME280-3.3` rộng `10.5–18 mm`; vòm côn trong `37.9°` trên `p08` giúp **0% nhựa support `SR-30` trong lòng ống**)
- **Mã nguồn CAD (VN)**: [heatguard_station_vn_21mm.py](enclosure/heatguard_station_vn_21mm.py) *(nhân tham số chung: [_station_f120_common.py](enclosure/_station_f120_common.py))*
- **Thư mục file in & lắp ráp (VN)**: [enclosure/exports/vn/](enclosure/exports/vn/)
  - **Khay 1 (Kết cấu ASA Xám/Đen)**: [stratasys_f120_tray1_structural_vn.step](enclosure/exports/vn/stratasys_f120_tray1_structural_vn.step) (`9/9` valid B-Rep, `0` lỗi FDM DFM, `0` va chạm)
  - **Khay 2 (Chắn bức xạ ASA Trắng)**: [stratasys_f120_tray2_shield_white_vn.step](enclosure/exports/vn/stratasys_f120_tray2_shield_white_vn.step) (`17/17` valid B-Rep, `0` lỗi FDM DFM, `0%` support mô hình)
  - **Bản lắp tổng STEP**: [heatguard_station_vn_assembly.step](enclosure/exports/vn/heatguard_station_vn_assembly.step) (`133/133` valid B-Rep, `0` va chạm thiết kế)
- **File CSV**: [BOM_VN_F120_COTS.csv](BOM_VN_F120_COTS.csv)

## Tóm tắt nơi mua nhanh tại Việt Nam

- [x] **Đã có sẵn** — Raspberry Pi 5 (8GB) + Quạt Active Cooler (`E01a`)
- [x] **Đã có sẵn** — Cục nguồn USB-C 5V/5A 27W PD (`E02`)
- [x] **Đã có sẵn** — Camera nhiệt FLIR Lepton 3.5 + Breakout Board v2.0 `250-0577-00` (`E04`)
- [x] **Đã có sẵn** — Điện thoại Smartphone làm camera RGB (`E06`)
- [ ] **Tiệm điện nước & kim khí dân dụng gần nhà (1 lần ghé)** — Ống nước nhựa uPVC **`Φ21` Bình Minh / Tiền Phong** (`M03`), Dây rút nhựa đen `8 × 400 mm` + miếng ruột xe đạp cũ (`M02`), Bình sơn xịt đen mờ **`ATM A212`** (`M09`), Keo Silicon trung tính **`Apollo A500`** (`M10`), Cút nối dây nhanh gạt cam **`PCT-215`** (`E07`), Dây mạng `Cat5e/Cat6` cắt lẻ 1 m (`E03`), và toàn bộ **Ốc 4 ly (`M4 × 10 / 16 / 25 / 35–40 / 60 mm`)** (`F03`, `F05`–`F09`)
- [ ] **Cửa hàng linh kiện điện tử VN (Hshop / Nshop / Thế Giới IC — gom 1 đơn)** — 2× Mạch cảm biến **`GY-BME280-3.3`** (`E05`), Hộp nối điện chống nước ABS IP65 `200 × 120 × 75 mm` (`M01`), Ốc siết cáp `PG7` × 2 + `PG16` × 1 (`M06`, `M07`), Dây bus Dupont + tụ `47 µF/16V` (`E07`), Ốc mạch nhỏ `M2×8`, `M2.5×12` (+ tán), `M3×16` (`F01`, `F02`, `F04`)
- [ ] **Nhà sách / Cửa hàng phụ kiện ĐT - Máy ảnh** — Thẻ nhớ microSD `32/64GB` (`E01b`), Bóng bàn `Ø40 mm` (`M08`), Kẹp điện thoại gắn tripod 2 lỗ `1/4"` + ốc `1/4"-20` (`M04`, `M05`)
- [ ] **In 3D** — Bộ file trong `enclosure/exports/vn/` (`P01`–`P13`)

---

## A. Điện tử, Cảm biến & Đấu dây trực tiếp GPIO (Không cần làm mạch PCB)

| Trạng thái | Mã | Tên linh kiện mua tại VN | Quy cách kỹ thuật | SL | Giá ước tính (VNĐ) | Nơi mua & Lưu ý lắp đặt |
|---|---|---|---|---:|---:|---|
| **Đã có** | E01a | ~~**Raspberry Pi 5 (8GB) + Active Cooler**~~ | Máy tính nhúng + quạt tản nhiệt chính hãng | 1 | *(Đã có)* | Bắt lên đế `p01` (đã vát 4 góc `13×13 mm` né trụ vặn ốc nắp hộp IP65 `200×120×75`) |
| Cần mua | E01b | **Thẻ nhớ microSD (32GB / 64GB)** | Chuẩn Class 10 / UHS-I / A2 (SanDisk / Kingston) | 1 | 150,000 | Thế Giới Di Động / CellphoneS / Phong Vũ / Shopee |
| **Đã có** | E02 | ~~**Nguồn USB-C 5V/5A 27W PD**~~ | Nguồn zin Raspberry Pi 27W | 1 | *(Đã có)* | Luồn **nguyên đầu cắm USB-C không cắt cáp** qua thân ốc siết cáp `PG16` (`M07`) |
| Cần mua | E03 | **Dây cáp mạng tròn 8 lõi `Cat5e / Cat6`** | Đường kính ngoài `5.5–6.2 mm`, cắt lẻ `1–2 m` *(ưu tiên `FTP` bọc bạc)* | 1 m | 10,000 | **Tiệm máy tính/camera hoặc tiệm điện nước**. Nếu dùng cáp `UTP` thường ở tiệm điện nước: xoắn từng cặp tín hiệu `SPI` với dây `GND` để chống nhiễu 16–20 MHz |
| **Đã có** | E04 | ~~**FLIR Lepton 3.5 + Breakout Board v2.0**~~ | Mã `250-0577-00` (`29.5×29.0 mm`, lỗ `25.5×16.0 mm` Ø2.0, J2 vuông góc) | 1 | *(Đã có)* | Cấp **`VIN` từ chân 5V RPi** vào J2 Pin 2 (tuyệt đối không cấp 3.3V vì màn trập FFC ăn dòng đỉnh 650 mA) |
| Cần mua | E05 | **Mạch cảm biến `GY-BME280-3.3` (Nhiệt độ + Độ ẩm + Áp suất I²C)** | Bo tím `GY-BME280` **3.3V** (`10.5–18 mm`, địa chỉ `0x76` & `0x77`; **KHÔNG mua nhầm `BMP280`**) | 2 | *(Cốt lõi)* | **Hshop / Nshop / Thế Giới IC**. **1× `0x76` (`SDO → GND`)** đặt vào hộc `p05a`; **1× `0x77` (`SDO → 3V3`)** đặt vào khe trụ `p08` tâm cầu đen Ø40 mm (đã có bậc đỡ đáy giữ chắc bo `10.5–11.5 mm`; hàn dây trực tiếp vào lỗ mạch, không hàn rào chân nhựa; bo 6 chân nối `CSB → 3V3`; **chỉ cấp 3.3V**) |
| **Đã có** | E06 | ~~**Smartphone (Camera RGB)**~~ | Ngang ~158 × 74 × 8.5 mm | 1 | *(Đã có)* | Đồng trục `X = 0`, nghiêng cố định `25°` cùng FLIR trên giá `p04c` |
| Cần mua | E07 | **Bộ dây đấu nối dân dụng (`Dupont + Cút gạt PCT-215 + Tụ 47µF + Dây 4 lõi`)** | 1 bẹ dây bus Dupont Cái–Cái (30 cm) + **2× Cút nối dây nhanh gạt cam `PCT-215` (5 cổng)** *(hoặc cầu đấu Domino nhựa)* + 1× tụ hóa `47 µF / 16V` + 1 m dây tín hiệu 4 lõi 24AWG + ống gen co nhiệt | 1 bộ | 35,000 | **Tiệm điện nước** có sẵn cút `PCT-215` (`~5.000₫/cái`) & gen co nhiệt; dây Dupont + tụ `47 µF` mua chung đơn shop điện tử |

---

## B. Vật tư Cơ khí Dân dụng (Tiệm điện nước · Kim khí · Phụ kiện VN)

| Trạng thái | Mã | Tên gọi mua tại cửa hàng VN | Quy cách kỹ thuật | SL | Đơn giá (VNĐ) | Thành tiền (VNĐ) |
|---|---|---|---|---:|---:|---:|
| Cần mua | M01 | **Hộp nối điện chống nước ngoài trời ABS IP65 (`200 × 120 × 75 mm`)** | Phủ bì **`200 × 120 × 75 mm`**, nắp đục trắng/xám có gioăng cao su | 1 | 85,000 | 85,000 |
| Cần mua | M02 | **Dây rút nhựa đen bản lớn `8 × 400 mm` (hoặc `8 × 500 mm`) + Đệm cao su `2–3 mm`** | Bịch dây rút PA66 đen chống UV + 2 miếng **ruột/săm xe đạp cũ** dán lên mặt chữ V `p02` *(rãnh `22×4.5 mm` cũng luồn vừa **cổ dê inox** tiệm điện nước)* | 1 bộ | 30,000 | 30,000 |
| Cần mua | M03 | **Ống nước nhựa uPVC `Φ21` (`DN15 - 1/2"`) Bình Minh hoặc Tiền Phong** | Ống nước uPVC tiêu chuẩn tiệm điện nước (OD `21.0–21.2 mm`, cắt đoạn dài **`177 mm`** — bản CAD VN ôm vừa khít trực tiếp!) | 1 m | 12,000 | 12,000 |
| Cần mua | M04 | **Kẹp điện thoại gắn Tripod (loại có 2 lỗ ốc `1/4"` lưng & đáy)** | Kẹp điện thoại có lỗ ren đồng `1/4"-20` ở mặt lưng *(mua ở shop phụ kiện máy ảnh/livestream như HL Studio, iCamera, HTCamera hoặc Shopee)* | 1 | 25,000 | 25,000 |
| Cần mua | M05 | **Ốc máy ảnh `1/4"-20` dài `12–15 mm`** *(hoặc ốc D-ring tripod)* | Ren hệ inch máy ảnh `1/4"-20 UNC` bắt lưng kẹp `M04` vào `p04c` (**không dùng ốc `M6` tiệm kim khí** vì khác bước ren) | 1 | 10,000 | 10,000 |
| Cần mua | M06 | **Ốc siết cáp nhựa chống nước `PG7`** | Cho dây tròn `3.5–6.5 mm` (1 cái gắn hông `+X` vỏ FLIR `p04a` + 1 cái gắn đáy hộp IP65) *(tiệm vật tư tủ điện / Thế Giới IC / Nshop)* | 2 | 4,000 | 8,000 |
| Cần mua | M07 | **Ốc siết cáp nhựa thường `PG16`** | Khoét lỗ `Ø22.5 mm` trên hộp IP65: thân trong `PG16` rộng `Ø15 mm` **đút lọt nguyên đầu cắm USB-C** (`12.4×6.5 mm`); rạch 1 đường dọc trên cục ron cao su bên trong để ôm dây `Ø4.5 mm` + quấn băng tan + trám `Apollo A500` | 1 | 6,000 | 6,000 |
| Cần mua | M08 | **Quả bóng bàn tiêu chuẩn `Ø40 mm`** | Bóng bàn nhựa nhám `Ø40 mm` (nhà sách / tiệm thể thao; khoét lỗ đáy **`Ø18–20 mm`** chụp qua trụ `Ø16.4 mm` của `p08`) | 1 hộp | 15,000 | 15,000 |
| Cần mua | M09 | **Sơn xịt đen mờ / đen nhám `ATM A212 (Flat Black)`** | Đúng mã **`ATM A212` Đen Mờ** tại tiệm kim khí (**tuyệt đối không lấy `A210` đen bóng**) | 1 bình | 38,000 | 38,000 |
| Cần mua | M10 | **Keo Silicon trung tính `Apollo A500` + Dây dù bảo hiểm chống rơi** | Đúng dòng **`Apollo A500` trung tính** (tiệm điện nước/nhôm kính; không dùng `A300` axit) + dây dù buộc dự phòng | 1 bộ | 45,000 | 45,000 |
| | | **Cộng vật tư cơ khí dân dụng** | | | | **274,000₫** |

---

## C. Ốc vít — Đã đồng bộ sang "Ốc 4 ly (`M4`)" tiệm kim khí dân dụng VN

| Trạng thái | Mã | Cỡ ốc (Tên gọi mua thực tế) | Vị trí lắp ráp | SL | Thành tiền (VNĐ) |
|---|---|---|---|---:|---:|
| Cần mua | F01 | **Ốc `M2 × 8 mm` Inox 304** *(shop điện tử)* | Tự ren vào 4 trụ `Ø1.65 mm` cao `8.5 mm` trong `p04a` giữ mạch FLIR Breakout v2.0 | 4 | 2,000 |
| Cần mua | F02 | **Ốc `M2.5 × 12 mm` + Tán `M2.5` Inox 304** *(shop điện tử)* | Giữ Raspberry Pi 5 lên đế `p01` (có hốc giữ tán lục giác `5.2 mm` mặt dưới) | 4 bộ | 4,000 |
| Cần mua | F03 | **Ốc `M4 × 10 mm`** *(hoặc vít tự ren `3.5–4 × 10 mm` tiệm điện nước)* | Vít khóa chống xoay đầu `p08` vào ống nước uPVC `Φ21` (khoan mồi `Ø4 mm` vào vỏ ống PVC) | 1 | 500 |
| Cần mua | F04 | **Ốc `M3 × 16 mm` (hoặc `M3 × 14 mm`) Inox 304** *(shop điện tử / kim khí)* | Đóng nắp sau `p04b` (`3 mm`) vào 4 trụ góc lỗ mù sâu `16.5 mm` của `p04a` (`+3.5 mm` dư đáy) | 4 | 3,000 |
| Cần mua | F05 | **Bulong `M4 × 16 mm` + Tán + Long đền** *(cùng cỡ `F08`, mua gộp chung)* | Bắt 2 tai ngang nắp `p04b` (`3 mm`) vào giá nghiêng `p04c` (`5.5 mm`) | 2 bộ | 2,500 |
| Cần mua | F06 | **Bulong `M4 × 35 mm` (hoặc `M4 × 40 mm`) + Tán + Long đền** *(tiệm kim khí)* | Kẹp đồng trục `p05a` (`2.1`) + yên trên `p05c` (`14.0`) + khe siết `3 mm` + quai dưới `p05b` (`6.0`) ôm chặt ống `Φ21` | 2 bộ | 4,000 |
| Cần mua | F07 | **Vít bắt mặt ổ cắm / Bulong `M4 × 60 mm` + 2 Tán + 2 Long đền** *(tiệm điện nước / kim khí)* | Xuyên giữ 5 tầng đĩa chắn bức xạ Stevenson + 12 ống chêm `p09_m4_spacer_8mm` (tổng dày `49.0 mm < 60 mm`) | 3 bộ | 9,000 |
| Cần mua | F08 | **Bulong `M4 × 16 mm` + Tán + Long đền** *(tiệm kim khí — mua 16–20 bộ dùng luôn cho `F05`)* | 4× góc đế `p01` + 4× mặt bích ống `p03` + 4× tai khối chữ V `p02` bắt vào vỏ hộp IP65 | 12 bộ | 15,000 |
| Cần mua | F09 | **Bulong `M4 × 25 mm` + Tán + Long đền** *(tiệm kim khí)* | 4× xuyên kẹp `p01 + đáy hộp IP65 + giá camera p04c` (`16.2 mm`) + 2× tai siết cổ ống `p03` (`18 mm`) | 6 bộ | 10,000 |
| | | **Cộng ốc vít** | | | **50,000₫** |

> **Tổng chi phí vật tư phụ dân dụng còn lại tại VN** *(Cơ khí + Ốc vít + Dây nối + Thẻ microSD; chưa tính 2 mạch `GY-BME280` & nhựa in 3D)*: **~519,000₫** (~369,000₫ nếu đã có sẵn thẻ nhớ microSD).

---

## D. Chi tiết In 3D Bản Việt Nam (`enclosure/exports/vn/` · ASA · `0.254 mm` · **Sparse Double-Dense**)

### Khay 1 — Kết cấu ASA Xám/Đen (`p01`–`p04`, `p05b`, `p05c`, `p08`)
- **File khay in**: [stratasys_f120_tray1_structural_vn.step](enclosure/exports/vn/stratasys_f120_tray1_structural_vn.step) (`9/9` valid B-Rep, `0` va chạm, **`0` lỗi FDM DFM**)
- **Chi tiết (9 món)**: `p01_rpi5_internal_sled`, `p02_pole_vblock_ziptie`, `p03_boom_wall_flange` (**họng `Ø21.7 mm`** vừa khít ống `Φ21` Bình Minh/Tiền Phong), `p04a_flir_pod_front`, `p04b_flir_pod_rear`, `p04c_camera_tilt_bracket_25deg`, `p05b_tube_clamp_strap` (**lòng `Ø21.3 mm`**), `p05c_shield_tube_saddle` (**lòng `Ø21.3 mm`**), `p08_black_globe_endcap` (**họng `Ø21.8 mm`** + vòm côn `37.9°` `0%` support `SR-30` trong lòng ống + bậc đỡ `GY-BME280`).

### Khay 2 — Chắn bức xạ mặt trời ASA Trắng (`p05a`, `p06`, `p07`, `p09`)
- **File khay in**: [stratasys_f120_tray2_shield_white_vn.step](enclosure/exports/vn/stratasys_f120_tray2_shield_white_vn.step) (`17/17` valid B-Rep, `0` va chạm, **`0` lỗi FDM DFM**, **`0%` support mô hình**)
- **Chi tiết (17 món)**: `p05a_shield_base_plate` (1×, lỗ kẹp `±16.2 mm` khớp `p05b/c` ống `Φ21` + bậc đỡ `GY-BME280`), `p06_shield_mid_plate` (3×), `p07_shield_top_cap` (1×), `p09_m4_spacer_8mm` (12×).
