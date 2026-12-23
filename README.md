# lektor-unirate

A [Lektor](https://www.getlektor.com/) plugin that converts prices between
currencies when your site is built, using exchange rates from the
[UniRate API](https://unirateapi.com). It has no dependencies beyond the
Python standard library and fetches each base currency's rates once per build.

## Install

```sh
lektor plugins add lektor-unirate
export UNIRATE_API_KEY=...   # free key from https://unirateapi.com
```

## Use in templates

```jinja
{{ this.price|convert_currency('EUR') }}            {# price in the base currency, shown in EUR #}
{{ this.price|convert_currency('JPY', decimals=0) }}
{{ this.price|convert_currency('USD', 'GBP') }}     {# from GBP instead of the base #}
1 USD = {{ exchange_rate('EUR') }} EUR
{% for code, rate in exchange_rates('EUR')|dictsort %}{{ code }} {{ rate }}{% endfor %}
```

## Configuration

Optional `configs/unirate.ini`:

```ini
base = USD                 ; currency your prices are written in
decimals = 2               ; rounding for convert_currency
api_key_env = UNIRATE_API_KEY  ; environment variable that holds the key
```

The key is read from the environment, so it stays out of the repository.
A missing key, an invalid key, a rate limit or an unknown currency stops the
build with a clear error rather than printing wrong prices.

Rates change, but Lektor only rebuilds changed sources. Run
`lektor build -f` (or a clean build in CI) to refresh every page.

## Development

```sh
PYTHONPATH=. python -m unittest discover -s tests     # no dependencies
pip install lektor . && python -m unittest tests.test_lektor_build
UNIRATE_LIVE=1 UNIRATE_API_KEY=... python -m unittest tests.test_live
```

## License

MIT. Made by [UniRate API](https://unirateapi.com).
