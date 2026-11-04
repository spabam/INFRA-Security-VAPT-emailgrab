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

# TheHarvester Email Checker

**Copyright (c) 2026-2036 Andrea Bodei**  
**Email: info@andreabodei.com**

## Overview

The TheHarvester Email Checker (`theharvester_checker.py`) is a specialized tool that uses TheHarvester to find email addresses associated with a domain. It leverages TheHarvester's powerful email discovery capabilities for comprehensive email enumeration.

## Runtime progress ownership

`theharvester_checker.py` is a nested EmailGrab collector, not a second
progress producer. EmailGrab owns this work, its single private
`.emailgrab.<uid>.<UTC timestamp>.progress/.log` pair, CLI/tool/generic path
precedence, canonical stdout/managed behavior, and report-gated completion.
The upstream tool's messages are diagnostic and never enter VAPTScan's
denominator separately. See [`../README.md`](../README.md).

## Features

### Core Capabilities
- **TheHarvester Integration**: Uses TheHarvester tool for email discovery
- **Email Extraction**: Extracts email addresses from TheHarvester output
- **Email Validation**: Validates extracted email addresses for proper format
- **Deduplication**: Removes duplicate email addresses automatically
- **Multiple Output Formats**: Supports text, CSV, and JSON output formats
- **Comprehensive Reporting**: Detailed statistics and analysis

### Advanced Features
- **Batch Processing**: EmailGrab invokes this single-domain collector once per selected target
- **Error Handling**: Robust error handling with detailed logging
- **Partial Results On Timeout**: The private collector's `--timeout` bounds
  the external theHarvester command. Captured output is parsed after this limit;
  the collector marks the run `PARTIAL`, writes `"timed_out": true` and
  `"complete": false` in its JSON, and exits nonzero. The public
  `--tool-timeout` independently bounds the whole collector; an outer hard kill
  may interrupt export and is reported as a failure.
- **Statistics Reporting**: Comprehensive statistics on discovered emails
- **Tool Integration**: Seamless integration with TheHarvester
- **Output Processing**: Advanced processing of TheHarvester results

## Installation

### Prerequisites
- Python 3.6 or higher
- The upstream `theHarvester` command installed
- Internet connectivity

### Dependencies
```bash
# The managed installer clones and verifies upstream TheHarvester as aiuser.
cd /path/to/VAPT
sudo ./installer.sh --only INFO
```

Do not pip-install a package named `theharvester` into EmailGrab's environment.
The upstream project has its own isolated dependency set and its console command
is case-sensitive: `theHarvester`.

## Usage

### Basic Usage
```bash
/usr/bin/emailgrab --tools theharvester <domain>
```

### Advanced Usage
```bash
/usr/bin/emailgrab --tools theharvester <domain> [options]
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
| `--timeout`, `-t` | Private collector's command timeout in seconds; captured output is parsed and a timeout marks the run partial | 60 |
| `--verbose` | Verbose output | False |
| `--banner` | Show banner and exit | - |

## Examples

### Single Domain Search
```bash
/usr/bin/emailgrab --tools theharvester example.com
```

### Custom Output Format
```bash
/usr/bin/emailgrab --tools theharvester example.com --output theharvester_emails.json
```

### Advanced Configuration
```bash
/usr/bin/emailgrab --tools theharvester example.com --tool-timeout 90 --verbose
```

## Output

### Generated Files
- **Text Output**: Simple list of discovered email addresses
- **CSV Output**: Structured data with TheHarvester source information
- **JSON Output**: Detailed information including discovery metadata

### Report Contents
- **Email Addresses**: All discovered and validated email addresses
- **Discovery Sources**: Which TheHarvester modules found each email
- **Statistics**: Email counts, errors, and processing time
- **Tool Output**: Raw TheHarvester output for reference

## Configuration

### Default Settings
- **Output Format**: Text format
- **Verbose Mode**: Off by default
- **TheHarvester Path**: The exact case-sensitive managed `theHarvester` command
- **Timeout**: 60 seconds per external command (private `--timeout`); the public
  whole-collector `--tool-timeout` defaults to 600 seconds

### Customization
- Provision the managed theHarvester application through the workspace installer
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
- Respect TheHarvester's terms of service
- Use appropriate delays between queries
- Follow responsible disclosure practices

## Troubleshooting

### Common Issues

1. **TheHarvester Not Found**
   ```
   Error: TheHarvester tool not found
   ```
   **Solution**: Install TheHarvester and ensure it is available on `PATH`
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
   Error: TheHarvester execution failed
   ```
   **Solution**: Check TheHarvester installation and dependencies

## Performance

### Optimization Tips
- Ensure TheHarvester is properly installed
- Use appropriate timeout values
- Monitor tool execution and output
- Use a shell loop for multiple domains

### Resource Usage
- **Memory**: ~100-300MB (depends on TheHarvester)
- **CPU**: Moderate usage during tool execution
- **Network**: High bandwidth usage for comprehensive searches
- **Storage**: Minimal, only for output files

## Integration

### Script Integration
```python
import os
import subprocess
import json

# Run TheHarvester checker
result = subprocess.run([
    '/usr/bin/emailgrab', '--tools', 'theharvester', 
    'example.com',
    '--output', 'theharvester_emails.json'
], capture_output=True, text=True)

# Parse results
with open('theharvester_emails.json', 'r') as f:
    data = json.load(f)

print(f"Found {len(data['emails'])} email addresses")
```

## Examples

### Comprehensive Email Discovery
```bash
#!/bin/bash
# Comprehensive email discovery using TheHarvester

DOMAIN="example.com"
OUTPUT_DIR="./theharvester_results"

/usr/bin/emailgrab --tools theharvester "$DOMAIN" \
    --output "$OUTPUT_DIR/${DOMAIN}_theharvester.json" \
    --verbose
```

### Multiple Domain Processing
```bash
#!/bin/bash
# Process multiple domains

DOMAINS=("example.com" "google.com" "github.com")
OUTPUT_DIR="./theharvester_results"

for domain in "${DOMAINS[@]}"; do
    echo "Using TheHarvester for $domain..."
    /usr/bin/emailgrab --tools theharvester "$domain" \
        --output "$OUTPUT_DIR/${domain}_theharvester.txt"
done
```

## License

This software is provided "as is" without warranty of any kind. Use at your own risk.

**Copyright (c) 2026-2036 Andrea Bodei - All rights reserved.**
<!-- Copyrights to Andrea Bodei 2026-2036 www.andreabodei.com -->
