import logging
import httpx
from typing import Dict, List, Any
from urllib.parse import urljoin, urlparse
from datetime import datetime, timezone
from bs4 import BeautifulSoup
from playwright.async_api import async_playwright
from app.config import get_settings

settings = get_settings()
logger = logging.getLogger(__name__)


class ScraperException(Exception):
    pass


class ScraperService:
    def __init__(self):
        self.timeout = settings.SCRAPE_TIMEOUT

    async def scrape_url(self, url: str) -> Dict[str, Any]:
        # Try fast path first (static pages)
        try:
            logger.info(f"Trying static scrape for {url}")
            result = await self._scrape_static(url)
            if self._is_meaningful(result):
                return result
            logger.info(f"Static scrape insufficient, falling back to Playwright for {url}")
        except Exception as e:
            logger.warning(f"Static scrape failed for {url}: {e}, falling back to Playwright")

        # Fall back to Playwright for JS-rendered pages
        try:
            return await self._scrape_dynamic(url)
        except Exception as e:
            logger.error(f"Playwright scrape failed for {url}: {e}")
            raise ScraperException(f"Failed to scrape {url}: {str(e)}")

    async def _scrape_static(self, url: str) -> Dict[str, Any]:
        async with httpx.AsyncClient(
            timeout=self.timeout,
            follow_redirects=True,
            headers={"User-Agent": "Mozilla/5.0 (compatible; ScraperBot/1.0)"}
        ) as client:
            response = await client.get(url)
            response.raise_for_status()
            return self._parse_html(response.text, url)

    async def _scrape_dynamic(self, url: str) -> Dict[str, Any]:
        async with async_playwright() as p:
            browser = await p.chromium.launch(
                args=[
                    "--no-sandbox",
                    "--disable-setuid-sandbox",
                    "--disable-dev-shm-usage",
                    "--disable-gpu",
                ]
            )
            try:
                page = await browser.new_page()
                await page.goto(
                    url,
                    wait_until="networkidle",
                    timeout=self.timeout * 1000
                )
                content = await page.content()
                return self._parse_html(content, url)
            finally:
                await browser.close()

    def _is_meaningful(self, result: Dict[str, Any]) -> bool:
        text = result.get("text", "")
        js_hints = ["enable javascript", "javascript is required", "please enable js"]
        if any(hint in text.lower() for hint in js_hints):
            return False
        return len(text.strip()) > 200

    def _parse_html(self, html: str, base_url: str) -> Dict[str, Any]:
        soup = BeautifulSoup(html, "lxml")

        for tag in soup(["script", "style", "nav", "footer", "noscript"]):
            tag.decompose()

        return {
            "title": self._extract_title(soup),
            "text": self._extract_text(soup),
            "images": self._extract_images(soup, base_url),
            "links": self._extract_links(soup, base_url),
            "meta_tags": self._extract_meta_tags(soup),
            "scraped_at": datetime.now(timezone.utc).isoformat(),
        }

    def _extract_title(self, soup: BeautifulSoup) -> str:
        title_tag = soup.find("title")
        if title_tag:
            return title_tag.get_text(strip=True)
        h1 = soup.find("h1")
        if h1:
            return h1.get_text(strip=True)
        return "Untitled"

    def _extract_text(self, soup: BeautifulSoup) -> str:
        text = soup.get_text(separator="\n", strip=True)
        lines = [line.strip() for line in text.split("\n") if line.strip()]
        return "\n".join(lines)

    def _extract_images(self, soup: BeautifulSoup, base_url: str) -> List[Dict[str, str]]:
        images = []
        for img in soup.find_all("img"):
            src = img.get("src") or img.get("data-src")
            if src:
                images.append({
                    "url": urljoin(base_url, src),
                    "alt": img.get("alt", "")
                })
        return images

    def _extract_links(self, soup: BeautifulSoup, base_url: str) -> List[Dict[str, str]]:
        links = []
        seen = set()
        for a in soup.find_all("a", href=True):
            href = urljoin(base_url, a.get("href", ""))
            text = a.get_text(strip=True)
            if href and text and href not in seen:
                parsed = urlparse(href)
                if parsed.scheme in ("http", "https"):
                    links.append({"url": href, "text": text})
                    seen.add(href)
        return links

    def _extract_meta_tags(self, soup: BeautifulSoup) -> Dict[str, str]:
        meta = {}
        for tag in soup.find_all("meta"):
            name = tag.get("name") or tag.get("property", "")
            content = tag.get("content", "")
            if name and content:
                meta[name] = content
        return meta