import React, { useState, useEffect } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { ArrowLeft, AlertCircle, CheckCircle2 } from 'lucide-react';
import api from '../api/client';
import { useAuthStore } from '../store/useAuthStore';
import { estimateCharges } from '../utils/charges';
import { formatINR } from '../utils/format';

const defaultTrigger = (side: 'BUY' | 'SELL', price: number) =>
  (price * (side === 'BUY' ? 1.05 : 0.95)).toFixed(2);

export const TradePage: React.FC = () => {
  const { symbol = 'RELIANCE' } = useParams<{ symbol: string }>();
  const navigate = useNavigate();
  const { user, updateUserBalance } = useAuthStore();

  const [stock, setStock] = useState<any | null>(null);
  const [side, setSide] = useState<'BUY' | 'SELL'>('BUY');
  const [productType, setProductType] = useState<'CNC' | 'MIS'>('CNC');
  const [orderType, setOrderType] = useState<'MARKET' | 'LIMIT' | 'SL_M'>('MARKET');
  const [quantity, setQuantity] = useState<number>(1);
  const [limitPrice, setLimitPrice] = useState<string>('');
  const [triggerPrice, setTriggerPrice] = useState<string>('');
  const [stockLoading, setStockLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    const fetchStock = async () => {
      setStockLoading(true);
      setLoadError(null);
      try {
        const res = await api.get(`/stocks/${symbol}`);
        if (cancelled) return;
        setStock(res.data);
        if (res.data?.quote?.price > 0) {
          setLimitPrice(res.data.quote.price.toFixed(2));
          setTriggerPrice(defaultTrigger(side, res.data.quote.price));
        }
      } catch (e: any) {
        if (cancelled) return;
        setStock(null);
        setLoadError(
          e?.response?.data?.detail || e?.message || 'Could not load this stock.'
        );
      } finally {
        if (!cancelled) setStockLoading(false);
      }
    };
    fetchStock();
    return () => {
      cancelled = true;
    };
  }, [symbol, side]);

  const quotePrice: number | null = stock?.quote?.price ?? null;
  const hasQuote = quotePrice !== null && quotePrice > 0;
  const currentPrice = quotePrice ?? 0;
  const dayChangePct: number | undefined = stock?.quote?.day_change_pct;
  const limitNum = parseFloat(limitPrice);
  const triggerNum = parseFloat(triggerPrice);
  const effectivePrice = orderType === 'LIMIT'
    ? (Number.isFinite(limitNum) && limitNum > 0 ? limitNum : currentPrice)
    : orderType === 'SL_M'
    ? (Number.isFinite(triggerNum) && triggerNum > 0 ? triggerNum : currentPrice)
    : currentPrice;
  const tradeValue = quantity * effectivePrice;
  const charges = estimateCharges(side, productType, quantity, effectivePrice);
  const requiredFunds = productType === 'MIS'
    ? tradeValue * 0.2 + charges
    : side === 'BUY'
    ? tradeValue + charges
    : 0;
  const availableCash = user?.cash_balance || 0;
  const hasEnoughFunds = side === 'SELL' && productType === 'CNC' ? true : availableCash >= requiredFunds;
  const expectedCashAfter = side === 'SELL' && productType === 'CNC'
    ? availableCash + tradeValue - charges
    : Math.max(0, availableCash - requiredFunds);
  const canSubmit = hasQuote && !loading && !stockLoading && hasEnoughFunds;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setSuccess(null);

    if (!hasQuote) {
      setError('A live quote is required before placing an order. Try refreshing in a moment.');
      return;
    }

    if (orderType === 'LIMIT') {
      const limit = parseFloat(limitPrice);
      if (!Number.isFinite(limit) || limit <= 0) {
        setError('Enter a valid limit price.');
        return;
      }
    }
    if (orderType === 'SL_M') {
      const trigger = parseFloat(triggerPrice);
      if (!Number.isFinite(trigger) || trigger <= 0) {
        setError('Enter a valid trigger price.');
        return;
      }
      if (side === 'BUY' && trigger <= currentPrice) {
        setError('BUY stop-loss trigger must be above the current market price.');
        return;
      }
      if (side === 'SELL' && trigger >= currentPrice) {
        setError('SELL stop-loss trigger must be below the current market price.');
        return;
      }
    }

    setLoading(true);

    try {
      const payload: any = {
        symbol: stock?.symbol || symbol,
        side,
        product_type: productType,
        order_type: orderType,
        quantity: Number(quantity),
        validity: 'DAY',
      };

      if (orderType === 'LIMIT') {
        payload.limit_price = parseFloat(limitPrice);
      } else if (orderType === 'SL_M') {
        payload.trigger_price = parseFloat(triggerPrice);
      }

      const res = await api.post('/orders', payload);
      setSuccess(`Order successfully submitted! Status: ${res.data.status}`);

      try {
        const meRes = await api.get('/auth/me');
        updateUserBalance(meRes.data.cash_balance);
      } catch {
        // ignore
      }
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Order placement failed.');
    } finally {
      setLoading(false);
    }
  };

  const formatCurrency = formatINR;

  return (
    <div className="space-y-6 max-w-5xl mx-auto">
      {/* Back button and title */}
      <div className="flex items-center justify-between">
        <button
          onClick={() => navigate(`/stock/${symbol}`)}
          className="flex items-center gap-2 text-xs font-bold text-slate-500 hover:text-slate-800 transition-colors"
        >
          <ArrowLeft className="w-4 h-4" /> Back to {symbol} Overview
        </button>
        <div className="flex items-center gap-2 text-xs text-slate-400">
          <span>Dedicated Trading Terminal</span>
        </div>
      </div>

      {/* Main Terminal Card */}
      <div className="bg-white rounded-3xl border border-slate-200/80 shadow-sm p-6 sm:p-8">
        {/* Stock Top Strip */}
        <div className="flex flex-col sm:flex-row sm:items-center justify-between pb-6 border-b border-slate-100 gap-4">
          <div className="flex items-center gap-4">
            <div className="w-12 h-12 rounded-2xl bg-indigo-600 text-white font-black text-lg flex items-center justify-center shadow-md">
              {symbol.slice(0, 2)}
            </div>
            <div>
              <div className="flex items-center gap-2">
                <h1 className="text-xl font-black text-slate-900">{stock?.company_name || symbol}</h1>
                <span className="text-xs px-2 py-0.5 rounded-full bg-slate-100 text-slate-600 font-bold">{stock?.exchange || 'NSE'}</span>
              </div>
              <p className="text-xs text-slate-400">{stock?.sector || 'Equity Market'}</p>
            </div>
          </div>

          <div className="text-right">
            <span className="text-2xl font-black text-slate-900">
              {stockLoading ? '…' : hasQuote ? `₹${currentPrice.toFixed(2)}` : '—'}
            </span>
            <p className={`text-xs font-bold ${
              !hasQuote || dayChangePct === undefined || dayChangePct === null
                ? 'text-slate-400'
                : dayChangePct >= 0
                ? 'text-emerald-600'
                : 'text-rose-600'
            }`}>
              {!hasQuote || dayChangePct === undefined || dayChangePct === null
                ? 'Quote unavailable'
                : `${dayChangePct >= 0 ? '+' : ''}${dayChangePct.toFixed(2)}% Today`}
            </p>
          </div>
        </div>

        {loadError && (
          <div role="alert" className="mt-4 p-3 bg-rose-50 border border-rose-200 text-rose-700 rounded-xl text-xs flex items-center gap-2">
            <AlertCircle className="w-4 h-4 shrink-0" />
            <span>{loadError} No order can be placed without a real quote.</span>
          </div>
        )}

        {/* 2-Column Trade Form */}
        <form onSubmit={handleSubmit} className="grid grid-cols-1 md:grid-cols-12 gap-8 pt-6">
          {/* Left Inputs (7 cols) */}
          <div className="md:col-span-7 space-y-5">
            {/* BUY / SELL Switch */}
            <div>
              <label className="text-xs font-bold text-slate-400 uppercase tracking-wider mb-2 block">Action</label>
              <div className="grid grid-cols-2 gap-2 p-1.5 bg-slate-100 rounded-2xl">
                <button
                  type="button"
                  onClick={() => {
                    setSide('BUY');
                    setTriggerPrice(defaultTrigger('BUY', currentPrice));
                  }}
                  className={`py-2.5 rounded-xl text-xs font-bold transition-all ${
                    side === 'BUY'
                      ? 'bg-emerald-600 text-white shadow-md'
                      : 'text-slate-600 hover:text-slate-900'
                  }`}
                >
                  BUY (LONG)
                </button>
                <button
                  type="button"
                  onClick={() => {
                    setSide('SELL');
                    setTriggerPrice(defaultTrigger('SELL', currentPrice));
                  }}
                  className={`py-2.5 rounded-xl text-xs font-bold transition-all ${
                    side === 'SELL'
                      ? 'bg-rose-600 text-white shadow-md'
                      : 'text-slate-600 hover:text-slate-900'
                  }`}
                >
                  SELL (SHORT)
                </button>
              </div>
            </div>

            {/* Product Type */}
            <div>
              <label className="text-xs font-bold text-slate-400 uppercase tracking-wider mb-2 block">Product Type</label>
              <div className="grid grid-cols-2 gap-3">
                <button
                  type="button"
                  onClick={() => setProductType('CNC')}
                  className={`p-3 rounded-2xl border text-left transition-all ${
                    productType === 'CNC'
                      ? 'border-indigo-600 bg-indigo-50/50 ring-2 ring-indigo-100'
                      : 'border-slate-200 hover:bg-slate-50'
                  }`}
                >
                  <p className="text-xs font-bold text-slate-800">Delivery (CNC)</p>
                  <p className="text-[11px] text-slate-400 mt-0.5">Cash & Carry for long-term</p>
                </button>
                <button
                  type="button"
                  onClick={() => setProductType('MIS')}
                  className={`p-3 rounded-2xl border text-left transition-all ${
                    productType === 'MIS'
                      ? 'border-indigo-600 bg-indigo-50/50 ring-2 ring-indigo-100'
                      : 'border-slate-200 hover:bg-slate-50'
                  }`}
                >
                  <p className="text-xs font-bold text-indigo-700">Intraday (MIS)</p>
                  <p className="text-[11px] text-indigo-500 mt-0.5">5x Leverage • Square-off 3:15</p>
                </button>
              </div>
            </div>

            {/* Order Type */}
            <div>
              <label className="text-xs font-bold text-slate-400 uppercase tracking-wider mb-2 block">Order Type</label>
              <div className="grid grid-cols-3 gap-2">
                {(['MARKET', 'LIMIT', 'SL_M'] as const).map((t) => (
                  <button
                    key={t}
                    type="button"
                    onClick={() => setOrderType(t)}
                    className={`py-2 rounded-xl text-xs font-bold transition-all ${
                      orderType === t
                        ? 'bg-slate-900 text-white shadow-sm'
                        : 'border border-slate-200 text-slate-600 hover:bg-slate-50'
                    }`}
                  >
                    {t === 'SL_M' ? 'Stop-Loss' : t}
                  </button>
                ))}
              </div>
            </div>

            {/* Quantity */}
            <div>
              <div className="flex justify-between items-center mb-1.5">
                <label htmlFor="trade-quantity" className="text-xs font-bold text-slate-400 uppercase tracking-wider">Quantity</label>
                <div className="flex gap-1 text-[11px]">
                  {[1, 5, 10, 25, 50].map((q) => (
                    <button
                      key={q}
                      type="button"
                      onClick={() => setQuantity((prev) => Math.max(1, prev + q))}
                      className="px-2 py-0.5 rounded-lg bg-slate-100 text-slate-600 font-bold hover:bg-slate-200"
                    >
                      +{q}
                    </button>
                  ))}
                </div>
              </div>
              <input
                id="trade-quantity"
                type="number"
                min="1"
                value={quantity}
                onChange={(e) => setQuantity(Math.max(1, parseInt(e.target.value) || 1))}
                className="w-full px-4 py-2.5 bg-slate-50 border border-slate-200 rounded-xl text-base font-bold text-slate-900 focus:outline-none focus:border-indigo-500"
              />
            </div>

            {/* Price Inputs */}
            {orderType === 'LIMIT' && (
              <div>
                <label htmlFor="trade-limit-price" className="text-xs font-bold text-slate-400 uppercase tracking-wider mb-1.5 block">Limit Price (₹)</label>
                <input
                  id="trade-limit-price"
                  type="number"
                  step="0.05"
                  value={limitPrice}
                  onChange={(e) => setLimitPrice(e.target.value)}
                  className="w-full px-4 py-2.5 bg-slate-50 border border-slate-200 rounded-xl text-sm font-bold text-slate-900 focus:outline-none focus:border-indigo-500"
                />
              </div>
            )}

            {orderType === 'SL_M' && (
              <div>
                <label htmlFor="trade-trigger-price" className="text-xs font-bold text-slate-400 uppercase tracking-wider mb-1.5 block">Trigger Price (₹)</label>
                <input
                  id="trade-trigger-price"
                  type="number"
                  step="0.05"
                  value={triggerPrice}
                  onChange={(e) => setTriggerPrice(e.target.value)}
                  className="w-full px-4 py-2.5 bg-slate-50 border border-slate-200 rounded-xl text-sm font-bold text-slate-900 focus:outline-none focus:border-indigo-500"
                />
              </div>
            )}
          </div>

          {/* Right Summary (5 cols) */}
          <div className="md:col-span-5 bg-slate-50 p-6 rounded-3xl border border-slate-200/80 flex flex-col justify-between space-y-6 text-xs">
            <div className="space-y-4">
              <h3 className="font-extrabold text-sm text-slate-900">Order Calculations</h3>

              <div className="space-y-2.5">
                <div className="flex justify-between text-slate-500">
                  <span>Gross Value:</span>
                  <span className="font-bold text-slate-800">{formatCurrency(tradeValue)}</span>
                </div>
                <div className="flex justify-between text-slate-500">
                  <span>Required Margin:</span>
                  <span className="font-extrabold text-indigo-700">{formatCurrency(requiredFunds)}</span>
                </div>
                <div className="flex justify-between text-slate-500">
                  <span>Available Balance:</span>
                  <span className={`font-semibold ${!hasEnoughFunds ? 'text-rose-600' : 'text-slate-800'}`}>
                    {formatCurrency(availableCash)}
                  </span>
                </div>
                <div className="flex justify-between text-slate-500">
                  <span>Est. Charges:</span>
                  <span className="font-semibold text-slate-800">{formatCurrency(charges)}</span>
                </div>
                <div className="flex justify-between text-slate-500 border-t border-slate-200 pt-2.5">
                  <span>Cash After Order:</span>
                  <span className="font-black text-slate-900">{formatCurrency(expectedCashAfter)}</span>
                </div>
              </div>

              {error && (
                <div className="p-3 bg-rose-50 border border-rose-200 text-rose-700 rounded-xl text-xs flex items-center gap-2">
                  <AlertCircle className="w-4 h-4 shrink-0" />
                  <span>{error}</span>
                </div>
              )}
              {success && (
                <div className="p-3 bg-emerald-50 border border-emerald-200 text-emerald-700 rounded-xl text-xs flex items-center gap-2">
                  <CheckCircle2 className="w-4 h-4 shrink-0" />
                  <span>{success}</span>
                </div>
              )}
            </div>

            <button
              type="submit"
              disabled={!canSubmit}
              className={`w-full py-3.5 rounded-2xl text-xs font-bold text-white shadow-lg transition-all ${
                side === 'BUY'
                  ? 'bg-indigo-600 hover:bg-indigo-700 shadow-indigo-200'
                  : 'bg-rose-600 hover:bg-rose-700 shadow-rose-200'
              } disabled:opacity-50 disabled:cursor-not-allowed`}
            >
              {loading
                ? 'Submitting...'
                : !hasQuote
                ? 'Quote unavailable'
                : !hasEnoughFunds
                ? 'Insufficient funds'
                : `Submit ${side} Order`}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
};
