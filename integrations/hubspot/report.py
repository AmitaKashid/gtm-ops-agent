"""Aggregate field coverage only; missing means unreturned or empty."""
from decimal import Decimal, InvalidOperation


def _present(value):
    return isinstance(value, str) and bool(value.strip())


def summarize(batch):
    result = {'source': 'hubspot_account_type_not_verified', 'deals_read': len(batch.records), 'pages_read': batch.pages,
              'truncated': batch.truncated, 'stage_returned': 0, 'owner_returned': 0,
              'amount_valid': 0, 'amount_zero': 0, 'amount_unreturned_or_empty': 0, 'amount_invalid': 0,
              'last_modified_returned': 0, 'note': 'Field presence only; not a CRM hygiene score or sales outcome.'}
    for properties in batch.records:
        result['stage_returned'] += _present(properties.get('dealstage'))
        result['owner_returned'] += _present(properties.get('hubspot_owner_id'))
        result['last_modified_returned'] += _present(properties.get('hs_lastmodifieddate'))
        amount = properties.get('amount')
        if not _present(amount):
            result['amount_unreturned_or_empty'] += 1
            continue
        try:
            value = Decimal(amount)
            if not value.is_finite(): raise InvalidOperation()
        except (InvalidOperation, ValueError):
            result['amount_invalid'] += 1
            continue
        result['amount_valid'] += 1
        result['amount_zero'] += value == 0
    return result
