# HYPERBALL : ODYSSEY — Next-Gen Kinetic Ball Simulation (GOTY Edition)

> **Contest Branch Info (`Anthropic_vs_Google_Contest_1`):**
> - Nếu bạn là Claude, hãy tự tạo nhánh và đẩy sản phẩm của mình lên nhánh `"CLAUDE"`
> - Nếu bạn là Gemini, hãy tự tạo nhánh và đẩy sản phẩm của mình lên nhánh `"GEMINI"` *(Nhánh hiện tại)*

---

## Giới thiệu / Overview

**HYPERBALL : ODYSSEY** là tựa game mô phỏng động lực học & khí động học quả bóng chuẩn AAA được xây dựng hoàn toàn bằng **Python + Pygame + NumPy** (100% procedural, không phụ thuộc bất kỳ file ảnh hay âm thanh bên ngoài nào).

### Điểm nhấn Công nghệ (AAA Tech Highlights)

1. **Shader Cầu 3D PBR Thời Gian Thực (`SphereRenderer3D`):**
   - Tích phân ma trận quay trực chuẩn 3 chiều theo công thức **Rodrigues** $(\omega_x, \omega_y, \omega_z)$ — đường chỉ khâu 12 ngũ giác chuẩn hình học đa diện đều (icosahedron) của quả bóng đá, rãnh bóng rổ, nỉ bóng tennis, số 8 bi-a hay vân đá bowling xoay thực trong không gian 3D.
   - Chiếu sáng **Blinn-Phong specular + viền Fresnel + HDR Additive Bloom** cùng biến dạng đàn hồi bảo toàn thể tích (**Squash & Stretch**) theo pháp tuyến va chạm.
2. **Engine Vật Lý 480Hz (8 Sub-steps/frame) & Khí Động Học Thực:**
   - **Hiệu ứng Magnus thực tế** ($\vec{F}_M \propto \rho C_M (\vec{\omega} \times \vec{v}_{\text{rel}})$): Sút xoáy lên (*Topspin*) làm bóng vọt qua hàng rào rồi cắm gắt xuống dưới xà ngang; xoáy ngược (*Backspin*) giúp bóng bay bổng lơ lửng.
   - **Truyền Xung Lượng Ma Sát Coulomb & Xoáy Tiếp Điểm**: Ném bóng xoáy ngược chạm sàn gỗ sẽ tự động cắn sàn và **giật ngược lại** (*Backspin Bite*) đúng chuẩn vật lý thực tế.
3. **Bóng Thạch Mềm 24 Điểm Áp Suất Khí Lý Tưởng (`Bio-Slime Soft-Body`):**
   - Mô phỏng hệ lưới 24 chất điểm nối lò xo chu vi + dây cung chéo + áp suất nội tại theo diện tích đa giác Shoelace, cho phép quả bóng nhũn nhặn ép dẹp chui lọt qua các khe ống hẹp 44px.
4. **Môi Trường Tương Tác Sống Động:**
   - **Lưới khung thành vải Verlet 2 chiều** (biến dạng ôm lấy bóng như dòng game bóng đá EA Sports, phát tiếng *swish* êm ái và tiếng *CLANG!* kim loại khi dội xà ngang).
   - **Hồ nước nông truyền sóng thực + lực đẩy Ác-si-mét** (bóng 7.26kg Bowling chìm sâu phá kính đáy hồ, bóng bãi biển 35g vọt tung bọt nước lên không trung).
   - **Kính cường lực vỡ mảnh đa giác**, **Hố đen hấp dẫn Kepler**, **Hẻm núi gió lốc**, **Cổng dịch chuyển bảo toàn động lượng**, và **Thảm cỏ sân vận động uốn cong theo bóng**.
5. **Âm Thanh Vật Lý Procedural & Replay Quay Chậm (`[F]`):**
   - Synthesizer tạo toàn bộ hiệu ứng va chạm theo chất liệu + định vị âm thanh nổi (**Positional Stereo Panning**) + nhạc nền Synthwave động.
   - Bộ đệm vòng 300 khung hình cho phép nhấn **`[F]`** bất cứ lúc nào để xem lại pha ghi bàn ở tốc độ **0.45x Slow-Motion** chuẩn truyền hình.

---

## Cài đặt & Chạy Game / Quick Start

Yêu cầu Python 3.9+ cùng `pygame` và `numpy`:

```bash
pip install -r requirements.txt
python main.py
```

---

## 4 Chế Độ Chơi / Game Modes

