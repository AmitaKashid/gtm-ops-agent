"""Conservative read-only field-presence insights for HubSpot-shaped records."""


def present(value):
    return value is not None and (not isinstance(value, str) or bool(value.strip()))


def review_batch(batch):
    """Return traceable review signals, not claims about CRM data quality."""
    rows = []
    for index, record in enumerate(batch.records, 1):
        owner = present(record.get('hubspot_owner_id'))
        amount = present(record.get('amount'))
        stage = present(record.get('dealstage'))
        modified = present(record.get('hs_lastmodifieddate'))
        checks = []
        if not owner: checks.append('Verify whether an owner is assigned before routing.')
        if not stage: checks.append('Verify the deal stage before pipeline reporting.')
        if not amount: checks.append('Verify the deal amount before revenue reporting.')
        rows.append({'record_number':index, 'owner_returned':owner, 'stage_returned':stage,
                     'amount_returned':amount, 'last_modified_returned':modified,
                     'verification_checks':checks})
    return {'deals_read':len(rows), 'pages_read':batch.pages, 'truncated':batch.truncated,
            'candidates':sum(bool(row['verification_checks']) for row in rows),
            'checks_count':sum(len(row['verification_checks']) for row in rows),
            'records':rows,
            'not_evaluated':['last_customer_contact','time_in_stage','contact_email','contact_phone','deal_currency'],
            'note':'Unreturned or empty fields are review signals, not confirmed defects. Last-modified is not last customer contact. No CRM changes made.'}
