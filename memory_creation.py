import json
import os
from datetime import datetime
from typing import Dict, List, Any, Optional
from openai import OpenAI
from dotenv import load_dotenv
import re

load_dotenv()

def get_ai_client():
    """Get SambaNova AI client"""
    api_key = os.getenv("OPENAI_API_KEY")
    if api_key:
        return OpenAI(
            api_key=api_key,
            base_url="https://api.sambanova.ai/v1"
        )
    return None

def analyze_content(text: str) -> List[str]:
    """Analyze text and identify main components using AI."""
    ai_client = get_ai_client()
    if not ai_client:
        print("No AI client available.")
        return []
    
    try:
        prompt = f"""
You are analyzing website content to identify ALL main information components.
Return ONLY a JSON array of component names, nothing else.

IMPORTANT: Discover whatever components actually exist in the content.
Look for ANY information sections, topics, or data categories.

Common examples (but discover whatever exists):
- services, pricing, locations, staff, warranty, financing, insurance
- faq, service_areas, operating_hours, contact_info, company_info
- products, testimonials, certifications, licenses, awards
- specialties, experience, team_members, equipment, tools
- policies, procedures, maintenance, emergency_services
- seasonal_services, promotions, deals, packages
- customer_support, after_sales_service, follow_up
- quality_standards, safety_protocols, environmental_practices

Content to analyze:
{text}

Return format: ["component1", "component2", "component3"]
Only include components that actually have content in the text.
"""
        
        response = ai_client.chat.completions.create(
            model="Meta-Llama-3.1-8B-Instruct",
            messages=[{"role": "user", "content": prompt}],
            temperature=0.1
        )
        
        result = response.choices[0].message.content.strip()
        
        # Handle markdown-formatted responses
        if '```json' in result:
            json_start = result.find('```json') + 7
            json_end = result.find('```', json_start)
            if json_end != -1:
                result = result[json_start:json_end].strip()
            else:
                result = result[json_start:].strip()
        
        # Try to parse the cleaned result
        try:
            components = json.loads(result)
        except json.JSONDecodeError:
            # Try to extract just the array part
            array_match = re.search(r'\[.*?\]', result)
            if array_match:
                try:
                    components = json.loads(array_match.group())
                except:
                    print(f"Failed to parse JSON array: {array_match.group()}")
                    return []
            else:
                print(f"Could not extract JSON array from response")
                return []
        
        print(f"AI Analysis: Discovered {len(components)} components")
        return components
        
    except Exception as e:
        print(f"AI analysis failed: {e}")
        return []

def extract_component_data(text: str, component: str) -> Dict[str, Any]:
    """Extract relevant data for a specific component using AI."""
    ai_client = get_ai_client()
    if not ai_client:
        return {"error": "No AI client available"}
    
    try:
        # For large texts, use chunked extraction
        if len(text) > 15000:
            return extract_component_data_chunked(text, component)
        
        prompt = f"""
Extract ALL information related to '{component}' from this website content.
Create a comprehensive package that includes EVERYTHING related to this component.

Content to analyze:
{text}

Return format: Create a comprehensive JSON structure that organizes ALL the {component} information.
Example structure (but adapt to whatever data exists):
{{
  "component_name": "{component}",
  "summary": "Brief overview of what this component contains",
  "detailed_information": "All the detailed information found",
  "specific_data": {{"field1": "value1", "field2": "value2"}},
  "lists": ["item1", "item2", "item3"],
  "related_text": "Any other relevant text found"
}}

Make this a complete, comprehensive package of ALL {component} information.
"""
        
        response = ai_client.chat.completions.create(
            model="Meta-Llama-3.1-8B-Instruct",
            messages=[{"role": "user", "content": prompt}],
            temperature=0.1
        )
        
        result = response.choices[0].message.content.strip()
        
        # Handle markdown-formatted responses
        if '```json' in result:
            json_start = result.find('```json') + 7
            json_end = result.find('```', json_start)
            if json_end != -1:
                result = result[json_start:json_end].strip()
            else:
                result = result[json_start:].strip()
        
        # Try to parse the cleaned result
        try:
            extracted_data = json.loads(result)
        except json.JSONDecodeError:
            # Try to extract just the JSON object part
            json_match = re.search(r'\{.*\}', result, re.DOTALL)
            if json_match:
                try:
                    extracted_data = json.loads(json_match.group())
                except:
                    extracted_data = {"error": "JSON parsing failed", "raw_response": result}
            else:
                extracted_data = {"error": "No JSON found", "raw_response": result}
        
        return extracted_data
        
    except Exception as e:
        print(f"AI extraction failed for {component}: {e}")
        return {"error": f"Extraction failed: {e}"}

