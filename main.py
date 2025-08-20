import json
from datetime import datetime
from web_scraper import scrape_url, find_logos_and_links
from url_ai_parse import company_name_logo
import json


from website_analyzer import analyze_complete_website

def setup(url):
    website_info = analyze_complete_website(url)
    return website_info

def save_to_file(data, url):
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"website_analysis_{timestamp}.txt"
    
    with open(filename, 'w', encoding='utf-8') as f:
        f.write(json.dumps(data, indent=2))
    
    print(f"Analysis saved to {filename}")

if __name__ == "__main__":
    target_url = "https://nordik.com"
    result = setup(target_url)
    save_to_file(result, target_url)
    print("Analysis complete!")

