#set page(
  width: 254mm,
  height: 142.875mm,
  margin: (x: 16mm, top: 11mm, bottom: 9mm),
  fill: white,
)

#set text(
  font: ("Noto Sans CJK KR", "SF Pro Text"),
  lang: "ko",
  size: 9.8pt,
  fill: rgb("#111111"),
)

#let ink = rgb("#111111")
#let muted = rgb("#52525B")
#let faint = rgb("#A1A1AA")
#let rule_col = rgb("#E4E4E7")
#let accent = rgb("#1D4ED8")

#let slide_title(title) = {
  text(size: 18.5pt, weight: "bold", fill: ink, title)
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
      #set par(leading: 0.44em)
      #text(size: 8.2pt, weight: "bold", fill: accent, num + "  ")
      #text(size: 8.5pt, weight: "bold", fill: ink, title)
      #if desc != "" [ \ #text(size: 7.3pt, fill: muted, desc) ]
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
    #text(size: 27pt, weight: "bold", fill: ink)[
      하드웨어 설계 현황 \
      HeatGuard Station
    ]
    #v(10mm)
    #grid(
      columns: (auto, 1fr),
      row-gutter: 4.5mm,
      column-gutter: 5mm,
      text(size: 9pt, weight: "bold", fill: accent, "01"),
      text(size: 9.5pt, fill: ink)[*CCTV형 폴 마운트 구조:* 본체와 WBGT 센서는 수평(0°)을 유지하고, \ 카메라부만 아래로 25° 독립 틸팅합니다.],
      text(size: 9pt, weight: "bold", fill: accent, "02"),
      text(size: 9.5pt, fill: ink)[*전용 연결 보드:* 개별 배선 대신 전용 커넥터를 적용해 \ 조립이 빠르고 오결선을 방지합니다.],
      text(size: 9pt, weight: "bold", fill: accent, "03"),
      text(size: 9.5pt, fill: ink)[*구조 강도 및 전원 검증:* 기둥에 견고하게 고정되어 \ 흔들림 없이 안정적으로 동작합니다.],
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
#slide_title("사용 부품 목록")
#v(6mm)

#table(
  columns: (68mm, 20mm, 1fr),
  inset: (x: 3.5mm, y: 2.7mm),
  stroke: (x: none, y: 0.5pt + rule_col),
  fill: (x, y) => if y == 0 { rgb("#F8FAFC") } else { white },
  align: (left + horizon, center + horizon, left + horizon),
  text(size: 8.3pt, weight: "bold", fill: muted, "부품 / 구성 요소"),
  text(size: 8.3pt, weight: "bold", fill: muted, "수량"),
  text(size: 8.3pt, weight: "bold", fill: muted, "시스템 내 역할"),

  text(size: 8.8pt, weight: "bold", "Raspberry Pi 5 (8GB)"),
  text(size: 8.8pt, weight: "bold", fill: accent, "1"),
  text(size: 8.8pt, "영상 및 센서 데이터를 처리하고 시스템을 제어하는 메인 보드."),

  text(size: 8.8pt, weight: "bold", "FLIR Lepton 3.5 열화상 카메라"),
  text(size: 8.8pt, weight: "bold", fill: accent, "1"),
  text(size: 8.8pt, "작업자 피부 표면 온도를 비접촉 원격 측정(인터페이스 보드 포함)."),

  text(size: 8.8pt, weight: "bold", "스마트폰"),
  text(size: 8.8pt, weight: "bold", fill: accent, "1"),
  text(size: 8.8pt, "작업자 인식 및 자세 추적을 위한 RGB 카메라로 활용."),

  text(size: 8.8pt, weight: "bold", "AM2302 온습도 센서"),
  text(size: 8.8pt, weight: "bold", fill: accent, "2"),
  text(size: 8.8pt, "1개는 대기 온습도 측정용, 1개는 흑구 내부 온도 측정용."),

  text(size: 8.8pt, weight: "bold", "무광 흑구 (40 mm)"),
  text(size: 8.8pt, weight: "bold", fill: accent, "1"),
  text(size: 8.8pt, "태양 복사열을 흡수하여 흑구 온도(Tg)를 측정."),

  text(size: 8.8pt, weight: "bold", "HeatGuard Mini-HAT 보드"),
  text(size: 8.8pt, weight: "bold", fill: accent, "1"),
  text(size: 8.8pt, "센서, 열화상 카메라, 상태 LED, 안전 종료 버튼을 하나로 통합."),

  text(size: 8.8pt, weight: "bold", "폴 클램프 및 카메라 틸트 브래킷"),
  text(size: 8.8pt, weight: "bold", fill: accent, "1 세트"),
  text(size: 8.8pt, "Ø48 mm 기둥에 본체를 수평 고정하고 카메라부만 25° 하향 조절."),

  text(size: 8.8pt, weight: "bold", "3D 프린팅 외함 및 센서 암"),
  text(size: 8.8pt, weight: "bold", fill: accent, "1 세트"),
  text(size: 8.8pt, "내부 부품 보호, 센서 직사광선 차단 및 본체 발열 분리."),
)
#page_num("2 / 7")

