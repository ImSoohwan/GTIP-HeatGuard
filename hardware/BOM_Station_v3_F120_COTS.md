# Bill of Materials (BOM) — HeatGuard Station v3.1 (Stratasys F120 + Max-COTS)

- **Version**: **v3.1** (Pole-Mount Ø48 mm, Max-COTS, Stratasys F120 ASA, **Direct Bare-Wire GPIO — No Mini-HAT PCB**)
- **CAD Source**: [heatguard_station_v3_f120_cots.py](enclosure/heatguard_station_v3_f120_cots.py)
- **Full Assembly STEP**: [heatguard_station_v3_f120_assembly.step](enclosure/exports_v3_f120/heatguard_station_v3_f120_assembly.step) (`0` design-part collisions verified via `gemcad_check_step`)
- **Machine-Readable CSV**: [BOM_Station_v3_F120_COTS.csv](BOM_Station_v3_F120_COTS.csv)

---

## A. Core Electronics, Sensors & Bare-Wire Wiring (No PCB)

| ID | Part Name | Specification | Qty | Est. (VND) | Notes |
|---|---|---|---:|---:|---|
| E01 | **Raspberry Pi 5 (8GB)** | + Active Cooler + microSD 32/64GB | 1 | *(Core)* | Seated on `p01` inside 200×120×75 IP65 box (`46.5 mm` USB-C clearance) |
| E02 | **USB-C Power Supply 5V/5A** | 27W USB-C PD + cable | 1 | *(Core)* | Passes **uncut** through PG13.5/M20 split gland (`M07`) |
| E03 | **Cáp tròn chống nhiễu 8 lõi (Cat5e/Cat6 FTP)** | OD `5.8–6.2 mm`, dài 1 m | 1 m | 15,000 | Luồn kín qua PG7 cho FLIR VoSPI + I2C + 5V/GND (chống nhiễu SPI 16–20 MHz) |
| E04 | **FLIR Lepton 3.5 + Breakout v2.0** | LWIR 160×120 radiometric thermal camera | 1 | *(Core)* | **Cấp nguồn `VIN` từ chân 5V RPi 5** (không dùng 3.3V để tránh sụt áp FFC 650 mA!) |
| E05 | **AM2302 / DHT22 Sensor** | Digital Air Temp + RH sensor | 2 | *(Core)* | 1× trong chụp che nắng (`p05a`), 1× hở tự do đúng tâm bóng đen (`p08`) |
| E06 | **Smartphone (RGB Camera)** | Landscape ~158 × 74 × 8.5 mm | 1 | *(Existing)* | Đồng trục góc cố định 25° với FLIR trên `p04c` |
| E07 | **Bộ nối dây trần** | Dupont F-F 40 sợi (30 cm) + 2× trở 4.7 kΩ + 2× Wago 221-415 + tụ 47 µF/16V (gắn tại FLIR `VIN`) + 1 m dây 3 lõi 24AWG + ống co nhiệt | 1 bộ | 45,000 | Trở 4.7 kΩ kéo lên DATA AM2302 (nếu dùng cảm biến 4 chân trần); hàn + bọc co nhiệt đầu cảm biến ngoài trời |

---

## B. Off-the-Shelf Mechanical Hardware (COTS)

| ID | Part Name | Specification | Qty | Est. Unit (VND) | Est. Subtotal (VND) |
|---|---|---|---:|---:|---:|
| M01 | **Hộp nối điện nhựa ABS/PC IP65** | **`200 × 120 × 75 mm`** ngoài, nắp đục trắng/xám có ron | 1 | 105,000 | 105,000 |
| M02 | **U-Bolt Inox 304 (Ø48 mm / DN40)** | Ren M6, tâm chân 56 mm (kèm 2 tán + 2 long đền/bộ) | 2 | 20,000 | 40,000 |
| M03 | **Ống nhựa PVC phi 21 mm (TCVN 8491)** | OD 21.0–21.3 mm, ID ~17 mm (cắt đoạn dài 177 mm) | 1 m | 15,000 | 15,000 |
| M04 | **Đầu kẹp điện thoại 2 lỗ ren 1/4"-20** | Có lỗ ren đồng 1/4"-20 ở mặt lưng & đáy | 1 | 20,000 | 20,000 |
| M05 | **Ốc máy ảnh 1/4"-20 × 12 mm** | Vòng D hoặc lục giác (bắt lưng kẹp ĐT vào `p04c`) | 1 | 8,000 | 8,000 |
| M06 | **Ốc siết cáp chống nước PG7 (IP68)** | Nylon PA66 cho cáp tròn `3.5–6.5 mm` (1× đáy vỏ FLIR `p04a` chống nước chảy ngược + 1× đáy hộp) | 2 | 4,000 | 8,000 |
| M07 | **Ốc siết cáp xẻ rãnh PG13.5 / M20** *(hoặc đầu nối USB-C IP67)* | Luồn lọt nguyên đầu phích USB-C `~12 mm` không cần cắt dây | 1 | 25,000 | 25,000 |
| M08 | **Bóng bàn Ø40 mm** | Nhựa ABS phổ thông (**khoét lỗ đáy Ø18–20 mm**) | 1 hộp | 15,000 | 15,000 |
| M09 | **Sơn xịt đen mờ (Matte Black)** | Sơn phủ quả cầu đen (không dùng đen bóng) | 1 chai | 35,000 | 35,000 |
| M10 | **Keo silicone trung tính RTV + Dây rút UV + Dây đeo bảo hiểm ĐT** | Bịt kín các lỗ khoan hộp IP65 & đầu ống PVC; chống rơi điện thoại | 1 bộ | 35,000 | 35,000 |
| | **Tổng phụ COTS Cơ khí & Chống nước** | | | | **306,000₫** |

