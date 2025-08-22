import requests
from bs4 import BeautifulSoup
from urllib.parse import urljoin, urlparse

"""This is a test file!"""

def scrape_url(url):
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/58.0.3029.110 Safari/537.3"
    }

    try:
        response = requests.get(url, headers=headers)
        response.raise_for_status()
        soup = BeautifulSoup(response.content, 'html.parser')
        

        
        for element in soup(["script", "style", "nav", "footer", "header", "aside"]):
            element.decompose()
    
        text_elements = []
    
        title = soup.find('title')
        if title:
            text_elements.append(title.get_text())
    
        for heading in soup.find_all(['h1', 'h2', 'h3', 'h4', 'h5', 'h6']):
            text_elements.append(heading.get_text())
            
        for paragraph in soup.find_all('p'):
            text_elements.append(paragraph.get_text())

        for list_item in soup.find_all('li'):
            text_elements.append(list_item.get_text())
        
        for link in soup.find_all('a'):
            text_elements.append(link.get_text())


        
        contact_links = soup.find_all('a', href=True)
        for link in contact_links:
            href = link.get('href')
            link_text = link.get_text().lower()
            if any(keyword in link_text for keyword in ['contact', 'about', 'location']):
                try:
                    contact_url = urljoin(url, href)
                    if urlparse(contact_url).netloc == urlparse(url).netloc:  # Same domain
                        contact_response = requests.get(contact_url, headers=headers, timeout=10)
                        contact_soup = BeautifulSoup(contact_response.content, 'html.parser')
                        for p in contact_soup.find_all('p'):
                            text_elements.append(f"CONTACT PAGE: {p.get_text()}")
                        for div in contact_soup.find_all('div'):
                            text = div.get_text().strip()
                            if text and len(text) < 500:
                                text_elements.append(f"CONTACT PAGE DIV: {text}")
                        break
                except:
                    continue

    
        clean_soup = '\n'.join(filter(None, text_elements))
        return clean_soup
        
    except requests.RequestException as e:
        print(f"Error fetching {url}: {e}")
        return None


def fetch_links(url):


    try:
        response = requests.get(url, timeout=10)
        response.raise_for_status()
    except requests.RequestException as e:
        print(f"Error fetching {url}: {e}")
        return []

    soup = BeautifulSoup(response.text, "html.parser")
    links = []
    seen = set()
    base_domain = urlparse(url).netloc

    for link_tag in soup.find_all("a", href=True):
        href = link_tag["href"].strip()
        # Consider absolute URLs and relative paths
        if href.startswith("http://") or href.startswith("https://") or href.startswith("/"):
            absolute_url = urljoin(url, href)
            # Only include links that remain on the same domain
            if urlparse(absolute_url).netloc != base_domain:
                continue
            if absolute_url not in seen:
                seen.add(absolute_url)
                links.append({
                    "href": absolute_url,
                    "text": link_tag.get_text(strip=True),
                    "title": link_tag.get("title", ""),
                    "class": link_tag.get("class", []),
                    "id": link_tag.get("id", ""),
                    "target": link_tag.get("target", ""),
                    "original_href": href
                })

    return links


def find_logos_and_links(url):
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/58.0.3029.110 Safari/537.3'
    }
    
    response = requests.get(url, headers=headers)
    soup = BeautifulSoup(response.content, 'html.parser')
    
    # Determine internal domain
    base_domain = urlparse(url).netloc

    # Get logo candidates using various selectors
    logo_candidates = []
    logo_types = [
        'img[class*="logo"]', 'img[id*="logo"]',
        'img[class*="brand"]', 'img[id*="brand"]',
        'img[alt*="logo"]', 'img[alt*="brand"]',
        '.logo img', '#logo img',
        '.brand img', '#brand img',
        '.header-logo img', '.navbar-brand img',
        '.site-logo img', '.company-logo img'
    ]
    
    for selector in logo_types:
        elements = soup.select(selector)
        for element in elements:
            src = element.get('src')
            if src:
                full_url = urljoin(url, src)
                logo_candidates.append({
                    'src': full_url,
                    'alt': element.get('alt', ''),
                    'class': element.get('class', []),
                    'id': element.get('id', ''),
                    'method': 'css_selector'
                })
    
    link_candidates = fetch_links(url)
    
    return {
        'logo_candidates': logo_candidates,
        'link_candidates': link_candidates
    }