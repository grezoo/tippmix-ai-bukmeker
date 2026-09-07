import time
import urllib.request
import xml.etree.ElementTree as ET
import logging
from typing import List, Dict, Any

logger = logging.getLogger(__name__)

CACHE_TTL_SECONDS = 900  # 15 minutes cache

class SportsNewsAggregator:
    def __init__(self):
        self.cached_news: Dict[str, Any] = {}
        self.last_fetched: float = 0.0

    def get_news(self) -> Dict[str, Any]:
        now = time.time()
        if self.cached_news and (now - self.last_fetched < CACHE_TTL_SECONDS):
            return self.cached_news

        try:
            feed_data = self._fetch_all_feeds()
            if feed_data and len(feed_data.get("all_articles", [])) > 0:
                self.cached_news = feed_data
                self.last_fetched = now
                return self.cached_news
        except Exception as e:
            logger.warning(f"Error fetching live feeds, using curated fallback: {e}")

        if not self.cached_news:
            self.cached_news = self._get_fallback_news()
            self.last_fetched = now
        return self.cached_news

    def _fetch_all_feeds(self) -> Dict[str, Any]:
        articles_hu = []
        articles_intl = []

        # 1. Nemzeti Sport / Magyar Foci RSS
        try:
            req = urllib.request.Request(
                "https://www.nemzetisport.hu/rss/labdarugas",
                headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
            )
            with urllib.request.urlopen(req, timeout=4) as res:
                xml_data = res.read()
                root = ET.fromstring(xml_data)
                for item in root.findall("./channel/item")[:8]:
                    title = item.findtext("title", "")
                    link = item.findtext("link", "")
                    desc = item.findtext("description", "")
                    pub_date = item.findtext("pubDate", "")
                    clean_desc = re_clean_html(desc)
                    if title:
                        articles_hu.append({
                            "title": title,
                            "link": link,
                            "summary": clean_desc[:180] + ("..." if len(clean_desc) > 180 else ""),
                            "source": "Nemzeti Sport Labdarúgás",
                            "category": "Magyar Foci & NB1",
                            "pub_date": pub_date,
                            "badge": "🇭🇺 NB1 & MLSZ",
                            "badge_color": "emerald"
                        })
        except Exception as e:
            logger.debug(f"NSO RSS fetch failed: {e}")

        # 2. Csakfoci RSS
        try:
            req = urllib.request.Request(
                "https://www.csakfoci.hu/feed",
                headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
            )
            with urllib.request.urlopen(req, timeout=4) as res:
                xml_data = res.read()
                root = ET.fromstring(xml_data)
                for item in root.findall("./channel/item")[:6]:
                    title = item.findtext("title", "")
                    link = item.findtext("link", "")
                    desc = item.findtext("description", "")
                    pub_date = item.findtext("pubDate", "")
                    clean_desc = re_clean_html(desc)
                    if title:
                        articles_hu.append({
                            "title": title,
                            "link": link,
                            "summary": clean_desc[:180] + ("..." if len(clean_desc) > 180 else ""),
                            "source": "Csakfoci Hírportál",
                            "category": "Magyar & Nemzetközi",
                            "pub_date": pub_date,
                            "badge": "⚡ Csakfoci",
                            "badge_color": "amber"
                        })
        except Exception as e:
            logger.debug(f"Csakfoci RSS fetch failed: {e}")

        # 3. BBC Sport Football RSS (Top International)
        try:
            req = urllib.request.Request(
                "https://feeds.bbci.co.uk/sport/football/rss.xml",
                headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
            )
            with urllib.request.urlopen(req, timeout=4) as res:
                xml_data = res.read()
                root = ET.fromstring(xml_data)
                for item in root.findall("./channel/item")[:8]:
                    title = item.findtext("title", "")
                    link = item.findtext("link", "")
                    desc = item.findtext("description", "")
                    pub_date = item.findtext("pubDate", "")
                    clean_desc = re_clean_html(desc)
                    if title:
                        articles_intl.append({
                            "title": title,
                            "link": link,
                            "summary": clean_desc[:180] + ("..." if len(clean_desc) > 180 else ""),
                            "source": "BBC Sport Football",
                            "category": "Nemzetközi Topfoci",
                            "pub_date": pub_date,
                            "badge": "🌍 Nemzetközi",
                            "badge_color": "blue"
                        })
        except Exception as e:
            logger.debug(f"BBC Sport RSS fetch failed: {e}")

        quant_articles = self._get_curated_quant_articles()
        mlsz_curated = self._get_curated_mlsz_articles()

        all_hu = (articles_hu + mlsz_curated)[:12]
        all_intl = (articles_intl + self._get_curated_intl_articles())[:12]

        ticker_items = [a["title"] for a in all_hu[:5]] + [a["title"] for a in all_intl[:5]]

        return {
            "ticker": ticker_items,
            "magyar_foci": all_hu,
            "nemzetkozi": all_intl,
            "kvant_olvasmanyok": quant_articles,
            "all_articles": all_hu + all_intl + quant_articles,
            "last_updated": time.strftime("%Y-%m-%d %H:%M")
        }

    def _get_curated_mlsz_articles(self) -> List[Dict[str, Any]]:
        return [
            {
                "title": "MLSZ Fegyelmi és Játékvezetői Körkép az OTP Bank Liga őszi szezonjában",
                "link": "https://mlsz.hu",
                "summary": "A Magyar Labdarúgó Szövetség legfrissebb versenykiírási és fegyelmi határozatai, sárga lapos eltiltások és mérkőzés-ellenőri jelentések a hétvégi fordulóra.",
                "source": "MLSZ Hivatalos",
                "category": "MLSZ & Szövetség",
                "pub_date": "Legfrissebb",
                "badge": "🏛️ MLSZ Hivatalos",
                "badge_color": "emerald"
            },
            {
                "title": "Magyar Válogatott Hírek: Nemzetek Ligája felkészülés és a légiósok formája",
                "link": "https://valogatott.mlsz.hu",
                "summary": "Marco Rossi szövetségi kapitány stábjának elemzései a nemzetközi ligákban szereplő magyar játékosok játékperceiről, fizikai állapotáról és taktikai beilleszkedéséről.",
                "source": "MLSZ Válogatott Portál",
                "category": "Magyar Válogatott",
                "pub_date": "Heti Összefoglaló",
                "badge": "🇭🇺 Válogatott",
                "badge_color": "rose"
            },
            {
                "title": "NB1 Elemző Műhely: xG eloszlás, hazai pálya előny és a döntetlen-arány",
                "link": "https://mlsz.hu/bajnoksagok",
                "summary": "Statisztikai mélyfúrás a hazai bajnokság gólszerzési hatékonyságáról: miért tér el a magyar bajnoki meccsek döntetlen-valószínűsége a Premier League átlagától?",
                "source": "Autonóm Kvantitatív Műhely",
                "category": "Taktika & Elemzés",
                "pub_date": "2026. Szeptember",
                "badge": "📊 Elemző Műhely",
                "badge_color": "purple"
            }
        ]

    def _get_curated_intl_articles(self) -> List[Dict[str, Any]]:
        return [
            {
                "title": "UEFA Bajnokok Ligája és Európa Liga: Taktikai előzetes és rotációs kockázatok",
                "link": "https://www.uefa.com/uefachampionsleague/",
                "summary": "Hogyan forgatják az európai elitklubok (Manchester City, Real Madrid, Bayern) a keretet a bajnoki és BL-meccsek között, és mikor érdemes ellenük fogadni?",
                "source": "UEFA Champions League",
                "category": "Bajnokok Ligája",
                "pub_date": "Kiemelt",
                "badge": "⭐ Bajnokok Ligája",
                "badge_color": "blue"
            },
            {
                "title": "Premier League Sérülésjelentés & Eltiltás Figyelő a Hétvégi Rangadók Előtt",
                "link": "https://www.premierleague.com",
                "summary": "Az angol első osztály hivatalos sérültlistája: a kulcsjátékosok kiesése drasztikusan elmozdítja a piaci ázsiai hendikep és gólhatár vonalakat.",
                "source": "Premier League Official",
                "category": "Premier League",
                "pub_date": "Heti Frissítés",
                "badge": "🦁 Premier League",
                "badge_color": "amber"
            }
        ]

    def _get_curated_quant_articles(self) -> List[Dict[str, Any]]:
        return [
            {
                "title": "Dixon-Coles Biváriáns Poisson Modell a Gyakorlatban: Alacsony Gólszámú Meccsek Korrekciója",
                "link": "https://en.wikipedia.org/wiki/Modelling_association_football_scores_and_inefficiencies_in_the_football_betting_market",
                "summary": "Miért bukik el az egyszerű Poisson-eloszlás a 0-0, 1-0 és 0-1-es eredményeknél? A Dixon-Coles korrekciós faktor és a függőségi paraméter szerepe a futballfogadásban.",
                "source": "Kvantitatív Szakirodalom",
                "category": "Matematikai Modellezés",
                "pub_date": "Klasszikus Tanulmány",
                "badge": "🧠 Dixon-Coles",
                "badge_color": "purple"
            },
            {
                "title": "A Pinnacle Záró Odds (CLV) Mint a Valódi Valószínűség Legjobb Ismert Becslője",
                "link": "https://www.pinnacle.com/en/betting-resources/betting-strategy/closing-line-value",
                "summary": "Hogyan bizonyította a pénzügyi közgazdaságtan a hatékony piac elméletét a sportfogadásban: ha hosszú távon megvered a záró oddspiacot, garantált a matematikai profit (+EV).",
                "source": "Pinnacle Research",
                "category": "Piaci Hatékonyság",
                "pub_date": "Szakmai Alapmű",
                "badge": "💹 CLV Szabály",
                "badge_color": "emerald"
            },
            {
                "title": "Opta xG (Várható Gólok) és PSxG (Kapura Tartó Lövések Minősége) a Bukmékeri Oddsok Ellen",
                "link": "https://theanalyst.com/eu/2021/07/what-is-expected-goals-xg/",
                "summary": "Egy csapat lőtt góljainak száma csalóka. A regresszió az átlaghoz: hogyan találunk túlárazott favoritokat az xG és a tényleges szerzett pontok különbségéből?",
                "source": "The Analyst (Opta)",
                "category": "Modern Metrikák",
                "pub_date": "Kiemelt Elemzés",
                "badge": "⚽ Opta xG",
                "badge_color": "amber"
            },
            {
                "title": "Nassim Taleb Barbell (Súlyzó) Stratégiája a Tőkevédelemben és Fogadásban",
                "link": "https://en.wikipedia.org/wiki/Antifragile_(book)",
                "summary": "Kerüljük el a középutas, ál-biztonságos megoldásokat. 95% ultra-biztonságos tőkevédelem és 5% aszimmetrikus, hatalmas hozamú opciók: a véletlen kezelése csődkockázat nélkül.",
                "source": "Antifragile & Risk Mgmt",
                "category": "Kockázatkezelés",
                "pub_date": "Tőkevédelmi Esszé",
                "badge": "⚖️ Barbell Tőke",
                "badge_color": "rose"
            }
        ]

    def _get_fallback_news(self) -> Dict[str, Any]:
        curated_mlsz = self._get_curated_mlsz_articles()
        curated_intl = self._get_curated_intl_articles()
        curated_quant = self._get_curated_quant_articles()
        all_art = curated_mlsz + curated_intl + curated_quant
        return {
            "ticker": [a["title"] for a in all_art[:6]],
            "magyar_foci": curated_mlsz,
            "nemzetkozi": curated_intl,
            "kvant_olvasmanyok": curated_quant,
            "all_articles": all_art,
            "last_updated": time.strftime("%Y-%m-%d %H:%M")
        }

def re_clean_html(raw_html: str) -> str:
    import re
    clean = re.sub(r'<.*?>', '', raw_html)
    clean = clean.replace('&nbsp;', ' ').replace('&quot;', '"').replace('&amp;', '&').replace('&#8211;', '–')
    return ' '.join(clean.split())

sports_news_service = SportsNewsAggregator()
