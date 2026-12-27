"""Regression tests for trading safety, validation and data integrity."""
import os
import sys
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from app.db import Base
import app.models  # noqa: F401  (registers all tables on Base.metadata)
from app.models.account import Account
from app.models.app_state import AppState
from app.models.order import Order
from app.models.position import Position
from app.models.stock import LatestQuote, PriceHistory, Stock
from app.models.trade import Trade
from app.models.user import User
from app.models.wallet import WalletTransaction
from app.schemas.order import OrderCreate
from app.services.ai_config import get_ai_config, set_ai_config
from app.services.backtest import run_backtest
from app.services.charges import compute_charges
from app.services.execution_service import execute_order
from app.services.market_clock import get_ist_now
from app.services.order_engine import run_order_engine
from app.services.order_service import cancel_order, place_order
from app.services.square_off import square_off_mis_positions


@pytest.fixture()
def engine(tmp_path):
    eng = create_engine(
        f"sqlite:///{tmp_path / 'test.db'}",
        connect_args={'check_same_thread': False},
    )
    Base.metadata.create_all(eng)
    yield eng
    eng.dispose()


@pytest.fixture()
def db(engine):
    Session = sessionmaker(bind=engine, autoflush=False)
    session = Session()
    try:
        yield session
    finally:
        session.close()


def _make_user(db, email='trader@example.com', cash=100_000_000):
    from app.services.auth_service import hash_password

    user = User(name='Test Trader', email=email, password_hash=hash_password('password123'))
    db.add(user)
    db.flush()
    account = Account(
        user_id=user.id,
        cash_balance=cash,
        starting_balance=cash,
        realized_pnl_total=0,
    )
    db.add(account)
    db.commit()
    db.refresh(user)
    db.refresh(account)
    return user, account


def _make_stock(db, symbol='TEST', price=10000, with_quote=True, day_high=None, day_low=None):
    stock = Stock(
        symbol=symbol,
        yf_symbol=f'{symbol}.NS',
        exchange='NSE',
        company_name='Test Industries',
        sector='Information Technology',
        is_active=True,
    )
    db.add(stock)
    db.flush()
    quote = None
    if with_quote:
        quote = LatestQuote(
            stock_id=stock.id,
            price=price,
            prev_close=int(price * 0.99),
            open=int(price * 0.995),
            day_high=day_high if day_high is not None else int(price * 1.01),
            day_low=day_low if day_low is not None else int(price * 0.99),
            volume=1000,
            day_change=int(price * 0.01),
            day_change_pct=1.0,
        )
        db.add(quote)
    db.commit()
    db.refresh(stock)
    if quote:
        db.refresh(quote)
    return stock, quote


def _enable_replay(db):
    db.add(AppState(key='replay_mode', value='true'))
    db.commit()


def _future():
    return datetime.now(timezone.utc).replace(tzinfo=None) + timedelta(days=1)


def test_execute_order_refuses_order_cancelled_in_another_session(db, engine):
    user, account = _make_user(db)
    stock, _ = _make_stock(db)
    account.cash_balance = 100_000 - 80_000
    db.commit()
    order = Order(
        user_id=user.id,
        stock_id=stock.id,
        side='BUY',
        product_type='CNC',
        order_type='LIMIT',
        quantity=8,
        limit_price=8000,
        placed_price=10000,
        placed_day_high=10100,
        placed_day_low=9900,
        validity='DAY',
        status='PENDING',
        blocked_amount=80_000,
        expires_at=_future(),
    )
    db.add(order)
    db.commit()
    stale_order = db.query(Order).filter(Order.id == order.id).one()

    # Another session cancels the order; this session still holds the stale
    # PENDING object. Executing it would double-credit the released block.
    other = sessionmaker(bind=engine)()
    try:
        other_order = other.query(Order).filter(Order.id == order.id).one()
        other_order.status = 'CANCELLED'
        other_order.blocked_amount = 0
        other.commit()
    finally:
        other.close()

    cash_before = db.query(Account).filter(Account.user_id == user.id).one().cash_balance
    with pytest.raises(ValueError):
        execute_order(db, stale_order, fill_price=8000, reason='LIMIT_HIT')
    db.rollback()
    db.expire_all()

    assert db.query(Account).filter(Account.user_id == user.id).one().cash_balance == cash_before
    assert db.query(Trade).filter(Trade.order_id == order.id).count() == 0


