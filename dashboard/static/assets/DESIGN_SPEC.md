# SZRT / Tippmix.hu Official-Grade UI & Layout Specification

> **Shared Stylesheet:** `dashboard/static/assets/szrt-design.css`  
> **Target Pages:** `index.html`, `player.html`, `lovi.html`, `lotto.html`, `lottoeu.html`, `portfolio.html`, `about.html`

---

## 1. Core Design Principles

1. **Light-First Official Financial & Lottery Aesthetic:** Clean `#F4F6F9` canvas with crisp `#FFFFFF` cards (`1px solid #E2E8F0`, subtle `0 1px 3px rgba(15,23,42,0.06)` shadow).
2. **Actionable Data First (Zero Clutter):** Today's +EV Tippmix picks, 5-digit SZRT terminal codes, latest lotto draws, and playable 10-ticket grids always sit at the top of the viewport.
3. **Methodology Tucked Away:** All long mathematical explanations, probability derivations, and Kódex rules MUST live inside `<details class="szrt-accordion">` so they never push actionable controls below the fold.
4. **Honest Math & Tabular Numbers:** All odds, 5-digit codes, HUF amounts, and percentages use `.szrt-mono` / `.szrt-num` (`JetBrains Mono`, `font-variant-numeric: tabular-nums`). Tippmix is `+EV` (0.25x Kelly protected); Lotto/Eurojackpot is explicitly labeled `-EV (Szórakozás)`.

---

## 2. Design Tokens Summary

| Token | Value | Usage |
| :--- | :--- | :--- |
| `--szrt-bg` | `#F4F6F9` | Page canvas background |
| `--szrt-surface` | `#FFFFFF` | Card & table background |
| `--szrt-border` | `#E2E8F0` | Card & table borders |
| `--szrt-emerald` | `#008744` | Primary CTA, active nav, +EV & hit highlights |
| `--szrt-emerald-tint` | `#ECFDF5` | +EV badges, odds pills, active mobile dock |
| `--szrt-navy` | `#0B1F3A` | Topbar, hero balance bar, 5-digit event codes |
| `--szrt-text` | `#0F172A` | Primary body copy |
| `--szrt-text-muted` | `#475569` | Secondary labels & descriptions |
| `--szrt-gold` | `#F59E0B` | Ötöslottó balls, Eurojackpot star balls, 20% Barbell |
| `--szrt-euro-indigo` | `#312E81` | Eurojackpot main balls & switcher pill |

---

## 3. Unified Navigation Shell

Every page wraps its `<body>` with `class="szrt-app"` and includes:

### A. Desktop Top Header (`.szrt-topbar`, visible `>= 768px`)
- Sticky `#0B1F3A` bar with `3px solid #008744` bottom accent.
- Left: Brand mark (`TIPPMIX PRO` + `.szrt-brand__badge`).
- Center: 4 primary nav links (`.szrt-nav__link`, `.is-active` on current route):
  1. `/` — **Főoldal**
  2. `/player` — **Sport & Kassza**
  3. `/lotto` — **Lottó**
  4. `/portfolio` — **Portfólió**
- Right: Compact `.szrt-status-pill` showing live engine/bankroll status.

### B. Mobile 4-Button Bottom Dock (`.szrt-bottom-nav`, visible `< 768px`)
- Fixed bottom bar with `env(safe-area-inset-bottom)` support and `min-height: 56px` (`>= 44px` touch targets).
- Exact 4 items matching the desktop routes:
  1. `/` (`Főoldal`)
  2. `/player` (`Sport`)
  3. `/lotto` (`Lottó`)
  4. `/portfolio` (`Portfólió`)

---

## 4. Page-by-Page Layout Blueprint

### 1. `index.html` — Főoldal Cockpit
1. **Top Hero Balance Bar (`.szrt-hero-bar`):** 3–4 compact KPIs: Aktív Tőke (HUF), Mai +EV Ajánlatok száma, Következő Lottó Jackpot, 80/20 Státusz.
2. **3-Column Actionable Summary (`.szrt-grid-3`):**
   - **Card 1 (`.szrt-card--emerald`):** *Mai Top Tippmix Tipp* — 5-jegyű terminálkód (`.szrt-event-code--lg`), mérkőzés, `01/02/03` kimenet chip (`.szrt-outcome-chip.is-selected`), szorzó (`.szrt-odds-pill`), 0.25x Kelly tét (HUF), CTA -> `/player`.
   - **Card 2 (`.szrt-card--gold`):** *Legfrissebb Ötöslottó & Eurojackpot* — 3D lottógömbök (`.szrt-ball--otos`, `.szrt-ball--euro`, `.szrt-ball--star`), sorsolás dátuma, CTA -> `/lotto`.
   - **Card 3:** *Gyors Belépők* — tiszta gombok (`/player`, `/lotto`, `/lottoeu`, `/portfolio`, `/about`).
