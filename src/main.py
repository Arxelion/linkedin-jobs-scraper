import asyncio
from urllib.parse import urlencode
from apify import Actor
from bs4 import BeautifulSoup
import httpx


async def fetch_page(url: str, headers: dict, proxy_config) -> str | None:
    """Fetches a search page, rotating proxy IPs if LinkedIn returns 429."""
    for attempt in range(1, 6):
        proxy_url = await proxy_config.new_url() if proxy_config else None
        try:
            async with httpx.AsyncClient(proxy=proxy_url, follow_redirects=True) as client:
                response = await client.get(url, headers=headers, timeout=30.0)
                if response.status_code == 200:
                    return response.text
                Actor.log.warning(
                    f"Attempt {attempt}: Received status {response.status_code}. Rotating proxy IP..."
                )
        except Exception as e:
            Actor.log.warning(f"Attempt {attempt} failed ({e}). Retrying...")

        await asyncio.sleep(2 * attempt)
    return None


async def main() -> None:
    async with Actor:
        actor_input = await Actor.get_input() or {}
        keywords = actor_input.get("keywords", "Python Developer")
        location = actor_input.get("location", "United States")
        max_results = int(actor_input.get("maxResults", 50))

        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
            "Accept-Language": "en-US,en;q=0.9",
        }

        proxy_config = await Actor.create_proxy_configuration()
        seen_urls = set()
        start = 0

        Actor.log.info(
            f"Searching up to {max_results} jobs for '{keywords}' in '{location}'..."
        )

        while len(seen_urls) < max_results:
            params = urlencode({"keywords": keywords, "location": location, "start": start})
            url = f"https://www.linkedin.com/jobs-guest/jobs/api/seeMoreJobPostings/search?{params}"

            html = await fetch_page(url, headers, proxy_config)
            if not html:
                Actor.log.warning(
                    "Could not fetch additional pages (rate limit or end of listings). Stopping."
                )
                break

            soup = BeautifulSoup(html, "html.parser")
            cards = soup.find_all("li")
            if not cards:
                Actor.log.info("No more job listings available.")
                break

            page_results = []
            for card in cards:
                if len(seen_urls) >= max_results:
                    break

                title_el = card.find("h3", class_="base-search-card__title")
                company_el = card.find("h4", class_="base-search-card__subtitle")
                location_el = card.find("span", class_="job-search-card__location")
                link_el = card.find("a", class_="base-card__full-link")
                date_el = card.find("time")

                if title_el and link_el:
                    job_url = link_el["href"].split("?")[0]
                    if job_url in seen_urls:
                        continue

                    seen_urls.add(job_url)
                    page_results.append({
                        "title": title_el.get_text(strip=True),
                        "company": company_el.get_text(strip=True) if company_el else "",
                        "location": location_el.get_text(strip=True) if location_el else "",
                        "postedAt": date_el.get("datetime", "") if date_el else "",
                        "url": job_url,
                    })

            if page_results:
                await Actor.push_data(page_results)
                Actor.log.info(
                    f"Offset {start}: +{len(page_results)} jobs extracted (Total: {len(seen_urls)}/{max_results})"
                )
            else:
                Actor.log.info("No new unique listings found on this page. Finishing.")
                break

            start += len(cards)
            await asyncio.sleep(1.5)

        Actor.log.info(f"Done. Extracted {len(seen_urls)} job listings in total.")


if __name__ == "__main__":
    asyncio.run(main())