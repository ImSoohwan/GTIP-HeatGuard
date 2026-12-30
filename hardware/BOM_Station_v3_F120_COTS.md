# Bill of Materials (BOM) — HeatGuard Station v3.2 (Stratasys F120 Lightened + Universal Pole V-Block + FLIR Breakout v2.0)

- **Version**: **v3.2** (Universal Campus Pole V-Block Ø25–250 mm & Square Posts, Official FLIR Breakout v2.0 `250-0577-00` fitment, Stratasys F120 ASA Lightened, **Direct Bare-Wire GPIO — No Mini-HAT PCB**)
- **CAD Source**: [heatguard_station_v3_f120_cots.py](enclosure/heatguard_station_v3_f120_cots.py)
- **Full Assembly STEP**: [heatguard_station_v3_f120_assembly.step](enclosure/exports_v3_f120/heatguard_station_v3_f120_assembly.step) (`131/131` valid B-Rep, `0` design-part collisions verified via `gemcad_check_step`)
- **Machine-Readable CSV**: [BOM_Station_v3_F120_COTS.csv](BOM_Station_v3_F120_COTS.csv)

---

## A. Core Electronics, Sensors & Bare-Wire Wiring (No PCB)

| ID | Part Name | Specification | Qty | Est. (VND) | Notes |
|---|---|---|---:|---:|---|
| E01 | **Raspberry Pi 5 (8GB)** | + Active Cooler + microSD 32/64GB | 1 | *(Core)* | Seated on lightened `p01` inside 200×120×75 IP65 box (`46.5 mm` USB-C clearance) |
| E02 | **USB-C Power Supply 5V/5A** | 27W USB-C PD + cable | 1 | *(Core)* | Passes **uncut** through PG13.5/M20 split gland (`M07`) |
| E03 | **Cáp tròn chống nhiễu 8 lõi (Cat5e/Cat6 FTP)** | OD `5.8–6.2 mm`, dài 1 m | 1 m | 15,000 | Luồn kín qua PG7 cho FLIR VoSPI + I2C + 5V/GND (chống nhiễu SPI 16–20 MHz) |
| E04 | **FLIR Lepton 3.5 + Breakout v2.0** | PN `250-0577-00` (`29.5×29.0 mm`, lỗ `25.5×16.0 mm` Ø2.0, J2 góc vuông) | 1 | *(Core)* | **Cấp nguồn `VIN` từ chân 5V RPi 5** vào J2 Pin 2 (không dùng 3.3V để tránh sụt áp FFC 650 mA!); khoang `p04a` chừa `+25 mm` bên phía J2 cho giắc Dupont |
| E05 | **AM2302 / DHT22 Sensor** | Digital Air Temp + RH sensor | 2 | *(Core)* | 1× trong chụp che nắng (`p05a`), 1× hở tự do đúng tâm bóng đen (`p08`) |
| E06 | **Smartphone (RGB Camera)** | Landscape ~158 × 74 × 8.5 mm | 1 | *(Existing)* | Đồng trục góc cố định 25° với tâm quang học FLIR `U1` (`X = 0`) trên `p04c` |
| E07 | **Bộ nối dây trần** | Dupont F-F 40 sợi (30 cm) + 2× trở 4.7 kΩ + 2× Wago 221-415 + tụ 47 µF/16V (gắn tại FLIR `VIN`) + 1 m dây 3 lõi 24AWG + ống co nhiệt | 1 bộ | 45,000 | Trở 4.7 kΩ kéo lên DATA AM2302 (nếu dùng cảm biến 4 chân trần); hàn + bọc co nhiệt đầu cảm biến ngoài trời |

---

## B. Off-the-Shelf Mechanical Hardware (COTS)

