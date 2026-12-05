"""Conversão cambial centralizada USD <-> BRL com PTAX (Banco Central), cache TTL e fallback."""

from __future__ import annotations

import logging
import threading
import time
from collections.abc import Callable
from contextlib import suppress
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from typing import Any, Protocol

import httpx
from pydantic import BaseModel, ConfigDict, field_validator

from buscai.config import Settings
from buscai.observability import log_operational_event

_TWO_DECIMALS = Decimal("0.01")
_FOUR_DECIMALS = Decimal("0.0001")

BCB_PTAX_OLINDA_URL = (
    "https://olinda.bcb.gov.br/olinda/servico/PTAX/versao/v1/odata/"
    "CotacaoDolarPeriodo(dataInicial=@dataInicial,dataFinalCotacao=@dataFinalCotacao)"
)
DEFAULT_PTAX_TTL_SECONDS = 86_400.0
DEFAULT_PTAX_FAILURE_COOLDOWN_SECONDS = 300.0


def _parse_decimal_input(
    value: object,
    field_name: str,
    *,
    allow_zero: bool = True,
) -> Decimal:
    if isinstance(value, bool) or not isinstance(value, (Decimal, int, str)):
        raise ValueError(f"{field_name} deve ser um valor decimal válido.")
    try:
        dec = value if isinstance(value, Decimal) else Decimal(value.strip() if isinstance(value, str) else str(value))
    except InvalidOperation as exc:
        raise ValueError(f"{field_name} deve ser um valor decimal válido.") from exc
    if not dec.is_finite():
        raise ValueError(f"{field_name} deve ser um número finito.")
    if allow_zero and dec < 0:
        raise ValueError(f"{field_name} não pode ser negativo.")
    if not allow_zero and dec <= 0:
        raise ValueError(f"{field_name} deve ser maior que zero.")
    return dec


def _clean_required_label(value: object, field_name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field_name} não pode ser vazio.")
    return value.strip()


class ExchangeRateInfo(BaseModel):
    """Metadados da taxa de câmbio USD -> BRL utilizada na conversão."""

    model_config = ConfigDict(frozen=True)

    base_currency: str = "USD"
    quote_currency: str = "BRL"
    rate: Decimal
    updated_at: str
    source: str
    is_estimate: bool = True

    @field_validator("rate", mode="before")
    @classmethod
    def _valid_rate(cls, value: object) -> Decimal:
        return _parse_decimal_input(value, "rate", allow_zero=False)

    @field_validator("updated_at", "source", mode="before")
    @classmethod
    def _valid_labels(cls, value: object, info: Any) -> str:
        return _clean_required_label(value, str(info.field_name))


class EstimatedPriceBRL(BaseModel):
    """Preço convertido para BRL com identificação explícita de estimativa."""

    model_config = ConfigDict(frozen=True)

    amount: Decimal
    currency: str = "BRL"
    original_amount: Decimal
    original_currency: str = "USD"
    rate: Decimal
    updated_at: str
    source: str
    is_estimate: bool = True

    @field_validator("amount", "original_amount", mode="before")
    @classmethod
    def _valid_amounts(cls, value: object, info: Any) -> Decimal:
        return _parse_decimal_input(value, str(info.field_name), allow_zero=True)

    @field_validator("rate", mode="before")
    @classmethod
    def _valid_rate(cls, value: object) -> Decimal:
        return _parse_decimal_input(value, "rate", allow_zero=False)


class ExchangeRateProvider(Protocol):
    """Protocolo extensível para fornecedores de taxa de câmbio USD -> BRL."""

    def get_usd_brl_rate(self) -> ExchangeRateInfo:
        """Retorna a taxa vigente de conversão de 1 USD para BRL."""
        ...


class FixedEnvExchangeRateProvider:
    """Provedor determinístico baseado em taxa fixa configurável por variáveis de ambiente."""

    def __init__(
        self,
        *,
        rate: Decimal | int | str,
        updated_at: str = "unknown",
        source: str = "env_fixed_rate",
    ) -> None:
        self._info = ExchangeRateInfo(
            rate=_parse_decimal_input(rate, "USD_BRL_RATE", allow_zero=False),
            updated_at=_clean_required_label(updated_at, "USD_BRL_RATE_UPDATED_AT"),
            source=_clean_required_label(source, "USD_BRL_RATE_SOURCE"),
            is_estimate=True,
        )

    @classmethod
    def from_settings(cls, settings: Settings) -> FixedEnvExchangeRateProvider:
        """Constrói o provedor a partir do objeto centralizado Settings."""
        return cls(
            rate=settings.usd_brl_rate,
            updated_at=settings.usd_brl_rate_updated_at,
            source=settings.usd_brl_rate_source,
        )

    def get_usd_brl_rate(self) -> ExchangeRateInfo:
        return self._info

    def peek_usd_brl_rate(self) -> ExchangeRateInfo:
        return self._info


