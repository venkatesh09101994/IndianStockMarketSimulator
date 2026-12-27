from datetime import datetime, timedelta, timezone
from sqlalchemy import func
from sqlalchemy.orm import Session
from app.config import settings
from app.models.account import Account
from app.models.stock import Stock
from app.models.order import Order
from app.models.holding import Holding
from app.models.wallet import WalletTransaction
from app.schemas.order import OrderCreate
from app.services.market_clock import (
    is_market_open, is_mis_allowed, get_ist_now
)
from app.services.execution_service import execute_order
from app.services.charges import compute_charges
from app.services.trading_lock import synchronized


def _next_market_close_utc() -> datetime:
    """UTC-naive timestamp of the next 15:30 IST close (weekdays only)."""
    now_ist = get_ist_now()
    close_ist = now_ist.replace(hour=15, minute=30, second=0, microsecond=0)
    if now_ist >= close_ist:
        close_ist += timedelta(days=1)
    while close_ist.weekday() >= 5:
        close_ist += timedelta(days=1)
    return close_ist.astimezone(timezone.utc).replace(tzinfo=None)


def _expiry_for(validity: str) -> datetime:
    if (validity or 'DAY').upper() == 'GTT':
        return (datetime.now(timezone.utc) + timedelta(days=365)).replace(tzinfo=None)
    return _next_market_close_utc()

@synchronized
def place_order(db: Session, user_id: int, order_in: OrderCreate) -> Order:
    stock = db.query(Stock).filter(Stock.symbol == order_in.symbol, Stock.is_active == True).first()
    if not stock:
        raise ValueError(f'Stock {order_in.symbol} not found or inactive')

    if not is_market_open(db):
        raise ValueError('Market is closed. Orders can only be placed during market hours (09:15 - 15:30 IST) or in Replay Mode.')

    if order_in.product_type == 'MIS' and not is_mis_allowed(db):
        raise ValueError('Intraday (MIS) orders are not allowed after 15:15 IST')

    account = db.query(Account).filter(Account.user_id == user_id).first()
    if not account:
        raise ValueError('Account not found')

    quote = stock.quote
    # Never invent a price. Executing against a fake fallback silently corrupts
    # cash balances and P&L, so refuse the order until a real quote exists.
    if not quote or not quote.price or quote.price <= 0:
        raise ValueError(
            f'No live quote available for {stock.symbol}. Wait for the next '
            'market-data refresh and try again.'
        )
    current_price = quote.price

    limit_paise = int(round(order_in.limit_price * 100)) if order_in.limit_price else None
    trigger_paise = int(round(order_in.trigger_price * 100)) if order_in.trigger_price else None

    if order_in.order_type == 'LIMIT':
        if not limit_paise:
            raise ValueError('Limit price is required for LIMIT orders')
        if abs(limit_paise - current_price) / current_price > 0.20:
            raise ValueError('Limit price cannot exceed 20% of current market price')

    if order_in.order_type == 'SL_M':
        if not trigger_paise:
            raise ValueError('Trigger price is required for Stop-Loss (SL_M) orders')
        if order_in.side == 'SELL' and trigger_paise >= current_price:
            raise ValueError('Trigger price for SELL SL_M must be below current market price')
        if order_in.side == 'BUY' and trigger_paise <= current_price:
            raise ValueError('Trigger price for BUY SL_M must be above current market price')

    if order_in.product_type == 'CNC' and order_in.side == 'SELL':
        holding = db.query(Holding).filter(Holding.user_id == user_id, Holding.stock_id == stock.id).first()
        available_qty = holding.quantity if holding else 0

        # Sum the *shares* reserved by pending sell orders, not the number of
        # orders. Counting rows let users oversell by splitting orders up.
        pending_sell_qty = db.query(
            func.coalesce(func.sum(Order.quantity - Order.filled_quantity), 0)
        ).filter(
            Order.user_id == user_id,
            Order.stock_id == stock.id,
            Order.product_type == 'CNC',
            Order.side == 'SELL',
            Order.status == 'PENDING'
        ).scalar() or 0
        if available_qty - pending_sell_qty < order_in.quantity:
            raise ValueError(f'Insufficient holdings: you have {available_qty} shares, cannot sell {order_in.quantity}')

    # Reserve funds/margin close to the price at which the order is expected
    # to fill. SL_M fills at the trigger (or a worse gap price), so blocking
    # against the pre-trigger price can leave the order permanently unfilled.
    if order_in.order_type == 'LIMIT' and limit_paise:
        est_price = limit_paise
    elif order_in.order_type == 'SL_M' and trigger_paise:
        est_price = trigger_paise
    else:
        est_price = current_price
    total_val = order_in.quantity * est_price
    blocked_amount = 0

    if order_in.product_type == 'CNC' and order_in.side == 'BUY':
        est_charges = compute_charges('BUY', 'CNC', order_in.quantity, est_price)
        total_needed = total_val + est_charges
        if account.cash_balance < total_needed:
            raise ValueError(f'Insufficient cash: required Rs {total_needed/100:.2f} (incl. charges), available Rs {account.cash_balance/100:.2f}')
        if order_in.order_type in ['LIMIT', 'SL_M']:
            blocked_amount = total_val + est_charges
            account.cash_balance -= blocked_amount

    elif order_in.product_type == 'MIS':
        req_margin = int(round(total_val * (settings.MIS_MARGIN_PERCENT / 100.0)))
        est_charges = compute_charges(order_in.side, 'MIS', order_in.quantity, est_price)
        total_needed = req_margin + est_charges
        if account.cash_balance < total_needed:
            raise ValueError(f'Insufficient cash for margin: required Rs {total_needed/100:.2f} (incl. charges), available Rs {account.cash_balance/100:.2f}')
        if order_in.order_type in ['LIMIT', 'SL_M']:
            blocked_amount = req_margin + est_charges
            account.cash_balance -= blocked_amount

    order = Order(
        user_id=user_id,
        stock_id=stock.id,
        side=order_in.side,
        product_type=order_in.product_type,
        order_type=order_in.order_type,
        quantity=order_in.quantity,
        limit_price=limit_paise,
        trigger_price=trigger_paise,
        placed_price=current_price,
        placed_day_high=quote.day_high or current_price,
        placed_day_low=quote.day_low or current_price,
        validity=order_in.validity,
        status='PENDING',
        blocked_amount=blocked_amount,
        expires_at=_expiry_for(order_in.validity),
        created_at=datetime.now(timezone.utc)
    )
    db.add(order)
    db.flush()

    if blocked_amount > 0:
        db.add(WalletTransaction(
            user_id=user_id,
            type='ORDER_BLOCK',
            amount=-blocked_amount,
            balance_after=account.cash_balance,
            ref_order_id=order.id,
            note=f'Blocked funds for {order_in.order_type} order #{order.id}'
        ))

    should_execute_now = False
    fill_price = current_price

    if order_in.order_type == 'MARKET':
        should_execute_now = True
    elif order_in.order_type == 'LIMIT':
        if order_in.side == 'BUY' and current_price <= limit_paise:
            should_execute_now = True
            fill_price = current_price
        elif order_in.side == 'SELL' and current_price >= limit_paise:
            should_execute_now = True
            fill_price = current_price

    if should_execute_now:
        execute_order(db, order, fill_price=fill_price, reason='USER')

    db.commit()
    db.refresh(order)
    return order