---

## C. Stainless Steel 304 Fasteners (Bu lông – Ốc vít Inox 304 — Đã kiểm Stack-up)

| ID | Size & Type | Stack-up & Where Used | Qty | Est. Subtotal (VND) |
|---|---|---|---:|---:|
| F01 | **M2 × 8 mm** (vít tự taro vào lỗ Ø1.65 mm) | Bắt FLIR Lepton Breakout v2.0 vào `p04a` (ăn ren 6.4 mm) | 4 | 2,000 |
| F02 | **M2.5 × 12 mm + tán M2.5** | Bắt RPi 5 vào `p01` (hốc gài tán 5.2 mm AF, tổng dày 11.1 mm) | 4 bộ | 4,000 |
| F03 | **M3 × 8 mm** (vít khóa) | Chốt `p08` vào ống PVC Ø21 mm (khoan mồi Ø3.5 mm trên ống) | 1 | 500 |
| F04 | **M3 × 16 mm** (vít tự taro lỗ Ø2.55 mm) | Ghép nắp `p04b` (4 mm) vào lỗ mù 14 mm của `p04a` (dư đáy 2 mm) | 4 | 3,200 |
| F05 | **M3 × 16 mm + tán + long đền** | Bắt 2 tai `p04b` (4 mm) lên `p04c` (6 mm) (tổng dày 12.9 mm) | 2 bộ | 2,000 |
| F06 | **M3 × 40 mm + tán + long đền** | Xuyên đồng trục `p05a` + `p05c` + khe siết 3 mm + `p05b` (tổng 36.5 mm) | 2 bộ | 4,000 |
| F07 | **Ty ren / Vít M3 × 60 mm + 2 tán + 2 long đền** | Ghép 5 đĩa chụp che nắng Stevenson + 12 ống đệm (tổng 51.6 mm) | 3 bộ | 18,000 |
| F08 | **M4 × 16 mm + tán + long đền** | 4× góc `p01` vào đáy hộp + 4× bích `p03` vào hông hộp (11.5–13.5 mm) | 8 bộ | 12,000 |
| F09 | **M4 × 25 mm + tán + long đền** | 4× xuyên `p01`+đáy hộp+`p04c` (17.5 mm) + 2× siết cổ `p03` (19 mm) | 6 bộ | 12,000 |
| F10 | **M4 × 40 mm DIN 912 lục giác chìm + tán + long đền** | Bắt 4 lỗ hạ bậc Ø8.4 mm của `p02` (28.5 mm) vào lưng hộp (3.5 mm) = 36 mm | 4 bộ | 10,000 |
| | **Tổng phụ Ốc vít Inox 304** | | | **67,700₫** |

> **Tổng ước tính toàn bộ COTS Cơ khí + Ốc vít + Dây chống nhiễu/nối trần (chưa gồm RPi 5 / FLIR / AM2302 / nhựa in)**: **~433,700₫** (306k cơ khí + 67.7k ốc vít + 60k cáp Cat5e/Dupont/Wago/tụ/trở).

---

## D. 3D-Printed Parts (Stratasys F120 — ASA, `0.254 mm` Layer)

### Tray 1 — Structural ASA (Đen / Xám) · `205.5 × 239.3 × 122.3 mm` · `346.3 cm³` (~365 g)
- GrabCAD Print Tray STEP: [stratasys_f120_tray1_structural.step](enclosure/exports_v3_f120/stratasys_f120_tray1_structural.step) (`9/9` valid B-Rep, `0` collisions, `0` DFM errors)
- Parts (9 pcs): `p01_rpi5_internal_sled` (1), `p02_pole_ubolt_adapter` (1), `p03_boom_wall_flange` (1), `p04a_flir_pod_front` (1), `p04b_flir_pod_rear` (1), `p04c_camera_tilt_bracket_25deg` (1), `p05b_tube_clamp_strap` (1), `p05c_shield_tube_saddle` (1), `p08_black_globe_endcap` (1).

### Tray 2 — Solar-Reflective ASA (Trắng / Ivory) · `245.2 × 173.6 × 12.6 mm` · `59.3 cm³` (~63 g)
- GrabCAD Print Tray STEP: [stratasys_f120_tray2_shield_white.step](enclosure/exports_v3_f120/stratasys_f120_tray2_shield_white.step) (`17/17` valid B-Rep, `0` collisions, `0` DFM errors, **0% support**)
- Parts (17 pcs): `p05a_shield_base_plate` (1), `p06_shield_mid_plate` (3), `p07_shield_top_cap` (1), `p09_m3_spacer_8mm` (12).