def test_square_off_does_not_invent_price_without_quote(db):
    user, _ = _make_user(db)
    stock, _ = _make_stock(db, with_quote=False)
    today = get_ist_now().strftime('%Y-%m-%d')
    pos = Position(
        user_id=user.id,
        stock_id=stock.id,
        trade_date=today,
        net_quantity=10,
        avg_price=10000,
        margin_blocked=20000,
        realized_pnl=0,
        is_open=True,
    )
    db.add(pos)
    db.commit()

    square_off_mis_positions(db)
    db.expire_all()

    refreshed = db.query(Position).filter(Position.id == pos.id).one()
    assert refreshed.is_open is True
    assert db.query(Trade).count() == 0


def test_square_off_closes_position_from_previous_session(db):
    user, _ = _make_user(db)
    stock, _ = _make_stock(db, price=12000, day_high=12200, day_low=11800)
    yesterday = (get_ist_now() - timedelta(days=1)).strftime('%Y-%m-%d')
    pos = Position(
        user_id=user.id,
        stock_id=stock.id,
        trade_date=yesterday,
        net_quantity=10,
        avg_price=11000,
        margin_blocked=22000,
        realized_pnl=0,
        is_open=True,
    )
    db.add(pos)
    db.commit()

    square_off_mis_positions(db)
    db.expire_all()

    refreshed = db.query(Position).filter(Position.id == pos.id).one()
    assert refreshed.is_open is False
    assert refreshed.net_quantity == 0
    assert db.query(Position).count() == 1
    trade = db.query(Trade).one()
    assert trade.reason == 'SQUARE_OFF'
    assert trade.price == 12000


def test_sl_m_gap_insufficient_funds_rejects_and_releases_block(db):
    user, account = _make_user(db, cash=0)
    stock, _ = _make_stock(db, price=12000, day_high=12000, day_low=9000)
    block = 10 * 10000 + compute_charges('BUY', 'CNC', 10, 10000)
    order = Order(
        user_id=user.id,
        stock_id=stock.id,
        side='BUY',
        product_type='CNC',
        order_type='SL_M',
        quantity=10,
        trigger_price=10000,
        placed_price=9900,
        placed_day_high=9900,
        placed_day_low=9800,
        validity='DAY',
        status='PENDING',
        blocked_amount=block,
        expires_at=_future(),
    )
    db.add(order)
    db.commit()

    run_order_engine(db)
    db.expire_all()

    o = db.query(Order).filter(Order.id == order.id).one()
    assert o.status == 'REJECTED'
    assert o.blocked_amount == 0
    acct = db.query(Account).filter(Account.user_id == user.id).one()
    assert acct.cash_balance == block
    assert db.query(Trade).count() == 0


def test_limit_buy_fills_when_price_crosses_limit(db):
    user, _ = _make_user(db)
    stock, quote = _make_stock(db, price=10000, day_high=10100, day_low=9950)
    _enable_replay(db)
    order = place_order(
        db,
        user.id,
        OrderCreate(
            symbol='TEST',
            side='BUY',
            product_type='CNC',
            order_type='LIMIT',
            quantity=5,
            limit_price=95.0,
        ),
    )
    assert order.status == 'PENDING'

    run_order_engine(db)
    db.expire_all()
    assert db.query(Order).filter(Order.id == order.id).one().status == 'PENDING'

    q = db.query(LatestQuote).filter(LatestQuote.stock_id == stock.id).one()
    q.price = 9400
    q.day_low = 9300
    db.commit()

    run_order_engine(db)
    db.expire_all()
    assert db.query(Order).filter(Order.id == order.id).one().status == 'EXECUTED'
    trade = db.query(Trade).filter(Trade.order_id == order.id).one()
    assert trade.price == 9400


