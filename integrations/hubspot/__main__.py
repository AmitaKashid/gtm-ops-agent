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
from .insights import review_batch


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--max-records', type=int, default=100, choices=range(1,501), metavar='1..500')
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--crm-review', action='store_true', help='show the conservative CRM review')
    mode.add_argument('--insights', action='store_true', help='show per-record field-presence review signals')
    args = parser.parse_args()
    load_dotenv()
    try:
        batch = asyncio.run(fetch_deals(os.getenv('HUBSPOT_ACCESS_TOKEN', ''), args.max_records))
    except HubSpotError as error:
        print(str(error), file=sys.stderr)
        return 1
    print(json.dumps(review_batch(batch) if args.insights else summarize_review(batch) if args.crm_review else summarize(batch), indent=2))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
