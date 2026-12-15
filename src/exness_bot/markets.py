"""Conservative broker-metadata classification; no assumed pair names or suffix parsing."""
from dataclasses import dataclass
import re
from typing import Mapping

FOREX_TIMEFRAMES = ('D1', 'H4', 'H1', 'M15')
CRYPTO_TIMEFRAMES = ('H4', 'H1')
# Supported fiat classification codes, NOT a tradable-pair whitelist. Unknown codes
# remain investigatory; metals, indices and digital assets are intentionally absent.
FIAT_CODES = frozenset('''AED AFN ALL AMD ANG AOA ARS AUD AWG AZN BAM BBD BDT BGN BHD
BIF BMD BND BOB BRL BSD BTN BWP BYN BZD CAD CDF CHF CLP CNY COP CRC CUP CVE CZK DJF
DKK DOP DZD EGP ERN ETB EUR FJD FKP GBP GEL GHS GIP GMD GNF GTQ GYD HKD HNL HTG HUF
IDR ILS INR IQD IRR ISK JMD JOD JPY KES KGS KHR KMF KPW KRW KWD KYD KZT LAK LBP LKR
LRD LSL LYD MAD MDL MGA MKD MMK MNT MOP MRU MUR MVR MWK MXN MYR MZN NAD NGN NIO NOK
NPR NZD OMR PAB PEN PGK PHP PKR PLN PYG QAR RON RSD RUB RWF SAR SBD SCR SDG SEK SGD
SHP SLE SOS SRD SSP STN SVC SYP SZL THB TJS TMT TND TOP TRY TTD TWD TZS UAH UGX USD
UYU UZS VED VES VND VUV WST XAF XCD XOF XPF YER ZAR ZMW ZWG ZWL'''.split())
_FOREX = re.compile(r'(?<![a-z])(?:forex|fx|foreign[ _-]*exchange|currenc(?:y[ _-]*pairs|ies))(?![a-z])', re.I)
_CRYPTO = re.compile(r'(?<![a-z])crypto(?:currency|currencies|s)?(?![a-z])', re.I)


@dataclass(frozen=True)
class Classification:
    market: str
    reason: str
    base_currency: str
    profit_currency: str


def classify(spec: Mapping):
    metadata = f"{spec.get('path') or ''} {spec.get('description') or ''}"
    base, quote = str(spec.get('currency_base') or '').upper(), str(spec.get('currency_profit') or '').upper()
    forex, crypto = bool(_FOREX.search(metadata)), bool(_CRYPTO.search(metadata))
    if forex and crypto:
        return Classification('unknown', 'Conflicting Forex/crypto metadata; investigate', base, quote)
    if crypto:
        return Classification('crypto', 'Explicit broker cryptocurrency metadata', base, quote)
    if forex and base in FIAT_CODES and quote in FIAT_CODES and base != quote:
        return Classification('forex', 'Explicit Forex metadata and supported distinct fiat currencies', base, quote)
    if forex:
        reason = 'Forex group but missing/unsupported/conflicting currency metadata; investigate'
    else:
        reason = 'No reliable supported market classification; investigate'
    return Classification('unknown', reason, base, quote)


def priority(spec):
    category = classify(spec).market
    return ({'forex': 0, 'crypto': 1, 'unknown': 2}[category], str(spec.get('name', '')))


def exclusion(classification, symbol, settings):
    if classification.market == 'unknown':
        return classification.reason
    market = getattr(settings, classification.market)
    if not market.enabled:
        return f'{classification.market} disabled by configuration'
    if symbol in market.excluded_symbols:
        return 'Symbol explicitly excluded by owner configuration'
    if market.symbols and symbol not in market.symbols:
        return 'Symbol outside configured exact-name selection'
    return None
