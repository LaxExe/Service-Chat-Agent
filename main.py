import json
import os
import PyPDF2
from datetime import datetime
from pathlib import Path
from multiprocessing import Process
from web_scraper import scrape_url, find_logos_and_links
from url_ai_parse import company_name_logo
from website_analyzer import analyze_complete_website
from app import app
import requests
import time
from chat_management import get_chat_dictionary
from chat_response import create_message
from memory_creation import analyze_file_by_pages

def run_flask():
    app.run(host='0.0.0.0', port=5000)

def start_background_server():
    server = Process(target=run_flask)
    server.daemon = True
    server.start()
    return server

def read_additional_files(folder_path="Additional_Information"):
    files = {}
    
    if not os.path.exists(folder_path):
        return files
    
    folder = Path(folder_path)
    
    for file_path in folder.iterdir():
        if file_path.is_file():
            filename = file_path.name
            
            try:
                if file_path.suffix.lower() in ['.txt', '.md', '.csv', '.json', '.xml', '.html']:
                    with open(file_path, 'r', encoding='utf-8') as f:
                        files[filename] = f.read()
                
                elif file_path.suffix.lower() == '.pdf':
                    with open(file_path, 'rb') as f:
                        reader = PyPDF2.PdfReader(f)
                        text = ""
                        for page in reader.pages:
                            text += page.extract_text() + "\n"
                        files[filename] = text.strip()
                        
            except:
                files[filename] = ""
    
    return files

def setup(url):
    website_info = analyze_complete_website(url)
    additional_info = read_additional_files()
    
    filename = "Additional_Files"
    with open(filename, 'w', encoding='utf-8') as f:
        f.write(json.dumps(additional_info, indent=2))

    print(f"Additional Files saved {filename}")

    return website_info

def save_to_file(data):
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"website_analysis_{timestamp}.txt"
    
    with open(filename, 'w', encoding='utf-8') as f:
        f.write(json.dumps(data, indent=2))
    
    print(f"Analysis saved to {filename}")

AlreadySetUp = False  

if __name__ == "__main__":
    flask_process = start_background_server()

    if AlreadySetUp == False:
        target_url = "https://nordik.com"
        result = setup(target_url)
        save_to_file(result)
        print("Analysis complete!")
        
        # Step 3: Memory Creation - Process scraped text into JSON packages
        print("Starting memory creation")
        try:
            # Find the most recent website analysis file
            analysis_files = [f for f in os.listdir('.') if f.startswith('website_analysis_') and f.endswith('.txt')]
            if analysis_files:
                latest_file = max(analysis_files)  # Get most recent file
                print(f"Processing {latest_file} for memory creation...")
                
                # Create memory packages using page-based analysis
                output_dir = "Memories"  
                memory_result = analyze_file_by_pages(latest_file, output_dir=output_dir)
                
                print(f"Memory creation complete! Packages saved to {output_dir}/")
                print(f"Created packages: {list(memory_result.keys())}")
            else:
                print("No website analysis files found for memory creation")
        except Exception as e:
            print(f"Memory creation failed: {e}")
    else:
        processed_phones = {}  # Track message count per phone
        print("Waiting for new messages...")
        
        try:
            while True:
                try:
                    # Get current phone and check if there are new messages
                    response = requests.get("http://localhost:5000/latest-phone")
                    current_phone = response.json()["phone_number"]
                    
                    if current_phone:
                        # Get current chat to check message count
                        chat_dict = get_chat_dictionary(current_phone)
                        
                        if chat_dict:
                            current_msg_count = chat_dict.get('message_count', 0)
                            last_processed_count = processed_phones.get(current_phone, 0)
                            
                            # Only process if there are new messages
                            if current_msg_count > last_processed_count:
                                print(f"New message(s) from {current_phone} (count: {current_msg_count})")
                                
                                # Process the chat with AI
                                success = create_message(current_phone, chat_dict)
                                
                                if success:
                                    print(f"AI response sent successfully to {current_phone}")
                                else:
                                    print(f"Failed to send AI response to {current_phone}")
                                
                                # Update processed count regardless of success
                                processed_phones[current_phone] = current_msg_count
                        
                    time.sleep(1)
                    
                except requests.exceptions.RequestException as e:
                    print(f"Request error: {e}")
                    time.sleep(2)
                except Exception as e:
                    print(f"Error processing message: {e}")
                    time.sleep(1)
                    
        except KeyboardInterrupt:
            print("\nDisconnection")
            flask_process.terminate()
            flask_process.join()