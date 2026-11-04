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

# Whois Email Checker and Extractor

**Copyright (c) 2026-2036 Andrea Bodei**  
**Email: info@andreabodei.com**

## Overview

The Whois Email Checker (`whois_email_checker.py`) is a specialized tool designed to extract email addresses from whois data for domains. It provides comprehensive email discovery capabilities for legitimate security assessments, contact information gathering, and compliance checking.

## Runtime progress ownership

`whois_email_checker.py` is a nested EmailGrab collector, not an independently
aggregated scanner. The parent accounts for it inside one `emailgrab` activity
and owns `.emailgrab.<uid>.<UTC timestamp>.progress/.log`, CLI/tool/generic
overrides, stdout and managed-mode behavior, and report-gated 100. Do not count
collector output as another progress source. See [`../README.md`](../README.md).

## Features

### Core Capabilities
- **Whois Query Execution**: Performs whois queries for specified domains
- **IP Resolution**: Resolves domain names to IP addresses and performs whois on IPs
- **Advanced Email Extraction**: Uses sophisticated regex patterns to find email addresses
- **Email Validation**: Validates extracted email addresses for proper format
- **Deduplication**: Removes duplicate email addresses automatically
- **Multiple Output Formats**: Supports text, CSV, and JSON output formats

### Advanced Features
- **Batch Processing**: Processes multiple domains in a single run
- **Error Handling**: Robust error handling with detailed logging
- **Statistics Reporting**: Comprehensive statistics on discovered emails
- **Domain Analysis**: Provides additional domain information
- **Contact Information**: Extracts various contact details from whois data

## Installation

### Prerequisites
- Python 3.6 or higher
- Internet connectivity
- whois command-line tool

### Dependencies
```bash
# Install whois tool
sudo apt install whois

# Python dependencies
cd /path/to/VAPT
sudo ./installer.sh --only INFO
```

## Usage

### Basic Usage
```bash
/usr/bin/emailgrab --tools whois <domain>
```

### Advanced Usage
```bash
/usr/bin/emailgrab --tools whois <domain> [options]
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
| `--verbose` | Verbose output | False |
| `--banner` | Show banner and exit | - |

## Examples

### Single Domain
```bash
/usr/bin/emailgrab --tools whois example.com
```

### Multiple Domains
```bash
/usr/bin/emailgrab --tools whois example.com google.com github.com
```

### Advanced Configuration
```bash
/usr/bin/emailgrab --tools whois example.com --format csv --output whois_emails.csv --verbose
```

## Output

### Generated Files
- **Text Output**: Simple list of discovered email addresses
- **CSV Output**: Structured data with domain and contact information
- **JSON Output**: Detailed information including whois data and metadata

### Report Contents
- **Email Addresses**: All discovered and validated email addresses
- **Domain Information**: Domain registration details
- **Contact Information**: Administrative and technical contacts
- **Statistics**: Total domains processed, emails found, processing time

## Configuration

### Default Settings
- **Output Format**: Text format
- **IP WHOIS**: Automatically queries the resolved IP when DNS resolution succeeds
- **Verbose Mode**: Off by default
- **Timeout**: 30 seconds per whois query

### Customization
- Review domain and IP WHOIS evidence separately in collector diagnostics
- Configure output formats for different use cases
- Adjust timeout values for slow networks
- Customize email validation patterns

## Security Considerations

### Legal Notice
This tool is intended for authorized security testing only. Users must:
- Obtain proper authorization before querying whois data
- Comply with all applicable laws and regulations
- Respect whois server rate limits
- Use responsibly and ethically

### Best Practices
- Always obtain proper authorization before use
- Respect whois server rate limits
- Use appropriate delays between queries
- Follow responsible disclosure practices

## Troubleshooting

### Common Issues

1. **Whois Command Not Found**
   ```
   Error: whois command not found
   ```
   **Solution**: Install whois tool
   ```bash
   sudo apt install whois
   ```

2. **Query Timeout**
   ```
   Error: Whois query timed out
   ```
   **Solution**: Check network connectivity or increase timeout

3. **Rate Limiting**
   ```
   Error: Too many requests
   ```
   **Solution**: Add delays between queries

## Performance

### Optimization Tips
- Pass multiple domains in one command or use a shell loop
- Add appropriate delays between queries
- Monitor whois server responses
- Consider using multiple whois servers

### Resource Usage
- **Memory**: ~10-50MB
- **CPU**: Low usage during queries
- **Network**: Moderate bandwidth usage
- **Storage**: Minimal, only for output files

## Integration

### Script Integration
```python
import os
import subprocess
import json

# Run whois email checker
result = subprocess.run([
    '/usr/bin/emailgrab', '--tools', 'whois', 
    'example.com',
    '--format', 'json',
    '--output', 'whois_emails.json'
], capture_output=True, text=True)

# Parse results
with open('whois_emails.json', 'r') as f:
    data = json.load(f)

print(f"Found {len(data['emails'])} email addresses")
```

## Examples

### Domain Investigation
```bash
#!/bin/bash
# Investigate multiple domains

DOMAINS=("example.com" "google.com" "github.com")
OUTPUT_DIR="./whois_results"

for domain in "${DOMAINS[@]}"; do
    echo "Checking whois for $domain..."
    /usr/bin/emailgrab --tools whois "$domain" \
        --output "$OUTPUT_DIR/${domain}_whois.txt" \
        --format txt
done
```

### Domain File Processing
```bash
#!/bin/bash
# Process domains from file

mapfile -t DOMAINS < domains.txt
/usr/bin/emailgrab --tools whois "${DOMAINS[@]}" \
    --format json \
    --output all_whois_emails.json \
    --verbose
```

## License

This software is provided "as is" without warranty of any kind. Use at your own risk.

**Copyright (c) 2026-2036 Andrea Bodei - All rights reserved.**
<!-- Copyrights to Andrea Bodei 2026-2036 www.andreabodei.com -->
