#set page(
  width: 254mm,
  height: 142.875mm,
  margin: (x: 16mm, top: 11mm, bottom: 9mm),
  fill: white,
)

#set text(
  font: "SF Pro Text",
  lang: "vi",
  size: 10pt,
  fill: rgb("#111111"),
)

#let ink = rgb("#111111")
#let muted = rgb("#52525B")
#let faint = rgb("#A1A1AA")
#let rule_col = rgb("#E4E4E7")
#let accent = rgb("#1D4ED8")

#let slide_title(title) = {
  text(size: 19pt, weight: "semibold", fill: ink, title)
}

#let page_num(num) = {
  place(
    bottom + right,
    text(size: 8.5pt, fill: faint, num),
  )
}

// Helper for exact 3D-projected typographic callouts inside a 222mm x 102mm stage
// Image (1600x1000) is centered at dx = 29.4mm, size 163.2mm x 102mm (scale = 0.102 mm/px)
#let callout(px, py, lx, ly, side, num, title, desc) = {
  let tx = 29.4mm + px * 0.102mm
  let ty = py * 0.102mm
  let elbow_x = if side == "left" { lx + 4.5mm } else { lx - 4.5mm }

  // Hairline leader with white halo
  place(top + left, line(start: (lx, ly), end: (elbow_x, ly), stroke: 1.8pt + white))
  place(top + left, line(start: (elbow_x, ly), end: (tx, ty), stroke: 1.8pt + white))
  place(top + left, line(start: (lx, ly), end: (elbow_x, ly), stroke: 0.65pt + rgb("#3F3F46")))
  place(top + left, line(start: (elbow_x, ly), end: (tx, ty), stroke: 0.65pt + rgb("#3F3F46")))

  // Minimal target point
  place(
    top + left,
    dx: tx - 1.25mm,
    dy: ty - 1.25mm,
    circle(radius: 1.25mm, fill: white, stroke: 0.95pt + accent),
  )
  place(
    top + left,
    dx: tx - 0.5mm,
    dy: ty - 0.5mm,
    circle(radius: 0.5mm, fill: accent),
  )

  // Clean typographic label
  let box_w = 57mm
  let bx = if side == "left" { lx - box_w - 2.2mm } else { lx + 2.2mm }
  let al = if side == "left" { right } else { left }
  let y_off = if desc == "" { 2.2mm } else { 4.8mm }
  place(
    top + left,
    dx: bx,
    dy: ly - y_off,
    box(width: box_w)[
      #set align(al)
      #set par(leading: 0.42em)
      #text(size: 8.4pt, weight: "semibold", fill: accent, num + "  ")
      #text(size: 8.7pt, weight: "semibold", fill: ink, title)
      #if desc != "" [ \ #text(size: 7.5pt, fill: muted, desc) ]
    ],
  )
}

// ============================================================================
// SLIDE 1: COVER
// ============================================================================
#v(8mm)
#grid(
  columns: (1.08fr, 0.92fr),
  gutter: 12mm,
  align: (left + horizon, center + horizon),
  [
    #text(size: 28.5pt, weight: "bold", fill: ink)[
      Thiết kế Phần cứng \
      HeatGuard Station
    ]
    #v(10mm)
    #grid(
      columns: (auto, 1fr),
      row-gutter: 4.5mm,
      column-gutter: 5mm,
      text(size: 9.2pt, weight: "semibold", fill: accent, "01"),
      text(size: 9.8pt, fill: ink)[*Kết cấu treo cột chuẩn CCTV:* giữ hộp và cụm cảm biến nằm ngang, gập riêng cụm camera hướng xuống 25°. ],
      text(size: 9.2pt, weight: "semibold", fill: accent, "02"),
      text(size: 9.8pt, fill: ink)[*Bo mạch kết nối riêng:* thay dây nối rời bằng jack cắm sẵn, lắp nhanh và chống cắm ngược.],
      text(size: 9.2pt, weight: "semibold", fill: accent, "03"),
      text(size: 9.8pt, fill: ink)[*Kiểm tra độ bền và nguồn điện:* kẹp cột chắc chắn, không rung lắc và vận hành ổn định.],
    )
  ],
  [
    #box(
      width: 100%,
      height: 102mm,
      fill: rgb("#F8FAFC"),
      radius: 4pt,
      inset: 3mm,
      align(center + horizon, image("assets/view1_pole_mount.png", height: 96mm, fit: "contain")),
    )
  ],
)
#page_num("1 / 7")

