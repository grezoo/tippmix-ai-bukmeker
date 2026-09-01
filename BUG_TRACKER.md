# 🐛 HIBAJEGYZÉK ÉS BUGFIX TÖRTÉNET (BUG TRACKER)
> **Projekt:** Szerencsejáték.hu AI Agent  
> **Utolsó frissítés:** 2026. szeptember 1.  
> **Státusz jelölések:** 🟢 `RESOLVED` (Kijavítva & Élesítve) | 🟡 `IN_PROGRESS` (Folyamatban) | 🔴 `OPEN` (Nyitott)

Ez a dokumentum és az alkalmazásba épített **`[ 🐛 Hiba ]`** menü strukturáltan nyilvántartja az összes eddig észlelt hibát, azok valódi gyökérokát, és a beépített végleges javításokat.

---

## 📊 ÖSSZESÍTŐ TÁBLÁZAT

| ID | Kategória | Hiba / Észrevétel Leírása | Valódi Gyökérok | Státusz |
| :--- | :--- | :--- | :--- | :--- |
| **BUG-001** | 🏇 Lovi | Régi 600 Ft-os alaptét és tesztfutam adatok | Nem a valós PMU API 800 Ft-os alaptétje volt beállítva. | 🟢 **JAVÍTVA** |
| **BUG-002** | 📊 Irányítópult | Grafikon és KPI kártya összege eltért (2M Széf vs 137k tőke) | A grafikon csak az aktív forgótőkét rajzolta, a Széfet nem adta hozzá a vonalhoz. | 🟢 **JAVÍTVA** |
| **BUG-003** | 🎾 Diagnosztika | "Teniszmeccsen kapus és 2:2 döntetlen" (Bullshit szövegek) | Az elszámoló modulban és a szöveggenerálóban csak focis sablonok voltak. | 🟢 **JAVÍTVA** |
| **BUG-004** | 🔄 Napló | Duplikált meccsek eltérő végeredményekkel a naplóban | Hiányzott a tétrakás előtti duplikáció-szűrő és a meccsszintű eredményzárolás. | 🟢 **JAVÍTVA** |
| **BUG-005** | 📱 Szelvény | Szelvény eltérés: délután más meccsekkel játszott az AI, mint amit a feleség megkapott | Nem volt napi zárolás; a háttérciklusok felülírták a délelőtti szelvényt. | 🟢 **JAVÍTVA** |
| **BUG-006** | 🧾 Lottózó | Tippmix Kötéstiltás / A terminál kidobta a szelvényt | Az AI nem vette figyelembe a Szerencsejáték.hu `minKotes` (kötési minimum) szabályát. | 🟢 **JAVÍTVA** |
| **BUG-007** | 🔄 UI / UX | A mobilos "Frissítés" gomb lecserélte az aznapi szelvényt | A gomb a teljes meccsgeneráló motort hívta meg ahelyett, hogy csak képernyőt töltött volna újra. | 🟢 **JAVÍTVA** |

---

## 🔍 RÉSZLETES HIBA- ÉS JAVÍTÁSI LEÍRÁSOK

### 🟢 BUG-001: Lovi Kincsem+ Alaptét és Futam Adatok
* **Észrevétel:** *"azt mondja, már nem 600 az alaptét! nem jó adatokat kértél le a mai futam a prix de saint volt..."*
* **Gyökérok:** A rendszer a korábbi 600 Ft-os tesztadatokkal indult el.
* **Elvégzett Javítás:**
  - Átállítva a hivatalos **800 Ft-os alaptétre** (Flexi 50% = 400 Ft).
  - Integrálva a valós napi futamok (Saint-Cloud, Deauville) és a PMU hivatalos befutói.
  - A Lovi átkerült egy tiszta információs lapra, így nem von le a költségvetésből.

---

### 🟢 BUG-002: Grafikon és KPI Kártya Eltérés
* **Észrevétel:** *"Nézd át a grafikont, és az összeget a kijelzőn. Melyik kijelző pontosan mit és miért mutat, mert nem egyezik"*
* **Gyökérok:** A felső KPI kártya a teljes vagyont (Széf + Aktív tőke = 2 138 385 Ft) mutatta, míg az ApexChart csak az aktív játéktőkét (137 185 Ft) ábrázolta a profit-zárolás után.
* **Elvégzett Javítás:**
  - 3-vonalas többgörbés grafikon bevezetése: 🟢 Összes Vagyon, 🔒 Széf, 🔵 Aktív tőke.
  - A Drawdown számítás átállítva a teljes vagyonra, így a profit-zárolást nem kezeli veszteségként.

---

### 🟢 BUG-003: Teniszben Kapus és 2:2 Döntetlen
* **Észrevétel:** *"Tenisz meccsen nincsen kapus?! nem bullshit a sok szöveg? vagy tévedek?"*
* **Gyökérok:** Az `adaptive_learning.py` és `settlement.py` kódokban fix focis kifejezések szerepeltek teniszmeccseknél is.
* **Elvégzett Javítás:**
  - Tenisz és asztalitenisz esetén az eredmény szigorúan szettekre megy (`2:0`, `2:1`, `0:2`, `1:2`), **nincs döntetlen (X)**.
  - A hibaelemző kizárólag szervastatisztikát (1. szerva %, bréklabda-kihasználás) elemez teniszben.
  - 25 korábbi tenisz tudásbázis bejegyzés kitakarítva és javítva az adatbázisban.

