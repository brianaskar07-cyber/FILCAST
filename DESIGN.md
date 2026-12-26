---
version: v6-atelier
name: FILCAST Desktop
description: Konsol instrumentasi filtrasi real-time berkanvas atmosfer berlapis, HUD cincin titik radial, panel kaca buram/asap, dan form lapang tanpa kotak kaku pada tema gelap maupun terang.
dial: ENERGY 2 / RHYTHM 2 / MOTION 2
themes: [dark, light]
default_theme: dark
---

# DESIGN.md (FILCAST Desktop v6)

Reading this as: atmospheric, layered desktop hydraulic instrumentation console for UMKM operators and filtration researchers, uniting twilight depth, frosted glass panels, cardless dotted tick-ring HUD gauges, smooth cubic splines, and open cardless forms across dual Dark and Light themes, dial `ENERGY 2 / RHYTHM 2 / MOTION 2`.

## Visual Craft Principles (Synthesized from 3 References)

- **Layered Atmospheric Canvas (`AmbientCanvas`):** Full-window gradient sky with low-opacity horizon silhouettes (`Borea AI`) and warm rim backlight anchored cleanly behind an integrated borderless top header (`ENERGY 2`).
- **Architectural Top Bar & Sliding Underline Navigation:** Eliminates the heavy left sidebar rail in favor of a borderless top bar with `FILCAST` brand left (`NavSav`-inspired light notch pill accent in Daylight mode), crisp top underline tabs animated via `220ms` ease-out indicator (`Borea AI`), live USB/HTTP badge, and compact segmented `Gelap | Terang` pill (`ThemeSwitch`).
- **Smoked & Frosted Translucent Panels (`R-10` scoped):** Cards render semi-translucent glass (`rgba(22, 24, 48, 0.72)` dark / `rgba(255, 255, 255, 0.80)` light) with subtle `1px` specular perimeter highlight so the atmospheric depth subtly shines through without hurting legibility.
- **Cardless Dotted Tick-Ring HUD (`TRQ` Micro-HUD):** Telemetry gauges (`Debit Q`, `Beda Tekanan ΔP`, `Beban %`) float cleanly on the open canvas with a `32`-dot `210°` radial tick ring, inner luminous arc, setpoint tick mark, animated reading interpolation (`MOTION 2`), and bold `24pt` centered numerals.
- **Cardless Open Form Stage (`Perangkat`, `Akuisisi`, `Pengaturan`):** Settings & device workflows sit cleanly inside spacious translucent smoked-glass inputs and hairline dividers without stacking boxy nested frames.

## Color Tokens

### Dark Atelier Theme (Default: Dusk Indigo, Plum Haze & Coral-Amber Rim)
- `ground`: `#0c0f22` (`#0b0e1f` -> `#181634` -> `#101326` backdrop + `#ff7e00` horizon rim backlight)
- `surface`: `#171a34` (`rgba(22, 24, 48, 0.72)` frosted smoked) / `surface-well`: `#111428` (`rgba(15, 17, 36, 0.70)`)
- `border`: `#2a315a` / `border-strong`: `#3e4778`
- `ink`: `#edf2fb` / `ink-strong`: `#ffffff` / `muted`: `#9eabc9` (`7.39:1` on surface)
- `signal`: `#f9743c` (`signal-fg`: `#120e1a`, `6.88:1` contrast) / `signal-accent`: `#5ec8e5`
- `series-primary`: `#5ec8e5` / `series-secondary`: `#ff8c2e` / `series-ref`: `#9eabc9`
- `normal`: `#4ade80` (`normal-text`: `#7ceaa4`) / `warning`: `#f59e0b` (`warning-text`: `#fbbf24`) / `danger`: `#f43f5e` (`danger-text`: `#fb7185`)

### Light Daylight Theme (Frosted Sea-Glass, Soft Mist & Deep Teal)
- `ground`: `#eef2f6` (`#e7edf2` -> `#f5f7f9` mist horizon + soft sea-glass radial glow `#d4eae6`)
- `surface`: `#ffffff` (`rgba(255, 255, 255, 0.80)` frosted glass) / `surface-well`: `#f4f7f9` (`rgba(244, 247, 249, 0.84)`)
- `border`: `#dbe3e9` / `border-strong`: `#bac7d1`
- `ink`: `#132229` / `ink-strong`: `#0d181e` / `muted`: `#4c5e66` (`6.77:1` on surface)
- `signal`: `#0b6f68` (`signal-fg`: `#ffffff`, `6.02:1` contrast) / `signal-accent`: `#0b6f68`
- `series-primary`: `#0b6f68` / `series-secondary`: `#c2640c` / `series-ref`: `#5a6c75`
- `normal`: `#0b6f68` (`normal-text`: `#0b6f68`) / `warning`: `#b45309` (`warning-text`: `#92400e`) / `danger`: `#be123c` (`danger-text`: `#be123c`)

## Motion & Accessibility Locks

- `MOTION 2`: Smooth `220ms OutCubic` horizontal sliding indicator on `UnderlineTabBar`, `260ms OutCubic` value interpolation on `SemiGauge`, interactive hover crosshair/tooltip on `TrendChart`, zero infinite loop pulses (`R-19`).
- WCAG AA `>= 4.5:1` verified for every text pair in both themes (`R-25`), `Tab`/`Escape` keyboard support (`R-32`), and zero em dashes (U+2014, `R-02`).
