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

# EmailHarvester Email Checker

**Copyright (c) 2026-2036 Andrea Bodei**  
**Email: info@andreabodei.com**

## Overview

The EmailHarvester Email Checker (`emailharvester_checker.py`) is a specialized tool that uses EmailHarvester to find email addresses associated with a domain. It leverages EmailHarvester's powerful email discovery capabilities for comprehensive email enumeration.

## Runtime progress ownership

`emailharvester_checker.py` is a nested EmailGrab collector, not a top-level
VAPTScan activity. `run_enumeration.sh` accounts for this work inside its one
`emailgrab` percentage and owns the private
`.emailgrab.<uid>.<UTC timestamp>.progress/.log` pair. The parent's CLI,
`EMAILGRAB_*`, `INFRA_*`, stdout, managed-mode, and report-gated completion
rules apply; direct collector messages are not a second progress source. See
[`../README.md`](../README.md).

## Features

### Core Capabilities
- **EmailHarvester Integration**: Uses EmailHarvester tool for email discovery
- **Email Extraction**: Extracts email addresses from EmailHarvester output
- **Email Validation**: Validates extracted email addresses for proper format
- **Deduplication**: Removes duplicate email addresses automatically
- **Multiple Output Formats**: Supports text, CSV, and JSON output formats
- **Comprehensive Reporting**: Detailed statistics and analysis

### Advanced Features
- **Batch Processing**: EmailGrab invokes this single-domain collector once per selected target
- **Error Handling**: Robust error handling with detailed logging
- **Statistics Reporting**: Comprehensive statistics on discovered emails
- **Tool Integration**: Seamless integration with EmailHarvester
- **Output Processing**: Advanced processing of EmailHarvester results

## Installation

### Prerequisites
- Python 3.6 or higher
- EmailHarvester tool installed
- Internet connectivity

### Dependencies
```bash
cd /path/to/VAPT
sudo ./installer.sh --only INFO
```

## Usage

### Basic Usage
```bash
/usr/bin/emailgrab --tools emailharvester <domain>
```

### Advanced Usage
```bash
/usr/bin/emailgrab --tools emailharvester <domain> [options]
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
| `--timeout`, `-t` | Private collector's subprocess timeout in seconds | 30 |
| `--verbose` | Verbose output | False |
| `--banner` | Show banner and exit | - |

## Examples

### Single Domain Search
```bash
/usr/bin/emailgrab --tools emailharvester example.com
```

### Custom Output Format
```bash
/usr/bin/emailgrab --tools emailharvester example.com --output emailharvester_emails.json
```

### Advanced Configuration
```bash
/usr/bin/emailgrab --tools emailharvester example.com --tool-timeout 45 --verbose
```

## Output

### Generated Files
- **Text Output**: Simple list of discovered email addresses
- **CSV Output**: Structured data with EmailHarvester source information
- **JSON Output**: Detailed information including discovery metadata

### Report Contents
- **Email Addresses**: All discovered and validated email addresses
- **Discovery Sources**: Which EmailHarvester modules found each email
- **Statistics**: Email counts, errors, and processing time
- **Tool Output**: Raw EmailHarvester output for reference

## Configuration

### Default Settings
- **Output Format**: Text format
- **Verbose Mode**: Off by default
- **EmailHarvester Path**: Auto-detected
- **Collector timeout**: 30 seconds per external invocation; EmailGrab separately
  bounds the whole collector with `--tool-timeout` (600 seconds by default)

### Customization
- Provision the scoped EmailHarvester command through the workspace installer
- Configure output formats for different use cases
- Adjust timeout values for slow networks
- Customize email validation patterns

## Security Considerations

### Legal Notice
This tool is intended for authorized security testing only. Users must:
- Obtain proper authorization before searching for email addresses
- Comply with all applicable laws and regulations
- Respect rate limits and usage policies
- Use responsibly and ethically

### Best Practices
- Always obtain proper authorization before use
- Respect EmailHarvester's terms of service
- Use appropriate delays between queries
- Follow responsible disclosure practices

## Troubleshooting

### Common Issues

1. **EmailHarvester Not Found**
   ```
   Error: EmailHarvester tool not found
   ```
   **Solution**: Install EmailHarvester and ensure it is available on `PATH`
   ```bash
   cd /path/to/VAPT
sudo ./installer.sh --only INFO
   ```

2. **No Results Found**
   ```
   Warning: No email addresses found
   ```
   **Solution**: Check domain spelling or try different domains

3. **Tool Execution Failed**
   ```
   Error: EmailHarvester execution failed
   ```
   **Solution**: Check EmailHarvester installation and dependencies

## Performance

### Optimization Tips
- Ensure EmailHarvester is properly installed
- Use appropriate timeout values
- Monitor tool execution and output
- Use a shell loop for multiple domains

### Resource Usage
- **Memory**: ~100-300MB (depends on EmailHarvester)
- **CPU**: Moderate usage during tool execution
- **Network**: High bandwidth usage for comprehensive searches
- **Storage**: Minimal, only for output files

## Integration

### Script Integration
```python
import os
import subprocess
import json

# Run EmailHarvester checker
result = subprocess.run([
    '/usr/bin/emailgrab', '--tools', 'emailharvester', 
    'example.com',
    '--output', 'emailharvester_emails.json'
], capture_output=True, text=True)

# Parse results
with open('emailharvester_emails.json', 'r') as f:
    data = json.load(f)

print(f"Found {len(data['emails'])} email addresses")
```

## Examples

### Comprehensive Email Discovery
```bash
#!/bin/bash
# Comprehensive email discovery using EmailHarvester

DOMAIN="example.com"
OUTPUT_DIR="./emailharvester_results"

/usr/bin/emailgrab --tools emailharvester "$DOMAIN" \
    --output "$OUTPUT_DIR/${DOMAIN}_emailharvester.json" \
    --verbose
```

### Multiple Domain Processing
```bash
#!/bin/bash
# Process multiple domains

DOMAINS=("example.com" "google.com" "github.com")
OUTPUT_DIR="./emailharvester_results"

for domain in "${DOMAINS[@]}"; do
    echo "Using EmailHarvester for $domain..."
    /usr/bin/emailgrab --tools emailharvester "$domain" \
        --output "$OUTPUT_DIR/${domain}_emailharvester.txt"
done
```

## License

This software is provided "as is" without warranty of any kind. Use at your own risk.

**Copyright (c) 2026-2036 Andrea Bodei - All rights reserved.**
<!-- Copyrights to Andrea Bodei 2026-2036 www.andreabodei.com -->