def extract_component_data_chunked(text: str, component: str) -> Dict[str, Any]:
    """Extract component data using chunked text analysis for large files."""
    chunks = chunk_text(text, max_chars=12000)
    all_extracted_data = []
    
    print(f"Extracting {component} data from {len(chunks)} chunks...")
    
    for i, chunk in enumerate(chunks):
        try:
            prompt = f"""
Find and extract ALL information related to '{component}' from this text chunk.
Focus ONLY on {component}-related content.

Text chunk {i+1}/{len(chunks)}:
{chunk}

Return format: JSON object with {component} information found in this chunk.
Example:
{{
  "found_information": "Specific {component} details from this chunk",
  "relevant_text": "Any text that relates to {component}",
  "data_points": ["point1", "point2"]
}}

If no {component} information is found in this chunk, return:
{{"found_information": "No {component} information in this chunk"}}
"""
            
            ai_client = get_ai_client()
            response = ai_client.chat.completions.create(
                model="Meta-Llama-3.1-8B-Instruct",
                messages=[{"role": "user", "content": prompt}],
                temperature=0.1
            )
            
            result = response.choices[0].message.content.strip()
            
            # Handle markdown-formatted responses
            if '```json' in result:
                json_start = result.find('```json') + 7
                json_end = result.find('```', json_start)
                if json_end != -1:
                    result = result[json_start:json_end].strip()
                else:
                    result = result[json_start:].strip()
            
            # Try to parse the cleaned result
            try:
                chunk_data = json.loads(result)
            except json.JSONDecodeError:
                # Try to extract just the JSON object part
                json_match = re.search(r'\{.*\}', result, re.DOTALL)
                if json_match:
                    try:
                        chunk_data = json.loads(json_match.group())
                    except:
                        chunk_data = {"error": "JSON parsing failed", "raw_response": result}
                else:
                    chunk_data = {"error": "No JSON found", "raw_response": result}
            
            # Only add chunks with actual information
            if "found_information" in chunk_data and "No " not in chunk_data["found_information"]:
                all_extracted_data.append(chunk_data)
                print(f"  Chunk {i+1}: Found {component} data")
            else:
                print(f"  Chunk {i+1}: No {component} data")
                
        except Exception as e:
            print(f"  Chunk {i+1}: Extraction failed - {e}")
            continue
    
    # Combine all extracted data into comprehensive package
    if all_extracted_data:
        combined_data = {
            "component_name": component,
            "summary": f"Comprehensive {component} information extracted from {len(chunks)} text chunks",
            "extracted_chunks": all_extracted_data,
            "total_chunks_analyzed": len(chunks),
            "chunks_with_data": len(all_extracted_data)
        }
    else:
        combined_data = {
            "component_name": component,
            "summary": f"No {component} information found in analyzed text",
            "extracted_chunks": [],
            "total_chunks_analyzed": len(chunks),
            "chunks_with_data": 0
        }
    
    return combined_data

def chunk_text(text: str, max_chars: int = 15000) -> List[str]:
    """Split large text into manageable chunks for AI analysis."""
    if len(text) <= max_chars:
        return [text]
    
    chunks = []
    current_chunk = ""
    sentences = text.split('. ')
    
    for sentence in sentences:
        if len(current_chunk) + len(sentence) < max_chars:
            current_chunk += sentence + '. '
        else:
            if current_chunk:
                chunks.append(current_chunk.strip())
            current_chunk = sentence + '. '
    
    if current_chunk:
        chunks.append(current_chunk.strip())
    
    return chunks

def analyze_large_content(text: str) -> List[str]:
    """Analyze large text by chunking it and combining results."""
    chunks = chunk_text(text)
    all_components = set()
    
    print(f"Analyzing {len(chunks)} text chunks...")
    
    for i, chunk in enumerate(chunks):
        print(f"Processing chunk {i+1}/{len(chunks)} ({len(chunk)} characters)")
        components = analyze_content(chunk)
        all_components.update(components)
    
    return list(all_components)