| ID | Part Name | Specification | Qty | Est. Unit (VND) | Est. Subtotal (VND) |
|---|---|---|---:|---:|---:|
| M01 | **Hộp nối điện nhựa ABS/PC IP65** | **`200 × 120 × 75 mm`** ngoài, nắp đục trắng/xám có ron | 1 | 105,000 | 105,000 |
| M02 | **Dây thít nhựa bản to 7.6–9 mm (dài 400–500 mm) + Đệm cao su EPDM 2–3 mm** | Bịch 20–50 sợi (dùng 4 sợi/lần lắp, nối tiếp cho cột đèn to Ø200+ mm) + 2 dải cao su dán mặt V `p02` chống trượt *(tùy chọn thay bằng dây khóa cam 20 mm hoặc cổ dê inox 12.7 mm cùng khe)* | 1 bộ | 35,000 | 35,000 |
| M03 | **Ống nhựa PVC phi 21 mm (TCVN 8491)** | OD 21.0–21.3 mm, ID ~17 mm (cắt đoạn dài 177 mm) | 1 m | 15,000 | 15,000 |
| M04 | **Đầu kẹp điện thoại 2 lỗ ren 1/4"-20** | Có lỗ ren đồng 1/4"-20 ở mặt lưng & đáy | 1 | 20,000 | 20,000 |
| M05 | **Ốc máy ảnh 1/4"-20 × 12 mm** | Vòng D hoặc lục giác (bắt lưng kẹp ĐT vào `p04c`) | 1 | 8,000 | 8,000 |
| M06 | **Ốc siết cáp chống nước PG7 (IP68)** | Nylon PA66 cho cáp tròn `3.5–6.5 mm` (1× mặt hông `+X` vỏ FLIR `p04a` thẳng hàng header J2 + 1× đáy hộp IP65) | 2 | 4,000 | 8,000 |
| M07 | **Ốc siết cáp xẻ rãnh PG13.5 / M20** *(hoặc đầu nối USB-C IP67)* | Luồn lọt nguyên đầu phích USB-C `~12 mm` không cần cắt dây | 1 | 25,000 | 25,000 |
| M08 | **Bóng bàn Ø40 mm** | Nhựa ABS phổ thông (**khoét lỗ đáy Ø18–20 mm**) | 1 hộp | 15,000 | 15,000 |
| M09 | **Sơn xịt đen mờ (Matte Black)** | Sơn phủ quả cầu đen (không dùng đen bóng) | 1 chai | 35,000 | 35,000 |
| M10 | **Keo silicone trung tính RTV + Dây dù bảo hiểm chống rơi** | Bịt kín các lỗ khoan hộp IP65 & đầu ống PVC; dây bảo hiểm móc cột khi test trên cao | 1 bộ | 35,000 | 35,000 |
| | **Tổng phụ COTS Cơ khí & Chống nước** | | | | **301,000₫** |

---

## C. Stainless Steel 304 Fasteners (Bu lông – Ốc vít Inox 304 — Đã kiểm Stack-up v3.2)

