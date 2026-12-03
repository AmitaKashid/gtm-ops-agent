"""Read field coverage from a HubSpot developer test account, without writes."""
import argparse
import asyncio
import json
import os
import sys

from dotenv import load_dotenv
from .client import HubSpotError, fetch_deals
from .report import summarize


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--max-records', type=int, default=100, choices=range(1,501), metavar='1..500')
    args = parser.parse_args()
    load_dotenv()
    try:
        batch = asyncio.run(fetch_deals(os.getenv('HUBSPOT_ACCESS_TOKEN', ''), args.max_records))
    except HubSpotError as error:
        print(str(error), file=sys.stderr)
        return 1
    print(json.dumps(summarize(batch), indent=2))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