def clean_component_name(component: str) -> str:
    """Clean component name to create safe filenames."""
    # Remove special characters and limit length
    cleaned = re.sub(r'[^\w\s-]', '', component)
    cleaned = re.sub(r'[-\s]+', '_', cleaned)
    cleaned = cleaned.strip('_')
    
    # Limit length to avoid filename issues
    if len(cleaned) > 50:
        cleaned = cleaned[:50]
    
    return cleaned or "unknown_component"

def ai_consolidate_components(components: List[str]) -> Dict[str, List[str]]:
    """Use AI to group components into logical categories."""
    
    consolidation_prompt = f"""
    You are an expert business analyst. Analyze these {len(components)} information components from a business website and group them into 8-12 logical categories that would be useful for customer service.

    Components to group: {components}

    Consider:
    - Which components are related and should be together?
    - What categories would customers naturally look for?
    - How should information be organized for easy access?
    - What makes sense for a customer service chatbot?

    Return ONLY a JSON object like this:
    {{
        "company_information": ["about_us", "our_story", "company_history"],
        "services": ["service", "installation", "maintenance"],
        "products": ["windows", "doors", "revocell"],
        "pricing": ["costs", "quotes", "payment_plans"],
        "locations": ["offices", "addresses", "contact_info"],
        "warranty_support": ["warranty", "customer_service", "faq"],
        "energy_efficiency": ["energy_star", "environmental"],
        "reviews": ["testimonials", "awards", "feedback"]
    }}

    Make categories that are intuitive and useful for customers.
    Use clear, descriptive category names.
    """
    
    try:
        # Get AI response
        ai_response = get_ai_client().chat.completions.create(
            model="Meta-Llama-3.1-8B-Instruct",
            messages=[{"role": "user", "content": consolidation_prompt}]
        )
        
        result = ai_response.choices[0].message.content.strip()
        
        # Clean the response and extract JSON
        if '```json' in result:
            json_start = result.find('```json') + 7
            json_end = result.find('```', json_start)
            if json_end != -1:
                result = result[json_start:json_end].strip()
            else:
                result = result[json_start:].strip()
        
        # Clean invalid control characters
        result = re.sub(r'[\x00-\x1f\x7f-\x9f]', '', result)
        
        # Parse the AI response
        groupings = json.loads(result)
        print(f"AI consolidation successful! Created {len(groupings)} logical categories")
        return groupings
        
    except Exception as e:
        print(f"AI consolidation failed: {e}")
        print("Using fallback consolidation...")
        return fallback_consolidation(components)

def fallback_consolidation(components: List[str]) -> Dict[str, List[str]]:
    """Fallback consolidation using keyword-based grouping."""
    
    fallback_groups = {
        "company_information": [],
        "services": [],
        "products": [],
        "pricing": [],
        "locations": [],
        "warranty_support": [],
        "energy_efficiency": [],
        "reviews": []
    }
    
    # Simple keyword matching as fallback
    for component in components:
        component_lower = component.lower()
        
        if any(word in component_lower for word in ["about", "story", "history", "goal", "value", "integrity"]):
            fallback_groups["company_information"].append(component)
        elif any(word in component_lower for word in ["service", "installation", "maintenance", "repair"]):
            fallback_groups["services"].append(component)
        elif any(word in component_lower for word in ["product", "window", "door", "revocell"]):
            fallback_groups["products"].append(component)
        elif any(word in component_lower for word in ["price", "cost", "quote", "payment", "deal"]):
            fallback_groups["pricing"].append(component)
        elif any(word in component_lower for word in ["location", "office", "address", "contact"]):
            fallback_groups["locations"].append(component)
        elif any(word in component_lower for word in ["warranty", "support", "faq", "help"]):
            fallback_groups["warranty_support"].append(component)
        elif any(word in component_lower for word in ["energy", "star", "environmental"]):
            fallback_groups["energy_efficiency"].append(component)
        elif any(word in component_lower for word in ["review", "testimonial", "award", "feedback"]):
            fallback_groups["reviews"].append(component)
        else:
            # Default to company information
            fallback_groups["company_information"].append(component)
    
    # Remove empty groups
    return {k: v for k, v in fallback_groups.items() if v}

