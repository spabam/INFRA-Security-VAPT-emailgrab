#!/usr/bin/env python3
# Copyrights to Andrea Bodei 2026-2036 www.andreabodei.com
# VANTAGE / INFRA AI OU PROJECT NOTICE
# Project-maintained VAPT integration by Andrea Bodei and INFRA AI OU for the
# VANTAGE project under the European Commission DIGITAL programme.
# AUTHORIZED USE ONLY: governments, companies, professionals, and other entities
# may use these tools only with explicit permission to perform VAPT against each
# specific target and only within the approved scope and rules of engagement.
# This repository grants no explicit or implicit authorization to test any target.
# Andrea Bodei, INFRA AI OU, the VANTAGE project, the DIGITAL programme, and the
# European Commission disclaim responsibility for unauthorized use or misuse.
# See PROJECT_NOTICE.md; applicable licenses and upstream notices remain authoritative.

"""
EmailHarvester Email Checker
===========================

Copyright (c) 2015-2035 Andrea Bodei - info@andreabodei.com
Version: 2.0.1.202510210253

This script uses EmailHarvester to find email addresses associated with a domain.
It leverages EmailHarvester's email discovery capabilities for comprehensive email enumeration.

WHAT THIS SCRIPT DOES:
=====================
1. Uses EmailHarvester to search for email addresses associated with a domain
2. Extracts and validates email addresses from EmailHarvester output
3. Removes duplicates and provides comprehensive results
4. Supports multiple output formats (TXT, CSV, JSON)
5. Provides detailed statistics and reporting

USAGE:
======
./python-env.sh python INFO/OSINT/emailgrab/scripts/emailharvester_checker.py <domain> [options]

REQUIREMENTS:
=============
- Python 3.6+
- EmailHarvester tool installed
- Internet connection for email discovery

LICENSE:
========
This script is provided as-is for educational and security assessment purposes.
Use responsibly and in accordance with applicable laws and regulations.
"""

import sys
import os
import json
import argparse
import time
import subprocess  # nosec B404 -- subprocess runs fixed argument lists without a shell; see the calls below
from datetime import datetime
from pathlib import Path
from typing import Set, List, Dict, Optional

import emailgrab_common as common

