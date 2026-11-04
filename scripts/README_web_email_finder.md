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

# Web Email Finder

**Copyright (c) 2026-2036 Andrea Bodei**  
**Email: info@andreabodei.com**

## Overview

The Web Email Finder (`web_email_finder.py`) is a reliable tool that finds email addresses by scraping websites and searching for email patterns. It serves as a dependable alternative to tools that may have installation or runtime issues.

## Runtime progress ownership

`web_email_finder.py` is a nested EmailGrab collector, not an independently
scheduled scanner. Its crawl is included in the one `emailgrab` activity. The
parent owns `.emailgrab.<uid>.<UTC timestamp>.progress/.log`, path override
precedence, the canonical stdout bar, managed suppression, and report-gated
100; direct collector detail is not another progress source. See
[`../README.md`](../README.md).

## Features

### Core Capabilities
- **Website Scraping**: Scrapes websites for email addresses using multiple methods
- **Pattern Matching**: Searches for common email patterns on websites
- **Email Extraction**: Extracts and validates email addresses
- **Deduplication**: Removes duplicate email addresses automatically
- **Multiple Output Formats**: Supports text, CSV, and JSON output formats
- **Reliable Operation**: Designed for consistent, reliable operation

### Advanced Features
- **Multiple Scraping Methods**: Uses various techniques to find emails
- **Batch Processing**: EmailGrab invokes this single-domain collector once per selected target
- **Error Handling**: Robust error handling with detailed logging
- **Statistics Reporting**: Comprehensive statistics on discovered emails
- **Website Analysis**: Provides additional website information

## Installation

### Prerequisites
- Python 3.6 or higher
- Internet connectivity
- Required Python packages

### Dependencies
```bash
cd /path/to/VAPT
sudo ./installer.sh --only INFO
```

## Usage

### Basic Usage
```bash
/usr/bin/emailgrab --tools webfinder <domain>
```

### Advanced Usage
```bash
/usr/bin/emailgrab --tools webfinder <domain> [options]
```

### Command Line Options

The following options and defaults describe the private Python collector.
The public `emailgrab` command accepts the orchestrator options documented in
[the runner guide](README_run_enumeration.md) and constructs collector
arguments itself. In particular, public `--tool-timeout` bounds the entire
collector (600 seconds by default); it does not set the private request or
subprocess `--timeout`. Collector output is merged into the automatic
per-target TXT/JSON reports and any requested combined report.

| Option | Description | Default |
|--------|-------------|---------|
| `--output` | Private collector output path | none |
| `--timeout`, `-t` | Private collector's request timeout in seconds | 10 |
| `--max-pages` | Maximum pages to scrape | 5 |
| `--verbose` | Verbose output | False |
| `--banner` | Show banner and exit | - |

## Examples

### Single Domain Search
```bash
/usr/bin/emailgrab --tools webfinder example.com
```

### Custom Output Format
```bash
/usr/bin/emailgrab --tools webfinder example.com --output web_emails.json
```

### Advanced Configuration
```bash
/usr/bin/emailgrab --tools webfinder example.com --max-pages 10 --tool-timeout 15 --verbose
```

## Output

### Generated Files
- **Text Output**: Simple list of discovered email addresses
- **CSV Output**: Structured data with website source information
- **JSON Output**: Detailed information including scraping metadata

### Report Contents
- **Email Addresses**: All discovered and validated email addresses
- **Source URLs**: URLs where each email was found
- **Scraping Statistics**: Total pages scraped, emails found, processing time
- **Website Analysis**: Additional website information and metadata

## Configuration

### Default Settings
- **Output Format**: Text format
- **Max Pages**: 50 pages per domain
- **Verbose Mode**: Off by default
- **Timeout**: 30 seconds per request (`--tool-timeout`). Every outbound request is explicitly bounded, including the `robots.txt` fetch, so a host that accepts the connection and then never answers cannot stall the run.

### Customization
- Configure maximum pages for large websites
- Adjust output formats for different use cases
- Modify timeout values for slow networks
- Customize email validation patterns

## Security Considerations

### Legal Notice
This tool is intended for authorized security testing only. Users must:
- Obtain proper authorization before scraping websites
- Comply with website terms of service and robots.txt
- Respect rate limits and server resources
- Use responsibly and ethically

### Best Practices
- Always check robots.txt before scraping
- Use appropriate delays to avoid overwhelming servers
- Respect website terms of service
- Only scrape websites you own or have permission to test

## Troubleshooting

### Common Issues

1. **Connection Timeout**
   ```
   Error: Connection timeout
   ```
   **Solution**: Increase timeout or check network connectivity

2. **Rate Limiting**
   ```
   Error: Too many requests
   ```
   **Solution**: Add delays between requests

3. **Permission Denied**
   ```
   Error: 403 Forbidden
   ```
   **Solution**: Check robots.txt and website access policies

## Performance

### Optimization Tips
- Use appropriate delays to avoid rate limiting
- Configure maximum pages for large websites
- Monitor memory usage for extensive scraping
- Consider using proxies for high-volume scraping

### Resource Usage
- **Memory**: ~50-200MB depending on scraping scope
- **CPU**: Moderate usage during active scraping
- **Network**: High bandwidth usage for large websites
- **Storage**: Minimal, only for output files

## Integration

### Script Integration
```python
import os
import subprocess
import json

# Run web email finder
result = subprocess.run([
    '/usr/bin/emailgrab', '--tools', 'webfinder', 
    'example.com',
    '--output', 'web_emails.json'
], capture_output=True, text=True)

# Parse results
with open('web_emails.json', 'r') as f:
    data = json.load(f)

print(f"Found {len(data['emails'])} email addresses")
```

## Examples

### Website Email Discovery
```bash
#!/bin/bash
# Discover emails from website scraping

DOMAIN="example.com"
OUTPUT_DIR="./web_results"

/usr/bin/emailgrab --tools webfinder "$DOMAIN" \
    --output "$OUTPUT_DIR/${DOMAIN}_web.json" \
    --max-pages 10 \
    --verbose
```

### Multiple Website Processing
```bash
#!/bin/bash
# Process multiple websites

DOMAINS=("example.com" "google.com" "github.com")
OUTPUT_DIR="./web_results"

for domain in "${DOMAINS[@]}"; do
    echo "Scraping emails from $domain..."
    /usr/bin/emailgrab --tools webfinder "$domain" \
        --output "$OUTPUT_DIR/${domain}_web.txt" \
        --max-pages 5
done
```

## License

This software is provided "as is" without warranty of any kind. Use at your own risk.

**Copyright (c) 2026-2036 Andrea Bodei - All rights reserved.**
<!-- Copyrights to Andrea Bodei 2026-2036 www.andreabodei.com -->
