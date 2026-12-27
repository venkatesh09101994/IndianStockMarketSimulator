import React, { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import api from '../../api/client';

interface TickerItem {
  symbol: string;
  name: string;
  price: number;
  day_change: number;
  day_change_pct: number;
  color?: string;
}

export const TickerBar: React.FC = () => {
  const navigate = useNavigate();
  // Only show real quotes from the backend. No hardcoded placeholder prices.
  const [items, setItems] = useState<TickerItem[]>([]);
  const [unavailable, setUnavailable] = useState(false);

  useEffect(() => {
    let cancelled = false;
    const fetchTicker = async () => {
      try {
        const res = await api.get('/market/ticker');
        if (cancelled) return;
        if (res.data && res.data.length > 0) {
          setItems(res.data);
        }
        setUnavailable(false);
      } catch {
        if (!cancelled) setUnavailable(true);
      }
    };
    fetchTicker();
    const interval = setInterval(fetchTicker, 20000);
    return () => {
      cancelled = true;
      clearInterval(interval);
    };
  }, []);

  // Duplicate for seamless infinite marquee loop
  const marqueeItems = [...items, ...items];

  return (
    <div className="w-full bg-white border-b border-slate-200/80 overflow-hidden select-none py-2 px-4 shadow-[0_1px_3px_rgba(0,0,0,0.02)]">
      {items.length === 0 ? (
        <span className="text-xs font-medium text-slate-400">
          {unavailable ? 'Live market ticker unavailable' : 'Loading market ticker…'}
        </span>
      ) : (
        <div className="animate-marquee flex items-center gap-6">
          {marqueeItems.map((item, idx) => (
            <div
              key={`${item.symbol}-${idx}`}
              onClick={() => navigate(`/stocks/${item.symbol}`)}
              className="flex items-center gap-2 cursor-pointer hover:opacity-75 transition-opacity whitespace-nowrap group shrink-0"
            >
              {/* Matte Black Stock Badge */}
              <div className="w-4 h-4 rounded-full bg-zinc-900 text-white text-[9px] font-black flex items-center justify-center shrink-0">
                {item.symbol.slice(0, 1)}
              </div>

              {/* Symbol */}
              <span className="font-bold text-xs text-slate-800 group-hover:text-black transition-colors">
                {item.symbol}
              </span>

              {/* Price */}
              <span className="text-xs font-semibold text-slate-700">
                ₹{item.price.toFixed(2)}
              </span>

              {/* Change % Badge */}
              <span
                className={`text-[11px] font-bold px-1.5 py-0.2 rounded-md ${
                  item.day_change_pct >= 0
                    ? 'text-emerald-700 bg-emerald-50'
                    : 'text-rose-700 bg-rose-50'
                }`}
              >
                {item.day_change_pct >= 0 ? '+' : ''}{item.day_change_pct.toFixed(2)}%
              </span>

              {/* Vertical separator */}
              <span className="text-slate-200 text-xs ml-3 font-light">|</span>
            </div>
          ))}
        </div>
      )}
    </div>
  );
};
