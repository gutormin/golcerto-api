"""Configurações centrais do GolCerto 2026 Backend."""
import os
from dotenv import load_dotenv

load_dotenv()

FOOTBALL_API_KEY: str = os.getenv("FOOTBALL_API_KEY", "")
FOOTBALL_API_URL: str = os.getenv("FOOTBALL_API_URL", "https://api.football-data.org/v4")
WC_COMPETITION_CODE: str = os.getenv("WC_COMPETITION_CODE", "WC")
CACHE_TTL_SECONDS: int = int(os.getenv("CACHE_TTL_SECONDS", "3600"))

HEADERS = {"X-Auth-Token": FOOTBALL_API_KEY}

# Mapeamento: ID football-data.org → código de bandeira flagcdn.com
TEAM_FLAG_MAP: dict[str, str] = {
    "Brazil": "br", "Mexico": "mx", "Argentina": "ar", "Germany": "de",
    "England": "gb-eng", "Portugal": "pt", "France": "fr", "Spain": "es",
    "Netherlands": "nl", "Belgium": "be", "Croatia": "hr", "Uruguay": "uy",
    "Colombia": "co", "Japan": "jp", "South Korea": "kr", "Morocco": "ma",
    "Senegal": "sn", "Ecuador": "ec", "USA": "us", "Canada": "ca",
    "Australia": "au", "Serbia": "rs", "Switzerland": "ch", "Poland": "pl",
    "Denmark": "dk", "Ghana": "gh", "Cameroon": "cm", "Tunisia": "tn",
    "Iran": "ir", "Qatar": "qa", "Saudi Arabia": "sa", "Wales": "gb-wls",
}

def get_flag_url(team_name: str, size: str = "w80") -> str:
    """Retorna URL da bandeira para um time."""
    code = TEAM_FLAG_MAP.get(team_name, "un")
    return f"https://flagcdn.com/{size}/{code}.png"
