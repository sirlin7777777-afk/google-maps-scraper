

import json
import re
import urllib.parse
from dataclasses import dataclass, asdict
from typing import Optional, List
import tls_client


@dataclass
class Business:
    name: str = ""
    place_id: Optional[str] = None
    rating: Optional[float] = None
    reviews_count: Optional[int] = None
    category: Optional[str] = None
    address: Optional[str] = None
    phone: Optional[str] = None
    website: Optional[str] = None
    menu_url: Optional[str] = None
    reservation_url: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    hours: Optional[str] = None
    plus_code: Optional[str] = None


class GoogleMapsScraper:
    SEARCH_URL = "https://www.google.com/search"
    PLACE_URL = "https://www.google.com/maps/preview/place"

    @staticmethod
    def _unwrap_google_redirect(url: str) -> Optional[str]:
        try:
            if not isinstance(url, str) or not url.startswith("http"):
                return None
            u = url.lower()
            if "google.com/url" not in u:
                return None
            parsed = urllib.parse.urlparse(url)
            qs = urllib.parse.parse_qs(parsed.query)
            target = qs.get("q", [None])[0]
            if not target or not isinstance(target, str):
                return None
            # Some targets are double-encoded
            target = urllib.parse.unquote(target)
            if not target.startswith("http"):
                return None
            return target
        except Exception:
            return None
    
    def __init__(self, proxy: Optional[str] = None):
        self.client = tls_client.Session(client_identifier="chrome_120")
        if proxy:
            self.client.proxies = {"http": proxy, "https": proxy}
        
        self.headers = {
            "accept": "*/*",
            "user-agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/146.0.0.0 Safari/537.36",
            "accept": "*/*",
            "accept-language": "en-US,en;q=0.9",
        }
        self.session_id = None
        self.browser_validation = None
        self.client_data = None
        self.diversion_context = None
        self.viewport_width = None
        self.viewport_height = None
        self.zoom = None
        self.search_lat = None
        self.search_lng = None
        self._ech_counter = 0  
        self._first_pb = None  
    
    def search(self, query: str, location: Optional[str] = None, max_results: int = 20, fetch_details: bool = True) -> List[Business]:
       
        search_query = f"{query} {location}" if location else query
        
        self._init_session()
        
        businesses = self._search_query(search_query, max_results)
        
        if fetch_details:
            print(f"\nextracting details for {len(businesses)} businesses...")
          
        return businesses
    
    def _init_session(self):
        url = "https://www.google.com/maps"
        headers = {
            "accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "user-agent": self.headers["user-agent"],
        }
        response = self.client.get(url, headers=headers)
        
        html = response.text
        
        match = re.search(r'"([a-zA-Z0-9_-]{20,})"', html)
        if match:
            self.session_id = match.group(1)
        
        match = re.search(r'"viewport":\s*\[?\s*(\d+)\s*,\s*(\d+)', html)
        if match:
            self.viewport_width = int(match.group(1))
            self.viewport_height = int(match.group(2))
        
        if self.viewport_width == 0:
            match = re.search(r'innerWidth["\']?\s*[:=]\s*(\d+)', html)
            if match:
                self.viewport_width = int(match.group(1))
        if self.viewport_height == 0:
            match = re.search(r'innerHeight["\']?\s*[:=]\s*(\d+)', html)
            if match:
                self.viewport_height = int(match.group(1))
        
        if self.viewport_width == 0 or self.viewport_height == 0:
            match = re.search(r'\[\s*\d+\s*,\s*\d+\s*,\s*\d+\s*,\s*(\d+)\s*,\s*(\d+)\s*\]', html)
            if match:
                self.viewport_width = int(match.group(1))
                self.viewport_height = int(match.group(2))
        
        if self.viewport_width == 0:
            self.viewport_width = 863
        if self.viewport_height == 0:
            self.viewport_height = 756
        
        match = re.search(r'"zoom"\s*:\s*(\d+)', html)
        if match:
            self.zoom = int(match.group(1))
        
        if self.zoom == 0:
            match = re.search(r',(\d+)\]\s*,\s*\[\s*\d+\s*,\s*\d+\s*\]\s*\]', html)
            if match:
                self.zoom = int(match.group(1))
        
        if self.zoom == 0:
            self.zoom = 13
        
        match = re.search(r'"browser-validation"\s*:\s*"([^"]+)"', html)
        if match:
            self.browser_validation = match.group(1)
        
        match = re.search(r'x-browser-validation["\']?\s*:\s*["\']([^"\']+)["\']', html)
        if match:
            self.browser_validation = match.group(1)
        
        match = re.search(r'"client-data"\s*:\s*"([^"]+)"', html)
        if match:
            self.client_data = match.group(1)
        
        match = re.search(r'x-client-data["\']?\s*:\s*["\']([^"\']+)["\']', html)
        if match:
            self.client_data = match.group(1)
        
        match = re.search(r'"maps-diversion-context-bin"\s*:\s*"([^"]+)"', html)
        if match:
            self.diversion_context = match.group(1)
        
        self.headers["x-browser-validation"] = self.browser_validation
        self.headers["x-client-data"] = self.client_data
        self.headers["x-maps-diversion-context-bin"] = self.diversion_context
    
    def _build_pb_param(self, query: str, page: int = 1) -> str:
        w = self.viewport_width or 863
        h = self.viewport_height or 756
        z = self.zoom or 13
        
        lat = self.search_lat if self.search_lat else -14.235004
        lng = self.search_lng if self.search_lng else -51.92528
        
        page_prefix = "!4m12"
        
        pb = (
            f"{page_prefix}!1m3!1d53322.54967468734!2d{lng}!3d{lat}!"
            f"2m3!1f0!2f0!3f0!3m2!1i{w}!2i{h}!4f13.1!7i20!"
        )
        
       
        if page > 1:
            pb += "8i20!"
        
        pb += (
            f"10b1!12m25!1m5!18b1!30b1!31m1!1b1!34e1!"
            f"2m4!5m1!6e2!20e3!39b1!10b1!12b1!13b1!16b1!17m1!3e1!20m3!5e2!6b1!14b1!46m1!1b0!96b1!99b1!"
            f"19m4!2m3!1i360!2i120!4i8!20m65!2m2!1i203!2i100!3m2!2i4!5b1!6m6!1m2!1i86!2i86!1m2!1i408!2i240!"
            f"7m33!1m3!1e1!2b0!3e3!1m3!1e2!2b1!3e2!1m3!1e2!2b0!3e3!1m3!1e8!2b0!3e3!1m3!1e10!2b0!3e3!"
            f"1m3!1e10!2b1!3e2!1m3!1e10!2b0!3e4!1m3!1e9!2b1!3e2!2b1!9b0!"
            f"15m16!1m7!1m2!1m1!1e2!2m2!1i195!2i195!3i20!1m7!1m2!1m1!1e2!2m2!1i195!2i195!3i20!"
            f"22m6!1s{self.session_id}%3A3!2s1i%3A0%2Ct%3A11886%2Cp%3A{self.session_id}%3A3!7e81!12e5!"
            f"17s{self.session_id}%3A109!18e15!"
            f"24m109!1m27!13m9!2b1!3b1!4b1!6i1!8b1!9b1!14b1!20b1!25b1!"
            f"18m16!3b1!4b1!5b1!6b1!9b1!13b1!14b1!17b1!20b1!21b1!22b1!32b1!33m1!1b1!34b1!36e2!"
            f"10m1!8e3!11m1!3e1!17b1!20m2!1e3!1e6!24b1!25b1!26b1!27b1!29b1!30m1!2b1!36b1!37b1!"
            f"39m3!2m2!2i1!3i1!43b1!52b1!54m1!1b1!55b1!56m1!1b1!61m2!1m1!1e1!"
            f"65m5!3m4!1m3!1m2!1i224!2i298!"
            f"72m22!1m8!2b1!5b1!7b1!12m4!1b1!2b1!4m1!1e1!4b1!8m10!1m6!4m1!1e1!4m1!1e3!4m1!1e4!"
            f"3sother_user_google_review_posts__and__hotel_and_vr_partner_review_posts!6m1!1e1!9b1!89b1!"
            f"90m2!1m1!1e2!98m3!1b1!2b1!3b1!103b1!113b1!114m3!1b1!2m1!1b1!117b1!122m1!1b1!126b1!127b1!128m1!1b0!"
            f"26m4!2m3!1i80!2i92!4i8!"
            f"30m28!1m6!1m2!1i0!2i0!2m2!1i530!2i{h}!1m6!1m2!1i813!2i0!2m2!1i{w}!2i{h}!"
            f"1m6!1m2!1i0!2i0!2m2!1i{w}!2i20!1m6!1m2!1i0!2i736!2m2!1i{w}!2i{h}!"
            f"34m19!2b1!3b1!4b1!6b1!8m6!1b1!3b1!4b1!5b1!6b1!7b1!9b1!12b1!14b1!20b1!23b1!25b1!26b1!31b1!37m1!1e81!"
            f"42b1!47m0!49m10!3b1!6m2!1b1!2b1!7m2!1e3!2b1!8b1!9b1!10e2!50m4!2e2!3m2!1b1!3b1!"
            f"67m5!7b1!10b1!14b1!15m1!1b0!69i771!77b1"
        )
        return pb
    
    def _search_query(self, query: str, max_results: int) -> List[Business]:
        all_businesses = []
        page = 1
        seen_place_ids = set()
        empty_pages = 0
        max_pages = max(20, (max_results // 10) + 10)
        
        while len(all_businesses) < max_results:
            base_url = "https://www.google.com/search"
            
            params = {
                "tbm": "map",
                "authuser": "0",
                "hl": "en",
                "gl": "iq",
                "pb": self._build_pb_param(query, page),
                "q": query,
            }
            
            if page > 1:
                params["ech"] = str(page)
                params["tch"] = "1"
                if self.session_id:
                    import time
                    timestamp = int(time.time() * 1000)
                    params["psi"] = f"{self.session_id}.{timestamp}.1"
                    print(f"  page {page}: added psi={params['psi']}")
                else:
                    print(f"  paage {page}: - session_id is still none")
            
            url = f"{base_url}?{urllib.parse.urlencode(params)}"
            
            response = self.client.get(url, headers=self.headers)
            
            text = response.text
            
            if response.status_code != 200:
                print(f"http {response.status_code} on page {page}")
                break
            
            businesses = self._parse_search_response(text, max_results)
            
            new_count = 0
            for b in businesses:
                if b.place_id not in seen_place_ids:
                    seen_place_ids.add(b.place_id)
                    all_businesses.append(b)
                    new_count += 1
            
            print(f"page {page}: {new_count} new businesses (total: {len(all_businesses)})")
            
            if new_count == 0:
                empty_pages += 1
                if empty_pages >= (3 if max_results > 100 else 2):
                    break
            else:
                empty_pages = 0
            
            page += 1
            
            if page > max_pages:
                break
        
        return all_businesses[:max_results]
    
    def _parse_search_response(self, text: str, max_results: int) -> List[Business]:
        businesses = []

        if "/*\"\"*/" in text:
            text = text.split("/*\"\"*/", 1)[0].strip()
        
        try:
            data = json.loads(text)
            if "d" in data:
                inner = data["d"]
                if inner.startswith(")]}'"):
                    inner = inner[5:].strip()

                if "/*\"\"*/" in inner:
                    inner = inner.split("/*\"\"*/", 1)[0].strip()
                
                try:
                    parsed = json.loads(inner)
                    
                    self._extract_search_center(parsed)
                    
                    businesses = self._extract_businesses(parsed, max_results)
                except json.JSONDecodeError as e:
                    print(f" parse error: {e}")
                    
        except json.JSONDecodeError:
            if text.startswith(")]}'"):
                text = text[5:].strip()
            if "/*\"\"*/" in text:
                text = text.split("/*\"\"*/", 1)[0].strip()
            try:
                parsed = json.loads(text)
                businesses = self._extract_businesses(parsed, max_results)
            except json.JSONDecodeError:
                pass
        
        return businesses[:max_results]
    
    def _extract_search_center(self, data):
        
        if isinstance(data, list) and len(data) >= 2:
            arr = data[1]
            if isinstance(arr, list) and len(arr) >= 4:
                first = arr[0]
                if isinstance(first, list) and len(first) >= 3:
                    if isinstance(first[1], (int, float)) and isinstance(first[2], (int, float)):
                        lng = float(first[1])
                        lat = float(first[2])
                        if -180 <= lng <= 180 and -90 <= lat <= 90:
                            self.search_lat = lat
                            self.search_lng = lng
                            if isinstance(arr[3], (int, float)):
                                self.zoom = int(arr[3])
                            return
    
    def _extract_businesses(self, data, max_results: int) -> List[Business]:
        businesses = []
        
        def find_businesses(obj, depth=0):
            if depth > 30 or len(businesses) >= max_results:
                return
            
            if isinstance(obj, list):
                for i, item in enumerate(obj):
                    if isinstance(item, str) and item.startswith("0x") and ":0x" in item:
                        b = self._extract_business_from_array(obj, i)
                        
                        if b:
                            businesses.append(b)
                            if len(businesses) >= max_results:
                                return
                
                
                for item in obj:
                    find_businesses(item, depth + 1)
                    if len(businesses) >= max_results:
                        return
            elif isinstance(obj, dict):
                for value in obj.values():
                    find_businesses(value, depth + 1)
        
        find_businesses(data)
        return businesses
    
    def _extract_business_from_array(self, arr: list, place_idx: int) -> Optional[Business]:
        b = Business(place_id=arr[place_idx])

        def classify_url(url: str) -> None:
            unwrapped = self._unwrap_google_redirect(url)
            if unwrapped:
                url = unwrapped
            u = url.lower()

            def maybe_set_homepage_from(url_for_homepage: str) -> None:
                if b.website:
                    return
                try:
                    p = urllib.parse.urlparse(url_for_homepage)
                    if p.scheme and p.netloc:
                        b.website = f"{p.scheme}://{p.netloc}/"
                except Exception:
                    return

            if "menu" in u and not b.menu_url:
                b.menu_url = url
                maybe_set_homepage_from(url)
                return
            if any(k in u for k in ["opentable", "thefork", "resy", "quandoo", "tock", "reserve", "reserva", "reservation", "book", "booking", "table"]):
                if not b.reservation_url:
                    b.reservation_url = url
                if not any(k in u for k in ["opentable", "thefork", "resy", "quandoo", "tock"]):
                    maybe_set_homepage_from(url)
                return
            if not b.website:
                b.website = url

        def set_coords(lat: float, lng: float) -> None:
            if not (-90 <= lat <= 90 and -180 <= lng <= 180):
                return
            if abs(lat) < 5 or abs(lng) < 5:
                return
            if b.latitude is None or b.longitude is None:
                b.latitude = lat
                b.longitude = lng
            else:
                if abs(lat - 31.9457) + abs(lng - 44.9054) < abs(b.latitude - 31.9457) + abs(b.longitude - 44.9054):
                    b.latitude = lat
                    b.longitude = lng

        def is_base64ish(s: str) -> bool:
            if len(s) < 15:  
                return False
            allowed = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/=_-"
            bad = sum(1 for c in s if c not in allowed)
            if bad > 0:
                return False
            if " " in s:
                return False
            upper_count = sum(1 for c in s if c.isupper())
            if upper_count > len(s) * 0.3:  
                return True
            return True

        def maybe_set_plus_code(s: str) -> None:
            if b.plus_code:
                return
            m = re.search(r"\b[2-9CFGHJMPQRVWX]{4}\+[2-9CFGHJMPQRVWX]{2,}\b", s)
            if m:
                b.plus_code = m.group(0)

        def scan_for_rating_reviews(obj) -> None:
            if isinstance(obj, list):
                
                if len(obj) >= 8:
                    null_count = sum(1 for i in range(7) if obj[i] is None)
                    if null_count >= 6 and isinstance(obj[7], (int, float)):
                        rating = float(obj[7])
                        if 1.0 <= rating <= 5.0:
                            if b.rating is None or (b.rating and abs(rating - 4.0) < abs(b.rating - 4.0)):
                                b.rating = rating
                
                if len(obj) == 2:
                    if isinstance(obj[0], (int, float)) and isinstance(obj[1], int):
                        r, rev = float(obj[0]), int(obj[1])
                        if 1.0 <= r <= 5.0 and 1 <= rev <= 100000:
                            if rev < 2000 or rev > 2100:
                                pass  
                            elif b.rating is None:
                                b.rating = r
                                b.reviews_count = rev
                
                for v in obj:
                    scan_for_rating_reviews(v)
            elif isinstance(obj, dict):
                for v in obj.values():
                    scan_for_rating_reviews(v)
        
        
        for i, item in enumerate(arr):
            if isinstance(item, str) and len(item) > 2:
                # Skip encoded strings, URLs, IDs
                if item.startswith("0x") or item.startswith("http") or item.startswith("/"):
                    continue
                if item.startswith("ChIJ") or item.startswith("Cgd"):  
                    continue
                if is_base64ish(item):
                    continue
                if item[0] in "0123456789:[]{}":  
                    continue
                if any(c.isalpha() for c in item) and not item.startswith("_"):
                    if not b.name or (len(item) > len(b.name) and len(item) < 100):
                        b.name = item
            
            if isinstance(item, str):
                maybe_set_plus_code(item)

        scan_for_rating_reviews(arr)
        
        for item in arr:
            if isinstance(item, list):
                for sub in item:
                    if isinstance(sub, str) and len(sub) > 2 and len(sub) < 50:
                        if sub[0].isupper() and any(c.isalpha() for c in sub):
                            if not b.category or (b.category and len(sub) < len(b.category)):
                                lower_sub = sub.lower()
                                if any(cat in lower_sub for cat in ["restaurant", "hotel", "cafe", "coffee", "shop", "store", "hospital", "bank", "school", "mosque", "church"]):
                                    b.category = sub
                    
                    if isinstance(sub, str) and len(sub) > 10 and len(sub) < 200:
                        if sub.startswith("0ahUKE") or "AOvVaw" in sub or sub.startswith(","):
                            continue
                        if sub.startswith("http") or "google.com/search" in sub:
                            continue
                        if "ibp=gwp" in sub or "local+guide" in sub:
                            continue
                        if any(c.isdigit() for c in sub) and any(c.isalpha() for c in sub):
                            if "," in sub or "street" in sub.lower() or "baghdad" in sub.lower():
                                if not b.address or len(sub) > len(b.address or ""):
                                    b.address = sub
                        maybe_set_plus_code(sub)
                    
                    if isinstance(sub, str) and sub.startswith("http"):
                        if "google.com" in sub:
                            if not self._unwrap_google_redirect(sub):
                                continue
                        if "maper.info" in sub:
                            continue
                        classify_url(sub)
                
                if isinstance(sub, list) and len(sub) >= 1:
                    if isinstance(sub[0], str) and sub[0].startswith("+"):
                        if re.match(r'^\+\d{1,3}\s*\d{2,4}[\s\-]?\d{3,5}[\s\-]?\d{3,5}$', sub[0]):
                            if not b.phone:
                                b.phone = sub[0]
                    if isinstance(sub[0], str) and sub[0].startswith("http"):
                        if "googleusercontent" in sub[0]:
                            pass
                        elif "google.com" not in sub[0]:
                            classify_url(sub[0])
                        elif self._unwrap_google_redirect(sub[0]):
                            classify_url(sub[0])
                
                if len(item) >= 2:
                    if isinstance(item[0], (int, float)) and isinstance(item[1], (int, float)):
                        lat, lng = float(item[0]), float(item[1])
                        set_coords(lat, lng)
                if len(item) >= 4:
                    if item[0] is None and item[1] is None:
                        if isinstance(item[2], (int, float)) and isinstance(item[3], (int, float)):
                            lat, lng = float(item[2]), float(item[3])
                            set_coords(lat, lng)
                if len(item) >= 3 and item[0] == 3:
                    if isinstance(item[1], (int, float)) and isinstance(item[2], (int, float)):
                        lng, lat = float(item[1]), float(item[2])
                        set_coords(lat, lng)
        
        return b


def save_to_json(businesses: List[Business], filename: str):
    data = []
    for b in businesses:
        d = {k: v for k, v in asdict(b).items() if v is not None}
        data.append(d)
    with open(filename, 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    print(f"saved {len(businesses)} businesses to {filename}")


if __name__ == "__main__":
    scraper = GoogleMapsScraper()
    
    query = input("search  example'restaurants in iran' ")
    max_results_raw = input("max results : ").strip()
    try:
        max_results = int(max_results_raw) if max_results_raw else 200
    except Exception:
        max_results = 200
    
    print(f"\nsearching for: {query}")
    
    try:
        results = scraper.search(query, max_results=max_results)
        
        print(f"\nfound {len(results)} businesses:\n")
        
        for i, business in enumerate(results, 1):
            print(f"{i}. {business.name or 'unknown'}")
            if business.place_id:
                print(f"   place ID: {business.place_id}")
            if business.rating:
                print(f"   rating: {business.rating}/5")
            if business.reviews_count:
                print(f"   reviews: {business.reviews_count}")
            if business.latitude and business.longitude:
                print(f"   coordinates: {business.latitude}, {business.longitude}")
            print()
        
        if results:
            save_to_json(results, "results.json")
        else:
            print("no results found.")
    
    except Exception as e:
        print(f"errror: {e}")
        import traceback
        traceback.print_exc()
