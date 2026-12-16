import asyncio
from urllib.parse import urlencode
from apify import Actor
from bs4 import BeautifulSoup
import httpx


async def main() -> None:
    async with Actor:
        actor_input = await Actor.get_input() or {}
        keywords = actor_input.get("keywords", "Python")
        location = actor_input.get("location", "Chile")

        params = urlencode({"keywords": keywords, "location": location, "start": 0})
        url = f"https://www.linkedin.com/jobs-guest/jobs/api/seeMoreJobPostings/search?{params}"

        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        }

        Actor.log.info(f"Buscando empleos de '{keywords}' en '{location}'...")

        async with httpx.AsyncClient() as client:
            response = await client.get(url, headers=headers, timeout=30.0)
            response.raise_for_status()

        soup = BeautifulSoup(response.text, "html.parser")
        cards = soup.find_all("li")
        results = []

        for card in cards:
            title_el = card.find("h3", class_="base-search-card__title")
            company_el = card.find("h4", class_="base-search-card__subtitle")
            location_el = card.find("span", class_="job-search-card__location")
            link_el = card.find("a", class_="base-card__full-link")

            if title_el and link_el:
                results.append({
                    "title": title_el.get_text(strip=True),
                    "company": company_el.get_text(strip=True) if company_el else "",
                    "location": location_el.get_text(strip=True) if location_el else "",
                    "url": link_el["href"].split("?")[0],
                })

        await Actor.push_data(results)
        Actor.log.info(f"Listo. Se extrajeron {len(results)} ofertas.")


if __name__ == "__main__":
    asyncio.run(main())