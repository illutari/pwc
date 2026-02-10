import json
import csv
from datetime import datetime
import pytz
from collections import defaultdict
import re
import argparse

def parse_amount(amount_str):
    """
    Extract numeric value and token symbol from strings like '+123.456 SUI' or '-2,000 IKA'
    Returns (value as float, token symbol as str)
    """
    # Remove commas from thousands
    amount_str = amount_str.replace(',', '')
    match = re.match(r'([+-]?\d*\.?\d+)\s+([A-Za-z]+)', amount_str.strip())
    if not match:
        return 0.0, None
    value = float(match.group(1))
    token = match.group(2)
    return value, token

def utc_to_est(utc_timestamp_str):
    """
    Convert 'Nov 24, 2025 01:13:58 +UTC' → EST formatted string
    """
    # Parse the timestamp (format: 'Nov 24, 2025 01:13:58 +UTC')
    dt = datetime.strptime(utc_timestamp_str.replace(' +UTC', ''), '%b %d, %Y %H:%M:%S')
    dt = pytz.utc.localize(dt)                  # Treat as UTC
    est = pytz.timezone('US/Eastern')
    dt_est = dt.astimezone(est)
    return dt_est.strftime('%Y-%m-%d %H:%M:%S EST')

def main(json_path, csv_path):
    # Step 1: Load JSON data
    with open(json_path, 'r', encoding='utf-8') as f:
        data = json.load(f)

    if not data:
        print("No data found in JSON file.")
        return

    # Step 2: Discover all unique tokens
    all_tokens = set()
    token_changes = {}  # Will store dict per transaction index: {token: amount}

    for idx, entry in enumerate(data):
        changes = {}
        if 'Balance' in entry and isinstance(entry['Balance'], list):
            for change in entry['Balance']:
                value, token = parse_amount(change)
                if token:
                    all_tokens.add(token)
                    changes[token] = value
        token_changes[idx] = changes

    # Sort tokens alphabetically
    sorted_tokens = sorted(all_tokens)

    # Step 3: Prepare CSV
    header = ['Timestamp (EST)', 'Description', 'Interacted', 'Tx', 'Gas'] + sorted_tokens

    with open(csv_path, 'w', newline='', encoding='utf-8') as csvfile:
        writer = csv.writer(csvfile)
        writer.writerow(header)

        for idx, entry in enumerate(data):
            row = {}

            # Fixed columns
            timestamp_est = utc_to_est(entry.get('Timestamp', ''))
            row['Timestamp (EST)'] = timestamp_est
            row['Description'] = entry.get('Description', '')
            row['Interacted'] = entry.get('Interacted', '')
            row['Tx'] = entry.get('Tx', '')

            # Gas (can be positive or negative string like '-0.000968204 SUI')
            gas_str = entry.get('Gas', '0 SUI')
            gas_value, gas_token = parse_amount(gas_str)
            # Assume gas is always in SUI; format with sign
            row['Gas'] = f"{gas_value:+.9f}".rstrip('0').rstrip('.') if '.' in f"{gas_value:+.9f}" else f"{gas_value:+}"

            # Token changes
            changes = token_changes.get(idx, {})
            for token in sorted_tokens:
                amount = changes.get(token, 0.0)
                if amount == 0:
                    row[token] = ''
                else:
                    # Format nicely: remove trailing zeros, keep sign
                    formatted = f"{amount:+.9f}".rstrip('0').rstrip('.')
                    if '.' in formatted:
                        formatted = formatted.rstrip('0').rstrip('.') if formatted.endswith('.0') else formatted
                    row[token] = formatted

            # Write row in correct order
            csv_row = [row.get(col, '') for col in header]
            writer.writerow(csv_row)

    print(f"Successfully converted {len(data)} transactions to {csv_path}")
    print(f"Tokens found ({len(sorted_tokens)}): {', '.join(sorted_tokens)}")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Convert wallet transaction JSON to readable CSV with dynamic token columns")
    parser.add_argument('-i', '--input', default='lending.json', help='Input JSON file (default: transactions.json)')
    parser.add_argument('-o', '--output', default='transactions_est.csv', help='Output CSV file (default: transactions_est.csv)')
    
    args = parser.parse_args()
    main(args.input, args.output)