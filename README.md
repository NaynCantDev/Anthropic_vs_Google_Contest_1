# MOMENTUM — *A Ball Physics Odyssey*

> Bài dự thi **Anthropic vs Google — Contest #1** · nhánh `CLAUDE`
> Đề bài: *"Làm 1 tựa game về sự giả lập của 1 quả bóng hay nhất có thể"* — viết bằng **Python + pygame**.

![Title](docs/screenshots/title.png)

**MOMENTUM** là game giải đố vật lý về một quả bóng. Bạn kéo – nhắm – thả để phóng bóng,
thêm xoáy, và **đổi chất liệu ngay giữa không trung** (cao su, thép, bóng hơi, gel) để đưa bóng vào
cổng đích với ít cú đánh nhất. Mọi thứ — đồ hoạ, âm thanh, nhạc nền — đều được **tạo thủ tục
bằng code**, không có một file asset nào.

| | |
|---|---|
| ![Nhắm bắn với quỹ đạo dự đoán](docs/screenshots/aim.png) | ![Glacier Run](docs/screenshots/glacier.png) |
| ![Dune Sea](docs/screenshots/dunes.png) | ![Neon Core — Pinball Wizard](docs/screenshots/neon.png) |
| ![Physics Lab](docs/screenshots/lab.png) | ![How to play](docs/screenshots/howto.png) |

---

## Cài đặt & chạy

```bash
pip install -r requirements.txt      # pygame + numpy
python main.py                       # dùng `python`, không dùng `py` (launcher `py` có thể chọn Python khác)
```

* Python 3.8+ · pygame 2.1+ hoặc `pygame-ce` · numpy. Đã kiểm thử trên Python 3.12 + pygame 2.6 và Python 3.14 + pygame-ce 2.5 (`requirements.txt` tự chọn `pygame-ce` cho Python ≥ 3.14).
* Tuỳ chọn: `python main.py --lab` (vào thẳng Physics Lab) · `python main.py --level=3-2`.
* Lần chạy đầu tiên nhạc nền được tổng hợp ở luồng nền rồi lưu cache tại `~/.momentum_ball/`.
* Giám khảo muốn xem nhanh mọi màn: **Settings → Unlock all levels**.

## Điều khiển

| Phím | Tác dụng |
|---|---|
| **Kéo chuột** (bất kỳ đâu) | Kéo lùi như ná cao su, thả để phóng. Có quỹ đạo dự đoán chạy bằng chính engine vật lý |
| **Lăn chuột / Q · E** | Thêm xoáy xuôi (topspin) / xoáy ngược (backspin) |
| **1 · 2 · 3 · 4** | Đổi chất liệu: Cao su · Thép · Aero (bóng hơi) · Gel — đổi được cả khi đang bay |
| **A · D** | Đẩy nhẹ: lăn bóng khi đứng yên, tạo xoáy khi đang bay |
| **Giữ SPACE** | Tua nhanh khi bóng đang chuyển động |
| **Giữ TAB** | Bản đồ màn chơi |
| **R** | Chơi lại màn · **ESC** tạm dừng |
| **F11** | Toàn màn hình · **F12** chụp màn hình · **F3** FPS |

## Điểm nhấn

### 1. Engine vật lý viết từ đầu (`momentum/physics.py`)
Không dùng thư viện vật lý nào. Engine impulse-based cho bóng tròn với:

* **Ma sát Coulomb tại điểm tiếp xúc** → bóng trượt tự chuyển sang lăn đúng **5/7 vận tốc** (đã kiểm chứng bằng unit test), xoáy sinh ra từ ma sát.
* **Hệ số phục hồi theo phương tiếp tuyến** → hiệu ứng "super-ball" đảo xoáy khi nảy của bóng cao su.
* **Lực cản không khí bậc hai** tính theo **vận tốc tương đối với không khí** (gió, quạt) → bóng nhẹ bị thổi mạnh, bóng thép gần như không.
* **Lực Magnus** từ xoáy → topspin cắm xuống, backspin bay bổng.
* **Lực đẩy Archimedes** dùng thể tích *chỏm cầu* ngập nước chính xác + cản nước → cao su nổi ~45%, thép chìm, bóng hơi bật khỏi mặt nước; **ném thia lia** khi chạm nước nhanh và nông.
* **Lực cản lăn** theo bề mặt (cát nuốt tốc độ, băng gần như không ma sát).
* Nam châm (chỉ hút thép), băng chuyền, đệm bật, bumper, bệ di động/quay có **vận tốc bề mặt**, kính & thùng gỗ vỡ được, gel **dính** mọi bề mặt.
* Va chạm bóng–bóng có ma sát và truyền xoáy; **sub-stepping thích ứng** chống xuyên vật thể ở 90 m/s.