// ============================================================================
// SLIDE 2: COMPONENT LIST (SUMMARY BOM)
// ============================================================================
#pagebreak()
#slide_title("Danh sách linh kiện sử dụng")
#v(6mm)

#table(
  columns: (68mm, 20mm, 1fr),
  inset: (x: 3.5mm, y: 2.7mm),
  stroke: (x: none, y: 0.5pt + rule_col),
  fill: (x, y) => if y == 0 { rgb("#F8FAFC") } else { white },
  align: (left + horizon, center + horizon, left + horizon),
  text(size: 8.4pt, weight: "semibold", fill: muted, "Linh kiện / Bộ phận"),
  text(size: 8.4pt, weight: "semibold", fill: muted, "Số lượng"),
  text(size: 8.4pt, weight: "semibold", fill: muted, "Vai trò trong hệ thống"),

  text(size: 9pt, weight: "semibold", "Raspberry Pi 5 (8GB)"),
  text(size: 9pt, weight: "semibold", fill: accent, "1"),
  text(size: 9pt, "Máy tính trung tâm xử lý dữ liệu hình ảnh, cảm biến và kết nối hệ thống."),

  text(size: 9pt, weight: "semibold", "Camera nhiệt FLIR Lepton 3.5"),
  text(size: 9pt, weight: "semibold", fill: accent, "1"),
  text(size: 9pt, "Đo nhiệt độ bề mặt da từ xa không tiếp xúc, gắn kèm bo giao tiếp."),

  text(size: 9pt, weight: "semibold", "Điện thoại thông minh"),
  text(size: 9pt, weight: "semibold", fill: accent, "1"),
  text(size: 9pt, "Tận dụng làm camera RGB để nhận diện người và theo dõi tư thế."),

  text(size: 9pt, weight: "semibold", "Cảm biến nhiệt độ, độ ẩm AM2302"),
  text(size: 9pt, weight: "semibold", fill: accent, "2"),
  text(size: 9pt, "Một chiếc đo nhiệt độ và ẩm không khí, một chiếc đặt trong quả cầu đen."),

  text(size: 9pt, weight: "semibold", "Quả cầu đen mờ 40 mm"),
  text(size: 9pt, weight: "semibold", fill: accent, "1"),
  text(size: 9pt, "Hấp thụ nhiệt bức xạ mặt trời để đo nhiệt độ cầu đen (Tg)."),

  text(size: 9pt, weight: "semibold", "Bo mạch HeatGuard Mini-HAT"),
  text(size: 9pt, weight: "semibold", fill: accent, "1"),
  text(size: 9pt, "Gom toàn bộ kết nối cảm biến, camera nhiệt, đèn báo và nút tắt máy."),

  text(size: 9pt, weight: "semibold", "Ngàm kẹp cột và khớp gập camera"),
  text(size: 9pt, weight: "semibold", fill: accent, "1 bộ"),
  text(size: 9pt, "Kẹp chặt hộp máy lên cột trụ Ø48 mm và gập riêng cụm camera hướng xuống 25°."),

  text(size: 9pt, weight: "semibold", "Bộ vỏ bảo vệ và thanh cần in 3D"),
  text(size: 9pt, weight: "semibold", fill: accent, "1 bộ"),
  text(size: 9pt, "Bảo vệ linh kiện, che nắng cho cảm biến và tách nhiệt khỏi thân hộp."),
)
#page_num("2 / 7")

