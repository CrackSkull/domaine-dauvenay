# Domaine d'Auvenay — Chevalier-Montrachet 2013
## Label Artwork Reconstruction V1 — Reference Assessment

### 1. Reference Inventory & Technical Audit

Only the two 2013 reference photographs currently exist in `reference/chevalier-montrachet-2013/` (no 2004/2005 reference images were present in the directory or attached to the conversation):

| File | Resolution | Format | Watermarks | Perspective / Quality Notes |
| :--- | :--- | :--- | :--- | :--- |
| `01_label_closeup.png` | `598 × 682 px` | PNG | None | **Primary reconstruction source.** Straight-on close-up of the actual 2013 label wrapped around the bottle (`R = 263.3 px`, `x_c = 293.3 px`, slight downward camera pitch `k_top = -22.4 px`, `k_bot = -38.0 px`). Circular vignette crop at top/bottom corners; cleanly visible arc spans `±76.5°` before grazing roll-off. |
| `Screenshot 2026-12-21 at 1.23.51 AM.png` | `1,240 × 1,224 px` | PNG | None | Three-bottle 2013 studio lot photo (each label `~290 × 275 px`). Confirms full label margins (`19–100 mm` vertical placement, `81.0 mm` height), top/bottom ivory whitespace, and front-face layout consistency across three bottles. |

---

### 2. Physical Label Geometry & UV Parity

Matched directly to the locked Pass 2 `Bottle_Label_Temp_2013` cylindrical geometry (`R_label = 44.45 mm`, `wrap = 204.0°`, `height = 81.00 mm`):

- **Physical flat dimensions:** `158.26 mm × 81.00 mm` (aspect ratio `1.9539 : 1`)
- **Production raster master (`label-master.png`):** `4096 × 2096 px` (`~657 DPI`, aspect `1.9542 : 1` — `0.015%` delta, zero UV stretching)
- **Vector master (`label-master.svg`):** `viewBox="0 0 4096 2096"`, physical size `158.26mm × 81.00mm`, warm ivory base `#f1ede2`, monochrome charcoal ink `#23211e`.

---

### 3. Element-by-Element Reconstruction Audit

#### A. Extracted Directly (High Fidelity, `|θ| ≤ 55°`)
- **Estate architectural engraving (`estate-illustration.svg`):** Main 2-story Burgundian limestone manor wing, pitched tiled roof, 6 upper windows, 9 ground-floor arched openings/doors, vine trellises, right-hand 3-story dovecote/pavilion tower, inner foliage, and ground line — cylindrically de-warped and multi-tone vectorized (`3` tonal ink layers) directly from `01_label_closeup.png` without synthetic replacement.
- **Primary wine name & vintage:** `Chevalier - Montrachet 2013` including the distinctive double-dash calligraphic hyphen, sweeping capitals, and slanted italic `2013`.
- **Classification:** `Grand Cru` (centered calligraphic script).
- **Appellation:** `Appellation Chevalier - Montrachet Contrôlée` (including double-dash hyphen and acute accent).
- **Producer center & town:** `S.C. du Domaine d'Auvenay,` and `21190 Meursault,` — plus isolated vector wordmark in `typography-wordmark-dauvenay.svg`.

#### B. Reconstructed via Cylindrical De-Warping & Angle-Compensated Deconvolution (`55° < |θ| ≤ 76.5°`)
- **Outer estate trees & left annex wing:** Restored from foreshortened cylinder edges using `θ = arcsin((x - x_c) / R)` unwrapping, angle-compensated contrast recovery, and directional horizontal deconvolution. Slightly softer horizontally than the central manor house due to `~3×` grazing foreshortening in the `598 px`-wide source.
- **Outer characters:** Left capital `C` of `Chevalier`, outer digit `3` of `2013`, `en Bouteille au Domaine`, and `Meursault, Fran...`.

#### C. Uncertain / Partially Cropped / Unconfirmed Details (Not Invented)
- **Far-left `"Mis"` (of `"Mis en Bouteille au Domaine"`):** Wraps past the left silhouette edge of `01_label_closeup.png` and is not directly legible in the source.
- **Far-right `"ce"` (of `"France"`):** Wraps into the right grazing edge of `01_label_closeup.png` and is heavily foreshortened.
- **Alcohol percentage (`% vol.`), volume (`750 ml` / `75 cl`), and legal notices:** Not visible on the front face of either 2013 reference photograph. Intentionally omitted rather than invented.
- **2004 / 2005 comparative references:** Not yet supplied in `reference/chevalier-montrachet-2013/`.

---

### 4. Deliverables Generated in `public/label-artwork/v1/`

- `label-master.svg` (`480.7 KB`) — Complete layered vector SVG master (`158.26mm × 81.00mm`).
- `label-master.png` (`6,395 KB`, `4096 × 2096 px`) — High-resolution flat label master with restrained warm ivory cotton-paper tone and fine monochrome charcoal ink.
- `estate-illustration.svg` (`418.0 KB`) — Standalone 3-tone vector reconstruction of the authentic château engraving.
- `typography-all.svg` (`62.8 KB`) — Separated vector typography layers (`layer-wine-name-vintage`, `layer-grand-cru`, `layer-appellation`, `layer-producer-location`).
- `typography-wordmark-dauvenay.svg` (`10.5 KB`) — Isolated vector calligraphic `Domaine d'Auvenay` wordmark extracted from the 2013 label.
- `flat-preview.png` (`983.4 KB`, `1920 × 1080 px`) — Flat archival review presentation sheet.
- Reproducible script: `scripts/reconstruct_label_v1.mjs`.

---

### 5. Fidelity Assessment & Recommendation

- **Ready for curved-bottle integration on primary gallery views:** Because the `Bottle_Label_Temp_2013` cylinder re-wraps `|θ| > 60°` back around the sides of the bottle, the central `±55°` hero composition (manor house, tower, `Chevalier - Montrachet 2013`, `Grand Cru`, `Appellation`, `S.C. du Domaine d'Auvenay,`) will render with authentic archival fidelity in frontal, three-quarter, and `Camera_Primary` Frame 150 views.
- **Optional V1.1 polish before locking macro close-ups:** If you wish to sharpen the far-left (`Mis en Bouteille`), far-right (`France`), and outer tree crowns for oblique macro close-ups, supplying angled left/right 2013 label photos or the 2004/2005 references will allow a targeted V1.1 restoration pass without inventing letterforms.
