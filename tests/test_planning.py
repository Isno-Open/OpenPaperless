"""Planification des passages : autour de la date attendue de la prochaine facture."""

from datetime import UTC, date, datetime, timedelta

from openpaperless.planning import LATE_RETRY, MAX_SILENCE, RETRY, expected, next_check, period

# Free : une facture le 2 de chaque mois.
MONTHLY = [date(2026, m, 2) for m in range(1, 13)]


def at(y, m, d, h=10):
    return datetime(y, m, d, h, tzinfo=UTC)


def test_period_is_the_usual_gap_and_ignores_a_credit_next_to_its_invoice():
    assert period(MONTHLY) == timedelta(days=31)  # médiane de 28, 30 et 31 jours
    with_credit = [*MONTHLY, date(2026, 12, 5)]  # avoir 3 jours après la facture
    assert period(with_credit) == period(MONTHLY)
    assert period([date(2026, 12, 2)]) is None and expected([]) is None


def test_no_visit_before_the_window_then_daily_until_it_arrives():
    last_run = at(2026, 12, 3)  # la facture du 2 décembre est arrivée
    nxt = next_check(MONTHLY, last_run, True, at(2026, 12, 11))
    assert date(2026, 12, 28) <= nxt.date() <= date(2026, 12, 31)  # fenêtre avant le 2 janvier
    assert nxt - last_run > timedelta(days=20)  # rien d'ici là
    in_window = at(2026, 12, 30)
    assert next_check(MONTHLY, in_window, True, in_window) == in_window + RETRY


def test_late_invoice_weekly_then_never_more_than_a_month_of_silence():
    late = at(2027, 1, 25)  # attendue le 2 janvier, toujours rien
    assert next_check(MONTHLY, late, True, late) == late + LATE_RETRY
    annual = [date(2024, 12, 1), date(2025, 12, 1), date(2026, 12, 1)]
    run = at(2026, 12, 2)
    assert next_check(annual, run, True, run) == run + MAX_SILENCE  # pas un an sans passer


def test_first_run_failure_and_unknown_rhythm():
    now = at(2026, 12, 11)
    assert next_check(MONTHLY, None, True, now) == now
    assert next_check(MONTHLY, at(2026, 12, 3), False, now) == at(2026, 12, 3) + RETRY  # échec : demain
    assert next_check([date(2026, 12, 2)], at(2026, 12, 3), True, now) == at(2026, 12, 3) + RETRY


def test_expected_amount_is_the_usual_one_and_ignores_credits():
    from decimal import Decimal

    from openpaperless.planning import expected_amount

    old = [(date(2026, m, 2), Decimal("39.99")) for m in (7, 8, 9)]  # ancien tarif
    new = [(date(2026, m, 2), Decimal("49.99")) for m in (10, 11, 12)]
    credits = [(date(2026, 11, 5), Decimal("-4.66")), (date(2026, 12, 5), Decimal("-4.66"))]
    # Le tarif récent, pas la moyenne de tout l'historique ; les avoirs n'y entrent pas.
    assert expected_amount(old + new + credits) == Decimal("49.99")
    assert expected_amount([(date(2026, 12, 2), None)]) is None
