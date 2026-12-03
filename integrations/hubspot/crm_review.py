"""Aggregate a conservative CRM review from the read-only HubSpot connector.

The provider may omit properties. Empty/unreturned data is a review signal,
not proof that a field is missing from the source CRM.
"""
from agents.crm_hygiene.nodes.analyze_deals import check_missing_fields


def summarize_review(batch):
    """Apply the existing CRM presence rule to available owner/value fields."""
    result = {
        'source': 'hubspot_account_type_not_verified',
        'deals_read': len(batch.records),
        'pages_read': batch.pages,
        'truncated': batch.truncated,
        'review_candidates': 0,
        'owner_unreturned_or_empty': 0,
        'amount_unreturned_or_empty': 0,
        'checks_not_evaluated': [
            'last_customer_contact', 'time_in_stage', 'contact_email', 'contact_phone'
        ],
        'note': ('Read-only aggregate preview. Unreturned or empty properties need '
                 'verification; they are not confirmed CRM defects. No CRM changes made.'),
    }
    for properties in batch.records:
        missing = check_missing_fields({
            'owner': properties.get('hubspot_owner_id'),
            'deal_value': properties.get('amount'),
        })
        owner = 'owner' in missing
        amount = 'deal_value' in missing
        result['owner_unreturned_or_empty'] += owner
        result['amount_unreturned_or_empty'] += amount
        result['review_candidates'] += owner or amount
    return result
