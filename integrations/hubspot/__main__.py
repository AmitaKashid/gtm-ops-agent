"""Read field coverage from a HubSpot developer test account, without writes."""
import argparse
import asyncio
import json
import os
import sys

from dotenv import load_dotenv
from .client import HubSpotError, fetch_deals
from .report import summarize
from .crm_review import summarize_review


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--max-records', type=int, default=100, choices=range(1,501), metavar='1..500')
    parser.add_argument('--crm-review', action='store_true', help='show the conservative CRM review instead of field coverage')
    args = parser.parse_args()
    load_dotenv()
    try:
        batch = asyncio.run(fetch_deals(os.getenv('HUBSPOT_ACCESS_TOKEN', ''), args.max_records))
    except HubSpotError as error:
        print(str(error), file=sys.stderr)
        return 1
    print(json.dumps(summarize_review(batch) if args.crm_review else summarize(batch), indent=2))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
