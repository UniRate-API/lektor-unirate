"""Lektor plugin: currency conversion at build time with the UniRate API.

Rates are fetched once per base currency per build (standard library only)
and exposed to templates as the ``convert_currency`` filter and the
``exchange_rate`` / ``exchange_rates`` globals.
"""
import json
import os
import urllib.error
import urllib.parse
import urllib.request

try:  # Lektor is the host application; keep the module importable without it
    from lektor.pluginsystem import Plugin
except ImportError:  # pragma: no cover - only used in tests without Lektor
    class Plugin:  # type: ignore[no-redef]
        def __init__(self, env=None, id=None):
            self.env, self.id = env, id

__version__ = "0.1.0"
API_URL = "https://api.unirateapi.com/api/rates"
USER_AGENT = "lektor-unirate/" + __version__


class UniRateError(Exception):
    """Raised when rates can not be fetched."""


_STATUS = {
    401: "Missing or invalid API key",
    404: "Currency not found",
    429: "Rate limit exceeded",
    503: "Service unavailable",
}


def fetch_rates(base, api_key, timeout=30, opener=urllib.request.urlopen):
    """Return ``{code: float}`` for all currencies against ``base``."""
    query = urllib.parse.urlencode({"from": base, "api_key": api_key})
    req = urllib.request.Request(
        API_URL + "?" + query,
        headers={"Accept": "application/json", "User-Agent": USER_AGENT},
    )
    try:
        with opener(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        msg = _STATUS.get(e.code, "HTTP %d" % e.code)
        raise UniRateError("UniRate API: %s (base %s)" % (msg, base)) from None
    except (urllib.error.URLError, OSError, ValueError) as e:
        raise UniRateError("UniRate API request failed: %s" % e) from None
    rates = data.get("rates") if isinstance(data, dict) else None
    if not isinstance(rates, dict) or not rates:
        raise UniRateError("UniRate API: unexpected response for base %s" % base)
    out = {code.upper(): float(v) for code, v in rates.items()}
    out[base.upper()] = 1.0
    return out


class UniRatePlugin(Plugin):
    name = "UniRate"
    description = "Convert prices between currencies at build time (UniRate API)."

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._cache = {}
        self.opener = urllib.request.urlopen

    # configuration ---------------------------------------------------
    def _config(self, key, default):
        try:
            return self.get_config().get(key, default)
        except Exception:  # no config file
            return default

    @property
    def base(self):
        return str(self._config("base", "USD")).upper()

    @property
    def decimals(self):
        return int(self._config("decimals", "2"))

    def api_key(self):
        env_name = self._config("api_key_env", "UNIRATE_API_KEY")
        key = os.environ.get(env_name, "").strip()
        if not key:
            raise UniRateError(
                "Set %s to a UniRate API key (free at https://unirateapi.com)"
                % env_name)
        return key

    # data ------------------------------------------------------------
    def rates(self, base=None):
        base = (base or self.base).upper()
        if base not in self._cache:
            self._cache[base] = fetch_rates(base, self.api_key(), opener=self.opener)
        return self._cache[base]

    def rate(self, to, base=None):
        to = to.upper()
        table = self.rates(base)
        if to not in table:
            raise UniRateError("UniRate API has no rate for %s" % to)
        return table[to]

    def convert(self, amount, to, from_=None, decimals=None):
        value = float(amount) * self.rate(to, from_)
        places = self.decimals if decimals is None else int(decimals)
        return round(value, places)

    # Lektor hooks ----------------------------------------------------
    def on_before_build_all(self, builder, **extra):
        self._cache.clear()

    def on_setup_env(self, **extra):
        env = self.env.jinja_env
        env.filters["convert_currency"] = (
            lambda amount, to, from_=None, decimals=None:
            self.convert(amount, to, from_, decimals))
        env.globals["exchange_rate"] = self.rate
        env.globals["exchange_rates"] = self.rates