def merge_component_data(component_group: Dict[str, List[str]], comprehensive_data: Dict) -> Dict:
    """Merge data from multiple related components into one comprehensive package."""
    
    category_name = component_group["category"]
    component_names = component_group["components"]
    
    # Create the structure that manager.py expects
    merged_data = {
        "name": f"{category_name}.json",
        "location": f"file_{len(comprehensive_data['components']):03d}_{category_name.lower().replace(' ', '_')}",
        "description": f"Contains comprehensive {category_name} information from {len(component_names)} components",
        # Keep the detailed data for internal use
        "category": category_name,
        "summary": f"Comprehensive {category_name} information",
        "all_components": component_names,
        "combined_data": {},
        "total_pages_analyzed": 0,
        "pages_with_data": set()
    }
    
    # Merge data from all related components
    for component_name in component_names:
        if component_name in comprehensive_data["components"]:
            component_data = comprehensive_data["components"][component_name]
            
            # Add component data to merged package
            merged_data["combined_data"][component_name] = component_data
            
            # Track page information
            merged_data["total_pages_analyzed"] += component_data["total_pages_contributing"]
            
            # Add pages where this component was found
            for page_data in component_data["all_extracted_data"]:
                merged_data["pages_with_data"].add(page_data["page_number"])
    
    # Convert set to list for JSON serialization
    merged_data["pages_with_data"] = list(merged_data["pages_with_data"])
    
    return merged_data

def split_text_by_pages(text: str, split_at_pages: List[int] = None) -> List[str]:
    """Split text at page boundaries to preserve context."""
    # Look for page identifiers like "ADDITIONAL PAGE 1:", "ADDITIONAL PAGE 2:", etc.
    page_pattern = r'ADDITIONAL PAGE (\d+):'
    page_matches = list(re.finditer(page_pattern, text, re.IGNORECASE))
    
    if not page_matches:
        print("No page boundaries found, returning original text")
        return [text]
    
    print(f"Found {len(page_matches)} page boundaries")
    
    # If specific pages requested, filter to those
    if split_at_pages:
        target_pages = [str(num) for num in split_at_pages]
        page_matches = [match for match in page_matches 
                      if match.group(1) in target_pages]
        print(f"Filtering to {len(page_matches)} target pages: {split_at_pages}")
    
    # Split text at page boundaries
    chunks = []
    start_pos = 0
    
    for match in page_matches:
        page_start = match.start()
        if page_start > start_pos:
            chunk = text[start_pos:page_start].strip()
            if chunk:
                chunks.append(chunk)
        start_pos = page_start
    
    # Add the final chunk (after last page boundary)
    if start_pos < len(text):
        final_chunk = text[start_pos:].strip()
        if final_chunk:
            chunks.append(final_chunk)
    
    print(f"Created {len(chunks)} text chunks")
    return chunks