def _normalize_ptax_timestamp(raw_ts: object) -> str:
    if not isinstance(raw_ts, str) or not raw_ts.strip():
        return "bcb_ptax"
    cleaned = raw_ts.strip()
    if "." in cleaned:
        cleaned = cleaned.split(".", 1)[0]
    return cleaned[:16] if len(cleaned) >= 16 else cleaned


class BcbPtaxExchangeRateProvider:
    """Provedor automático via API pública PTAX (Banco Central) com cache TTL (24h) e fallback."""

    def __init__(
        self,
        *,
        fallback_provider: ExchangeRateProvider,
        ttl_seconds: float = DEFAULT_PTAX_TTL_SECONDS,
        failure_cooldown_seconds: float = DEFAULT_PTAX_FAILURE_COOLDOWN_SECONDS,
        timeout_seconds: float = 3.5,
        lookback_days: int = 10,
        endpoint_url: str = BCB_PTAX_OLINDA_URL,
        http_client: httpx.Client | None = None,
        clock: Callable[[], float] = time.monotonic,
        today_fn: Callable[[], date] = date.today,
        logger: logging.Logger | None = None,
    ) -> None:
        if ttl_seconds <= 0:
            raise ValueError("ttl_seconds deve ser maior que zero.")
        if failure_cooldown_seconds < 0:
            raise ValueError("failure_cooldown_seconds não pode ser negativo.")
        if timeout_seconds <= 0:
            raise ValueError("timeout_seconds deve ser maior que zero.")
        if lookback_days < 1:
            raise ValueError("lookback_days deve ser pelo menos 1.")

        self._fallback = fallback_provider
        self._ttl_seconds = float(ttl_seconds)
        self._failure_cooldown_seconds = float(failure_cooldown_seconds)
        self._timeout_seconds = float(timeout_seconds)
        self._lookback_days = int(lookback_days)
        self._endpoint_url = endpoint_url
        self._owns_client = http_client is None
        self._client = http_client or httpx.Client(timeout=self._timeout_seconds)
        self._clock = clock
        self._today_fn = today_fn
        self._logger = logger or logging.getLogger("buscai")

        self._lock = threading.Lock()
        self._cached_info: ExchangeRateInfo | None = None
        self._cached_at: float | None = None
        self._last_failed_at: float | None = None

    @classmethod
    def from_settings(
        cls,
        settings: Settings,
        *,
        http_client: httpx.Client | None = None,
        logger: logging.Logger | None = None,
    ) -> BcbPtaxExchangeRateProvider:
        """Constrói o provedor PTAX usando FixedEnvExchangeRateProvider como fallback seguro."""
        fallback = FixedEnvExchangeRateProvider.from_settings(settings)
        return cls(
            fallback_provider=fallback,
            ttl_seconds=float(settings.usd_brl_ptax_ttl_seconds),
            timeout_seconds=float(settings.usd_brl_ptax_timeout_seconds),
            http_client=http_client,
            logger=logger,
        )

    def peek_usd_brl_rate(self) -> ExchangeRateInfo:
        """Retorna a cotação em cache ou o fallback sem disparar chamadas de rede (uso em /v1/health)."""
        with self._lock:
            if self._cached_info is not None:
                return self._cached_info
        return self._fallback.get_usd_brl_rate()

    def _fetch_from_bcb(self) -> ExchangeRateInfo:
        end_day = self._today_fn()
        start_day = end_day - timedelta(days=self._lookback_days)
        params = {
            "@dataInicial": f"'{start_day.strftime('%m-%d-%Y')}'",
            "@dataFinalCotacao": f"'{end_day.strftime('%m-%d-%Y')}'",
            "$format": "json",
            "$orderby": "dataHoraCotacao desc",
            "$top": "5",
        }
        response = self._client.get(self._endpoint_url, params=params, timeout=self._timeout_seconds)
        response.raise_for_status()
        payload = response.json()
        if not isinstance(payload, dict):
            raise ValueError("Resposta inválida da API PTAX.")

        raw_items = payload.get("value")
        if not isinstance(raw_items, list) or not raw_items:
            raise ValueError("Nenhuma cotação PTAX retornada para o período consultado.")

        valid_entries = [item for item in raw_items if isinstance(item, dict)]
        if not valid_entries:
            raise ValueError("Itens de cotação PTAX em formato inesperado.")

        # Ordena por dataHoraCotacao desc como garantia extra mesmo que algum proxy ignore $orderby.
        valid_entries.sort(key=lambda item: str(item.get("dataHoraCotacao") or ""), reverse=True)
        latest = valid_entries[0]

        raw_rate = latest.get("cotacaoVenda")
        if raw_rate is None:
            raw_rate = latest.get("cotacaoCompra")
        if raw_rate is None or isinstance(raw_rate, bool):
            raise ValueError("Campo cotacaoVenda ausente na resposta PTAX.")

        rate_dec = Decimal(str(raw_rate)).quantize(_FOUR_DECIMALS, rounding=ROUND_HALF_UP)
        if not rate_dec.is_finite() or rate_dec <= 0:
            raise ValueError("Taxa PTAX inválida ou não positiva.")

        updated_at = _normalize_ptax_timestamp(latest.get("dataHoraCotacao"))
        return ExchangeRateInfo(
            rate=rate_dec,
            updated_at=updated_at,
            source="bcb_ptax",
            is_estimate=True,
        )

    def get_usd_brl_rate(self) -> ExchangeRateInfo:
        """Retorna cotação PTAX com cache TTL (24h por padrão) e fallback resiliente."""
        with self._lock:
            now = self._clock()
            if (
                self._cached_info is not None
                and self._cached_at is not None
                and (now - self._cached_at) < self._ttl_seconds
            ):
                return self._cached_info

            if (
                self._last_failed_at is not None
                and (now - self._last_failed_at) < self._failure_cooldown_seconds
            ):
                return self._cached_info if self._cached_info is not None else self._fallback.get_usd_brl_rate()

            t0 = time.perf_counter()
            try:
                fresh = self._fetch_from_bcb()
            except Exception as exc:
                duration_ms = round((time.perf_counter() - t0) * 1000.0, 2)
                self._last_failed_at = self._clock()
                log_operational_event(
                    self._logger,
                    logging.WARNING,
                    "ptax_exchange_rate_fallback",
                    stage="exchange_rate",
                    provider="bcb_ptax",
                    duration_ms=duration_ms,
                    error_type=type(exc).__name__,
                )
                return self._cached_info if self._cached_info is not None else self._fallback.get_usd_brl_rate()

            duration_ms = round((time.perf_counter() - t0) * 1000.0, 2)
            self._cached_info = fresh
            self._cached_at = self._clock()
            self._last_failed_at = None
            log_operational_event(
                self._logger,
                logging.INFO,
                "ptax_exchange_rate_refreshed",
                stage="exchange_rate",
                provider="bcb_ptax",
                duration_ms=duration_ms,
            )
            return fresh

    def close(self) -> None:
        """Fecha o cliente HTTP interno quando gerenciado pelo próprio provedor."""
        if self._owns_client:
            with suppress(Exception):
                self._client.close()


