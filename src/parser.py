import json
import re
from typing import Any, Dict, Optional
from playwright.async_api import Page


class LinkedInParser:

    @staticmethod
    async def extract_leads_from_search_results(page: Page) -> list[Dict[str, Any]]:
        leads = []

        try:
            script_tags = await page.locator("script").all()
            for script in script_tags:
                text_content = await script.text_content()
                if text_content and ("graphql" in text_content or "elements" in text_content):
                    try:
                        json_matches = re.finditer(r'\{[^{}]*"entityUrn"[^{}]*\}', text_content)
                        for match in json_matches:
                            try:
                                element = json.loads(match.group(0))
                                lead = LinkedInParser._parse_lead_element(element)
                                if lead:
                                    leads.append(lead)
                            except (json.JSONDecodeError, AttributeError):
                                continue
                    except (json.JSONDecodeError, AttributeError):
                        pass
        except Exception as e:
            pass

        if not leads:
            leads = await LinkedInParser._extract_from_dom(page)

        return leads
    
    @staticmethod
    async def _extract_from_dom(page: Page) -> list[Dict[str, Any]]:
        leads = []
        try:
            lead_cards = await page.locator('div[data-x-search-result="LEAD"]').all()
            
            if not lead_cards:
                lead_cards = await page.locator('div[data-test-id="search-result"]').all()
            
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