| ID | Size & Type | Stack-up & Where Used | Qty | Est. Subtotal (VND) |
|---|---|---|---:|---:|
| F01 | **M2 × 8 mm** (vít tự taro vào lỗ Ø1.65 mm) | Bắt FLIR Lepton Breakout v2.0 (`25.5×16.0 mm`) vào trụ `8.5 mm` của `p04a` | 4 | 2,000 |
| F02 | **M2.5 × 12 mm + tán M2.5** | Bắt RPi 5 vào `p01` (hốc gài tán 5.2 mm AF, tổng dày 10.8 mm) | 4 bộ | 4,000 |
| F03 | **M3 × 8 mm** (vít khóa) | Chốt `p08` vào ống PVC Ø21 mm (khoan mồi Ø3.5 mm trên ống) | 1 | 500 |
| F04 | **M3 × 16 mm** (vít tự taro lỗ Ø2.55 mm) | Ghép nắp `p04b` (3 mm) vào 4 lỗ mù 13 mm của `p04a` | 4 | 3,200 |
| F05 | **M3 × 16 mm + tán + long đền** | Bắt 2 tai `p04b` (3 mm) lên `p04c` (5.5 mm) (tổng dày 11.5 mm) | 2 bộ | 2,000 |
| F06 | **M3 × 40 mm + tán + long đền** | Xuyên đồng trục `p05a` (2.1) + `p05c` (14.0) + khe siết 3 mm + `p05b` (6.0) (hoặc M3×35 mm) | 2 bộ | 4,000 |
| F07 | **Ty ren / Vít M3 × 60 mm + 2 tán + 2 long đền** | Ghép 5 đĩa chụp che nắng Stevenson + 12 ống đệm (tổng 49.0 mm) | 3 bộ | 18,000 |
| F08 | **M4 × 16 mm + tán + long đền** | 4× góc `p01` vào đáy hộp + 4× bích `p03` vào hông hộp + 4× tai `p02` (8.5 mm) vào lưng hộp (3.5 mm) | 12 bộ | 18,000 |
| F09 | **M4 × 25 mm + tán + long đền** | 4× xuyên `p01`+đáy hộp+`p04c` (16.2 mm) + 2× siết cổ `p03` (18 mm) | 6 bộ | 12,000 |
| | **Tổng phụ Ốc vít Inox 304** | *(Đã bỏ M4×40 DIN 912 nhờ tai `p02` mỏng 8.5 mm!)* | | **63,700₫** |

> **Tổng ước tính toàn bộ COTS Cơ khí + Ốc vít + Dây chống nhiễu/nối trần (chưa gồm RPi 5 / FLIR / AM2302 / nhựa in)**: **~424,700₫** (301k cơ khí + 63.7k ốc vít + 60k cáp Cat5e/Dupont/Wago/tụ/trở).

---

## D. 3D-Printed Parts (Stratasys F120 — ASA, `0.254 mm` Layer, **Sparse Double-Dense**)

### Tray 1 — Structural ASA (Đen / Xám) · `236.2 × 236.6 × 71.0 mm` · `234.5 cm³` (~251 g)
- **So với v3.1:** Thể tích giảm **-32.3%** (`346.3 → 234.5 cm³`), chiều cao khay giảm **-42.0%** (`122.3 → 71.0 mm` nhờ xoay `p04c` úp mặt sống lưng phẳng tự đỡ 25°!), **`0` lỗi DFM (`0` overhang > 45°, `0` sliver, `0` thin-wall)**!
- GrabCAD Print Tray STEP: [stratasys_f120_tray1_structural.step](enclosure/exports_v3_f120/stratasys_f120_tray1_structural.step) (`9/9` valid B-Rep, `0` collisions)
- Parts (9 pcs): `p01_rpi5_internal_sled` (`31.4 cm³`), `p02_pole_vblock_ziptie` (`67.0 cm³`), `p03_boom_wall_flange` (`20.6 cm³`), `p04a_flir_pod_front` (`22.1 cm³`), `p04b_flir_pod_rear` (`9.5 cm³`), `p04c_camera_tilt_bracket_25deg` (`45.5 cm³`), `p05b_tube_clamp_strap` (`5.1 cm³`), `p05c_shield_tube_saddle` (`8.8 cm³`), `p08_black_globe_endcap` (`24.6 cm³`).

### Tray 2 — Solar-Reflective ASA (Trắng / Ivory) · `242.4 × 173.2 × 11.1 mm` · `47.3 cm³` (~51 g)
- **So với v3.1:** Thể tích giảm **-20.2%** (`59.3 → 47.3 cm³`), **`0% support`**!
- GrabCAD Print Tray STEP: [stratasys_f120_tray2_shield_white.step](enclosure/exports_v3_f120/stratasys_f120_tray2_shield_white.step) (`17/17` valid B-Rep, `0` collisions, `0` DFM errors)
- Parts (17 pcs): `p05a_shield_base_plate` (1), `p06_shield_mid_plate` (3), `p07_shield_top_cap` (1), `p09_m3_spacer_8mm` (12).
