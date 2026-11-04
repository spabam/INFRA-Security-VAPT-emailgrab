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

# Email Checker and Web Crawler

**Copyright (c) 2026-2036 Andrea Bodei**  
**Email: info@andreabodei.com**

## Overview

The Email Checker (`email_checker.py`) is a comprehensive web crawler designed to extract email addresses from websites. It provides advanced email discovery capabilities for legitimate security assessments, contact information gathering, and compliance checking.

## Runtime progress ownership

`email_checker.py` is an EmailGrab collector, not an independently aggregated
scanner. When `run_enumeration.sh` launches it, its crawl is included in one
top-level `emailgrab` activity and it does not create another standardized
progress source. The parent owns the private
`.emailgrab.<uid>.<UTC timestamp>.progress/.log` pair, canonical stdout bar,
CLI/tool/generic path overrides, managed-mode suppression, and report-gated
completion. Any direct collector status is diagnostic output only and must not
enter the VAPTScan denominator. See [`../README.md`](../README.md).

## Features

### Core Capabilities
- **Multi-threaded Web Crawling**: Efficient crawling of websites with configurable thread count
- **Duplicate-Safe Queueing**: Worker threads own the crawl queue and URLs are queued once
- **Advanced Email Extraction**: Uses sophisticated regex patterns to find email addresses
- **Link Following**: Automatically follows internal links to discover all pages
- **Email Validation**: Validates extracted email addresses for proper format
- **Deduplication**: Removes duplicate email addresses automatically
- **Multiple Output Formats**: Supports text, CSV, and JSON output formats

### Advanced Features
- **Rate Limiting**: Configurable delays to respect server resources
- **User Agent Rotation**: Uses different user agents to avoid detection
- **Error Handling**: Robust error handling with detailed logging
- **Progress Tracking**: Real-time progress updates during crawling
- **Statistics Reporting**: Comprehensive statistics on discovered emails

## Installation

### Prerequisites
- Python 3.6 or higher
- Internet connectivity
- Required Python packages (see requirements.txt)

### Dependencies
```bash
cd /path/to/VAPT
sudo ./installer.sh --only INFO
```

## Usage

### Basic Usage
```bash
/usr/bin/emailgrab --tools web <target_url>
```

### Advanced Usage
```bash
/usr/bin/emailgrab --tools web <target_url> [options]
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
| `--output` | Collector output path | none |
| `--format` | Output format (txt, csv, json) | txt |
| `--max-depth` | Maximum crawl depth | 5 |
| `--max-pages` | Maximum pages to crawl | 100 |
| `--threads` | Number of worker threads | 3 |
| `--delay` | Delay between requests (seconds) | 1 |
| `--domain` | Restrict crawling to a specific domain | start URL domain |
| `--no-robots` | Do not check robots.txt | False |
| `--verbose` | Verbose output | False |

## Examples

### Basic Web Crawling
```bash
/usr/bin/emailgrab --tools web https://example.com
```

### Advanced Configuration
```bash
/usr/bin/emailgrab --tools web https://example.com --threads 10 --delay 0.5 --format json --output emails.json
```

### Large Site Crawling
```bash
/usr/bin/emailgrab --tools web https://large-site.com --max-pages 500 --threads 15 --verbose
```

## Output

### Generated Files
- **Text Output**: Simple list of discovered email addresses
- **CSV Output**: Structured data with additional metadata
- **JSON Output**: Detailed information including source URLs and timestamps

### Report Contents
- **Email Addresses**: All discovered and validated email addresses
- **Source URLs**: URLs where each email was found
- **Statistics**: Total pages crawled, emails found, processing time
- **Validation Results**: Information about email validation

## Configuration

### Default Settings
- **Thread Count**: 3 worker threads
- **Request Delay**: 1 second between requests
- **Max Pages**: 100 pages per crawl
- **Max Depth**: 5 link levels
- **User Agent**: `Web-Email-Scraper/1.0 (Educational Tool)`
- **Timeout**: 10 seconds per request. Every outbound request is explicitly bounded, including the `robots.txt` fetch, so a host that accepts the connection and then never answers cannot stall the crawl.
- **Robots.txt**: Respected unless `--no-robots` is set

### Customization
- Modify thread count for performance tuning
- Adjust delays to respect server resources
- Configure maximum pages for large sites
- Customize user agents and headers

## Security Considerations

### Legal Notice
This tool is intended for authorized security testing only. Users must:
- Obtain proper authorization before crawling websites
- Comply with robots.txt and website terms of service
- Respect rate limits and server resources
- Use responsibly and ethically

### Best Practices
- Always check robots.txt before crawling
- Use appropriate delays to avoid overwhelming servers
- Respect website terms of service
- Only crawl websites you own or have permission to test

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
   **Solution**: Increase delay between requests

3. **Permission Denied**
   ```
   Error: 403 Forbidden
   ```
   **Solution**: Check robots.txt and website access policies

## Performance

### Optimization Tips
- Adjust thread count based on target server capacity
- Use appropriate delays to avoid rate limiting
- Monitor memory usage for large crawls
- Consider using proxies for high-volume crawling

### Resource Usage
- **Memory**: ~50-200MB depending on crawl size
- **CPU**: Moderate usage during active crawling
- **Network**: High bandwidth usage for large sites
- **Storage**: Minimal, only for output files

## Integration

### Script Integration
```python
import os
import subprocess
import json

# Run email checker
result = subprocess.run([
    '/usr/bin/emailgrab', '--tools', 'web', 
    'https://example.com',
    '--format', 'json',
    '--output', 'emails.json'
], capture_output=True, text=True)

# Parse results
with open('emails.json', 'r') as f:
    data = json.load(f)

print(f"Found {len(data['emails'])} email addresses")
```

## License

This software is provided "as is" without warranty of any kind. Use at your own risk.

**Copyright (c) 2026-2036 Andrea Bodei - All rights reserved.**
<!-- Copyrights to Andrea Bodei 2026-2036 www.andreabodei.com -->
