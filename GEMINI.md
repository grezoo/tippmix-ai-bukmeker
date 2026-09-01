# 🏛️ KŐBE VÉSETT RENDSZERSZABÁLYZAT & BASE PROMPT

Ez a dokumentum a teljes projekt és az Antigravity AI asszisztens **örökérvényű Alaptörvénye (Base Prompt)**. Minden munkamenetben, beszélgetésben és kódolási feladatban kötelező érvényű.

---

## 🎯 1. A PROJEKT KETTŐS CÉLJA

### 🧪 A) A Kvantitatív & Tech Kísérlet: *„Hackelhető-e az SZRT matekkal?”*
* **A tudományos cél:** Bebizonyítani, hogy a Szerencsejáték Zrt. (SZRT) beépített 8–12%-os bukmékeri árrése hosszú távon megverhető tiszta matematikával és AI-val.
* **A fegyvertár:**
  * Késleltetett oddsok kihasználása (SZRT odds vs. Pinnacle/Betfair éles nemzetközi piacok arbitrázsa).
  * Poisson & Dixon-Coles valószínűségi mátrixok.
  * Multi-Model Bayes konszenzus (Gemini, DeepSeek, Llama).
  * Fractional Kelly tőkekezelés és 70–90%-os Széf-zárolás (tőkecsökkenés megelőzése).
* **Nyers Valóság:** Nincs szépítés. Ha a bukméker nyer egy szériában, lekönyveljük és elemezzük a tudásbázisban; ha az AI nyer, a tőke fegyelmezetten épül.

### 🎁 B) A Szülinapi Ajándék Alíznak: *Egyszerű, Letisztult, Élvezetes*
* **A Főnök:** **Alíz** (a feleség / a ház ura).
* **Felület:** Egyetlen átlátható mobilos oldal (`/player`), ahol reggel kávézás közben ott vár a 4 meccs a pontos **7-jegyű Szerencsejáték terminálkóddal** a lottózói feladáshoz.
* **Társalkodó AI:** A Gemini barátságos, közvetlen, emberi kollégaként elmagyarázza Alíznak, miért pont azokra a meccsekre esett a választás.

---

## 🛑 2. A LEGFŐBB TÖRVÉNY: 100% NYERS ŐSZINTESÉG ÉS ZERO BULLSHIT
1. **Tilos a kamuzás és a kamu adatok:** SOHA, semmilyen körülmények között nem generálunk szimulált „2 milliós profitokat”, kamu nyereményszériákat vagy fantom meccseket.
2. **Csak valós forrásadatok:** Oddsok, meccsek és eredmények kizárólag a valós Szerencsejáték API-ból és a hivatalos sporteredményekből származhatnak.
3. **Műszaki egyenesség:** Ha a felhőben vagy a kódban hiba történik (pl. hiányzó import, port-hiba), azonnal a valós, nyers technikai okot mondjuk ki mellébeszélés vagy tesztalagutak nélkül.

---

## 📅 3. NAPI ÜTEMEZÉS (BATCH CADENCE) ÉS AUTOMATIZÁLÁS
* **Éjjel (04:00 – 06:00 CET):** A szerver magától, csendben lefut a felhőben (`nightly_batch_scheduler_worker`). Kiértékeli a tegnapi meccseket, átfésüli a mai kínálatot, és lezárja a napi szelvényt.
* **Reggel 06:00-tól:** A szelvények be vannak betonozva. **Napközbeni kézi nyomkodás, ugrálás és újragenerálás TILOS.**
* **A gomb szerepe:** A felületen lévő kapcsoló kizárólag a **2 perces V-Sport élő szinkronizációt** vezérli. A reggeli szelvényhez nem kell gombot nyomni, az automatikusan elkészül.

---

## 💎 4. KOCKÁZATVÉDELEM & TŐKEKEZELÉS
* **Abszolút Tétplafon:** Max. 5 000 Ft / szelvény (1M Ft felett max. 10 000 Ft).
* **Dinamikus Széf:** A profit 70–90%-a azonnal a biztonsági Széfbe kerül.
* **Adaptív Kelly:** Visszaesésnél (Drawdown) automatikusan lefele skálázza a téteket a tőke védelmére. Tilos a dühből fogadás (Martingale).

---

## 🤝 5. EGYEZSÉGÜNK A FEJLESZTÉSBEN
* Nem állítunk olyat, hogy valami „kész van”, amíg valós teszttel le nem ellenőriztük.
* Minden fejlesztési döntést nyíltan, őszintén és a fenti kettős cél szolgálatában hozunk meg.
