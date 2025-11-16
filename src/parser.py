import json
import re
from typing import Any, Dict, Optional
from playwright.async_api import Page
from bs4 import BeautifulSoup
import os


class LinkedInParser:

    @staticmethod
    def parse_linkedin_search(html: str) -> list[Dict[str, Any]]:
        soup = BeautifulSoup(html, "html.parser")
        results = []

        containers = soup.select("li.artdeco-list__item div[data-x-search-result='LEAD']")
        if not containers:
            containers = soup.select("div[data-x-search-result='LEAD']")

        for c in containers:
            d = {}

            name = c.select_one('[data-anonymize="person-name"]')
            if name:
                full = name.get_text(strip=True)
                parts = full.split()
                d["name"] = full
                d["firstName"] = parts[0]
                d["lastName"] = " ".join(parts[1:]) if len(parts) > 1 else ""
            else:
                d["name"] = d["firstName"] = d["lastName"] = ""

            t = c.select_one('[data-anonymize="title"]')
            d["headline"] = t.get_text(strip=True) if t else ""
            d["jobTitle"] = d["headline"]

            loc = c.select_one('[data-anonymize="location"]')
            d["location"] = loc.get_text(strip=True) if loc else ""

            comp = c.select_one('[data-anonymize="company-name"]')
            d["companyName"] = comp.get_text(strip=True) if comp else ""

            link = (
                c.select_one("a[data-lead-search-result*='profile-link']")
                or c.select_one("a[href*='/sales/lead/']")
                or c.find("a", href=True)
            )
            if link and link.has_attr("href"):
                href = link["href"]
                d["profileUrl"] = "https://www.linkedin.com" + href if href.startswith("/") else href
            else:
                d["profileUrl"] = ""

            pid = ""
            if d["profileUrl"]:
                m = re.search(r"/sales/lead/([^/?&,]+)", d["profileUrl"])
                if m:
                    pid = m.group(1)
            d["profileId"] = pid

            img = (
                c.select_one('img[data-anonymize="headshot-photo"]')
                or c.select_one("img[src*='media']")
            )
            d["profilePictureUrl"] = img["src"] if img and img.has_attr("src") else ""

            degree = c.select_one(".artdeco-entity-lockup__degree")
            txt = degree.get_text(strip=True) if degree else ""
            if "1st" in txt:
                d["connectionType"] = "1st"
            elif "2nd" in txt:
                d["connectionType"] = "2nd"
            else:
                d["connectionType"] = "3rd"

            results.append(d)

        return results

    @staticmethod
    async def extract_leads_from_search_results(page: Page) -> list[Dict[str, Any]]:
        try:
            html_content = await page.content()
            leads = LinkedInParser.parse_linkedin_search(html_content)
            return leads
        except Exception as e:
            return []
    
    @staticmethod
    def _parse_with_beautifulsoup(html_content: str) -> list[Dict[str, Any]]:
        leads = []
        soup = BeautifulSoup(html_content, 'html.parser')
        
        result_containers = soup.find_all('div', attrs={'data-x-search-result': 'LEAD'})
        
        if not result_containers:
            print(f"No LEAD containers found. HTML length: {len(html_content)}")
        
        for container in result_containers:
            data = {}
            
            name_tag = container.find('span', attrs={'data-anonymize': 'person-name'})
            if name_tag:
                full_name = name_tag.text.strip()
                data['name'] = full_name
                name_parts = full_name.split()
                data['firstName'] = name_parts[0] if len(name_parts) > 0 else ""
                data['lastName'] = ' '.join(name_parts[1:]) if len(name_parts) > 1 else ""
            
            headline_tag = container.find('span', attrs={'data-anonymize': 'title'})
            if headline_tag:
                data['headline'] = headline_tag.text.strip()
            
            location_tag = container.find('span', attrs={'data-anonymize': 'location'})
            if location_tag:
                data['location'] = location_tag.text.strip()
            
            company_tag = container.find('a', attrs={'data-anonymize': 'company-name'})
            if company_tag:
                data['companyName'] = company_tag.text.strip()
            
            img_tag = container.find('img', attrs={'data-anonymize': 'headshot-photo'})
            if img_tag and img_tag.get('src'):
                data['profilePictureUrl'] = img_tag['src']
            
            link_tag = container.find('a', attrs={'data-lead-search-result': lambda x: x and 'profile-link' in x if x else False})
            if link_tag and link_tag.get('href'):
                href = link_tag['href']
                data['profileUrl'] = 'https://www.linkedin.com' + href if href.startswith('/') else href
                match = re.search(r'/sales/lead/([^,]+)', href)
                if match:
                    data['profileId'] = match.group(1)
            
            degree_tag = container.find('span', class_='artdeco-entity-lockup__degree')
            if degree_tag:
                degree_text = degree_tag.text.strip()
                if '1st' in degree_text:
                    data['connectionType'] = 1
                elif '2nd' in degree_text:
                    data['connectionType'] = 2
                else:
                    data['connectionType'] = 3
            else:
                data['connectionType'] = 3
            
            data['openLink'] = False
            data['pendingInvitation'] = False
            data['premium'] = False
            data['saved'] = False
            data['viewed'] = False
            
            leads.append(data)
        
        return leads
    
    @staticmethod
    async def _extract_from_dom(page: Page) -> list[Dict[str, Any]]:
        leads = []
        try:
            lead_cards = await page.locator('div[data-x-search-result="LEAD"]').all()
            
            if not lead_cards:
                lead_cards = await page.locator('div[data-test-id="search-result"]').all()
            
            if not lead_cards:
                try:
                    count = await page.locator('div[data-x-search-result]').count()
                    print(f"No LEAD containers found. Found {count} elements with data-x-search-result attribute")
                    
                    divs_with_data = await page.locator('div[data-x-search-result]').all()
                    if divs_with_data:
                        first_attr = await divs_with_data[0].get_attribute('data-x-search-result')
                        print(f"First element has data-x-search-result='{first_attr}'")
                    
                    body_html = await page.content()
                    if "artdeco-entity-lockup" in body_html:
                        print("Page contains 'artdeco-entity-lockup' - results may be loaded in different container")
                    if "data-anonymize" in body_html:
                        print("Page contains 'data-anonymize' attributes - trying to find by these")
                        count_anonymize = await page.locator('[data-anonymize]').count()
                        print(f"Found {count_anonymize} elements with data-anonymize attribute")
                    
                except Exception as e:
                    pass
            
            for card in lead_cards:
                try:
                    lead = {}
                    
                    name_elem = await card.locator('span[data-anonymize="person-name"]').first
                    if not name_elem:
                        name_elem = await card.locator('[data-test-id="name"]').first
                    if name_elem:
                        full_name = await name_elem.text_content()
                        if full_name:
                            parts = full_name.strip().split()
                            lead["firstName"] = parts[0] if len(parts) > 0 else None
                            lead["lastName"] = " ".join(parts[1:]) if len(parts) > 1 else None
                    
                    headline_elem = await card.locator('span[data-anonymize="title"]').first
                    if not headline_elem:
                        headline_elem = await card.locator('[data-test-id="headline"]').first
                    if headline_elem:
                        lead["headline"] = await headline_elem.text_content()
                    
                    location_elem = await card.locator('span[data-anonymize="location"]').first
                    if not location_elem:
                        location_elem = await card.locator('[data-test-id="location"]').first
                    if location_elem:
                        lead["location"] = await location_elem.text_content()
                    
                    company_elem = await card.locator('a[data-anonymize="company-name"]').first
                    if company_elem:
                        lead["companyName"] = await company_elem.text_content()
                    
                    profile_link = await card.locator('a[data-lead-search-result*="profile-link"]').first
                    if not profile_link:
                        profile_link = await card.locator('a[href*="/sales/lead/"]').first
                    if not profile_link:
                        profile_link = await card.locator('a[href*="/in/"]').first
                    
                    if profile_link:
                        href = await profile_link.get_attribute("href")
                        if href:
                            lead["salesNavigatorUrl"] = href if href.startswith('http') else f"https://www.linkedin.com{href}"
                            sales_lead_id = re.search(r'/sales/lead/([^,]+)', href)
                            if sales_lead_id:
                                lead["profileId"] = sales_lead_id.group(1)
                            else:
                                public_id = re.search(r'/in/([^/?]+)', href)
                                if public_id:
                                    lead["publicId"] = public_id.group(1)
                                    lead["publicUrl"] = f"https://www.linkedin.com/in/{public_id.group(1)}"
                    
                    degree_elem = await card.locator('span.artdeco-entity-lockup__degree').first
                    if degree_elem:
                        degree_text = await degree_elem.text_content()
                        if degree_text:
                            if '1st' in degree_text or '1' in degree_text:
                                lead["connectionType"] = 1
                            elif '2nd' in degree_text or '2' in degree_text:
                                lead["connectionType"] = 2
                            else:
                                lead["connectionType"] = 3
                    
                    if any(lead.values()):
                        leads.append(lead)
                except Exception:
                    continue
        except Exception:
            pass
        
        return leads

    @staticmethod
    def _parse_lead_element(element: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        try:
            lead_data = {
                "profileId": None,
                "firstName": None,
                "lastName": None,
                "jobTitle": None,
                "companyName": None,
                "location": None,
                "connectionType": None,
                "publicUrl": None,
                "salesNavigatorUrl": None,
                "headline": None,
            }

            if "entityUrn" in element:
                entity_urn = element["entityUrn"]
                profile_id = entity_urn.split(":")[-1]
                lead_data["profileId"] = profile_id
                lead_data["salesNavigatorUrl"] = (
                    f"https://www.linkedin.com/sales/people/{profile_id}"
                )

            if "publicId" in element:
                public_id = element["publicId"]
                lead_data["publicUrl"] = f"https://www.linkedin.com/in/{public_id}"
                lead_data["publicId"] = public_id

            if "title" in element and element["title"]:
                name_parts = element["title"].split()
                if len(name_parts) > 0:
                    lead_data["firstName"] = name_parts[0]
                if len(name_parts) > 1:
                    lead_data["lastName"] = " ".join(name_parts[1:])

            if "headline" in element:
                lead_data["headline"] = element["headline"]
                match = re.search(
                    r"^(.*?)\s+at\s+(.+?)(?:\s+\||$)", element["headline"]
                )
                if match:
                    lead_data["jobTitle"] = match.group(1).strip()
                    lead_data["companyName"] = match.group(2).strip()

            if "subTitle" in element:
                lead_data["location"] = element["subTitle"]

            if "connectionDegree" in element:
                degree = element["connectionDegree"]
                if degree == "FIRST_DEGREE":
                    lead_data["connectionType"] = 1
                elif degree == "SECOND_DEGREE":
                    lead_data["connectionType"] = 2
                elif degree == "THIRD_DEGREE":
                    lead_data["connectionType"] = 3
                else:
                    lead_data["connectionType"] = 0

            return lead_data if any(lead_data.values()) else None

        except Exception as e:
            return None

    @staticmethod
    async def extract_profile_details(page: Page) -> Dict[str, Any]:
        profile_data = {
            "profileId": None,
            "firstName": None,
            "lastName": None,
            "headline": None,
            "location": None,
            "summary": None,
            "positions": [],
            "educations": [],
            "skills": [],
            "connections": 0,
        }

        try:
            script_tags = await page.locator("script").all()
            for script in script_tags:
                text_content = await script.text_content()
                if text_content and "ProfileView" in text_content:
                    try:
                        json_match = re.search(
                            r'window\.artifactContent\s*=\s*({.*?});',
                            text_content,
                            re.DOTALL,
                        )
                        if json_match:
                            json_str = json_match.group(1)
                            data = json.loads(json_str)
                            profile_data = LinkedInParser._parse_profile_json(
                                data, profile_data
                            )
                    except (json.JSONDecodeError, AttributeError):
                        pass
        except Exception as e:
            pass

        return profile_data

    @staticmethod
    def _parse_profile_json(
        data: Dict[str, Any], profile_data: Dict[str, Any]
    ) -> Dict[str, Any]:
        try:
            if "included" in data:
                for item in data["included"]:
                    if item.get("$type") == "com.linkedin.voyager.identity.Profile":
                        profile_data["profileId"] = item.get("entityUrn", "").split(
                            ":"
                        )[-1]
                        profile_data["firstName"] = item.get("firstName")
                        profile_data["lastName"] = item.get("lastName")
                        profile_data["headline"] = item.get("headline")
                        profile_data["location"] = item.get("locationName")
                        profile_data["summary"] = item.get("summary")

                    elif item.get("$type") == "com.linkedin.voyager.identity.Position":
                        position = {
                            "title": item.get("title"),
                            "companyName": item.get("companyName"),
                            "location": item.get("locationName"),
                            "description": item.get("description"),
                            "current": item.get("current", False),
                        }
                        profile_data["positions"].append(position)

                    elif item.get("$type") == "com.linkedin.voyager.identity.Education":
                        education = {
                            "schoolName": item.get("schoolName"),
                            "fieldOfStudy": item.get("fieldOfStudy"),
                            "degreeType": item.get("degreeType"),
                        }
                        profile_data["educations"].append(education)

                    elif item.get("$type") == "com.linkedin.voyager.identity.Skill":
                        skill = {
                            "name": item.get("name"),
                            "endorsements": item.get("numOfEndorsement", 0),
                        }
                        profile_data["skills"].append(skill)
        except Exception as e:
            pass

        return profile_data

    @staticmethod
    async def find_next_page_button(page: Page) -> Optional[str]:
        try:
            next_button = await page.locator(
                'button[aria-label*="Next"], [data-test-id="pagination-next"]'
            ).first.get_attribute("href")
            return next_button
        except Exception:
            return None

    @staticmethod
    async def extract_current_page_number(page: Page) -> int:
        try:
            pagination_text = await page.locator('[data-test-id*="pagination"]').text_content()
            match = re.search(r"Page\s+(\d+)", pagination_text)
            if match:
                return int(match.group(1))
        except Exception:
            pass

        return 1
