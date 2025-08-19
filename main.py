from web_scraper import scrape_url, find_logos_and_links
from url_ai_parse import company_name_logo


def setup(url):
    target = url
    soup = scrape_url(target)
    if soup is None:
        print(f"Error: Couldn't fetch target page: {target}")
        return

    logoslinks = find_logos_and_links(target)
    logos = logoslinks.get('logo_candidates', [])
    links = logoslinks.get('link_candidates', [])

    #print(links)

    scraped_texts = {}
    scraped_texts[target] = soup

    for link_obj in links[:5]:
        link_url = link_obj.get('href')
        try:
            link_soup = scrape_url(link_url)
            if link_soup is None:
                print(f"Error fetching {link_url}")
                continue
            scraped_texts[link_url] = link_soup
        except Exception as e:
            print(f"Error fetching {link_url}: {e}")

    root_info = company_name_logo(soup, logos)
 

    print("\n\n\nCompany Name and Logo:", root_info)
    print("\n\n\nScraped Texts:")
    for page_url, content in scraped_texts.items():
        print("=" * 50)
        print(f"Page URL: {page_url}")
        print("=" * 50)
        print(content)
        print("\n")


    print(root_info)


setup("https://nordik.com")


