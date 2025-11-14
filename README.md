## LinkedIn Sales Navigator Scraper

An Apify actor that automates scraping of LinkedIn Sales Navigator search results using Playwright browser automation. Extracts lead information including names, job titles, companies, locations, profile URLs, and connection degrees. Supports authentication via LinkedIn session cookies, configurable delays, proxy settings, and multi-page pagination.

## Features

- **LinkedIn Authentication** - Inject session cookies for authenticated access to Sales Navigator
- **Lead Data Extraction** - Parse and extract structured lead information from search results
- **Multi-Page Scraping** - Automatically handle pagination with configurable page limits
- **Proxy Support** - Optional Apify proxy integration with residential IP support
- **Request Delays** - Configurable min/max delays between requests with jitter to avoid detection
- **Error Handling** - Comprehensive error handling with detailed logging
- **User Agent Spoofing** - Custom user agent support for browser identification
- **[Apify SDK](https://docs.apify.com/sdk/python/)** - Full Apify integration for cloud execution
- **[Playwright](https://playwright.dev/python/)** - Browser automation for JavaScript-rendered content


## Configuration

### Input Parameters

- **cookies** *(required, array)* - Array of LinkedIn session cookies for authentication. Each cookie should have:
  - `name` - Cookie name
  - `value` - Cookie value
  - `domain` - Cookie domain (typically `.linkedin.com`)
  - Other standard cookie properties (path, expires, secure, httpOnly, sameSite)

- **searchUrl** *(required, string)* - LinkedIn Sales Navigator search URL to scrape
  - Example: `https://www.linkedin.com/sales/search/people?query=...`

- **userAgent** *(optional, string)* - Browser user agent string
  - Default: Modern Chrome user agent

- **maxPages** *(optional, integer)* - Maximum number of search result pages to scrape
  - 0 = unlimited pagination
  - Default: 0

- **minDelay** *(optional, integer)* - Minimum delay between requests in seconds
  - Default: 5

- **maxDelay** *(optional, integer)* - Maximum delay between requests in seconds
  - Default: 30

- **proxy** *(optional, object)* - Proxy configuration
  - `useApifyProxy` - Enable Apify proxy (boolean)
  - `apifyProxyGroups` - Proxy groups to use, e.g., ["RESIDENTIAL"]

### Output Data

The actor extracts the following lead information for each profile:

```json
{
  "profileId": "LinkedIn profile ID",
  "salesNavigatorUrl": "Direct Sales Navigator profile URL",
  "publicUrl": "Public LinkedIn profile URL",
  "firstName": "First name",
  "lastName": "Last name",
  "headline": "Current position headline",
  "jobTitle": "Job title",
  "companyName": "Current company",
  "location": "Location",
  "connectionType": 1,
  "openLink": false,
  "saved": false,
  "viewed": false
}
```

## Getting Started

### Local Testing

1. Update `storage/key_value_stores/default/INPUT.json` with your LinkedIn cookies and search URL
2. Run the actor locally:

```bash
cd Linkedin-Profile-Scraper
apify run
```

### Extracting LinkedIn Cookies

1. Open LinkedIn Sales Navigator in your browser
2. Open Developer Tools (F12)
3. Go to Application → Cookies
4. Export cookies (you can use browser extensions or manually copy them)
5. Format as JSON array and add to INPUT.json

## Project Structure

```
src/
├── main.py              - Main actor entry point and orchestration
├── auth.py              - LinkedIn authentication and cookie handling
├── parser.py            - HTML parsing and lead data extraction
├── proxy.py             - Proxy management and configuration
├── pagination.py        - Multi-page navigation handling
├── delays.py            - Request delays with jitter and exponential backoff
└── errors.py            - Error handling and logging utilities
```

## Deployment to Apify

### Method 1: Git Repository

1. Go to [Actor creation page](https://console.apify.com/actors/new)
2. Click **Link Git Repository** button
3. Configure and deploy

### Method 2: Local Push

```bash
apify login
apify push
```

## Error Handling

The actor includes comprehensive error handling for:

- **Authentication Errors** - Invalid or expired cookies
- **Network Errors** - Connection timeouts and failures
- **Parsing Errors** - HTML structure changes
- **Navigation Errors** - Page navigation failures
- **Proxy Errors** - Proxy connection issues

All errors are logged with context for debugging.

## Rate Limiting

The actor implements configurable delays to avoid detection:

- Random delay between `minDelay` and `maxDelay`
- Additional jitter (0.8x - 1.2x multiplier)
- Exponential backoff on failures

## Important Notes

- ⚠️ Ensure LinkedIn session cookies are valid and not expired
- ⚠️ Respect LinkedIn's Terms of Service
- ⚠️ Use appropriate delays to avoid account restrictions
- 💡 Consider using Apify's Residential Proxy for better success rates

## Resources

- [Apify Python SDK documentation](https://docs.apify.com/sdk/python)
- [Playwright documentation](https://playwright.dev/python/)
- [Apify Platform documentation](https://docs.apify.com/platform)
- [Apify Discord Community](https://discord.com/invite/jyEM2PRvMU)