// ============================================================================
// SLIDE 3: ANNOTATED FULL SYSTEM (POLE MOUNT)
// ============================================================================
#pagebreak()
#slide_title("HeatGuard Station 전체 구성 (폴 마운트형)")
#v(3mm)
#box(width: 222mm, height: 102mm)[
  #place(top + left, dx: 29.4mm, image("assets/view1_pole_mount.png", width: 163.2mm, height: 102mm))

  // Left callouts
  #callout(518.9, 262.8, 59mm, 17mm, "left", "01", "풍속 센서", "")
  #callout(603.0, 458.5, 59mm, 37mm, "left", "02", "메인 보호 외함", "수평 유지, 메인 보드 및 연결 보드 수납")
  #callout(624.4, 544.3, 59mm, 56mm, "left", "03", "25° 각도 조절 틸트 브래킷", "카메라부만 아래로 독립 틸팅")
  #callout(680.6, 570.5, 59mm, 74mm, "left", "04", "FLIR Lepton 3.5 열화상 카메라", "스마트폰과 동일 축으로 25° 하향")
  #callout(708.7, 684.3, 59mm, 91mm, "left", "05", "스마트폰 (RGB 카메라)", "하단 클램프 장착, CCTV 하향 시야각")

  // Right callouts
  #callout(788.6, 186.8, 162mm, 17mm, "right", "06", "설치 기둥 및 후면 클램프", "Ø48 mm 폴 고정, CCTV 높이 설치")
  #callout(1190.5, 286.4, 162mm, 37mm, "right", "07", "무광 흑구 (40 mm)", "태양 복사열 흑구 온도(Tg) 측정")
  #callout(1035.2, 390.2, 162mm, 59mm, "right", "08", "5단 복사열 차폐막", "직사광선 차단, 항상 0° 수직 유지")
  #callout(918.0, 462.4, 162mm, 81mm, "right", "09", "16 cm WBGT 센서 암", "본체 발열로부터 센서 열적 분리")
]
#page_num("3 / 7")

