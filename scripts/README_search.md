<!-- Copyrights to Andrea Bodei 2026-2036 www.andreabodei.com -->
<!--
VANTAGE / INFRA AI OU PROJECT NOTICE
Project-maintained VAPT integration by Andrea Bodei and INFRA AI OU for the
VANTAGE project under the European Commission DIGITAL programme.
AUTHORIZED USE ONLY: governments, companies, professionals, and other entities
may use these tools only with explicit permission to perform VAPT against each
specific target and only within the approved scope and rules of engagement.
This repository grants no explicit or implicit authorization to test any target.
Andrea Bodei, INFRA AI OU, the VANTAGE project, the DIGITAL programme, and the
European Commission disclaim responsibility for unauthorized use or misuse.
See PROJECT_NOTICE.md; applicable licenses and upstream notices remain authoritative.
-->

# Search Engine Email Checker and Extractor

A comprehensive tool for searching email addresses related to a domain using multiple search engines (Google, DuckDuckGo, Yahoo). This tool provides powerful email discovery capabilities for legitimate security assessments, contact information gathering, and compliance checking.

## Runtime progress ownership

`search.py` is a nested EmailGrab collector, not an independently aggregated
scanner. Its work belongs to the parent `emailgrab` activity; the parent owns
`.emailgrab.<uid>.<UTC timestamp>.progress/.log`, override precedence, the
canonical stdout bar, managed-mode suppression, and report-gated completion.
Any direct search status is collector output only. See
[`../README.md`](../README.md).

## Features

- **Multi-Search Engine Support**: Searches Google, DuckDuckGo, and Yahoo simultaneously
- **Advanced Email Detection**: Multiple regex patterns to find various email formats in search results
- **Intelligent Validation**: Email address validation and deduplication
- **Rate Limiting**: Respectful delays between requests to avoid being blocked
- **Comprehensive Reporting**: Detailed statistics and progress tracking
- **Multiple Export Formats**: Text, CSV, and JSON output options
- **Error Handling**: Graceful handling of search engine failures and timeouts

## Email Pattern Detection

The checker can detect emails in various formats from search results:
- Standard email addresses: `user@domain.com`
- Obfuscated emails: `user[at]domain[dot]com`
- JavaScript emails: `"user@domain.com"`
- Mailto links: `mailto:user@domain.com`
- Search result content: Emails found in web page content

## Installation

### Quick Setup

1. Run the managed installer:
```bash
cd /path/to/VAPT
sudo ./installer.sh --only INFO
```

2. Use the run script:
```bash
/usr/bin/emailgrab --tools search example.com
```

### Scoped Python Setup

EmailGrab uses `/home/aiuser/.local/share/vantage/emailgrab/venv`. From the VAPT workspace root,
using any account, provision its base dependencies only through the workspace
installer, which dispatches each operation as `aiuser`; do not create or activate
a caller-owned or project-local environment:

```bash
sudo /home/spabam/Dropbox/Public/VANTAGE/Security/VAPT/installer.sh --only INFO
```

## Usage

### Basic Usage

```bash
# Basic search engine email extraction
/usr/bin/emailgrab --tools search example.com

# Multiple domains
/usr/bin/emailgrab --tools search example.com google.com github.com

# With output file
/usr/bin/emailgrab --tools search example.com --output emails.txt
```

### Advanced Options

```bash
# Export in different formats
/usr/bin/emailgrab --tools search example.com --output results.json --format json
/usr/bin/emailgrab --tools search example.com --output results.csv --format csv

# Use specific search engines
/usr/bin/emailgrab --tools search example.com --engines google,duckduckgo

# Custom delay and timeout
/usr/bin/emailgrab --tools search example.com --delay 3.0 --tool-timeout 15

# Verbose logging
/usr/bin/emailgrab --tools search example.com --verbose
```

### Using the Run Script

```bash
# Basic search
/usr/bin/emailgrab --tools search example.com

# Multiple domains
/usr/bin/emailgrab --tools search example.com google.com github.com

# With options
/usr/bin/emailgrab --tools search example.com --output emails.txt

# Specific engines
/usr/bin/emailgrab --tools search example.com --engines google,duckduckgo

# Show banner
/usr/bin/emailgrab --tools search --banner
```

## Examples

### Basic Email Discovery

```bash
$ /usr/bin/emailgrab --tools search microsoft.com
🔍 Starting search engine email extraction
📋 Domains: microsoft.com
============================================================

📊 SEARCH RESULTS:
   Domains searched: 1
   Emails found: 2
   Unique emails: 2
   Errors: 0
   Duration: 0:00:06.441943
============================================================

📧 EMAIL ADDRESSES FOUND (2):
----------------------------------------
   1. satyan@microsoft.com
   2. wehelp@microsoft.com
```

### Multiple Domains