| Chế độ | Mô tả |
| :--- | :--- |
| **1. Chiến Dịch Odyssey** | **8 màn chơi giải đố & kỹ thuật vật lý** được thiết kế thủ công (mở khóa sẵn cả 8 màn ngay trên Menu để tiện trải nghiệm nhanh), chấm điểm Hạng `S+` và `3 Sao`. |
| **2. Sân Vận Động EA Arena** | Thử thách sút phạt hàng rào chuyên nghiệp: gió đổi hướng theo vòng, hàng rào chắn, thủ môn máy di động, vòng thưởng Góc Chữ A (*Top-Bin +500*) và lưới vải Verlet. |
| **3. Phòng Thí Nghiệm Vật Lý** | Sandbox tự do: vẽ tường/dốc, vẽ kính cường lực, thả nhiều bóng va chạm, đặt hố đen/bumper, đổi trọng lực **5 hành tinh** (*Trái Đất, Mặt Trăng, Sao Hỏa, Sao Mộc, Zero-G*) kèm **Đồ thị sóng Năng lượng & Vector lực trực tiếp**. |
| **4. Lò Phản Ứng Vô Tận** | Arcade tốc độ cao: sàn plasma tử thần, kết hợp **Bullet-Time** trên không trung phá kính & ăn lõi năng lượng tích chuỗi nhân điểm `x12 Overdrive`. |

---

## Điều Khiển / Controls

| Phím / Thao tác | Chức năng |
| :--- | :--- |
| **Kéo & Thả Chuột Trái** | Ngắm lực sút / bắn bóng (kèm đường cong dự đoán quỹ đạo Magnus & nảy đầu tiên) |
| **Giữ Chuột Phải** *(hoặc kéo chuột khi bóng đang bay)* | Kích hoạt **Bullet-Time (Làm chậm thời gian 0.16x)** |
| **`Q` / `E` / Con lăn chuột / Kéo Tâm Xoáy góc phải dưới** | Điều chỉnh **Backspin (Xoáy ngược)** / **Topspin (Xoáy cắm)** & Xoáy 3D |
| **`A` / `D` / `W` (`Space`) / `S`** | Lăn xoáy trực tiếp trái/phải, nhảy (*Hop*) và ép bóng xuống nhanh |
| **`1` – `8`** *(hoặc click thanh chọn bóng)* | Đổi tức thì giữa **8 loại bóng**: *Bóng Đá, Bóng Rổ, Tennis, Bi-a #8, Bowling 7.2kg, Bóng Biển, Bóng Thạch Soft-Body, Lõi Plasma* |
| **`F`** | Xem **Instant Action Replay** quay chậm 0.45x |
| **`R`** | Đặt lại nhanh màn chơi / lượt sút |
| **`Tab`** | Bật / tắt **Bảng Đồ Thị Động Lực Học (Oscilloscope Telemetry & Force Vectors)** |
| **`P` / `N`** *(trong Chiến Dịch)* | Chuyển nhanh Màn trước / Màn tiếp theo |
| **`G`** *(trong Phòng Thí Nghiệm)* | Đổi môi trường trọng lực hành tinh |
| **`L`** | Chuyển đổi ngôn ngữ Tiếng Việt / Tiếng Anh (`VN / EN`) |
| **`M`** / **`F11`** / **`Esc`** | Bật tắt nhạc nền / Toàn màn hình / Quay về Menu |

---

## Kiến Trúc Thư Mục / Architecture

```text
├── main.py                 # Entry point (DPI-aware, 60 FPS loop)
├── requirements.txt        # pygame & numpy dependencies
└── hyperball/
    ├── config.py           # Thông số vật lý thực của 8 loại bóng, 5 hành tinh & đa ngôn ngữ VN/EN
    ├── audio.py            # Bộ tổng hợp âm thanh vật lý stereo & nhạc nền Synthwave procedural
    ├── renderer3d.py       # Shader cầu 3D Quaternion PBR + Soft-body membrane renderer
    ├── physics.py          # Engine vật lý 480Hz, khí động học Magnus, ma sát Coulomb & Replay buffer
    ├── environment.py      # Lưới vải Verlet, hồ sóng nước nông, kính vỡ đa giác, hố đen, gió, cỏ động
    ├── fx.py               # Đèn pha sân vận động volumetric, hạt va chạm, vệt ruy-băng siêu thanh, camera shake
    ├── levels.py           # 8 màn chơi Chiến Dịch, EA Arena, Sandbox & Reactor Survival
    ├── ui.py               # Giao diện kính mờ (Glassmorphism), Spin Pad 3D & Đồ thị sóng năng lượng
    └── game.py             # Máy trạng thái tổng hợp & lưu tiến trình
```
