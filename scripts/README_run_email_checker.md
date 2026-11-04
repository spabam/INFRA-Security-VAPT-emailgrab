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

# Email Checker Runner Script

**Copyright (c) 2026-2036 Andrea Bodei**  
**Email: info@andreabodei.com**

## Overview

`run_email_checker.sh` is a private EmailGrab collector launcher. Operators use
`/usr/bin/emailgrab --tools web`; the dispatcher supplies the fixed `aiuser`
environment before this child runs.

## Runtime progress ownership

`run_email_checker.sh` is a collector launcher inside EmailGrab, not a separate
suite scanner. Its child crawl is counted by the parent `emailgrab` producer,
which owns the private `.emailgrab.<uid>.<UTC timestamp>.progress/.log` pair,
CLI/tool/generic overrides, canonical stdout, managed-mode suppression, and
report-gated 100. Do not register this launcher or its child as an additional
VAPTScan activity. See [`../README.md`](../README.md).

## Features

### Core Capabilities
- **Scoped Environment**: The managed installer supplies `/home/aiuser/.local/share/vantage/emailgrab/venv`; the private launcher uses its interpreter without activation
- **Argument Passing**: Passes through all command line arguments to the Python script
- **Environment Check**: Confirms that the EmailGrab environment exists
- **Error Handling**: Provides clear error messages for common issues
- **Convenient Interface**: Simple command-line interface for tool execution

### Advanced Features
- **Fail-Closed Runtime**: Refuses a missing EmailGrab environment; runtime never creates or repairs it
- **Dependency Management**: The workspace installer provisions dependencies before launch
- **Path Resolution**: Handles path resolution for the Python script
- **Exit Code Handling**: Proper exit code handling and error reporting

## Installation

### Prerequisites
- Bash shell
- Python 3.6 or higher
- The scoped `/home/aiuser/.local/share/vantage/emailgrab/venv`, provisioned through the managed workspace installer

### Dependencies
- Email Checker Python script (`email_checker.py`)
- Required Python packages in the scoped `/home/aiuser/.local/share/vantage/emailgrab/venv`

## Usage

### Basic Usage
```bash
/usr/bin/emailgrab --tools web <url>
```

### Advanced Usage
```bash
/usr/bin/emailgrab --tools web <url> [options]
```

### Command Line Options

The private launcher forwards its arguments to the Python collector. Public
`emailgrab` accepts the orchestrator's documented options and constructs the
collector arguments itself; it does not forward arbitrary collector flags.
See [the main runner guide](README_run_enumeration.md) for operator options.

## Examples

### Basic Web Crawling
```bash
/usr/bin/emailgrab --tools web https://example.com
```

### Advanced Configuration
```bash
/usr/bin/emailgrab --tools web https://example.com --max-depth 3 --output emails.txt
```

### Custom Output
```bash
/usr/bin/emailgrab --tools web https://example.com --output custom_emails.txt --format csv
```

### Verbose Output
```bash
/usr/bin/emailgrab --tools web https://example.com --verbose
```

## Script Workflow

### Execution Flow
1. **Identity and Environment Check**: Verifies the dispatched `aiuser` identity and EmailGrab environment
2. **Interpreter Selection**: Uses `/home/aiuser/.local/share/vantage/emailgrab/venv/bin/python` without activation
3. **Script Execution**: Runs the email checker with provided arguments; it never installs packages at runtime
4. **Result Handling**: Processes and returns results

### Error Handling
- **Environment Issues**: Clear error messages for environment problems
- **Script Failures**: Proper error handling for script execution failures
- **Argument Validation**: Validates arguments before passing to Python script

## Configuration

### Default Settings
- **Virtual Environment**: Uses `/home/aiuser/.local/share/vantage/emailgrab/venv`; the path is fixed by the managed component runtime
- **Python Script**: Uses default script path
- **Argument Passing**: Passes all arguments to underlying script

### Customization
- Add or update requirements through the workspace installer; do not mutate the managed environment from a scan shell
- Adjust Python script path if relocated
- Customize error handling and logging

## Security Considerations

### Legal Notice
This tool is intended for authorized security testing only. Users must:
- Obtain proper authorization before crawling websites
- Comply with website terms of service and robots.txt
- Respect rate limits and server resources
- Use responsibly and ethically

### Best Practices
- Always check robots.txt before crawling
- Use appropriate delays to avoid overwhelming servers
- Respect website terms of service
- Only crawl websites you own or have permission to test

## Troubleshooting

### Common Issues

1. **Virtual Environment Not Found**
   ```
   Error: Virtual environment not found
   ```
   **Solution**: Ensure virtual environment is properly set up

2. **Permission Denied**
   Re-run the workspace installer and verify `/usr/bin/emailgrab`; do not alter
   private source-runner permissions as a scan workaround.

3. **Python Script Not Found**
   ```
   Error: Python script not found
   ```
   **Solution**: Ensure email_checker.py is in the correct location

## Performance

### Optimization Tips
- Ensure virtual environment is properly configured
- Use appropriate arguments for the underlying script
- Monitor system resources during execution
- Use supported `/usr/bin/emailgrab` options for advanced configurations

### Resource Usage
- **Memory**: Minimal overhead, depends on underlying script
- **CPU**: Low overhead, depends on underlying script
- **Network**: Depends on underlying script usage
- **Storage**: Minimal, only for script execution

## Integration

### Script Integration
```bash
#!/bin/bash
# Integration with other scripts

TARGET="https://example.com"
OUTPUT_DIR="./email_results"

# Run email checker
/usr/bin/emailgrab --tools web "$TARGET" \
    --output "$OUTPUT_DIR/emails.txt" \
    --format txt

# Process results
process_email_results "$OUTPUT_DIR/emails.txt"
```

## Examples

### Automated Email Discovery
```bash
#!/bin/bash
# Automated email discovery using email checker

TARGETS=("https://example.com" "https://google.com" "https://github.com")
OUTPUT_DIR="./automated_results"

for target in "${TARGETS[@]}"; do
    echo "Crawling $target for emails..."
    /usr/bin/emailgrab --tools web "$target" \
        --output "$OUTPUT_DIR/$(basename $target)_emails.txt" \
        --format txt
done
```

### Batch Processing
```bash
#!/bin/bash
# Batch processing with email checker

while IFS= read -r url; do
    echo "Processing $url..."
    /usr/bin/emailgrab --tools web "$url" \
        --output "./results/$(basename $url)_emails.txt"
done < urls.txt
```

## License

This software is provided "as is" without warranty of any kind. Use at your own risk.

**Copyright (c) 2026-2036 Andrea Bodei - All rights reserved.**
<!-- Copyrights to Andrea Bodei 2026-2036 www.andreabodei.com -->