```bash
$ /usr/bin/emailgrab --tools search microsoft.com google.com
🔍 Starting search engine email extraction
📋 Domains: microsoft.com, google.com
============================================================

📊 SEARCH RESULTS:
   Domains searched: 2
   Emails found: 3
   Unique emails: 3
   Errors: 0
   Duration: 0:00:12.883886
============================================================

📧 EMAIL ADDRESSES FOUND (3):
----------------------------------------
   1. satyan@microsoft.com
   2. wehelp@microsoft.com
   3. support@google.com
```

### Export to File

```bash
$ /usr/bin/emailgrab --tools search microsoft.com --output search_emails.txt
# Results saved to search_emails.txt with detailed breakdown
```

### CSV Export

```bash
$ /usr/bin/emailgrab --tools search microsoft.com --output results.csv --format csv
# Creates CSV with columns: Email, Domain, Email_Domain
```

## Command Line Options

- `domains`: Domain(s) to search for email addresses (required)
- `--output, -o`: Output file path
- `--format`: Output format (txt, csv, json)
- `--engines`: Comma-separated list of search engines (default: google,duckduckgo,yahoo)
- `--delay`: Delay between requests in seconds (public EmailGrab default: 1.0)
- `--tool-timeout`: Whole-collector wall-clock limit in seconds (default: 600;
  `0` disables). The private search collector separately bounds each request.
- `--verbose, -v`: Enable verbose logging
- `--banner`: Show tool banner and exit

## Supported Search Engines

- **Google**: Primary search engine with comprehensive results
- **DuckDuckGo**: Privacy-focused search engine
- **Yahoo**: Alternative search engine for additional coverage

## Output Formats

### Text Format
```
Search Engine Email Checker Results
===================================

Domains Searched: 1
Emails Found: 2
Unique Emails: 2
Errors: 0
Duration: 0:00:06.441943

All Email Addresses Found:
------------------------------
satyan@microsoft.com
wehelp@microsoft.com

Emails by Domain:
------------------------------

microsoft.com:
  satyan@microsoft.com
  wehelp@microsoft.com
```

### CSV Format
```csv
Email,Domain,Email_Domain
satyan@microsoft.com,microsoft.com,microsoft.com
wehelp@microsoft.com,microsoft.com,microsoft.com
```

### JSON Format
```json
{
  "domains": [
    {
      "domain": "microsoft.com",
      "emails": ["satyan@microsoft.com", "wehelp@microsoft.com"],
      "search_results": {
        "google": {
          "engine": "google",
          "engine_name": "Google",
          "emails": ["wehelp@microsoft.com"],
          "results_processed": 20,
          "error": null
        },
        "duckduckgo": {
          "engine": "duckduckgo",
          "engine_name": "DuckDuckGo",
          "emails": ["satyan@microsoft.com"],
          "results_processed": 20,
          "error": null
        }
      },
      "error": null
    }
  ],
  "all_emails": ["satyan@microsoft.com", "wehelp@microsoft.com"],
  "domain_emails": {
    "microsoft.com": ["satyan@microsoft.com", "wehelp@microsoft.com"]
  },
  "stats": {
    "domains_searched": 1,
    "emails_found": 2,
    "unique_emails": 2,
    "errors": 0,
    "start_time": "2025-10-13 01:52:03.794000",
    "end_time": "2025-10-13 01:52:03.946000"
  }
}
```

## Security Considerations

- **Legitimate Use Only**: This tool is designed for legitimate security assessments and research
- **Authorization Required**: Always obtain proper authorization before testing
- **Respectful Searching**: Implements rate limiting to avoid being blocked
- **Public Information Only**: Only searches for publicly available information
- **Legal Compliance**: Use in accordance with applicable laws and regulations

## Use Cases

- **Security Assessments**: Email discovery for penetration testing
- **Contact Information Gathering**: Finding contact details for legitimate purposes
- **Compliance Checking**: Verifying email address exposure in public sources
- **Domain Analysis**: Analyzing publicly available email addresses
- **Data Discovery**: Inventory of email addresses from search engines

## Requirements

- Python 3.6+
- requests library
- beautifulsoup4 library
- urllib3 library
- lxml library
- Internet connection

## Performance Tips

- **Rate Limiting**: Use appropriate delays to avoid being blocked by search engines
- **Search Engine Selection**: Choose specific engines for faster results
- **Timeout Settings**: Adjust timeout based on network conditions
- **Batch Processing**: Process multiple domains in a single command

## Limitations

- **Search Engine Policies**: Results may be limited by search engine anti-bot measures
- **Rate Limiting**: Must respect search engine rate limits to avoid blocking
- **Result Quality**: Search results may vary based on search engine algorithms
- **Network Dependency**: Requires stable internet connection

## License

This tool is provided as-is for educational and security assessment purposes.
Use responsibly and in accordance with applicable laws and regulations.

## Copyright

Copyright (c) 2026-2036 Andrea Bodei - info@andreabodei.com
<!-- Copyrights to Andrea Bodei 2026-2036 www.andreabodei.com -->
