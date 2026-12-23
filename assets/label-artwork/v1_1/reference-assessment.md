# Domaine d'Auvenay — Chevalier-Montrachet 2013
## Label Artwork Reconstruction V1.1 — Updated Reference Assessment & V1 Comparison

### 1. Source & Methodology (Zero Resampling of V1)

V1.1 was rebuilt from scratch directly from the lossless original source pixels of `reference/chevalier-montrachet-2013/01_label_closeup.png` (`598 × 682 px`) in a **single Lanczos-3 cylindrical unwrapping pass** (`4096 × 2096 px` = `158.26 × 81.00 mm`, matching locked `Bottle_Label_Temp_2013` to `0.015%`).

### 2. V1 → V1.1 Technical Improvements

| Area | V1 | V1.1 | Visual Result |
| :--- | :--- | :--- | :--- |
| **Paper background separation** | Post-unwrap large-radius box blur (`max(raw, roughBg)`), dragged down by dark roof tiles & bold text. | **Native-resolution `31×31` 90th-percentile paper estimator** clamped strictly inside bottle paper bounds (`x ∈ [36..550]`, `y ≥ 208`). | Clean, uniform ivory paper across the full width with zero edge bands and richer ink density on roof tiles, `C`, `2013`, and `Appellation`. |
| **Resampling & sharpness** | Bicubic unwrap + wide `19 px` horizontal box unsharp mask (caused horizontal haloing). | **Single-pass Lanczos-3 unwrap** + subtle `3×3` micro-sharpening (`amt = 0.35`) at native source resolution. | Crisper window mullions, finer roof-tile stippling, and cleaner calligraphic stroke edges without artificial haloing. |
| **Tonal curve & hairlines** | Hard noise floor (`0.068` on text) clipped delicate upstrokes on `C`, `2013`, `Appellation`, `Contrôlée`. | **Continuous smoothstep tonal curve** (`0.022–0.075` text, `0.016–0.055` engraving). | Unbroken hairline flourishes on capital `C`, double-dash hyphen, `2013` numerals, `Grand Cru`, and `Appellation`. |
| **Vector & raster deliverables** | 3-tone SVG + raster master only. | **4-tone precision SVG** (`0.65–0.95 px` RDP tolerance) + **isolated lossless RGBA layers** (`estate-illustration.png`, `typography-all.png`) + **200% source comparison sheet**. | Preserves continuous multi-tonal engraving subtlety in raster while delivering tighter vector paths for typography and architecture. |

### 3. Remaining Source-Limited Uncertainties (Not Fabricated)

1. **Far-left wrap edge (`|θ| > 64°`):** `"Mis"` (of `"Mis en Bouteille au Domaine"`) wraps past the left edge of `01_label_closeup.png`; `"en Bouteille"` and the outer left tree crown remain horizontally softer due to `~3×` grazing foreshortening in the `598 px` source.
2. **Far-right wrap edge (`|θ| > 64°`):** `"ce"` (of `"France"`) and the outer edge of the right tree crown sit at the grazing roll-off of `01_label_closeup.png` and remain softer than the central `±58°` hero zone.
3. **Front-face legal text:** Alcohol percentage (`% vol.`), volume (`750 ml`), and sulfite notices are absent from the front face of both supplied 2013 photographs and were not invented.
4. **2004 / 2005 references:** None were present in `reference/chevalier-montrachet-2013/`.

### 4. Deliverables in `public/label-artwork/v1_1/`

- `flat-preview.png` (`1920 × 1080`, `1,097 KB`) — Flat archival review presentation sheet.
- `label-master.png` (`4096 × 2096`, `6,712 KB`) — High-resolution flat label master for zero-distortion UV mapping.
- `label-master.svg` (`980 KB`) — Layered vector master (`158.26mm × 81.00mm`).
- `estate-illustration.svg` (`831 KB`) & `estate-illustration.png` (`1,599 KB`, transparent RGBA) — Isolated estate engraving.
- `typography-all.svg` (`149 KB`) & `typography-all.png` (`558 KB`, transparent RGBA) — Separated typography layers.
- `typography-wordmark-dauvenay.svg` (`15.8 KB`) — Isolated calligraphic `Domaine d'Auvenay` wordmark.
- `source-vs-v1_1-zoom-comparison.png` (`1,247 KB`) — 200% macro comparison (original source vs V1.1).
- Reproducible script: `scripts/reconstruct_label_v1_1.mjs`.