3. **Optional Footer Accordion (`.szrt-accordion`):** Rövid működési összefoglaló alapértelmezetten összecsukva.

### 2. `player.html` (& `lovi.html`) — Sport & Kassza
1. **Top Tab Bar (`.szrt-tabs`):**
   - `Kasszás HUD` | `Meccskatalógus` | `Lovi / PMU` (links or switches cleanly to `lovi.html` / tab panel).
2. **Match / Ticket Cards (`.szrt-card`):**
   - Monumentális 5-jegyű terminálkód (`.szrt-event-code--lg`) bal oldalon, jól másolhatóan.
   - Esemény neve, liga, kezdési időpont.
   - Számlálós kimenet chipek (`.szrt-outcome-group`): `01 (H)`, `02 (D)`, `03 (V)` — az ajánlott kimenet `.is-selected` zöld kiemeléssel.
   - Szorzó (`.szrt-odds-pill`), becsült él (`+EV %`), és 0.25x Kelly tét javaslat HUF-ban.
3. **Collapsible Math (`.szrt-accordion`):** Kelly-kritérium és Poisson/Elo modell leírása összecsukva.

### 3. `lotto.html` & `lottoeu.html` — Lottó Központ
1. **Top Pill Switcher (`.szrt-pill-switch`):**
   - `Ötöslottó (5/90)` (`.is-active` Emerald) <-> `Eurojackpot (5/50 + 2/12)` (`.is-active--indigo` Indigo).
2. **Latest Draw Banner + Dynamic History Dropdown:**
   - Legutóbbi sorsolás számai 3D-hatású gömbökkel (`.szrt-ball--lg`), mellette `.szrt-select` dropdown a korábbi hetek lekérdezéséhez.
   - Egyértelmű `.szrt-badge--gold` jelzés: `-EV (Fegyelmezett szórakozás)`.
3. **10-Ticket Playable Grid (`.szrt-grid-2` vagy `.szrt-table-wrap`):**
   - A 10 játszható szelvény azonnal látható, soronként `.szrt-ball--sm` gömbökkel (találatoknál `.szrt-ball--hit`).
4. **Collapsible Theory (`.szrt-accordion`):** Tércsökkentési táblázatok, kombinatorika és statisztikai grafikonok összecsukva.

### 4. `portfolio.html` & `about.html` — Portfólió & Kódex
1. **80/20 Barbell Visual Bar (`.szrt-barbell`):**
   - Vizuális aránysáv: `80% Tippmix (+EV Core)` smaragdzöldben és `20% Lottó / PMU (Aszimmetrikus Szórakozás)` aranyban.
2. **Real 0.25x Kelly Calculator (`.szrt-card`):**
   - Tiszta `.szrt-input` mezők (Bankroll HUF, Odds, Saját becsült esély %) -> azonnali `.szrt-num` kimenet (Javasolt tét HUF, Edge %).
3. **Honest Yield & Risk Summary:**
   - Tippmix reális célhozam (`5–8%` yield, szórás elleni 0.25x Kelly védelem), Lottó/Eurojackpot őszinte `-EV` besorolás.
4. **Collapsible Kódex (`about.html` & `portfolio.html`):**
   - A teljes SZRT / Pénzügyi Kódex és módszertan `<details class="szrt-accordion">` blokkokba rendezve.

---

## 5. Implementation Checklist for Web Developer

- [ ] Include `<link rel="stylesheet" href="/static/assets/szrt-design.css">` (or relative `assets/szrt-design.css`) in every HTML `<head>`.
- [ ] Load `Inter` and `JetBrains Mono` (or fallback cleanly to system fonts defined in `--szrt-font-sans` / `--szrt-font-mono`).
- [ ] Add `class="szrt-app"` to `<body>` and wrap page content in `<main class="szrt-container szrt-stack">`.
- [ ] Include both `.szrt-topbar` (desktop) and `.szrt-bottom-nav` (mobile) on every main page with the matching `.is-active` class.
- [ ] Keep all long explanatory text inside `<details class="szrt-accordion">`.
