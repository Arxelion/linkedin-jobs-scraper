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
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
            "Accept-Language": "en-US,en;q=0.9,es;q=0.8",
        }

        # Configura el Proxy de Apify
        proxy_config = await Actor.create_proxy_configuration()

        Actor.log.info(f"Buscando empleos de '{keywords}' en '{location}'...")

        html = None
        for intento in range(1, 6):
            proxy_url = await proxy_config.new_url() if proxy_config else None
            try:
                async with httpx.AsyncClient(proxy=proxy_url, follow_redirects=True) as client:
                    response = await client.get(url, headers=headers, timeout=30.0)
                    if response.status_code == 200:
                        html = response.text
                        break
                    Actor.log.warning(f"Intento {intento}: LinkedIn respondió {response.status_code}. Rotando IP...")
            except Exception as e:
                Actor.log.warning(f"Intento {intento} falló ({e}). Reintentando...")

            await asyncio.sleep(2 * intento)

        if not html:
            raise RuntimeError("LinkedIn bloqueó todos los intentos. Prueba usando proxies residenciales en Apify.")

        soup = BeautifulSoup(html, "html.parser")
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