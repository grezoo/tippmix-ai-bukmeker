# ⚡ Autonóm Bukméker & Könyvvizsgáló AI Ügynök (Szerencsejáték.hu / Tippmix)

Egy professzionális, matematikai és statisztikai alapokon működő, önálló döntéshozó és könyvvizsgálói AI rendszer sportfogadásokhoz.

---

## 🎯 Fő Képességek & Architektúra

1. **Adatgyűjtés & Piaci Konszenzus:**
   - Automatikusan lekéri a Szerencsejáték.hu / Tippmix fogadható meccseit (hagyományos sportok: Labdarúgás, Kosárlabda, stb. és E-Sport / Szimulált RNG ligák).
   - Összeveti az oddsokat a nemzetközi éles piacok (Pinnacle, Betfair, The Odds API) konszenzusával.
   - Matematikailag árrésmentesíti (De-vigging: Shin & Multiplicative módszer) a szorzókat a tiszta valószínűségek kinyeréséhez.

2. **Könyvvizsgálói Anomália- és Bukmékeri Hiba Észlelés:**
   - Keresi a Szerencsejáték árképzési tévedéseit (*Bookmaker Blunder*), a késleltetett odds-reakciókat (*Delayed Line Movement*), és a kirívó árréseket.

3. **Kvantitatív & Statisztikai Fair Odds Motor:**
   - **Dixon-Coles & Poisson Modell**: Pontos gólszám-mátrix és kimeneteli valószínűségek számítása.
   - **Elo & Momentum Rating**: Csapaterősség és formaindex dinamikus becslése.
   - **Bayesi Fúzió**: Statisztika + Hírek/Sérülések/Motiváció/H2H kvalitatív szintézise.
   - Piacok: 1X2 (3-esélyes), Alatt/Felett (Over/Under), Mindkét csapat szerez gólt (BTTS), Páros/Páratlan gólszám, RNG mező/hullám fogadások.

4. **Értékkereső (+EV) & Kelly Tőkekezelés:**
   - Kizárólag pozitív matematikai várható értékű (+EV) fogadások azonosítása.
   - Frakcionális Kelly-kritérium ($f^* = \frac{bp - q}{b}$) a tőke optimális növelésére és védelmére.
   - **Kockázati Módok**: *Autonóm Adaptív* (az AI dönt a portfólió állapota és a drawdown alapján), *Agresszív*, *Kiegyensúlyozott*, *Konzervatív*.

5. **Tranzakciós Napló (Paper Trading) & Eredményelszámolás:**
   - SQLite adatbázisban tárolt tétnapló, 100 000 Ft induló virtuális tőke, folyamatos egyenleg- és hozamkövetés.
   - Eredmények automatikus ellenőrzése és elszámolása (Nyert / Vesztett / Érvénytelen).

6. **Öntanuló Tudásbázis (Siker- és Hibafaktorok):**
   - Minden lezárt fogadás matematikai indoklását és extrapolációját kielemezi.
   - Pontokba szedve gyűjti a siker és a hiba faktorait az adatbázisban a folyamatos finomhangoláshoz.

7. **Megosztható Webes Irányítópult & Google Sheets Export:**
   - Modern, sötét módú, reszponzív dashboard ApexCharts grafikonnal.
   - Exportálás Google Sheets kompatibilis CSV formátumban és vágólapra másolható összefoglaló jelentés.

---

## 🚀 Használat és Parancsok

A projekt könyvtárában (`C:\Users\grezo\.gemini\antigravity\scratch\autonomous_betting_agent`):

### 1. Webes Irányítópult Indítása
```bash
python main.py
```
vagy:
```bash
python main.py --dashboard --port 8000
```
Nyisd meg a böngésződben: **`http://localhost:8000`**

### 2. Egyetlen Autonóm Ciklus Futtatása (CLI)
```bash
python main.py --cycle
```

### 3. Több Heti Ciklus Szimulálása & Tesztelése
```bash
python main.py --simulate 5
```

### 4. Részletes Könyvvizsgálói Audit Riport Megjelenítése
```bash
python main.py --audit
```

### 5. Google Sheets CSV Export Generálása
```bash
python main.py --export-sheets
```

---

## ⚙️ Beállítások (.env)

A `.env` fájlban tetszőlegesen megadhatod a saját API kulcsaidat:
```env
STARTING_BANKROLL=100000.0
CURRENCY=HUF
RISK_MODE=auto

# Opcionális külső API kulcsok (ha rendelkezel velük):
ODDS_API_KEY=
FOOTBALL_DATA_API_KEY=
RAPID_API_KEY=
GEMINI_API_KEY=
```
