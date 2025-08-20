from openai import OpenAI
from dotenv import load_dotenv
import os
import json
import re

load_dotenv()
openai_api_key = os.getenv("OPENAI_API_KEY")

ai_client = OpenAI(
    api_key=openai_api_key,
    base_url="https://api.sambanova.ai/v1"
)

def choose_best_website_pages(all_website_links, maximum_pages=10):
    website_link_details = []
    for page_number, single_link in enumerate(all_website_links[:50]):
        website_link_details.append({
            "index": page_number,
            "url": single_link.get('href', ''),
            "text": single_link.get('text', ''),
            "title": single_link.get('title', ''),
            "class": ' '.join(single_link.get('class', [])),
            "id": single_link.get('id', '')
        })
    
    page_selection_prompt = f"""
You are analyzing a website's navigation links to select the {maximum_pages} most important pages for comprehensive website analysis.

Available links (first 50):
{json.dumps(website_link_details, indent=2)}

Please select the {maximum_pages} most important and diverse pages that would give the best understanding of this company/website. Prioritize:
1. About us / Company information pages
2. Services / Products pages  
3. Contact information pages
4. Team / Leadership pages
5. Case studies / Portfolio pages
6. News / Blog pages (recent)
7. Careers / Jobs pages
8. FAQ / Support pages
9. Pricing / Plans pages
10. Location / Office pages

Avoid selecting:
- Duplicate or very similar pages
- External links to other domains
- Privacy policy, terms of service (unless no better options)
- Archive or old blog posts
- Login/signup pages

Return ONLY a JSON array of the selected link indices (numbers), like: [0, 5, 12, 18, 23, 30, 35, 42, 47, 49]
"""

    try:
        ai_page_selection_response = ai_client.chat.completions.create(
            model="Meta-Llama-3.1-8B-Instruct",
            messages=[
                {
                    "role": "user",
                    "content": page_selection_prompt
                }
            ]
        )
        
        ai_selected_pages_response = ai_page_selection_response.choices[0].message.content.strip()
        
        try:
            chosen_page_indices = json.loads(ai_selected_pages_response)
            if not isinstance(chosen_page_indices, list):
                raise ValueError("Response is not a list")
        except:
            page_numbers = re.findall(r'\\d+', ai_selected_pages_response)
            chosen_page_indices = [int(number) for number in page_numbers[:maximum_pages]]
        
        best_selected_links = []
        for page_index in chosen_page_indices:
            if 0 <= page_index < len(all_website_links):
                best_selected_links.append(all_website_links[page_index])
        
        if len(best_selected_links) < maximum_pages:
            important_page_keywords = ['about', 'service', 'contact', 'product', 'team', 'blog', 'news']
            for website_link in all_website_links:
                if len(best_selected_links) >= maximum_pages:
                    break
                if website_link not in best_selected_links:
                    link_text_content = (website_link.get('text', '') + ' ' + website_link.get('href', '')).lower()
                    if any(keyword in link_text_content for keyword in important_page_keywords):
                        best_selected_links.append(website_link)
        
        return best_selected_links[:maximum_pages]
        
    except Exception as error:
        backup_important_links = []
        for website_link in all_website_links[:50]:
            if len(backup_important_links) >= maximum_pages:
                break
            link_text_content = (website_link.get('text', '') + ' ' + website_link.get('href', '')).lower()
            if any(important_word in link_text_content for important_word in ['about', 'service', 'contact', 'product', 'team']):
                backup_important_links.append(website_link)
        
        for remaining_link in all_website_links:
            if len(backup_important_links) >= maximum_pages:
                break
            if remaining_link not in backup_important_links:
                backup_important_links.append(remaining_link)
                
        return backup_important_links[:maximum_pages]

def create_complete_website_summary(all_scraped_page_content, business_information):
    final_website_summary = []
    
    final_website_summary.append("=" * 80)
    final_website_summary.append(f"WEBSITE COMPREHENSIVE ANALYSIS")
    final_website_summary.append(f"Company: {business_information.get('company_name', 'Unknown')}")
    final_website_summary.append(f"Logo: {business_information.get('logo', 'Not found')}")
    final_website_summary.append("=" * 80)
    final_website_summary.append("")
    
    main_website_url = next(iter(all_scraped_page_content))
    final_website_summary.append("MAIN WEBSITE PAGE:")
    final_website_summary.append("-" * 40)
    final_website_summary.append(all_scraped_page_content[main_website_url])
    final_website_summary.append("")
    final_website_summary.append("")
    
    for additional_page_number, (additional_page_url, page_content) in enumerate(list(all_scraped_page_content.items())[1:], 1):
        final_website_summary.append(f"ADDITIONAL PAGE {additional_page_number}: {additional_page_url}")
        final_website_summary.append("-" * 40)
        final_website_summary.append(page_content)
        final_website_summary.append("")
        final_website_summary.append("")
    
    final_website_summary.append("=" * 80)
    final_website_summary.append(f"END OF WEBSITE ANALYSIS - Total pages analyzed: {len(all_scraped_page_content)}")
    final_website_summary.append("=" * 80)
    
    return "\\n".join(final_website_summary)

def analyze_complete_website(website_url, maximum_additional_pages=9):
    from web_scraper import scrape_url, find_logos_and_links
    from url_ai_parse import company_name_logo
    
    main_page_content = scrape_url(website_url)
    if main_page_content is None:
        return None

    website_logos_and_links = find_logos_and_links(website_url)
    all_company_logos = website_logos_and_links.get('logo_candidates', [])
    all_website_navigation_links = website_logos_and_links.get('link_candidates', [])
    
    most_important_selected_links = choose_best_website_pages(all_website_navigation_links, maximum_additional_pages)
    
    all_scraped_website_content = {website_url: main_page_content}
    
    for selected_link_object in most_important_selected_links:
        selected_link_url = selected_link_object.get('href')
        
        try:
            scraped_subpage_content = scrape_url(selected_link_url)
            if scraped_subpage_content is not None:
                all_scraped_website_content[selected_link_url] = scraped_subpage_content
        except Exception:
            continue

    company_details = company_name_logo(main_page_content, all_company_logos)
    complete_website_analysis = create_complete_website_summary(all_scraped_website_content, company_details)
    
    return complete_website_analysis

if __name__ == "__main__":
    target_website_url = "https://nordik.com"
    website_analysis_result = analyze_complete_website(target_website_url)
    print(website_analysis_result)