"""
Configuration for Forward Deployed Engineer job scraper.
"""

# Search keywords - all variations of the role
SEARCH_KEYWORDS = [
    "forward deployed engineer",
    "forward deployed software engineer",
    "field engineer",
    "deployment engineer",
]

# Primary keyword for display / output
PRIMARY_KEYWORD = "forward deployed engineer"

# HTTP request headers to mimic a real browser
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (X11; Linux x86_64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/122.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.5",
}

# Request timeout in seconds
REQUEST_TIMEOUT = 15

# Output directory for results
OUTPUT_DIR = "results"