def test_cancel_pending_order_releases_blocked_cash(db):
    user, _ = _make_user(db)
    _make_stock(db, price=10000)
    _enable_replay(db)
    order = place_order(
        db,
        user.id,
        OrderCreate(
            symbol='TEST',
            side='BUY',
            product_type='CNC',
            order_type='LIMIT',
            quantity=5,
            limit_price=95.0,
        ),
    )
    assert order.blocked_amount > 0

    cancelled = cancel_order(db, user.id, order.id)
    assert cancelled.status == 'CANCELLED'
    assert cancelled.blocked_amount == 0
    db.expire_all()
    acct = db.query(Account).filter(Account.user_id == user.id).one()
    assert acct.cash_balance == 100_000_000
    releases = db.query(WalletTransaction).filter(
        WalletTransaction.type == 'ORDER_RELEASE',
        WalletTransaction.ref_order_id == order.id,
    ).count()
    assert releases == 1

    with pytest.raises(ValueError):
        cancel_order(db, user.id, order.id)


def test_backtest_backfill_does_not_duplicate_candles(db, monkeypatch):
    stock, _ = _make_stock(db)
    base = datetime(2025, 1, 1)
    for i in range(40):
        db.add(PriceHistory(
            stock_id=stock.id,
            interval='1d',
            ts=base + timedelta(days=i),
            open=10000,
            high=10100,
            low=9900,
            close=10000 + i,
            volume=1000,
        ))
    db.commit()

    aware_base = base.replace(tzinfo=timezone.utc)
    history = [
        {
            'ts': aware_base + timedelta(days=i),
            'open': 10000,
            'high': 10200,
            'low': 9800,
            'close': 10000 + i,
            'volume': 1100,
        }
        for i in range(60)
    ]

    class FakeProvider:
        def get_history(self, symbol, interval='1d', period='2y'):
            return history

    import app.providers as providers
    monkeypatch.setattr(providers, 'get_active_provider', lambda is_replay=False: FakeProvider())

    result = run_backtest(db, 'TEST', 'buy_hold', {}, 60)
    assert 'error' not in result

    rows = db.query(PriceHistory).filter(
        PriceHistory.stock_id == stock.id,
        PriceHistory.interval == '1d',
    ).all()
    timestamps = [row.ts for row in rows]
    assert len(timestamps) == 60
    assert len(set(timestamps)) == 60


def test_test_connection_never_leaks_stored_key_to_other_host():
    from app.api.ai import _resolve_test_connection

    stored = {
        'base_url': 'http://localhost:11434/v1',
        'api_key': 'stored-secret',
        'model': 'llama3.1',
    }
    with pytest.raises(ValueError):
        _resolve_test_connection({'base_url': 'https://evil.example/v1'}, stored)

    url, key, model = _resolve_test_connection(
        {'base_url': 'https://evil.example/v1', 'api_key': 'user-key'}, stored
    )
    assert (url, key) == ('https://evil.example/v1', 'user-key')

    url, key, model = _resolve_test_connection({}, stored)
    assert (url, key, model) == ('http://localhost:11434/v1', 'stored-secret', 'llama3.1')

    _url, key, _model = _resolve_test_connection(
        {'base_url': 'http://localhost:11434/v1/'}, stored
    )
    assert key == 'stored-secret'

    with pytest.raises(ValueError):
        _resolve_test_connection({'base_url': 'file:///etc/passwd'}, stored)


def test_ai_config_ignores_invalid_numbers(db):
    set_ai_config(db, {
        'enabled': True,
        'watchlist': ['tcs', ' infy '],
        'interval_minutes': 'abc',
        'max_trades_per_day': None,
        'cooldown_minutes': -5,
        'min_confidence': 'nope',
        'dry_run': True,
    })
    cfg = get_ai_config(db)
    assert cfg['watchlist'] == ['TCS', 'INFY']
    assert cfg['interval_minutes'] >= 1
    assert cfg['max_trades_per_day'] >= 1
    assert cfg['cooldown_minutes'] >= 0
    assert 0.0 <= cfg['min_confidence'] <= 1.0


def test_backtest_rejects_bad_params(db):
    stock, _ = _make_stock(db)
    base = datetime(2025, 1, 1)
    for i in range(105):
        db.add(PriceHistory(
            stock_id=stock.id,
            interval='1d',
            ts=base + timedelta(days=i),
            open=10000,
            high=10100,
            low=9900,
            close=10000 + i,
            volume=1000,
        ))
    db.commit()

    assert 'error' in run_backtest(db, 'TEST', 'sma_crossover', {'fast': 0, 'slow': 10})
    assert 'error' in run_backtest(db, 'TEST', 'sma_crossover', {'fast': 'abc', 'slow': 10})
