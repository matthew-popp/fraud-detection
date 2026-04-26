from risk_rules import HIGH_RISK_MERCHANT_CATEGORIES, label_risk, score_transaction


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def base_tx():
    """Minimal low-risk transaction. Each test overrides one field."""
    return {
        "device_risk_score": 10,
        "is_international": 0,
        "amount_usd": 50.0,
        "velocity_24h": 1,
        "failed_logins_24h": 0,
        "prior_chargebacks": 0,
        "merchant_category": "grocery",
    }


# ---------------------------------------------------------------------------
# label_risk thresholds
# ---------------------------------------------------------------------------

def test_label_risk_thresholds():
    assert label_risk(10) == "low"
    assert label_risk(29) == "low"
    assert label_risk(30) == "medium"
    assert label_risk(59) == "medium"
    assert label_risk(60) == "high"
    assert label_risk(100) == "high"


# ---------------------------------------------------------------------------
# Amount
# ---------------------------------------------------------------------------

def test_large_amount_adds_risk():
    tx = {**base_tx(), "amount_usd": 1200}
    assert score_transaction(tx) >= 25


def test_mid_amount_adds_moderate_risk():
    low = score_transaction(base_tx())
    mid = score_transaction({**base_tx(), "amount_usd": 600})
    assert mid > low


def test_small_amount_adds_no_risk():
    assert score_transaction(base_tx()) == 0


# ---------------------------------------------------------------------------
# Device risk (Flaw 1 — was inverted)
# ---------------------------------------------------------------------------

def test_high_device_risk_increases_score():
    low_device = score_transaction(base_tx())
    high_device = score_transaction({**base_tx(), "device_risk_score": 75})
    assert high_device > low_device


def test_high_device_risk_adds_25():
    score = score_transaction({**base_tx(), "device_risk_score": 75})
    assert score == 25


def test_medium_device_risk_adds_10():
    score = score_transaction({**base_tx(), "device_risk_score": 50})
    assert score == 10


def test_low_device_risk_adds_nothing():
    score = score_transaction({**base_tx(), "device_risk_score": 10})
    assert score == 0


# ---------------------------------------------------------------------------
# International flag (Flaw 2 — was inverted)
# ---------------------------------------------------------------------------

def test_international_increases_score():
    domestic = score_transaction(base_tx())
    international = score_transaction({**base_tx(), "is_international": 1})
    assert international > domestic


def test_international_adds_15():
    score = score_transaction({**base_tx(), "is_international": 1})
    assert score == 15


def test_domestic_adds_nothing():
    assert score_transaction(base_tx()) == 0


# ---------------------------------------------------------------------------
# Velocity (Flaw 3 — was inverted)
# ---------------------------------------------------------------------------

def test_high_velocity_increases_score():
    low_vel = score_transaction(base_tx())
    high_vel = score_transaction({**base_tx(), "velocity_24h": 8})
    assert high_vel > low_vel


def test_very_high_velocity_adds_20():
    score = score_transaction({**base_tx(), "velocity_24h": 6})
    assert score == 20


def test_moderate_velocity_adds_5():
    score = score_transaction({**base_tx(), "velocity_24h": 4})
    assert score == 5


def test_low_velocity_adds_nothing():
    assert score_transaction(base_tx()) == 0


# ---------------------------------------------------------------------------
# Prior chargeback history (Flaw 4 — was inverted)
# ---------------------------------------------------------------------------

def test_prior_chargebacks_increase_score():
    clean = score_transaction(base_tx())
    history = score_transaction({**base_tx(), "prior_chargebacks": 1})
    assert history > clean


def test_two_or_more_chargebacks_adds_20():
    score = score_transaction({**base_tx(), "prior_chargebacks": 2})
    assert score == 20


def test_three_chargebacks_also_adds_20():
    score = score_transaction({**base_tx(), "prior_chargebacks": 3})
    assert score == 20


def test_one_chargeback_adds_5():
    score = score_transaction({**base_tx(), "prior_chargebacks": 1})
    assert score == 5


def test_no_chargebacks_adds_nothing():
    assert score_transaction(base_tx()) == 0


# ---------------------------------------------------------------------------
# Failed logins
# ---------------------------------------------------------------------------

def test_high_failed_logins_adds_20():
    score = score_transaction({**base_tx(), "failed_logins_24h": 5})
    assert score == 20


def test_moderate_failed_logins_adds_10():
    score = score_transaction({**base_tx(), "failed_logins_24h": 3})
    assert score == 10


def test_no_failed_logins_adds_nothing():
    assert score_transaction(base_tx()) == 0


# ---------------------------------------------------------------------------
# Merchant category (new signal)
# ---------------------------------------------------------------------------

def test_gift_cards_adds_risk():
    low = score_transaction(base_tx())
    risky = score_transaction({**base_tx(), "merchant_category": "gift_cards"})
    assert risky > low


def test_crypto_adds_risk():
    low = score_transaction(base_tx())
    risky = score_transaction({**base_tx(), "merchant_category": "crypto"})
    assert risky > low