// ============================================================================
// SLIDE 2: ANNOTATED FULL SYSTEM
// ============================================================================
#pagebreak()
#slide_title("Cấu tạo tổng thể HeatGuard Station (bản treo cột)")
#v(3mm)
#box(width: 222mm, height: 102mm)[
  #place(top + left, dx: 29.4mm, image("assets/view1_pole_mount.png", width: 163.2mm, height: 102mm))

  // Left callouts
  #callout(518.9, 262.8, 59mm, 17mm, "left", "01", "Cảm biến gió", "")
  #callout(603.0, 458.5, 59mm, 37mm, "left", "02", "Hộp bảo vệ trung tâm", "Giữ nằm ngang, chứa máy tính và mạch")
  #callout(624.4, 544.3, 59mm, 56mm, "left", "03", "Khớp gập chỉnh góc 25°", "Gập riêng cụm camera hướng xuống")
  #callout(680.6, 570.5, 59mm, 74mm, "left", "04", "Camera nhiệt FLIR Lepton 3.5", "Nghiêng 25° đồng trục với điện thoại")
  #callout(708.7, 684.3, 59mm, 91mm, "left", "05", "Điện thoại (Camera RGB)", "Gắn kẹp dưới khớp, góc chiếu CCTV")

  // Right callouts
  #callout(788.6, 186.8, 162mm, 17mm, "right", "06", "Cột treo và ngàm kẹp sau", "Ôm trụ Ø48 mm, lắp cao theo chuẩn CCTV")
  #callout(1190.5, 286.4, 162mm, 37mm, "right", "07", "Quả cầu đen mờ 40 mm", "Đo nhiệt độ bức xạ mặt trời (Tg)")
  #callout(1035.2, 390.2, 162mm, 59mm, "right", "08", "Lồng chắn bức xạ 5 tầng", "Che nắng, luôn giữ thẳng đứng 0°")
  #callout(918.0, 462.4, 162mm, 81mm, "right", "09", "Thanh cần WBGT dài 16 cm", "Tách cảm biến xa hơi nóng từ thân hộp")
]
#page_num("3 / 7")

// ============================================================================
// SLIDE 3: ANNOTATED INTERNAL & WIRING
// ============================================================================
#pagebreak()
#slide_title("Nội thất hộp máy và đường đi dây kết nối")
#v(3mm)
#box(width: 222mm, height: 102mm)[
  #place(top + left, dx: 29.4mm, image("assets/view2_internal_wiring.png", width: 163.2mm, height: 102mm))

  // Top & Left callouts
  #callout(139.3, 297.9, 65mm, 12mm, "right", "01", "Cảm biến nhiệt cầu đen", "Dây đỏ, cam, đen đi ngầm trong cần")
  #callout(451.0, 443.5, 59mm, 82mm, "left", "02", "Cảm biến nhiệt và ẩm khí", "Đặt gọn bên trong lồng chắn bức xạ")
  #callout(754.0, 530.8, 122mm, 91mm, "left", "03", "Bó dây cảm biến WBGT", "Luồn qua lỗ vách hộp, không lộ dây")

  // Right & Top-right callouts
  #callout(1012.5, 437.2, 134mm, 13mm, "right", "04", "Cụm camera nhiệt mặt trước", "Cố định trên 4 trụ đỡ, hướng ra ngoài")
  #callout(1134.7, 457.6, 162mm, 34mm, "right", "05", "Bó 8 dây camera nhiệt", "Cắm sẵn đầu nối, ôm gọn sát mép phải")
  #callout(997.2, 486.7, 162mm, 53mm, "right", "06", "Bo mạch kết nối HeatGuard", "Nâng cao 14 mm, né hoàn toàn quạt CPU")
  #callout(1147.1, 608.6, 162mm, 72mm, "right", "07", "Máy tính Raspberry Pi 5", "Cố định chắc chắn ở tầng dưới của hộp")
  #callout(919.7, 713.6, 140mm, 91mm, "right", "08", "Cổng nguồn USB-C mặt sau", "Cấp nguồn trực tiếp không cần mở nắp")
]
#page_num("4 / 7")