// ============================================================================
// SLIDE 4: ANNOTATED INTERNAL & WIRING
// ============================================================================
#pagebreak()
#slide_title("외함 내부 배치 및 배선 경로")
#v(3mm)
#box(width: 222mm, height: 102mm)[
  #place(top + left, dx: 29.4mm, image("assets/view2_internal_wiring.png", width: 163.2mm, height: 102mm))

  // Top & Left callouts
  #callout(139.3, 297.9, 65mm, 12mm, "right", "01", "흑구 온도 센서", "적/주황/흑 배선, 암 내부 매립")
  #callout(451.0, 443.5, 59mm, 82mm, "left", "02", "대기 온습도 센서", "복사열 차폐막 내부에 수납")
  #callout(754.0, 530.8, 122mm, 91mm, "left", "03", "WBGT 센서 배선 다발", "외함 측벽 관통, 외부 노출 없음")

  // Right & Top-right callouts
  #callout(1012.5, 437.2, 134mm, 13mm, "right", "04", "전면 열화상 카메라 모듈", "4개 지지 기둥 고정, 정면 배치")
  #callout(1134.7, 457.6, 162mm, 34mm, "right", "05", "열화상 카메라 8선 하네스", "전용 커넥터 결합, 우측 벽면 정리")
  #callout(997.2, 486.7, 162mm, 53mm, "right", "06", "HeatGuard Mini-HAT 보드", "14 mm 스탠드오프, CPU 쿨러 간섭 회피")
  #callout(1147.1, 608.6, 162mm, 72mm, "right", "07", "Raspberry Pi 5 보드", "외함 하단부에 견고하게 고정")
  #callout(919.7, 713.6, 140mm, 91mm, "right", "08", "후면 USB-C 전원 포트", "뚜껑 개방 없이 외부 직접 전원 공급")
]
#page_num("4 / 7")

// ============================================================================
// SLIDE 5: PCB 2D DRAWING (FRONT & BACK SIDE BY SIDE)
// ============================================================================
#pagebreak()
#slide_title("HeatGuard Mini-HAT 2층 PCB 도면 (65 x 30 mm)")
#v(8mm)

#grid(
  columns: (1fr, 1fr),
  gutter: 10mm,
  align: (left + top, left + top),
  [
    #text(size: 9.8pt, weight: "bold", fill: ink, "상면 (Top)")
    #v(1.5mm)
    #text(size: 8.3pt, fill: muted, "광폭 3.3V 전원 라인, 센서 신호 배선 및 핀 실크스크린 표기.")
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
    #text(size: 9.8pt, weight: "bold", fill: ink, "하면 (Bottom)")
    #v(1.5mm)
    #text(size: 8.3pt, fill: muted, "I2C 통신 라인, 보조 전원 분기 및 노이즈 차단 접지(GND) 면.")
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
// SLIDE 6: ANNOTATED 3D PCB MINI-HAT
// ============================================================================
#pagebreak()
#slide_title("HeatGuard Mini-HAT 3D 보드 모델")
#v(3mm)
#box(width: 222mm, height: 102mm)[
  #place(top + left, dx: 29.4mm, image("assets/view3_mini_hat_pcba.png", width: 163.2mm, height: 102mm))

  // Top & Sides
  #callout(800.0, 380.4, 90mm, 13mm, "right", "01", "RPi 5용 40핀 헤더", "단일 결합 방식, 개별 점퍼선 제거")
  #callout(1185.6, 464.3, 162mm, 32mm, "right", "02", "안전 종료 버튼", "정상 종료 유도, SD 카드 손상 방지")
  #callout(800.0, 497.9, 59mm, 26mm, "left", "03", "상태 표시 LED", "녹색: 정상 / 적색: 고온 경고")
  #callout(609.0, 534.0, 59mm, 45mm, "left", "04", "전원 및 신호 필터 회로", "장시간 가동 시 노이즈 억제")

  // Bottom connectors
  #callout(421.5, 582.6, 59mm, 81mm, "left", "05", "대기 온습도 센서 잭", "역삽입 방지 커넥터 적용")
  #callout(595.6, 582.6, 98mm, 91mm, "left", "06", "흑구 온도 센서 잭", "역삽입 방지 커넥터 적용")
  #callout(789.4, 582.6, 118mm, 91mm, "right", "07", "예비 확장 포트", "추가 센서 연동 대비")
  #callout(1086.1, 582.6, 162mm, 81mm, "right", "08", "열화상 카메라 8핀 잭", "전원 및 통신 신호 단일 커넥터 통합")
]
#page_num("6 / 7")