def build_exchange_rate_provider(
    settings: Settings,
    *,
    allow_live_ptax: bool = True,
    http_client: httpx.Client | None = None,
    logger: logging.Logger | None = None,
) -> FixedEnvExchangeRateProvider | BcbPtaxExchangeRateProvider:
    """Seleciona o provedor PTAX (com cache 24h + fallback) ou taxa fixa conforme contexto."""
    if allow_live_ptax and settings.usd_brl_ptax_enabled:
        return BcbPtaxExchangeRateProvider.from_settings(
            settings,
            http_client=http_client,
            logger=logger,
        )
    return FixedEnvExchangeRateProvider.from_settings(settings)


class CurrencyConverter:
    """Componente centralizado para conversões USD <-> BRL."""

    def __init__(self, provider: ExchangeRateProvider) -> None:
        self._provider = provider

    def rate_info(self) -> ExchangeRateInfo:
        """Retorna os metadados da taxa de câmbio atualmente fornecida."""
        return self._provider.get_usd_brl_rate()

    def peek_rate_info(self) -> ExchangeRateInfo:
        """Inspeciona os metadados de câmbio ativos sem acionar chamadas externas."""
        peek_fn = getattr(self._provider, "peek_usd_brl_rate", None)
        if callable(peek_fn):
            info = peek_fn()
            if isinstance(info, ExchangeRateInfo):
                return info
        return self._provider.get_usd_brl_rate()

    def usd_to_brl(self, amount_usd: Decimal | int | str) -> EstimatedPriceBRL:
        """Converte um valor em USD para uma estimativa transparente em BRL."""
        usd = _parse_decimal_input(amount_usd, "amount_usd", allow_zero=True)
        info = self.rate_info()
        amount_brl = (usd * info.rate).quantize(_TWO_DECIMALS, rounding=ROUND_HALF_UP)
        return EstimatedPriceBRL(
            amount=amount_brl,
            currency=info.quote_currency,
            original_amount=usd,
            original_currency=info.base_currency,
            rate=info.rate,
            updated_at=info.updated_at,
            source=info.source,
            is_estimate=True,
        )

    def brl_to_usd(self, amount_brl: Decimal | int | str) -> Decimal:
        """Converte um orçamento em BRL para USD (usado em filtros da eBay)."""
        brl = _parse_decimal_input(amount_brl, "amount_brl", allow_zero=True)
        info = self.rate_info()
        return (brl / info.rate).quantize(_TWO_DECIMALS, rounding=ROUND_HALF_UP)