// ============================================================================
// SLIDE 4: PCB 2D DRAWING (FRONT & BACK SIDE BY SIDE)
// ============================================================================
#pagebreak()
#slide_title("Bản vẽ mạch in 2 lớp HeatGuard Mini-HAT (65 x 30 mm)")
#v(8mm)

#grid(
  columns: (1fr, 1fr),
  gutter: 10mm,
  align: (left + top, left + top),
  [
    #text(size: 10pt, weight: "semibold", fill: ink, "Mặt trên")
    #v(1.5mm)
    #text(size: 8.5pt, fill: muted, "Đường nguồn 3.3V bản rộng, dây tín hiệu cảm biến và ký hiệu chân cắm.")
    #v(4mm)
    #box(
      width: 100%,
      height: 66mm,
      fill: rgb("#F8FAFC"),
      radius: 4pt,
      inset: 5mm,
      align(center + horizon, image("assets/pcb_2d_front.svg", width: 96mm, fit: "contain")),
    )
  ],
  [
    #text(size: 10pt, weight: "semibold", fill: ink, "Mặt dưới")
    #v(1.5mm)
    #text(size: 8.5pt, fill: muted, "Đường truyền I2C, nhánh nguồn phụ và lớp phủ đất chống nhiễu.")
    #v(4mm)
    #box(
      width: 100%,
      height: 66mm,
      fill: rgb("#F8FAFC"),
      radius: 4pt,
      inset: 5mm,
      align(center + horizon, image("assets/pcb_2d_back.svg", width: 96mm, fit: "contain")),
    )
  ],
)
#page_num("5 / 7")

// ============================================================================
// SLIDE 5: ANNOTATED 3D PCB MINI-HAT
// ============================================================================
#pagebreak()
#slide_title("Mô hình 3D bo mạch HeatGuard Mini-HAT")
#v(3mm)
#box(width: 222mm, height: 102mm)[
  #place(top + left, dx: 29.4mm, image("assets/view3_mini_hat_pcba.png", width: 163.2mm, height: 102mm))

  // Top & Sides
  #callout(800.0, 380.4, 90mm, 13mm, "right", "01", "Hàng chân 40 pin xuống RPi 5", "Cắm trực tiếp một thao tác, không nối dây rời")
  #callout(1185.6, 464.3, 162mm, 32mm, "right", "02", "Nút tắt máy an toàn", "Tắt hệ thống đúng quy trình, tránh hỏng thẻ nhớ")
  #callout(800.0, 497.9, 59mm, 26mm, "left", "03", "Đèn LED báo trạng thái", "Xanh: bình thường. Đỏ: cảnh báo nhiệt cao")
  #callout(609.0, 534.0, 59mm, 45mm, "left", "04", "Mạch lọc nguồn và tín hiệu", "Giữ tín hiệu sạch, tránh nhiễu khi chạy lâu")

  // Bottom connectors
  #callout(421.5, 582.6, 59mm, 81mm, "left", "05", "Jack cảm biến không khí", "Đầu cắm định hướng chống cắm ngược")
  #callout(595.6, 582.6, 98mm, 91mm, "left", "06", "Jack cảm biến cầu đen", "Đầu cắm định hướng chống cắm ngược")
  #callout(789.4, 582.6, 118mm, 91mm, "right", "07", "Cổng mở rộng dự phòng", "Sẵn sàng gắn thêm cảm biến khi cần")
  #callout(1086.1, 582.6, 162mm, 81mm, "right", "08", "Jack 8 chân cho Camera nhiệt", "Gom trọn nguồn và tín hiệu vào 1 đầu cắm")
]
#page_num("6 / 7")

