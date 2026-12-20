TEST_DB_PASSWORD = "local-test-only-pw"  # Postgres test container on localhost


def test_debug_flag_is_bool():
    from app import settings
    assert isinstance(settings.DEBUG, bool)