def build_comprehensive_json_from_pages(text_chunks: List[str], output_dir: str = "Memories") -> Dict[str, str]:
    """Build comprehensive JSON with all component data, updated after each page."""
    os.makedirs(output_dir, exist_ok=True)
    
    # Initialize the comprehensive JSON
    comprehensive_json = {
        "total_pages_analyzed": len(text_chunks),
        "total_components_discovered": 0,
        "components": {}
    }
    
    print(f"Building comprehensive JSON from {len(text_chunks)} page chunks...")
    
    for i, chunk in enumerate(text_chunks):
        print(f"\n--- Processing Chunk {i+1}/{len(text_chunks)} ---")
        print(f"Chunk size: {len(chunk)} characters")
        
        # Analyze this chunk for components
        components = analyze_content(chunk)
        print(f"Found components: {components}")
        
        # Extract data for each component in this chunk
        for component in components:
            print(f"  Extracting {component}...")
            
            # Extract data for this component from this chunk
            component_data = extract_component_data(chunk, component)
            
            # Initialize component if not seen before
            if component not in comprehensive_json["components"]:
                comprehensive_json["components"][component] = {
                    "component_name": component,
                    "all_extracted_data": [],
                    "total_pages_contributing": 0,
                    "first_discovered_in_page": i + 1,
                    "last_updated_in_page": i + 1
                }
            
            # Add data from this page to the comprehensive component
            page_data = {
                "page_number": i + 1,
                "page_data": component_data
            }
            
            comprehensive_json["components"][component]["all_extracted_data"].append(page_data)
            comprehensive_json["components"][component]["total_pages_contributing"] += 1
            comprehensive_json["components"][component]["last_updated_in_page"] = i + 1
        
        # Update processing info
        comprehensive_json["total_components_discovered"] = len(comprehensive_json["components"])
        
        # Save updated comprehensive JSON after each page
        comprehensive_filepath = os.path.join(output_dir, "comprehensive_components.json")
        with open(comprehensive_filepath, 'w', encoding='utf-8') as f:
            json.dump(comprehensive_json, f, indent=2, ensure_ascii=False)
        
        print(f"  Updated comprehensive_components.json with page {i+1} data")
    
    # AI consolidation to group related components into logical categories
    print(f"\n--- AI Consolidation: Grouping {len(comprehensive_json['components'])} Components into Logical Categories ---")
    
    # Get all component names
    all_components = list(comprehensive_json["components"].keys())
    
    # AI to consolidate components into logical groups
    consolidated_groups = ai_consolidate_components(all_components)
    
    print(f"AI consolidation created {len(consolidated_groups)} logical categories:")
    for category, components in consolidated_groups.items():
        print(f"  {category}: {len(components)} components")
    
    # Create consolidated JSON packages
    print(f"\n Creating Consolidated Component Packages")
    created_files = {}
    
    for category_name, component_names in consolidated_groups.items():
        # Create component group structure
        component_group = {
            "category": category_name,
            "components": component_names
        }
        
        # Merge data from all related components
        merged_data = merge_component_data(component_group, comprehensive_json)
        
        # Create filename for this category
        filename = f"{clean_component_name(category_name)}.json"
        filepath = os.path.join(output_dir, filename)
        
        # Save consolidated package to JSON file
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(merged_data, f, indent=2, ensure_ascii=False)
        
        created_files[category_name] = filepath
        print(f"Created: {filename} (merged {len(component_names)} components from {merged_data['total_pages_analyzed']} pages)")
    
    # Add comprehensive JSON to created files
    created_files["comprehensive"] = comprehensive_filepath
    
    print(f"\nCreated {len(created_files)-1} consolidated packages from {len(all_components)} original components!")
    return created_files

def analyze_file_by_pages(file_path: str, split_at_pages: List[int] = None, 
                         output_dir: str = "Memories") -> str:
    """Analyze a text file by splitting at page boundaries and building JSON iteratively."""
    print(f"Starting page-based analysis of: {file_path}")
    
    # Read the text file
    with open(file_path, 'r', encoding='utf-8') as f:
        text = f.read()
    
    print(f"File size: {len(text)} characters")
    
    # Step 1: Split text by page boundaries
    text_chunks = split_text_by_pages(text, split_at_pages)
    
    if len(text_chunks) == 1:
        print("Only one chunk found, using standard analysis")
        return analyze_file(file_path, output_dir)
    
    # Step 2: Build JSON iteratively from chunks
    print(f"Building JSON iteratively from {len(text_chunks)} chunks...")
    return build_comprehensive_json_from_pages(text_chunks, output_dir)

def analyze_file(file_path: str, output_dir: str = "Memories") -> Dict[str, str]:
    """Analyze a text file and create JSON packages."""
    print(f"Analyzing file: {file_path}")
    
    # Read the text file
    with open(file_path, 'r', encoding='utf-8') as f:
        text = f.read()
    
    print(f"File size: {len(text)} characters")
    
    # Process the text and create JSON packages
    return create_json_packages(text, output_dir)

def create_json_packages(text: str, output_dir: str = "Memories") -> Dict[str, str]:
    """Create separate JSON files for each discovered component."""
    # Create output directory if it doesn't exist
    os.makedirs(output_dir, exist_ok=True)
    
    # Step 1: Analyze content to discover what components exist
    if len(text) > 15000:
        print("Large text detected, using chunked analysis...")
        components = analyze_large_content(text)
    else:
        components = analyze_content(text)
    print(f"Creating JSON packages for {len(components)} components...")
    
    created_files = {}
    
    # Step 2: Extract data for each discovered component
    for component in components:
        # Extract relevant data for this specific component
        component_data = extract_component_data(text, component)
        
        # Create filename for this component
        filename = f"{clean_component_name(component)}.json"
        filepath = os.path.join(output_dir, filename)
        
        # Save component data to JSON file
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(component_data, f, indent=2, ensure_ascii=False)
        
        created_files[component] = filepath
        print(f"Created: {filename}")
    
    return created_files




