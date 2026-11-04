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

**Copyright (c) 2026-2036 Andrea Bodei**  
**Email: info@andreabodei.com**

## Overview

The Search Engine Email Checker (`search_email_checker.py`) is a powerful tool that searches for email addresses related to a domain using multiple search engines. It provides comprehensive email discovery capabilities through Google, DuckDuckGo, and Yahoo search results.

## Runtime progress ownership

`search_email_checker.py` is a nested EmailGrab collector, not a top-level
VAPTScan activity. EmailGrab includes it in the single `emailgrab` percentage
and owns the private `.emailgrab.<uid>.<UTC timestamp>.progress/.log` pair,
path overrides, stdout/managed behavior, and report-gated 100. Collector status
must not be averaged again. See [`../README.md`](../README.md).

## Features

### Core Capabilities
- **Multi-Search Engine Support**: Searches Google, DuckDuckGo, and Yahoo
- **Advanced Email Pattern Matching**: Uses sophisticated regex patterns to find email addresses
- **Email Validation**: Validates extracted email addresses for proper format
- **Deduplication**: Removes duplicate email addresses automatically
- **Rate Limiting**: Respectful searching with configurable delays
- **Multiple Output Formats**: Supports text, CSV, and JSON output formats
- **TLS Verification**: Verifies TLS certificates by default, with explicit `--insecure` opt-in

### Advanced Features
- **Engine Selection**: Choose specific search engines to use. `google`, `duckduckgo` and `yahoo` are the only implemented engines; any other name passed to `--engines` is reported with a warning and skipped instead of being discarded silently, and a run in which every requested engine is unsupported exits with status `2` rather than reporting success with zero results.
- **Multiple Domains**: Processes multiple domains in a single run
- **Error Handling**: Robust error handling with detailed logging
- **Statistics Reporting**: Comprehensive statistics on discovered emails
- **Professional Output**: Clean, organized output formatting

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
/usr/bin/emailgrab --tools search <domain>
```

### Advanced Usage
```bash
/usr/bin/emailgrab --tools search <domain> [options]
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
| `--format` | Output format (txt, csv, json) | txt |
| `--engines` | Search engines to use (google,duckduckgo,yahoo) | all |
| `--delay` | Delay between requests (seconds) | 2 |
| `--timeout` | Private collector's request timeout (seconds) | 10 |
| `--insecure` | Disable TLS certificate verification | False |
| `--verbose` | Verbose output | False |

## Examples

### Single Domain Search
```bash
/usr/bin/emailgrab --tools search example.com
```

### Specific Search Engines
```bash
/usr/bin/emailgrab --tools search example.com --engines google,duckduckgo
```

### Custom Output Format
```bash
/usr/bin/emailgrab --tools search example.com --format json --output search_emails.json
```

### Multiple Domains
```bash
/usr/bin/emailgrab --tools search example.com example.org --output search_emails.csv --format csv
```

### Advanced Configuration
```bash
/usr/bin/emailgrab --tools search example.com --engines google --delay 3 --verbose
```

### Explicitly Disable TLS Verification
```bash
/usr/bin/emailgrab --tools search example.com --insecure
```

## Output

### Generated Files
- **Text Output**: Simple list of discovered email addresses
- **CSV Output**: Structured data with search engine source information
- **JSON Output**: Detailed information including search results and metadata

### Report Contents
- **Email Addresses**: All discovered and validated email addresses
- **Search Engine Sources**: Which search engine found each email
- **Search Queries**: Queries used to find emails
- **Statistics**: Total searches performed, emails found, processing time

## Configuration

### Default Settings
- **Search Engines**: All implemented engines (Google, DuckDuckGo, Yahoo)
- **Request Delay**: 2 seconds between requests
- **Output Format**: Text format
- **Verbose Mode**: Off by default
- **TLS Verification**: Enabled by default

### Customization
- Select specific search engines for targeted searches
- Adjust delays to respect search engine rate limits
- Configure output formats for different use cases
- Customize search queries and patterns

## Security Considerations

### Legal Notice
This tool is intended for authorized security testing only. Users must:
- Obtain proper authorization before searching for email addresses
- Comply with search engine terms of service
- Respect rate limits and usage policies
- Use responsibly and ethically

### Best Practices
- Always obtain proper authorization before use
- Respect search engine rate limits and terms of service
- Use appropriate delays between requests
- Follow responsible disclosure practices

## Troubleshooting

### Common Issues

1. **Search Engine Blocking**
   ```
   Error: Search engine blocked requests
   ```
   **Solution**: Increase delay between requests or use different engines

2. **No Results Found**
   ```
   Warning: No email addresses found
   ```
   **Solution**: Try different search engines or modify search queries

3. **Rate Limiting**
   ```
   Error: Too many requests
   ```
   **Solution**: Increase delay between requests

4. **Local TLS Interception**
   ```
   Error: certificate verify failed
   ```
   **Solution**: Fix local trust settings where possible. Use `--insecure` only as an explicit temporary workaround.

## Performance

### Optimization Tips
- Use appropriate delays to avoid rate limiting
- Select specific search engines for faster results
- Monitor search engine responses
- Consider using proxies for high-volume searches

### Resource Usage
- **Memory**: ~50-100MB
- **CPU**: Low to moderate usage during searches
- **Network**: Moderate bandwidth usage
- **Storage**: Minimal, only for output files

## Integration

### Script Integration
```python
import os
import subprocess
import json

# Run search email checker
result = subprocess.run([
    '/usr/bin/emailgrab', '--tools', 'search', 
    'example.com',
    '--format', 'json',
    '--output', 'search_emails.json'
], capture_output=True, text=True)

# Parse results
with open('search_emails.json', 'r') as f:
    data = json.load(f)

print(f"Found {len(data['emails'])} email addresses")
```

## Examples

### Multi-Engine Search
```bash
#!/bin/bash
# Search multiple engines for emails

DOMAIN="example.com"
OUTPUT_DIR="./search_results"

/usr/bin/emailgrab --tools search "$DOMAIN" \
    --engines google,duckduckgo,yahoo \
    --format json \
    --output "$OUTPUT_DIR/${DOMAIN}_search.json" \
    --verbose
```

### Multi-Domain Search
```bash
#!/bin/bash
# Process multiple domains

DOMAINS=("example.com" "google.com" "github.com")
OUTPUT_DIR="./batch_search_results"

mkdir -p "$OUTPUT_DIR"
/usr/bin/emailgrab --tools search "${DOMAINS[@]}" \
    --output "$OUTPUT_DIR/search.txt" \
    --format txt
```

## License

This software is provided "as is" without warranty of any kind. Use at your own risk.

**Copyright (c) 2026-2036 Andrea Bodei - All rights reserved.**
<!-- Copyrights to Andrea Bodei 2026-2036 www.andreabodei.com -->