// ============================================================================
// SLIDE 5: KEY PARAMETERS & PRACTICAL MEANING
// ============================================================================
#pagebreak()
#slide_title("Thông số thiết kế chính và ý nghĩa thực tế")
#v(5mm)

#grid(
  columns: (1fr, 1fr, 1fr),
  gutter: 10mm,
  [
    #text(size: 8.5pt, weight: "medium", fill: muted, "Góc chiếu cụm Camera")
    #v(1.5pt)
    #text(size: 23pt, weight: "bold", fill: ink)[25° #text(size: 11.5pt, weight: "regular", fill: muted)[gập độc lập]]
    #v(2pt)
    #text(size: 8.5pt, fill: muted)[Cả camera nhiệt và RGB cùng nghiêng xuống theo góc CCTV, trong khi cụm đo WBGT giữ ngang 0°.]
  ],
  [
    #text(size: 8.5pt, weight: "medium", fill: muted, "Khả năng chịu lực thanh cần")
    #v(1.5pt)
    #text(size: 23pt, weight: "bold", fill: ink)[> 8 #text(size: 11.5pt, weight: "regular", fill: muted)[lần tải thực]]
    #v(2pt)
    #text(size: 8.5pt, fill: muted)[Thanh cần đỡ cảm biến cứng cáp, độ võng đầu cần chỉ khoảng 1 mm, không rung hay gãy.]
  ],
  [
    #text(size: 8.5pt, weight: "medium", fill: muted, "Độ ổn định nguồn 3.3V")
    #v(1.5pt)
    #text(size: 23pt, weight: "bold", fill: ink)[< 1% #text(size: 11.5pt, weight: "regular", fill: muted)[dao động]]
    #v(2pt)
    #text(size: 8.5pt, fill: muted)[Điện áp giữ ổn định khi camera nhiệt chụp liên tục, giúp cảm biến không bị nhiễu hoặc treo.]
  ],
)

#v(5mm)
#table(
  columns: (46mm, 42mm, 1fr),
  inset: (x: 3.5mm, y: 2.3mm),
  stroke: (x: none, y: 0.5pt + rule_col),
  fill: (x, y) => if y == 0 { rgb("#F8FAFC") } else { white },
  align: left + horizon,
  text(size: 8.5pt, weight: "semibold", fill: muted, "Hạng mục"),
  text(size: 8.5pt, weight: "semibold", fill: muted, "Thông số thiết kế"),
  text(size: 8.5pt, weight: "semibold", fill: muted, "Ý nghĩa thực tế đối với hệ thống"),

  text(size: 9pt, weight: "semibold", "Khoảng cách tách nhiệt"),
  text(size: 9pt, weight: "semibold", fill: accent, "Lệch ngang 16 cm"),
  text(size: 9pt, "Đặt 2 cảm biến nhiệt cách xa thân hộp, tránh hơi nóng từ máy tính làm sai lệch chỉ số WBGT."),

  text(size: 9pt, weight: "semibold", "Ngàm treo cột sau"),
  text(size: 9pt, weight: "semibold", fill: accent, "2 vòng kẹp Ø48 mm"),
  text(size: 9pt, "Ôm trực tiếp cột trụ bằng 4 bu-lông M6, chịu rung gió ngoài trời mà không cần chân máy."),

  text(size: 9pt, weight: "semibold", "Khoảng hở tản nhiệt"),
  text(size: 9pt, weight: "semibold", fill: accent, "Nâng bo mạch 14 mm"),
  text(size: 9pt, "Né hoàn toàn quạt làm mát bên dưới, đồng thời còn dư khoảng 6 mm dưới nắp hộp để đi dây."),

  text(size: 9pt, weight: "semibold", "Độ bền vỏ và khớp gập"),
  text(size: 9pt, weight: "semibold", fill: accent, "Chịu lực trên 2 kg"),
  text(size: 9pt, "Thành hộp dày 3 mm kết hợp khớp chữ U siết ốc M6 giữ chắc cả camera nhiệt lẫn điện thoại."),
)
#page_num("7 / 7")
