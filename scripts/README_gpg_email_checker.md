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

# GPG/PGP Email Checker

**Copyright (c) 2026-2036 Andrea Bodei**  
**Email: info@andreabodei.com**

## Overview

The GPG/PGP Email Checker (`gpg_email_checker.py`) is a specialized tool that searches GPG/PGP key servers for email addresses associated with a domain. It provides comprehensive email discovery capabilities through multiple GPG key servers.

## Runtime progress ownership

`gpg_email_checker.py` is a nested EmailGrab collector, not a top-level
VAPTScan activity. EmailGrab accounts for it inside the single `emailgrab`
producer and owns `.emailgrab.<uid>.<UTC timestamp>.progress/.log`, path
override precedence, canonical stdout, managed suppression, and report-gated
completion. Direct key-search messages are diagnostics, not another percentage.
See [`../README.md`](../README.md).

## Features

### Core Capabilities
- **Multi-Server Support**: Queries multiple GPG key servers
- **Email Extraction**: Extracts email addresses from GPG key data
- **Email Validation**: Validates extracted email addresses for proper format
- **Deduplication**: Removes duplicate email addresses automatically
- **Multiple Output Formats**: Supports text, CSV, and JSON output formats
- **Key Server Integration**: Connects to major GPG key servers

### Advanced Features
- **Server Coverage**: Queries the three built-in keyserver integrations; there is no server-selection CLI option
- **Batch Processing**: EmailGrab invokes this single-domain collector once per selected target
- **Error Handling**: Robust error handling with detailed logging
- **Statistics Reporting**: Comprehensive statistics on discovered emails
- **Collection Statistics**: Reports server-query and error counts with the discovered addresses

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
/usr/bin/emailgrab --tools gpg <domain>
```

### Advanced Usage
```bash
/usr/bin/emailgrab --tools gpg <domain> [options]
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
| `--verbose` | Verbose output | False |
| `--banner` | Show banner and exit | - |

## Examples

### Single Domain Search
```bash
/usr/bin/emailgrab --tools gpg example.com
```

### Custom Output Format
```bash
/usr/bin/emailgrab --tools gpg example.com --output gpg_emails.json
```

### Advanced Configuration
```bash
/usr/bin/emailgrab --tools gpg example.com --tool-timeout 15 --verbose
```

## Output

### Generated Files
- **Text Output**: Simple list of discovered email addresses
- **CSV Output**: Structured data with GPG key information
- **JSON Output**: Addresses, target domain, timestamps, and collection statistics

### Report Contents
- **Email Addresses**: All discovered and validated email addresses
- **Source**: GPG Key Server attribution; the report does not export key IDs,
  creation dates, or per-address keyserver provenance
- **Statistics**: Total servers queried, emails found, processing time

## Configuration

### Default Settings
- **GPG Servers**: All available servers (keys.openpgp.org, pgp.mit.edu, keyserver.ubuntu.com)
- **Output Format**: Text format
- **Verbose Mode**: Off by default
- **Timeout**: 10 seconds per request

### Customization
- Choose output format by using `.txt`, `.json`, or `.csv` output extensions
- Adjust timeout values for slow networks
- Customize email validation patterns

## Security Considerations

### Legal Notice
This tool is intended for authorized security testing only. Users must:
- Obtain proper authorization before searching for email addresses
- Comply with GPG key server terms of service
- Respect server rate limits and usage policies
- Use responsibly and ethically

### Best Practices
- Always obtain proper authorization before use
- Respect GPG server rate limits
- Use appropriate delays between queries
- Follow responsible disclosure practices

## Troubleshooting

### Common Issues

1. **Server Connection Failed**
   ```
   Error: Failed to connect to GPG server
   ```
   **Solution**: Check network connectivity or try different servers

2. **No Results Found**
   ```
   Warning: No email addresses found
   ```
   **Solution**: Try different GPG servers or check domain spelling

3. **Rate Limiting**
   ```
   Error: Server rate limit exceeded
   ```
   **Solution**: Add delays between queries or use different servers

## Performance

### Optimization Tips
- Use appropriate delays to avoid rate limiting
- Use the public whole-collector time limit to bound a slow keyserver run
- Monitor server responses and availability
- Consider using multiple servers in parallel

### Resource Usage
- **Memory**: ~20-50MB
- **CPU**: Low usage during queries
- **Network**: Low to moderate bandwidth usage
- **Storage**: Minimal, only for output files

## Integration

### Script Integration
```python
import os
import subprocess
import json

# Run GPG email checker
result = subprocess.run([
    '/usr/bin/emailgrab', '--tools', 'gpg', 
    'example.com',
    '--output', 'gpg_emails.json'
], capture_output=True, text=True)

# Parse results
with open('gpg_emails.json', 'r') as f:
    data = json.load(f)

print(f"Found {len(data['emails'])} email addresses")
```

## Examples

### GPG Search
```bash
#!/bin/bash
# Search GPG key servers

DOMAIN="example.com"
OUTPUT_DIR="./gpg_results"

/usr/bin/emailgrab --tools gpg "$DOMAIN" \
    --output "$OUTPUT_DIR/${DOMAIN}_gpg.json" \
    --verbose
```

### Multiple Domain Search
```bash
#!/bin/bash
# Process multiple domains

DOMAINS=("example.com" "google.com" "github.com")
OUTPUT_DIR="./gpg_results"

for domain in "${DOMAINS[@]}"; do
    echo "Searching GPG keys for $domain..."
    /usr/bin/emailgrab --tools gpg "$domain" \
        --output "$OUTPUT_DIR/${domain}_gpg.txt"
done
```

## License

This software is provided "as is" without warranty of any kind. Use at your own risk.

**Copyright (c) 2026-2036 Andrea Bodei - All rights reserved.**
<!-- Copyrights to Andrea Bodei 2026-2036 www.andreabodei.com -->
