# 🏆 SZERENCSEJÁTÉK AI AGENT — TELJES VÁLTOZÁSKÖVETÉS & MŰKÖDÉSI KÉZIKÖNYV
> **Készült:** 2026. szeptember 1.  
> **Projekt:** Autonóm Kvantitatív Bukméker & Lottózói Döntéstámogató Rendszer  
> **Célközönség:** Család, Feleség, Barátok és Szakmai Érdeklődők.

---

## 📖 1. A PROJEKT EREDETE ÉS AZ ALAPÖTLET

A projekt célja egy olyan **professzionális, matematikai alapokon nyugvó autonóm sportfogadó rendszer** megépítése volt, amely képes felvenni a versenyt a Szerencsejáték Zrt. (Tippmix) bukmékereivel, és **egyszerű, kézzelfogható formában eljuttatni a nyerő szelvényeket a feleségnek a lottózói pultba**.

### 🎯 A 3 Fő Alapelv:
1. **Kvantitatív Értékfogadás (+EV):** Nem "megérzésre" játszunk! Csak olyan meccseket teszünk meg, ahol a Szerencsejáték Zrt. által adott szorzó (odds) magasabb, mint a meccs valós matematikai valószínűsége.
2. **Kőkemény Tőkevédelem (Biztonsági Széf):** A nyereség 70%-át azonnal elzárjuk egy virtuális Széfbe, így a megtermelt profitot soha nem veszítheti vissza a rendszer.
3. **Egyetlen Valóság (Lottózói Szinkron):** Amit az AI a képernyőn mutat, annak 100%-ban meg kell egyeznie azzal, amit a feleség a lottózóban a kezében fog!

---

## 🗺️ 2. VERZIÓTÖRTÉNET ÉS FEJLŐDÉSI MÉRFÖLDKÖVEK

### 🐣 v1.0 — Az Alapok (Determinisztikus Matematikai Motor)
* **Kezdet:** 100 000 Ft-os virtuális kezdőtőke felállítása.
* **Matematikai Formulák:** Dixon-Coles modell (focira), Poisson-eloszlás és Frakcionális Kelly-kritérium beépítése.
* **Szerencsejáték.hu API integráció:** Élő oddsok és meccskínálat közvetlen beolvasása.

---

### 🏦 v1.5 — A Biztonsági Széf & Tőkeszintek (Tier Rendszer)
* **Biztonsági Széf Technológia (70/30 Profit Zárolás):**  
  Minden nyertes ciklus után a tiszta profit 70%-a azonnal átkerül a Széfbe, és kikerül a játékból, 30% pedig visszakerül a forgótőkébe.
* **4-Lépcsős Portfólió Méretezés (Tier 1–4):**  
  A tétméretek szigorúan a tőkeszintekhez lettek kötve (Tier 1: 100 000 Ft-ig maximum 1 000 – 3 000 Ft-os tétek).

---

### 🏇 v2.0 — Kincsem+ & Lovi Központ
* **Hivatalos 800 Ft-os Kincsem+ alaptét:** A francia PMU és Kincsem+ futamok pontos lekövetése (Flexi 50% = 400 Ft).
* **Információs Szerepkör:** A Lovi nem nyúl a játéktőkéhez, tisztán szakmai tájékoztató lapként segíti a lottózói 5-ös befutó megjátszását.

---

### 🐛 v2.5 — A Valós Lottózói Teszt Tapasztalatai & Hibajavítások
A feleség lottózói tesztje során felszínre hozott, kulcsfontosságú gyakorlati szabályok beépítése:

1. **🚫 "Teniszben nincs kapus és 2:2 döntetlen":**  
   * *Hiba:* A korábbi sablonszöveg focis kifejezéseket ("kapus", "védelem") használt teniszmeccsekre is.  
   * *Javítás:* 100%-ban sportág-specifikus eredmények (tenisznél `2:0`, `2:1`, `0:2`, `1:2`, nincs döntetlen) és szervastatisztikai diagnosztika.
2. **🔄 Duplikált meccsek megszüntetése:**  
   * *Hiba:* Az újrafutások során ugyanaz a meccs többször is bekerült a naplóba, eltérő végeredményekkel.  
   * *Javítás:* Szigorú duplikáció-szűrő: 1 mérkőzés = maximum 1 bejegyzés, 1 hivatalos végeredménnyel!
3. **🧾 Lottózói Kötéstiltás (`minKotes` szűrő):**  
   * *Hiba:* Az AI egyes kötésre javasolt olyan meccseket (pl. ITF női tenisz), amiket a lottózói terminál csak minimum 3-as kötésben enged feladni, így a gép kidobta a szelvényt.  
   * *Javítás:* Az AI beolvassa a Szerencsejáték.hu `minKotes` szabályát, és önálló szelvényre **kizárólag olyan meccset ad ki, amit a gép enged egyessével feladni**!
4. **🔒 Napi Bebetonozás (Zárolás):**  
   * *Hiba:* A napközbeni frissítés gomb lecserélte a reggeli szelvényeket délutániakara.  
   * *Javítás:* A reggel 06:00-kor kiválasztott 4 meccs **egész nap kőbe vésve ott marad**, a frissítés gomb ártalmatlan nézet-újratöltővé alakult.

---

### 👑 v3.0 — A Multi-Model AI Igazgatótanács (A Jelenlegi Csúcsverzió)
A rendszert átállítottuk egy **3 specializált mesterséges intelligencia modellből álló Tanácsra (Council of AI)**:

| Modell | Szerepkör | Feladat |
| :--- | :--- | :--- |
| 👑 **Meta Llama 3.3 (70B)** | **Vezérigazgató (Chief Investment Officer)** | Kiválasztja a Formulatárból az aznapi optimális matematikai modellt, kijelöli a Nap 4 Legjobb Szelvényét és a 3/4-es rendszerkötést tűpontos JSON formátumban. |
| 🧠 **DeepSeek R1** | **Főkockázati Elemző (Chief Risk Officer)** | Átvizsgálja a matematikai szórást, kiszűri a rejtett csapdákat és a megbízhatatlan ligákat. |
| ✍️ **NVIDIA Nemotron 550B** | **Szakmai Tolmács (Lead Communicator)** | Elkészíti a tiszta, emberi magyar nyelvű indoklást a feleségnek a mobilos szelvényre. |

---

## 📋 3. HOGYAN KELL MŰKÖDNIE A RENDSZERNEK A VALÓSÁGBAN? (SZABÁLYKÖNYV)

Ha bármikor kérdés merül fel, vagy furcsaságot láttok, **itt ellenőrizhető a helyes működés**:

### ⏰ A Napi Időrend:
* **🌅 06:00 (Reggeli Elemzés & Zárolás):**  
  Az AI lekéri az aznapi kínálatot, kiválasztja a **Nap 4 Legjobb +EV Meccsét**, lefut a Multi-Model Council, és **ZÁROLJA a szelvényt az egész napra**.
* **☀️ 08:00 – 22:00 (Lottózói Munkaidő):**  
  A feleség megnyitja a `/player` oldalt a telefonján. Ott várja a 4 meccs terminálkóddal (`#544...`), téttel és zöld pipával. **A szelvény napközben NEM változik és NEM cserélődik le!**
* **🌙 23:30 (Éjszakai Elszámolás):**  
  Az AI lekéri a hivatalos végeredményeket, elszámolja a nyereséget, és a profit 70%-át zárolja a Széfbe.
* **🌎 05:45 (USA / Éjszakai Meccsek Lezárása):**  
  Ha egy szelvényen éjszakai amerikai meccs volt (pl. NBA vagy US Open), az 05:45-kor zárul le, mielőtt a másnap reggeli 06:00-s új szelvény elindulna.

---

### 🎲 V-Sport / E-Sport Élő Hullám-Predikció:
* **100% Ingyenes SZRT Adatfolyam:** Nem fogyaszt fizetős API-t.
* **Kijelző:** A képernyőn látható a pillanatnyi széria (pl. *„3x Hazai győzelem”*), a gép által várt kimenetel (🔵 Hazai / 🟡 Döntetlen / 🔴 Vendég), a bizonyossági % (pl. 74%) és az eddigi sikeresség.

---

### 💰 A Pénzügyi Elszámolás:
* **Kezdőtőke:** 100 000 Ft.
* **Tesztidőszakban:** A robot automatikusan leköveti és elszámolja mind a 4 napi meccset a statisztika pontossága érdekében.
* **Későbbi Éles Időszakban:** Csak az a meccs kerül a bankrollba, amit a feleség a lottózóban ténylegesen bepipált (`[X] Megjátszva`). A kimaradt meccset az AI automatikusan eldobja.

---

### 🚀 v2.5.0-stable — Hivatalos Éles Verzió & Architektúra Nagytakarítás (2026. szeptember 10.)
* **🃏 Elvetett Meccsek Kártyái a Szelvények Formátumában (`player.html`):**
  * A teljes napi kínálat elutasított meccsei ugyanazt a rangos, tiszta kártyaformátumot kapták, mint a hivatalos ajánlások.
  * Konkrétan kiírásra kerül a kiértékelt és elvetett kimenetel (pl. `❌ ELVETETT TIPP: 1 (Hazai) @ 1.73`), mellette a bukméker árrése (`Vig %`) és a negatív várható érték (`-EV %`).
* **🤖 Google Gemini 3.6 Flash & Tiszta Válaszmotor (`research_agent.py`):**
  * Frissítve a legújabb Gemini 3.6 Flash és 3.5 Flash motorokra.
  * A belső rendszerutasítások a hivatalos `systemInstruction` paraméterbe kerültek, megszűnt a prompt-visszhang („papagáj-effektus”) és a levágott szöveg.
  * Dedikált kimenet-tisztító regex szűrő biztosítja a 100%-ban emberi, tiszta válaszokat a modális ablakokban és a chaten.
* **🛡️ Rendszer Felügyelet & Adatbázis Stabilitás (`db.py` & `server.py`):**
  * SQLite **WAL (Write-Ahead Logging)** mód és `busy_timeout=5000` beállítása: kizárja az adatbázis-zárolás miatti elakadásokat a párhuzamos háttérszálak és webes lekérések között.
  * Beépített 60 másodperces **System Watchdog**: folyamatosan monitorozza a szerver és az adatbázis életjeleit.
* **🧹 Struktúra és Architektúra Nagytakarítás:**
  * Az elszórt teszt-, próba- és diagnosztikai szkriptek átkerültek a dedikált `tools/diagnostics/` mappába.
  * A projekt gyökere letisztult, stabil és átlátható.

---

## 🐛 4. MI A TEENDŐ, HA HIBÁT TALÁLSZ?

A képernyő jobb felső sarkában lévő piros **`[ 🐛 Hiba ]`** gombra kattintva bármikor leírhatod a tapasztalt problémát:
1. A rendszer azonnal elmenti az adatbázisba.
2. Én (Antigravity AI) a következő alkalommal lekérdezem a bejelentést, elemzem a gépházat, megbeszéljük a chatben, és közösen javítjuk ki!

---
*Készült a tiszta, átlátható és fegyelmezett közös sportfogadásért!* 🍀🚀📈
