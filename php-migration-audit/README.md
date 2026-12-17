# PHP 7.x to 8.x Static Migration Pre-Check

Lexer-based static scanner identifying removed PHP 8.x functions, curly-brace string offsets, non-Countable `count()` risks, `HTML-ENTITIES` deprecations, plugin `Requires PHP` headers, and standalone `mail()` entrypoints prior to staging validation.

```bash
python php_compat_scan.py --test
python php_compat_scan.py --sample
```
