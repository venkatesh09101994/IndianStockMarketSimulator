"""Runtime configuration for the AI trader, stored in app_state (DB)."""
from typing import Any, Dict
from sqlalchemy.orm import Session
from app.models.app_state import AppState

_KEYS = {
    'llm_base_url': 'LLM_BASE_URL',
    'llm_api_key': 'LLM_API_KEY',
    'llm_model': 'LLM_MODEL',
    'ai_enabled': 'AI_ENABLED',
    'ai_watchlist': 'AI_WATCHLIST',
    'ai_interval_minutes': 'AI_INTERVAL_MINUTES',
    'ai_max_trades_per_day': 'AI_MAX_TRADES_PER_DAY',
    'ai_cooldown_minutes': 'AI_COOLDOWN_MINUTES',
    'ai_min_confidence': 'AI_MIN_CONFIDENCE',
    'ai_dry_run': 'AI_DRY_RUN',
}


def _get(db: Session, key: str, default: str = '') -> str:
    row = db.query(AppState).filter(AppState.key == key).first()
    return row.value if row else default


def _set(db: Session, key: str, value: str):
    row = db.query(AppState).filter(AppState.key == key).first()
    if row:
        row.value = value
    else:
        db.add(AppState(key=key, value=value))


def _mask_secret(value: str) -> str:
    if not value:
        return ''
    if len(value) <= 8:
        return '•' * 8
    return value[:3] + '•' * 6 + value[-4:]


def get_llm_config(db: Session, reveal: bool = False) -> Dict[str, Any]:
    """Return LLM settings.

    By default the API key is masked because this dict is serialised to the
    browser. Internal callers (the LLM client) must pass ``reveal=True``.
    """
    from app.config import settings
    api_key = _get(db, 'llm_api_key', settings.LLM_API_KEY)
    return {
        'base_url': _get(db, 'llm_base_url', settings.LLM_BASE_URL),
        'api_key': api_key if reveal else _mask_secret(api_key),
        'api_key_set': bool(api_key),
        'model': _get(db, 'llm_model', settings.LLM_MODEL),
    }


def set_llm_config(db: Session, base_url: str, api_key: str, model: str):
    # The UI receives a masked key. Never overwrite the stored secret with the
    # mask or with an empty value.
    if base_url:
        _set(db, 'llm_base_url', base_url)
    if api_key and '•' not in api_key:
        _set(db, 'llm_api_key', api_key)
    if model:
        _set(db, 'llm_model', model)
    db.commit()


def _safe_int(value: Any, default: int, minimum: int, maximum: int) -> int:
    try:
        parsed = int(float(value))
    except (TypeError, ValueError):
        return default
    return max(minimum, min(maximum, parsed))


def _safe_float(value: Any, default: float, minimum: float, maximum: float) -> float:
    try:
        parsed = float(value)
    except (TypeError, ValueError):
        return default
    if parsed != parsed:  # NaN
        return default
    return max(minimum, min(maximum, parsed))


def _normalize_watchlist(value: Any) -> list[str]:
    if isinstance(value, str):
        items = value.split(',')
    elif isinstance(value, (list, tuple, set)):
        items = value
    else:
        items = []
    return [str(s).strip().upper() for s in items if str(s).strip()]


def _normalize_ai_config(cfg: Dict[str, Any]) -> Dict[str, Any]:
    return {
        'enabled': bool(cfg.get('enabled')),
        'watchlist': _normalize_watchlist(cfg.get('watchlist')),
        'interval_minutes': _safe_int(cfg.get('interval_minutes'), 15, 1, 1440),
        'max_trades_per_day': _safe_int(cfg.get('max_trades_per_day'), 5, 1, 100),
        'cooldown_minutes': _safe_int(cfg.get('cooldown_minutes'), 30, 0, 1440),
        'min_confidence': _safe_float(cfg.get('min_confidence'), 0.6, 0.0, 1.0),
        'dry_run': bool(cfg.get('dry_run', True)),
    }


def get_ai_config(db: Session) -> Dict[str, Any]:
    watchlist = _get(db, 'ai_watchlist', '')
    return {
        'enabled': _get(db, 'ai_enabled', 'false').lower() == 'true',
        'watchlist': _normalize_watchlist(watchlist),
        'interval_minutes': _safe_int(_get(db, 'ai_interval_minutes', '15') or 15, 15, 1, 1440),
        'max_trades_per_day': _safe_int(_get(db, 'ai_max_trades_per_day', '5') or 5, 5, 1, 100),
        'cooldown_minutes': _safe_int(_get(db, 'ai_cooldown_minutes', '30') or 30, 30, 0, 1440),
        'min_confidence': _safe_float(_get(db, 'ai_min_confidence', '0.6') or 0.6, 0.6, 0.0, 1.0),
        'dry_run': _get(db, 'ai_dry_run', 'true').lower() == 'true',
    }


def set_ai_config(db: Session, cfg: Dict[str, Any]):
    normalized = _normalize_ai_config(cfg or {})
    _set(db, 'ai_enabled', 'true' if normalized['enabled'] else 'false')
    _set(db, 'ai_watchlist', ','.join(normalized['watchlist']))
    _set(db, 'ai_interval_minutes', str(normalized['interval_minutes']))
    _set(db, 'ai_max_trades_per_day', str(normalized['max_trades_per_day']))
    _set(db, 'ai_cooldown_minutes', str(normalized['cooldown_minutes']))
    _set(db, 'ai_min_confidence', str(normalized['min_confidence']))
    _set(db, 'ai_dry_run', 'true' if normalized['dry_run'] else 'false')
    db.commit()