@synchronized
def cancel_order(db: Session, user_id: int, order_id: int) -> Order:
    order = db.query(Order).filter(Order.id == order_id, Order.user_id == user_id).first()
    if not order:
        raise ValueError('Order not found')
    if order.status != 'PENDING':
        raise ValueError(f'Cannot cancel order with status {order.status}')

    # Atomically move PENDING -> CANCELLED. If another worker claimed or
    # expired the order first, the conditional UPDATE affects no rows.
    claimed = (
        db.query(Order)
        .filter(Order.id == order_id, Order.user_id == user_id, Order.status == 'PENDING')
        .update({Order.status: 'CANCELLED'}, synchronize_session=False)
    )
    if not claimed:
        db.rollback()
        raise ValueError('Order is no longer pending')

    if order.blocked_amount > 0:
        account = db.query(Account).filter(Account.user_id == user_id).first()
        if account:
            account.cash_balance += order.blocked_amount
            db.add(WalletTransaction(
                user_id=user_id,
                type='ORDER_RELEASE',
                amount=order.blocked_amount,
                balance_after=account.cash_balance,
                ref_order_id=order.id,
                note=f'Released blocked funds on order #{order.id} cancellation'
            ))
        order.blocked_amount = 0

    order.status = 'CANCELLED'
    db.commit()
    db.refresh(order)
    return order


@synchronized
def reject_pending_order(db: Session, order_id: int, reason: str) -> bool:
    """Reject a still-pending order and release any cash it is holding."""
    order = db.query(Order).filter(Order.id == order_id, Order.status == 'PENDING').first()
    if not order:
        return False
    if order.blocked_amount and order.blocked_amount > 0:
        account = db.query(Account).filter(Account.user_id == order.user_id).first()
        if account:
            account.cash_balance += order.blocked_amount
            db.add(WalletTransaction(
                user_id=order.user_id,
                type='ORDER_RELEASE',
                amount=order.blocked_amount,
                balance_after=account.cash_balance,
                ref_order_id=order.id,
                note=f'Released blocked funds: order #{order.id} rejected',
            ))
        order.blocked_amount = 0
    order.status = 'REJECTED'
    order.reject_reason = (reason or 'Rejected')[:255]
    db.commit()
    return True


@synchronized
def expire_pending_orders(db: Session, now: datetime | None = None) -> int:
    """Expire DAY/GTT orders whose deadline has passed and release their cash.

    Called by the 15:30 IST scheduler job and again by the order engine so a
    missed job cannot leave blocked funds locked indefinitely.
    """
    now_utc = (now or datetime.now(timezone.utc))
    if now_utc.tzinfo is not None:
        now_utc = now_utc.astimezone(timezone.utc).replace(tzinfo=None)

    pending = db.query(Order).filter(
        Order.status == 'PENDING',
        Order.expires_at.isnot(None),
        Order.expires_at <= now_utc,
    ).all()
    if not pending:
        return 0

    for order in pending:
        if order.blocked_amount and order.blocked_amount > 0:
            account = db.query(Account).filter(Account.user_id == order.user_id).first()
            if account:
                account.cash_balance += order.blocked_amount
                db.add(WalletTransaction(
                    user_id=order.user_id,
                    type='ORDER_RELEASE',
                    amount=order.blocked_amount,
                    balance_after=account.cash_balance,
                    ref_order_id=order.id,
                    note=f'Released blocked funds on expiry of order #{order.id}'
                ))
            order.blocked_amount = 0
        order.status = 'EXPIRED'
        order.reject_reason = 'Order expired at market close'

    db.commit()
    return len(pending)