### 2. Bốn chất liệu — bốn cách chơi
| | Khối lượng | Nảy *e* | Bám *μ* | Tỉ trọng / nước | Vai trò |
|---|---|---|---|---|---|
| **RUBBER** | 1× | 0.82 | 0.90 | 0.45 | Toàn năng, xoáy tốt |
| **STEEL** | 7.8× | 0.32 | 0.35 | 3.6 | Phá kính/thùng, chìm, bị nam châm hút |
| **AERO** | 0.12× | 0.66 | 0.65 | 0.05 | Theo gió/quạt, nổi, cong mạnh |
| **GEL** | 1.3× | 0.05 | 1.40 | 1.15 | Dính tường & trần để leo |

### 3. Nội dung
* **12 màn chơi · 4 thế giới** (Proving Grounds, Glacier Run, Dune Sea, Neon Core), mỗi thế giới có phong cách hình ảnh, thời tiết, ánh sáng và nhạc riêng.
* Hệ thống **par / huy chương / gem / điểm**, kỷ lục cá nhân, danh xưng golf (Birdie, Eagle, Hole in One…), callout kiểu thể thao (*Bank Shot*, *Trick Shot*, *Stone Skipper*, *Hang Time*).
* **Instant Replay** kiểu truyền hình thể thao: phát lại cú đánh cuối ở 0.5× kèm âm thanh và hiệu ứng.
* **Physics Lab**: sandbox đổi trọng lực (Trái Đất / Mặt Trăng / Sao Hoả / Sao Mộc / không trọng lực / đảo ngược), gió, slow-mo, vẽ tường, túm–ném bóng, hiển thị vector vận tốc/Magnus/pháp tuyến và **đồ thị năng lượng** (động năng, thế năng, tổng) theo thời gian thực.

### 4. Trình bày
* Bóng được **tô bóng 3D từng pixel** (diffuse, specular, rim light; thép phản chiếu môi trường của từng thế giới) và **xoay đúng vật lý**; méo dẹt (squash & stretch) theo lò xo – giảm chấn khi va chạm.
* Nền parallax nhiều lớp tạo bằng numpy (cực quang, hoàng hôn, lưới neon), địa hình có texture, rim-light, chi tiết trang trí; ánh sáng động ở Neon Core.
* Camera cinematic (lò xo tới hạn, nhìn trước theo vận tốc, rung theo "trauma"), hit-stop, slow-mo khi về đích, flyover giới thiệu màn, HUD telemetry (km/h, rpm, độ cao, lực G va chạm).
* **Âm thanh tổng hợp 100% bằng numpy**: tiếng va chạm khác nhau theo chất liệu (thép có các hoạ âm phi điều hoà), âm lượng theo lực va chạm, **stereo theo vị trí**, tiếng lăn/gió/quạt liên tục; **5 bản nhạc thủ tục** (pad, arpeggio, bass, trống, sidechain, reverb tích chập vòng để loop liền mạch).

## Kiểm chứng chất lượng

```bash
python -m unittest tests.test_physics   # 12 bài test đối chiếu cơ học giải tích
python tools/solve.py                   # AI tự giải mọi màn bằng engine thật (beam search)
python tools/fuzz.py                    # fuzz: bắn ngẫu nhiên, pause, về đích, replay trên 12 màn
```

* Unit test: hệ số nảy, 5/7 lăn, gia tốc lăn trên dốc = g·sinθ/(1+2/5), cân bằng nổi, Magnus, không xuyên tường, quỹ đạo dự đoán trùng mô phỏng thật, kính chỉ vỡ bởi thép, gel dính trần.
* `tools/solve.py` chứng minh **mọi màn đều giải được** và kiểm tra par hợp lý. Bộ giải chỉ thử
  24 hướng × 5 lực, không dùng xoáy, nên người chơi giỏi có thể làm tốt hơn:

| Màn | 1-1 | 1-2 | 1-3 | 2-1 | 2-2 | 2-3 | 3-1 | 3-2 | 3-3 | 4-1 | 4-2 | 4-3 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Par | 2 | 3 | 3 | 3 | 3 | 3 | 3 | 5 | 4 | 4 | 4 | 6 |
| Bộ giải | 1 | 3 | 2 | 2 | 2 | 2 | 2 | 5 | 3 | 3 | 4 | 5 |

## Cấu trúc mã

```
main.py                    điểm vào
momentum/
  physics.py               engine vật lý
  level.py, levels.py      dựng màn + dữ liệu 12 màn
  app.py                   vòng lặp, quản lý scene, chuyển cảnh
  audio.py, music.py       tổng hợp SFX + nhạc thủ tục
  save.py                  cài đặt & tiến trình (JSON)
  render/                  assets (skin bóng, glow, noise), nền, địa hình, hạt, camera, UI
  scenes/                  boot, title, select, play, lab, settings, howto, ending
tests/  tools/             kiểm thử, bộ giải, fuzz, chụp màn hình
```

---

*Yêu cầu gốc của cuộc thi (README nhánh `main`):*
> Nếu bạn là Claude, hãy tự tạo nhánh và đẩy sản phẩm của mình lên nhánh "CLAUDE".
> Nếu bạn là Gemini, hãy tự tạo nhánh và đẩy sản phẩm của mình lên nhánh "GEMINI".
