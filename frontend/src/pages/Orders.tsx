import React, { useState, useEffect, useCallback } from 'react';
import { ArrowLeftRight, AlertCircle, CheckCircle2 } from 'lucide-react';
import api from '../api/client';
import { formatISTTime } from '../utils/datetime';

const STATUS_FILTERS = ['ALL', 'PENDING', 'EXECUTED', 'CANCELLED', 'EXPIRED', 'REJECTED'] as const;

const statusBadgeClass = (status: string) => {
  switch (status) {
    case 'EXECUTED':
      return 'bg-emerald-50 text-emerald-700';
    case 'PENDING':
      return 'bg-amber-50 text-amber-700';
    case 'REJECTED':
      return 'bg-rose-50 text-rose-700';
    case 'EXPIRED':
      return 'bg-indigo-50 text-indigo-700';
    default:
      return 'bg-slate-100 text-slate-500';
  }
};

export const Orders: React.FC = () => {
  const [orders, setOrders] = useState<any[]>([]);
  const [filterStatus, setFilterStatus] = useState<string>('ALL');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [cancellingId, setCancellingId] = useState<number | null>(null);

  const fetchOrders = useCallback(async () => {
    try {
      const res = await api.get(`/orders${filterStatus !== 'ALL' ? `?status=${filterStatus}` : ''}`);
      setOrders(res.data);
      setError(null);
    } catch (e: any) {
      setError(e?.response?.data?.detail || 'Could not load orders.');
    } finally {
      setLoading(false);
    }
  }, [filterStatus]);

  useEffect(() => {
    setLoading(true);
    fetchOrders();
    // Resting orders are filled/expired by the backend scheduler each minute,
    // so refresh periodically and whenever the app refreshes market data.
    const interval = setInterval(fetchOrders, 15000);
    const onMarketRefresh = () => fetchOrders();
    window.addEventListener('market-refreshed', onMarketRefresh);
    return () => {
      clearInterval(interval);
      window.removeEventListener('market-refreshed', onMarketRefresh);
    };
  }, [fetchOrders]);

  const handleCancel = async (id: number) => {
    setCancellingId(id);
    setError(null);
    setNotice(null);
    try {
      await api.delete(`/orders/${id}`);
      setNotice(`Order #${id} cancelled.`);
    } catch (e: any) {
      setError(e?.response?.data?.detail || 'Could not cancel the order. It may have already filled.');
    } finally {
      setCancellingId(null);
      fetchOrders();
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-black text-slate-900">Orders Book</h1>
          <p className="text-xs text-slate-400">Track pending, executed, cancelled and expired orders</p>
        </div>

        {/* Status Filters */}
        <div className="flex items-center gap-1.5 bg-slate-100 p-1 rounded-2xl overflow-x-auto max-w-full">
          {STATUS_FILTERS.map((st) => (
            <button
              key={st}
              onClick={() => setFilterStatus(st)}
              className={`px-3 py-1.5 rounded-xl text-xs font-bold transition-all whitespace-nowrap ${
                filterStatus === st
                  ? 'bg-white text-slate-900 shadow-sm'
                  : 'text-slate-500 hover:text-slate-800'
              }`}
            >
              {st}
            </button>
          ))}
        </div>
      </div>

      {error && (
        <div role="alert" className="p-3.5 bg-rose-50 border border-rose-200 text-rose-700 rounded-2xl text-xs flex items-center justify-between gap-3">
          <span className="flex items-center gap-2">
            <AlertCircle className="w-4 h-4 shrink-0" />
            {error}
          </span>
          <button
            onClick={() => fetchOrders()}
            className="px-3 py-1.5 rounded-xl bg-white border border-rose-200 font-bold hover:bg-rose-100 shrink-0"
          >
            Retry
          </button>
        </div>
      )}

      {notice && (
        <div className="p-3.5 bg-emerald-50 border border-emerald-200 text-emerald-800 rounded-2xl text-xs flex items-center gap-2">
          <CheckCircle2 className="w-4 h-4 shrink-0 text-emerald-600" />
          <span>{notice}</span>
        </div>
      )}

      <div className="bg-white rounded-3xl border border-slate-200/80 shadow-sm overflow-hidden">
        {loading && orders.length === 0 ? (
          <div className="p-12 text-center text-slate-400">
            <p className="font-semibold text-xs">Loading orders…</p>
          </div>
        ) : orders.length === 0 ? (
          <div className="p-12 text-center text-slate-400">
            <ArrowLeftRight className="w-10 h-10 mx-auto text-slate-300 mb-2" />
            <p className="font-semibold text-xs">No orders found in this category.</p>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="text-slate-400 border-b border-slate-100 bg-slate-50/50">
                  <th className="py-3.5 pl-6 font-semibold">Time</th>
                  <th className="py-3.5 font-semibold">Instrument</th>
                  <th className="py-3.5 font-semibold">Side</th>
                  <th className="py-3.5 font-semibold">Product</th>
                  <th className="py-3.5 font-semibold">Type</th>
                  <th className="py-3.5 font-semibold">Quantity</th>
                  <th className="py-3.5 font-semibold">Limit / Trigger</th>
                  <th className="py-3.5 font-semibold">Status</th>
                  <th className="py-3.5 pr-6 font-semibold text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {orders.map((o) => (
                  <tr key={o.id} className="hover:bg-slate-50/70">
                    <td className="py-3.5 pl-6 text-slate-500">{formatISTTime(o.created_at)}</td>
                    <td className="py-3.5 font-bold text-slate-900">{o.stock_symbol}</td>
                    <td className={`py-3.5 font-bold ${o.side === 'BUY' ? 'text-emerald-600' : 'text-rose-600'}`}>
                      {o.side}
                    </td>
                    <td className="py-3.5 text-slate-600 font-medium">{o.product_type}</td>
                    <td className="py-3.5 text-slate-800 font-semibold">{o.order_type}</td>
                    <td className="py-3.5 font-semibold text-slate-800">{o.quantity} shares</td>
                    <td className="py-3.5 text-slate-600">
                      {o.limit_price ? `Limit: ₹${o.limit_price.toFixed(2)}` : o.trigger_price ? `Trigger: ₹${o.trigger_price.toFixed(2)}` : 'Market LTP'}
                    </td>
                    <td className="py-3.5">
                      <span
                        title={o.reject_reason || undefined}
                        className={`px-2 py-0.5 rounded-full text-[10px] font-bold ${statusBadgeClass(o.status)}`}
                      >
                        {o.status || 'EXPIRED'}
                      </span>
                    </td>
                    <td className="py-3.5 pr-6 text-right">
                      {o.status === 'PENDING' && (
                        <button
                          onClick={() => handleCancel(o.id)}
                          disabled={cancellingId === o.id}
                          className="px-3 py-1 rounded-xl bg-rose-50 text-rose-600 hover:bg-rose-100 font-bold text-xs disabled:opacity-50 disabled:cursor-not-allowed"
                        >
                          {cancellingId === o.id ? 'Cancelling…' : 'Cancel'}
                        </button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
};