class EmailHarvesterChecker:
    """
    EmailHarvester Email Checker for finding email addresses using EmailHarvester
    """
    
    def __init__(self, domain: str, output_file: Optional[str] = None, 
                 verbose: bool = False, timeout: int = 30):
        """
        Initialize the EmailHarvester checker
        
        Args:
            domain: Target domain to search for
            output_file: Optional output file path
            verbose: Enable verbose logging
            timeout: Command timeout in seconds
        """
        self.domain = domain
        self.output_file = output_file
        self.verbose = verbose
        self.timeout = timeout
        
        # Results storage
        self.emails = set()
        self.stats = {
            'start_time': None,
            'end_time': None,
            'emails_found': 0,
            'errors': 0
        }

    def print_banner(self):
        """Print the tool banner"""
        print("""
╔══════════════════════════════════════════════════════════════════════════════╗
║                        EmailHarvester Email Checker                        ║
║                                                                              ║
║  Copyright (c) 2015-2035 Andrea Bodei - info@andreabodei.com                ║
║  Version: 2.0.1.202510210253                                                  ║
║                                                                              ║
║  This tool uses EmailHarvester to find email addresses associated with      ║
║  a domain. It leverages EmailHarvester's email discovery capabilities.      ║
║                                                                              ║
║  SECURITY NOTE: Use responsibly and in accordance with applicable laws      ║
║  and regulations. Always obtain proper authorization before testing.        ║
╚══════════════════════════════════════════════════════════════════════════════╝
        """)
    
    def is_valid_email(self, email: str) -> bool:
        """
        Validate email address format and domain
        
        Args:
            email: Email address to validate
            
        Returns:
            True if valid, False otherwise
        """
        # Keep the domain and any subdomain; the old exact-suffix check dropped
        # every subdomain address EmailHarvester surfaced.
        return (common.is_valid_email(email)
                and common.matches_domain(email, self.domain,
                                          include_subdomains=True))
    
    def check_emailharvester_installed(self) -> bool:
        """
        Check if EmailHarvester is installed and accessible
        
        Returns:
            True if installed, False otherwise
        """
        try:
            # Try to run emailharvester --help
            result = subprocess.run(  # nosec B603 B607 -- fixed argv '--help' probe of the installed tool on the runtime PATH, no shell
                ['emailharvester', '--help'],
                capture_output=True,
                text=True,
                timeout=10
            )
            return result.returncode == 0
        except (subprocess.TimeoutExpired, FileNotFoundError, subprocess.SubprocessError):
            return False
    
    @staticmethod
    def _decode_stream(stream) -> str:
        """Return captured subprocess output as text, whatever its type."""
        if not stream:
            return ''
        if isinstance(stream, bytes):
            return stream.decode('utf-8', errors='replace')
        return stream

    def run_emailharvester(self) -> Set[str]:
        """
        Run EmailHarvester to find email addresses
        
        Returns:
            Set of found email addresses
        """
        emails = set()
        
        try:
            if self.verbose:
                print(f"🔍 Running EmailHarvester for {self.domain}...")
            
            # Check if EmailHarvester is installed
            if not self.check_emailharvester_installed():
                if self.verbose:
                    print("  ❌ EmailHarvester is not installed or not in PATH")
                self.stats['errors'] += 1
                return emails
            
            # Try different EmailHarvester command variations
            commands = [
                ['emailharvester', '-d', self.domain],
                ['emailharvester', '-d', self.domain, '-l', '10'],
                ['emailharvester', '-d', self.domain, '-e', 'google'],
                ['emailharvester', '-d', self.domain, '-e', 'bing']
            ]
            
            for cmd in commands:
                try:
                    if self.verbose:
                        print(f"  📝 Trying command: {' '.join(cmd)}")
                    
                    # nosemgrep: python.lang.security.audit.dangerous-subprocess-use-audit -- argv list without a shell; the only variable is the target domain passed as the value of -d
                    result = subprocess.run(  # nosec B603 -- argv list, no shell; the domain is the value of -d, which the tool's parser cannot take as an option
                        cmd,
                        capture_output=True,
                        text=True,
                        timeout=self.timeout
                    )
                    
                    if result.returncode == 0:
                        # Parse output for email addresses
                        output = result.stdout
                        if self.verbose:
                            print(f"  📄 Output length: {len(output)} characters")

                        # Extract emails from output. Each engine variant can
                        # surface different addresses, so union every command's
                        # results instead of stopping at the first that hits.
                        for email in common.extract_emails(output):
                            if self.is_valid_email(email):
                                emails.add(email)
                                if self.verbose:
                                    print(f"  ✅ Found: {email}")

                        if self.verbose:
                            print(f"  📊 Total valid emails found so far: {len(emails)}")
                    else:
                        if self.verbose:
                            print(f"  ❌ Command failed with return code: {result.returncode}")
                            if result.stderr and "TypeError: decode() argument 'encoding' must be str, not None" in result.stderr:
                                print(f"  🔧 Known EmailHarvester bug detected, trying next command...")
                            elif result.stderr:
                                print(f"  📄 Error output: {result.stderr}")
                
                except subprocess.TimeoutExpired as exc:
                    # TimeoutExpired carries everything written before the kill;
                    # discarding it reported zero for a run that had already
                    # surfaced real addresses.
                    self.stats['errors'] += 1
                    partial = self._decode_stream(exc.stdout)
                    for email in common.extract_emails(partial):
                        if self.is_valid_email(email):
                            emails.add(email)
                    if self.verbose:
                        print(f"  ⏰ Command timed out after {self.timeout} seconds; "
                              f"kept {len(emails)} address(es) from partial output")
                    continue
                except (OSError, subprocess.SubprocessError) as e:
                    if self.verbose:
                        print(f"  ❌ Error running command: {e}")
                    continue
            
            if not emails:
                self.stats['errors'] += 1

        except OSError as e:
            # Per-command TimeoutExpired is already handled in the loop above;
            # this guards only against failures constructing/launching commands.
            if self.verbose:
                print(f"  ❌ Error running EmailHarvester: {e}")
            self.stats['errors'] += 1

        return emails
    
    def save_results(self, emails: Set[str]):
        """Save results to file(s) if specified.

        Always writes both a plain .txt and a structured .json report (plus
        .csv when the requested path used that extension).
        """
        if not self.output_file:
            return

        requested = self.output_file
        try:
            for path, fmt in common.report_outputs(requested):
                self.output_file = path
                if fmt == 'json':
                    self.save_json(emails)
                elif fmt == 'csv':
                    self.save_csv(emails)
                else:
                    self.save_txt(emails)
                print(f"📁 Results saved to: {path}")
        except OSError as e:
            print(f"❌ Error saving results: {e}")
        finally:
            self.output_file = requested
    
    def save_txt(self, emails: Set[str]):
        """Save results as text file"""
        with open(self.output_file, 'w', encoding='utf-8') as f:
            f.write(f"# EmailHarvester Email Checker Results for {self.domain}\n")
            f.write(f"# Generated on: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
            f.write(f"# Copyright (c) 2015-2035 Andrea Bodei - info@andreabodei.com\n")
            f.write(f"# Total emails found: {len(emails)}\n\n")
            
            for email in sorted(emails):
                f.write(f"{email}\n")
    
    def save_json(self, emails: Set[str]):
        """Save results as JSON file"""
        data = {
            'domain': self.domain,
            'timestamp': datetime.now().isoformat(),
            'copyright': 'Copyright (c) 2015-2035 Andrea Bodei - info@andreabodei.com',
            'statistics': {
                'start_time': self.stats['start_time'].isoformat() if self.stats['start_time'] else None,
                'end_time': self.stats['end_time'].isoformat() if self.stats['end_time'] else None,
                'emails_found': len(emails),
                'errors': self.stats['errors']
            },
            'emails': sorted(list(emails))
        }
        
        with open(self.output_file, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2)
    
    def save_csv(self, emails: Set[str]):
        """Save results as CSV file"""
        with open(self.output_file, 'w', newline='', encoding='utf-8') as f:
            writer = common.csv_writer(f)
            writer.writerow(['# Copyright (c) 2015-2035 Andrea Bodei - info@andreabodei.com'])
            writer.writerow(['Email', 'Domain', 'Source'])
            
            for email in sorted(emails):
                writer.writerow([email, self.domain, 'EmailHarvester'])
    
    def print_summary(self, emails: Set[str]):
        """Print summary of results"""
        print(f"\n{'='*60}")
        print(f"📊 EMAILHARVESTER EMAIL SEARCH SUMMARY")
        print(f"{'='*60}")
        print(f"Target Domain: {self.domain}")
        print(f"Emails Found: {len(emails)}")
        print(f"Errors: {self.stats['errors']}")
        
        if self.stats['start_time'] and self.stats['end_time']:
            duration = self.stats['end_time'] - self.stats['start_time']
            print(f"Duration: {duration}")
        
        if emails:
            print(f"\n📧 EMAIL ADDRESSES FOUND ({len(emails)}):")
            print("-" * 40)
            for i, email in enumerate(sorted(emails), 1):
                print(f"{i:3d}. {email}")
        else:
            print(f"\n❌ No emails found using EmailHarvester")
        
        print(f"\nCopyright (c) 2015-2035 Andrea Bodei - info@andreabodei.com")
    
    def run_search(self) -> bool:
        """
        Run the complete EmailHarvester email search process
        
        Returns:
            True if successful, False otherwise
        """
        self.print_banner()
        
        print(f"🎯 Starting EmailHarvester search for: {self.domain}")
        
        self.stats['start_time'] = datetime.now()
        
        # Run EmailHarvester
        self.emails = self.run_emailharvester()
        
        self.stats['end_time'] = datetime.now()
        self.stats['emails_found'] = len(self.emails)
        
        # Save results if output file specified
        if self.output_file:
            self.save_results(self.emails)
        
        # Print summary
        self.print_summary(self.emails)
        
        return True

def main():
    """Main function"""
    parser = argparse.ArgumentParser(
        description='EmailHarvester Email Checker - Find emails using EmailHarvester\n\nCopyright (c) 2015-2035 Andrea Bodei - info@andreabodei.com',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Basic EmailHarvester email search
  ./python-env.sh python INFO/OSINT/emailgrab/scripts/emailharvester_checker.py example.com
  
  # With output file
  ./python-env.sh python INFO/OSINT/emailgrab/scripts/emailharvester_checker.py example.com --output emails.txt
  
  # JSON output
  ./python-env.sh python INFO/OSINT/emailgrab/scripts/emailharvester_checker.py example.com --output emails.json
  
  # CSV output
  ./python-env.sh python INFO/OSINT/emailgrab/scripts/emailharvester_checker.py example.com --output emails.csv
  
  # Verbose output
  ./python-env.sh python INFO/OSINT/emailgrab/scripts/emailharvester_checker.py example.com --verbose
  
  # Show banner
  ./python-env.sh python INFO/OSINT/emailgrab/scripts/emailharvester_checker.py --banner

Copyright (c) 2015-2035 Andrea Bodei - info@andreabodei.com
        """
    )
    
    parser.add_argument('domain', nargs='?', help='Target domain to search for')
    parser.add_argument('--output', '-o', help='Output file path (supports .txt, .json, .csv)')
    parser.add_argument('--verbose', '-v', action='store_true', help='Enable verbose output')
    parser.add_argument('--timeout', '-t', type=int, default=30, help='Command timeout in seconds (default: 30)')
    parser.add_argument('--banner', action='store_true', help='Show banner and exit')
    
    if len(sys.argv) == 1:
        sys.exit(0)

    args = parser.parse_args()
    
    # Handle banner display
    if args.banner:
        checker = EmailHarvesterChecker('example.com')
        checker.print_banner()
        sys.exit(0)
    
    # Validate arguments
    if not args.domain:
        print("Copyright (c) 2015-2035 Andrea Bodei - info@andreabodei.com")
        parser.error("Domain is required")
    
    # Create checker instance
    checker = EmailHarvesterChecker(
        domain=args.domain,
        output_file=args.output,
        verbose=args.verbose,
        timeout=args.timeout
    )
    
    # Run search
    try:
        success = checker.run_search()
        sys.exit(0 if success else 1)
    except KeyboardInterrupt:
        print("\n\n⚠️  Search interrupted by user")
        sys.exit(1)
    except Exception as e:
        print(f"❌ Unexpected error: {e}")
        sys.exit(1)

if __name__ == '__main__':
    if not common.require_dispatched_aiuser("emailharvester_checker.py"):
        raise SystemExit(77)
    main()
# Copyrights to Andrea Bodei 2026-2036 www.andreabodei.com