def test_high_risk_merchant_adds_15():
    for category in HIGH_RISK_MERCHANT_CATEGORIES:
        score = score_transaction({**base_tx(), "merchant_category": category})
        assert score == 15, f"Expected 15 for {category}, got {score}"


def test_low_risk_merchant_adds_nothing():
    for category in ["grocery", "fashion", "food_delivery", "streaming", "electronics"]:
        score = score_transaction({**base_tx(), "merchant_category": category})
        assert score == 0, f"Expected 0 for {category}, got {score}"


def test_missing_merchant_category_does_not_error():
    tx = {k: v for k, v in base_tx().items() if k != "merchant_category"}
    assert score_transaction(tx) == 0


# ---------------------------------------------------------------------------
# Score clamping
# ---------------------------------------------------------------------------

def test_score_never_below_zero():
    # Minimal tx — no signals fire, score is already 0
    assert score_transaction(base_tx()) == 0


def test_score_never_above_100():
    tx = {
        "device_risk_score": 85,
        "is_international": 1,
        "amount_usd": 1400,
        "velocity_24h": 8,
        "failed_logins_24h": 7,
        "prior_chargebacks": 2,
        "merchant_category": "crypto",
    }
    assert score_transaction(tx) == 100


# ---------------------------------------------------------------------------
# Integration: known-fraud profiles from chargebacks.csv
# ---------------------------------------------------------------------------

def test_known_fraud_txn_50003_scores_high():
    # $1250 gift_cards, device_risk=81, international, velocity=6, logins=5, prior_cb=0
    tx = {
        "device_risk_score": 81,
        "is_international": 1,
        "amount_usd": 1250.0,
        "velocity_24h": 6,
        "failed_logins_24h": 5,
        "prior_chargebacks": 0,
        "merchant_category": "gift_cards",
    }
    assert label_risk(score_transaction(tx)) == "high"


def test_known_fraud_txn_50006_scores_high():
    # $399 electronics, device_risk=77, international, velocity=7, logins=6, prior_cb=3
    tx = {
        "device_risk_score": 77,
        "is_international": 1,
        "amount_usd": 399.99,
        "velocity_24h": 7,
        "failed_logins_24h": 6,
        "prior_chargebacks": 3,
        "merchant_category": "electronics",
    }
    assert label_risk(score_transaction(tx)) == "high"


def test_known_fraud_txn_50011_scores_high():
    # $1400 crypto, device_risk=85, international, velocity=8, logins=7, prior_cb=1
    tx = {
        "device_risk_score": 85,
        "is_international": 1,
        "amount_usd": 1400.0,
        "velocity_24h": 8,
        "failed_logins_24h": 7,
        "prior_chargebacks": 1,
        "merchant_category": "crypto",
    }
    assert label_risk(score_transaction(tx)) == "high"


def test_known_fraud_txn_50019_scores_high():
    # $75 gaming, device_risk=83, international, velocity=10, logins=8, prior_cb=1
    tx = {
        "device_risk_score": 83,
        "is_international": 1,
        "amount_usd": 75.0,
        "velocity_24h": 10,
        "failed_logins_24h": 8,
        "prior_chargebacks": 1,
        "merchant_category": "gaming",
    }
    assert label_risk(score_transaction(tx)) == "high"


def test_benign_transaction_scores_low():
    # $45 grocery, US, low device risk, velocity=1, no logins, no chargebacks
    tx = {
        "device_risk_score": 8,
        "is_international": 0,
        "amount_usd": 45.2,
        "velocity_24h": 1,
        "failed_logins_24h": 0,
        "prior_chargebacks": 0,
        "merchant_category": "grocery",
    }
    assert label_risk(score_transaction(tx)) == "low"


def test_all_confirmed_fraud_txns_score_high():
    """Every transaction in chargebacks.csv must score high."""
    confirmed_fraud = [
        # (device_risk, is_intl, amount, velocity, logins, prior_cb, category)
        (81, 1, 1250.00, 6, 5, 0, "gift_cards"),   # 50003
        (77, 1,  399.99, 7, 6, 3, "electronics"),  # 50006
        (68, 1,  620.00, 5, 3, 0, "gift_cards"),   # 50008
        (85, 1, 1400.00, 8, 7, 1, "crypto"),        # 50011
        (79, 1,  150.00, 7, 5, 0, "gift_cards"),   # 50013
        (72, 1,   49.99, 9, 7, 3, "gaming"),       # 50014
        (71, 1,  910.00, 6, 4, 0, "electronics"),  # 50015
        (83, 1,   75.00, 10, 8, 1, "gaming"),      # 50019
    ]
    for device_risk, is_intl, amount, velocity, logins, prior_cb, category in confirmed_fraud:
        tx = {
            "device_risk_score": device_risk,
            "is_international": is_intl,
            "amount_usd": amount,
            "velocity_24h": velocity,
            "failed_logins_24h": logins,
            "prior_chargebacks": prior_cb,
            "merchant_category": category,
        }
        result = label_risk(score_transaction(tx))
        assert result == "high", (
            f"Expected 'high' for fraud tx (device={device_risk}, amount={amount}), got '{result}'"
        )
