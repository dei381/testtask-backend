from app.security import build_webhook_signature, verify_webhook_signature


def test_build_webhook_signature_matches_expected_example():
    payload = {
        "transaction_id": "5eae174f-7cd0-472c-bd36-35660f00132b",
        "user_id": 1,
        "account_id": 1,
        "amount": 100,
    }

    assert build_webhook_signature(payload, "gfdmhghif38yrf9ew0jkf32") == "7b47e41efe564a062029da3367bde8844bea0fb049f894687cee5d57f2858bc8"


def test_verify_webhook_signature_rejects_invalid_signature():
    payload = {
        "transaction_id": "5eae174f-7cd0-472c-bd36-35660f00132b",
        "user_id": 1,
        "account_id": 1,
        "amount": 100,
        "signature": "invalid",
    }

    assert verify_webhook_signature(payload, "gfdmhghif38yrf9ew0jkf32") is False
