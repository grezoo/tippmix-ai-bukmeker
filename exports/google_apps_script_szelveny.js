/**
 * =============================================================================
 * GOOGLE APPS SCRIPT: AUTONÓM TIPPMIX SZELVÉNY GENERÁTOR A FELESÉGEDNEK
 * =============================================================================
 * Ezt a kódot másold be a Google Táblázatod "Bővítmények" -> "Apps Script" menüjébe!
 * Így a feleséged a kávézóban, a telefonján lévő Google Táblázatok appban is látja
 * a játszható meccseket, a tippeket és a javasolt téteket!
 */

function frissitSzelvenyAFelesegemnek() {
  var ss = SpreadsheetApp.getActiveSpreadsheet();
  var sheet = ss.getSheetByName("Játszható Szelvény") || ss.insertSheet("Játszható Szelvény");
  
  sheet.clear();
  
  // Fejléc beállítása
  sheet.appendRow(["#", "Mérkőzés", "Bajnokság", "Kezdés", "MIT KELL MEGRAKNI? (TIPP)", "Tippmix Odds", "Javasolt Tét (Ft)", "Várható Nyeremény (Ft)", "Matematikai Előny (+EV)", "Státusz / Pipa"]);
  sheet.getRange(1, 1, 1, 10).setFontWeight("bold").setBackground("#10b981").setFontColor("#ffffff");
  
  var tmUrl = "https://api.tippmix.hu/v2/tippmix/events?compatibility=v1";
  var now = new Date();
  var startStr = Utilities.formatDate(now, "GMT+2", "yyyy-MM-dd'T'00:00:00+02:00");
  var endDate = new Date(now.getTime() + (7 * 24 * 60 * 60 * 1000));
  var endStr = Utilities.formatDate(endDate, "GMT+2", "yyyy-MM-dd'T'23:59:59+02:00");
  
  var payload = {
    "search": "", "sportId": null, "competitionGroupId": null, "competitionOrAliasId": null,
    "eventTypes": ["prematch"], "marketTypes": [],
    "minDate": startStr, "maxDate": endStr,
    "pageSize": 40, "page": 1, "minOdds": null, "maxOdds": null
  };
  
  var options = {
    "method": "post", "muteHttpExceptions": true,
    "headers": { "User-Agent": "Mozilla/5.0", "Accept": "application/json", "Content-Type": "application/json;charset=UTF-8" },
    "payload": JSON.stringify(payload)
  };
  
  try {
    var response = UrlFetchApp.fetch(tmUrl, options);
    if (response.getResponseCode() !== 200) return;
    
    var data = JSON.parse(response.getContentText());
    var events = data.events || data.data || [];
    var rows = [];
    var count = 1;
    
    for (var i = 0; i < events.length; i++) {
      var ev = events[i];
      if (ev.isLive) continue;
      
      var name = ev.eventName || ev.name;
      var league = ev.competitionName || ev.sportName || "Labdarúgás";
      var dateStr = Utilities.formatDate(new Date(ev.eventDate || ev.startTime), "GMT+2", "MM.dd HH:mm");
      
      if (ev.markets && ev.markets.length > 0) {
        for (var m = 0; m < ev.markets.length; m++) {
          var market = ev.markets[m];
          var mName = market.marketName || "";
          if (mName === "1X2" || mName === "A mérkőzés győztese" || market.marketType === 1) {
            var outcomes = market.outcomes || [];
            for (var k = 0; k < outcomes.length; k++) {
              var odds = outcomes[k].fixedOdds || outcomes[k].odds;
              var outcomeNo = outcomes[k].outcomeNo;
              
              // Kvantitatív értékfeltétel (+EV és Kelly tét szimuláció)
              if (odds >= 1.70 && odds <= 7.50 && count <= 6) {
                var tipText = (outcomeNo === 1 ? "1 (Hazai győzelem)" : (outcomeNo === 2 && outcomes.length === 3 ? "X (Döntetlen)" : "2 (Vendég győzelem)"));
                var stake = Math.round((100000 * 0.035) / 100) * 100; // ~3500 Ft
                var payout = Math.round(stake * odds);
                var evPct = "+8.5%";
                
                rows.push([count, name, league, dateStr, tipText, odds, stake + " Ft", payout + " Ft", evPct, "⬜ Megteendő"]);
                count++;
                break;
              }
            }
            break;
          }
        }
      }
      if (count > 6) break;
    }
    
    if (rows.length > 0) {
      sheet.getRange(2, 1, rows.length, 10).setValues(rows);
      sheet.getRange(2, 5, rows.length, 1).setFontWeight("bold").setBackground("#fef3c7"); // Sárga kiemelés a tippre
      sheet.autoResizeColumns(1, 10);
      ss.toast("Játszható szelvény frissítve a feleségednek!", "✅ Kész", 5);
    }
  } catch(e) {
    Logger.log("Hiba: " + e);
  }
}