// ============================================================================
// SLIDE 7: KEY PARAMETERS & PRACTICAL MEANING
// ============================================================================
#pagebreak()
#slide_title("주요 설계 사양 및 실무적 의미")
#v(5mm)

#grid(
  columns: (1fr, 1fr, 1fr),
  gutter: 10mm,
  [
    #text(size: 8.3pt, weight: "medium", fill: muted, "카메라 틸팅 각도")
    #v(1.5pt)
    #text(size: 22pt, weight: "bold", fill: ink)[25° #text(size: 11pt, weight: "regular", fill: muted)[독립 하향]]
    #v(2pt)
    #text(size: 8.3pt, fill: muted)[열화상과 RGB 카메라를 CCTV 각도로 함께 \ 기울이면서 WBGT 센서는 수평(0°)을 유지합니다.]
  ],
  [
    #text(size: 8.3pt, weight: "medium", fill: muted, "센서 암 구조 강도")
    #v(1.5pt)
    #text(size: 22pt, weight: "bold", fill: ink)[> 8 #text(size: 11pt, weight: "regular", fill: muted)[배 안전율]]
    #v(2pt)
    #text(size: 8.3pt, fill: muted)[센서 암 끝단 처짐이 약 1 mm 수준으로 견고해 \ 야외 바람이나 진동에도 흔들리지 않습니다.]
  ],
  [
    #text(size: 8.3pt, weight: "medium", fill: muted, "3.3V 전원 안정성")
    #v(1.5pt)
    #text(size: 22pt, weight: "bold", fill: ink)[< 1% #text(size: 11pt, weight: "regular", fill: muted)[전압 변동]]
    #v(2pt)
    #text(size: 8.3pt, fill: muted)[열화상 카메라 연속 촬영 시에도 전압을 \ 안정적으로 유지해 센서 오작동을 방지합니다.]
  ],
)

#v(5mm)
#table(
  columns: (44mm, 42mm, 1fr),
  inset: (x: 3.5mm, y: 2.3mm),
  stroke: (x: none, y: 0.5pt + rule_col),
  fill: (x, y) => if y == 0 { rgb("#F8FAFC") } else { white },
  align: left + horizon,
  text(size: 8.3pt, weight: "bold", fill: muted, "항목"),
  text(size: 8.3pt, weight: "bold", fill: muted, "설계 사양"),
  text(size: 8.3pt, weight: "bold", fill: muted, "시스템에 미치는 실무적 효과"),

  text(size: 8.8pt, weight: "bold", "열적 이격 거리"),
  text(size: 8.8pt, weight: "bold", fill: accent, "수평 16 cm 이격"),
  text(size: 8.8pt, "온습도 및 흑구 센서를 본체에서 충분히 띄워 메인 보드 발열로 인한 WBGT 오차를 방지합니다."),

  text(size: 8.8pt, weight: "bold", "후면 폴 클램프"),
  text(size: 8.8pt, weight: "bold", fill: accent, "Ø48 mm 이중 클램프"),
  text(size: 8.8pt, "M6 볼트 4개로 기둥에 직접 체결해 삼각대 없이도 야외 풍하중과 진동을 견딥니다."),

  text(size: 8.8pt, weight: "bold", "내부 방열 공간"),
  text(size: 8.8pt, weight: "bold", fill: accent, "보드 14 mm 상승 배치"),
  text(size: 8.8pt, "하단 냉각팬과 완전히 분리되며 상단 뚜껑 아래 약 6 mm의 여유 배선 공간을 확보합니다."),

  text(size: 8.8pt, weight: "bold", "외함 및 틸트부 강도"),
  text(size: 8.8pt, weight: "bold", fill: accent, "2 kg 이상 지지"),
  text(size: 8.8pt, "3 mm 외함 벽면과 M6 볼트 고정 틸트 브래킷으로 열화상 카메라와 스마트폰을 안정 지지합니다."),
)
#page_num("7 / 7")