---

### 🟢 BUG-004: Duplikált Meccsek és Eltérő Végeredmények
* **Észrevétel:** *"Van olyan meccs, amit kétszer tesz meg az app?! ... sőt találtam olyat is, aminek ugyanazon meccsszámon más lett a kimenetele"*
* **Gyökérok:** Az Auto-Pilot újrafutásakor nem ellenőrizte, hogy a meccs már meg van-e téve, és a lezáráskor minden tét külön sorsolt eredményt.
* **Elvégzett Javítás:**
  - Szigorú duplikáció-gátló: ha egy meccsre már létezik nyitott vagy lezárt szelvény, az AI **automatikusan átugorja**.
  - Meccs-szintű eredményzárolás: 1 mérkőzéshez pontosan 1 hivatalos eredmény rögzül az adatbázisban.

---

### 🟢 BUG-005: Szelvény Eltérés (Két Külön Világ Felszámolása)
* **Észrevétel:** *"a feleségem lekért szelvényeket.. utána megnézte a fogadási listát.. és full más meccsekkel játszott az AI... nem dicsekedhet olyan nyereménnyel, amit nem is ajánlott"*
* **Gyökérok:** Az AI a háttérben percenként futtatott virtuális ciklusokat, felülírva a reggeli valós szelvényt.
* **Elvégzett Javítás:**
  - **Napi 1 Hivatalos Szelvény:** Reggel 06:00-kor legenerálva és egész napra bebetonozva.
  - **Tiszta Lap (Clean Slate):** 100 000 Ft-os valós kezdőtőke visszaállítva, fantom-tétek törölve.
  - Az AI kizárólag azokkal a meccsekkel növeli a tőkét, amit a feleségnek kiajánlott!

---

### 🟢 BUG-006: Tippmix Kötéstiltás / Terminál Hiba
* **Észrevétel:** *"mondta, hogy tilos kötésben rakni.. Namost a gép kidobta a szelvényt a lottózóban, mert azt a meccset csak kötésben lehet rakni"*
* **Gyökérok:** A Szerencsejáték Zrt. kisebb meccsekre (pl. ITF tenisz) minimum 3-as kötést ír elő (`minKotes = 3`). Az AI mégis önálló játékra javasolta őket.
* **Elvégzett Javítás:**
  - A `strategy/formula_library.py`-ban beépítve a `validate_terminal_minkotes` ellenőrző.
  - Ha az AI önálló játékot javasol, **kiszűri az összes `minKotes > 1` meccset**.
  - 4 meccs esetén 3/4-es Rendszerkombinációt (System Bet) javasol, amit a terminál mindig elfogad, és 1 hiba esetén is nyer!

---

### 🟢 BUG-007: Zavart Keltő "🔄 Frissítés" Gomb a Mobilon
* **Észrevétel:** *"akkor lekerül a frissités gomb ami összezavar mindent?"*
* **Gyökérok:** A gomb a `run-cycle` végpontot hívta meg, ami napközben új meccseket generált a meglévők helyett.
* **Elvégzett Javítás:**
  - A gomb átnevezve **`🔄 Újratöltés`**-re, ami a `safeReloadPlayerView()` függvénnyel csak a képernyőt frissíti, de nem nyúl a szelvényekhez.

---

### 🟢 BUG-008: V-Sport / E-Sport Real-Time Kétsebességes Követés (Jegy #9)
* **Észrevétel:** *"Az automata üzem, autopilot 30p.. de nem lehet realtime a vsport, ha csak 30 percenként frissit? Nem kéne legalább a vsportot sűrűbben kérdezni?"*
* **Gyökérok:** Az Auto-Pilot 30 perces ciklusa a hagyományos meccsekhez igazodott, így a 3 percenként pörgő virtuális sport predikció lemaradt a valóságtól.
* **Elvégzett Javítás:**
  - Kétsebességes háttérmotor beépítve a `dashboard/server.py`-ba:
    - **⚡ V-Sport / E-Sport:** Dedikált **2 perces (120 mp)** valós idejű ingyenes SZRT lekérdező ciklus (`vsport_realtime_stream_worker`).
    - **⚽ Nagypályás Meccsek:** 30 perces általános vizsgálat és **23:00-s esti hivatalos elszámolás**.
  - A színes 🔵 / 🟡 / 🔴 predikciós pötty most már 100%-ban élő és valós idejű a pult előtt!

---

## 📱 HOGYAN HASZNÁLD A BEÉPÍTETT HIBAJELENTŐT?
1. Nyisd meg a telefont vagy az irányítópultot: **http://localhost:8000** vagy **/player**.
2. Kattints a jobb felső sarokban lévő **`[ 🐛 Hiba ]`** gombra.
3. Írd be a kategóriát és a hibaleírást, majd kattints a **`Mentés`** gombra.
4. A hiba bekerül az adatbázisba, és azonnal láthatóvá válik!
