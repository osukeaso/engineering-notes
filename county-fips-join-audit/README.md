# Your ledger balances. Where did the money go on the map?

*Three payments add up to $350.59. Only $50.29 makes it onto a county map. Here’s how to catch the missing payments before a blank spot turns into a story.*

Imagine an editor asks which counties received money for school repairs. The agency’s cover sheet lists three payments. You count three rows in the CSV, total the dollar column, and check both numbers against the cover sheet. Everything agrees. Then you join the payments to a map. Autauga County, Alabama, comes up blank.

It’s tempting to call the district and ask why it missed out. First, try a question you can answer without picking up the phone. **How much money survived the join?**

Here’s a small experiment you can run offline. The payments, projects and local coding scheme are invented. The two county identifiers come from the Census Bureau’s January 2026 TIGERweb tables for [Alabama](https://tigerweb.geo.census.gov/tigerwebmain/Files/acs26/tigerweb_acs26_county_al.html) and [Florida](https://tigerweb.geo.census.gov/tigerwebmain/Files/acs26/tigerweb_acs26_county_fl.html). You can check the entire ledger by eye.

```csv
payment_id,mail_zip,municipal_code,county_fips,project,usd
P01,02108,0042,01001,"Roof, east",100.10
P02,02108,0042,01001,Windows,200.20
P03,07030,0091,12001,Doors,50.29
```

## Make a county disappear

Save [county_check.py](./county_check.py) and run these commands in its directory. The script uses the Python standard library and includes the ledger above. I tested it with Python 3.12.10.

```sh
python county_check.py --test
python county_check.py --demo
```

Look for three numbers in the demo output. The ledger has 35,059 cents. The simulated join keeps 5,029 cents. The difference, 30,030 cents, is exactly the sum of the roof and window payments.

The simulation changes one thing on one side of the join. It runs the ledger’s county code through `str(int(code))`, as if someone had imported the column as a whole number and exported it again. The map still uses the original text keys.

![Autauga’s 01001 becomes 1001 and misses the map key. Alachua’s 12001 survives. Keeping both as text restores the mapped total from $50.29 to $350.59.](./county-join.png)

*The bars show the dollars that match a county in each run. The gray remainder represents payments without a match. All payments are fictional.*

The failure has a geographic pattern. In these Census tables, the five-character county GEOID combines two state digits with three county digits. Autauga is `01` plus `001`. Alachua is `12` plus `001`. A spot check in Florida will pass every time. And if you try joining on just the last three digits, both counties answer to `001`.

When checking a larger file, pull a sample from the **unmatched** rows. Group them by the length of the key and sum their dollars. If four-character keys account for the gap, compare a few against the untouched download. That gives you a specific hypothesis to test before you change any values.

## Write down what a row means

In this example, each row represents one payment, identified by a unique payment ID. The question concerns where the work happened. The payee’s mailing ZIP can be hundreds of miles from the school. The project county is the key to use.

The fictional agency defines municipal codes as four digits. Your agency may use different widths or reuse codes across states. Check the data dictionary for the scope of each identifier. If it covers only one state, include that state in the join key whenever you combine files.

The script checks the exact header, field count and payment ID, then applies these rules to the location fields.

```python
require(re.fullmatch(r"[0-9]{5}", postal), n, "mail_zip")
require(re.fullmatch(r"[0-9]{4}", town), n, "municipal_code")
require(re.fullmatch(r"[0-9]{5}", county), n, "county_fips")
require(county in COUNTIES, n, "county lookup")
```

The first two checks can catch dropped zeros. They can’t tell you whether the address exists. The last check goes further. A five-digit county code must appear in the two-county reference table. A perfectly valid third county will stop this demonstration. For a real story, load the keys from the boundary file you’ll actually draw, verify that each key occurs once at the level you plan to join, and check its vintage against the payment records.

Try saving the CSV as `payments.csv`. Change only the last county to `99999`, then run `python county_check.py payments.csv`. The script reports `record 4: check county lookup` on standard error and exits unsuccessfully. The header counts as record one. The first two payments pass, but no summary reaches standard output. Restore the original code and run again.

A four-digit value like `1001` might be an export accident. It could also belong to a different code system. Padding it to five digits can make the warning disappear while assigning a payment to the wrong place. If the original download already has shortened values, ask the agency for the export specification and an example you can trace to a named location.

## Catch damage before the first row

The script starts with bytes. It records a SHA-256 fingerprint of the input in the successful report, so a colleague can tell whether a later download is identical. Keep the download alongside the agency’s documentation. A fingerprint alone can’t recover the file.

By default, the script uses [Python’s UTF-8 decoder with optional signature](https://docs.python.org/3/library/codecs.html#encodings.utf_8_sig). That handles a byte order mark at the beginning of the file. Invalid byte sequences stop the run. The [CSV reader](https://docs.python.org/3/library/csv.html) then reads fields as strings and respects the quoted comma in “Roof, east.”

One test puts the Japanese word 入口 in the project field using the Windows CP932 encoding. The default run fails. With CP932 specified explicitly, the test recovers the original characters. For an export documented that way, use `python county_check.py payments.csv --encoding cp932`.

A successful decode can still produce nonsense. Some bytes make sense to more than one decoder. Compare a name containing accents or other distinctive characters with a separate agency publication. If the source has already replaced a character with a question mark, switching decoders won’t bring it back.

## Count cents before comparing totals

Try `int(0.29 * 100)` in Python. You’ll get 28. The [binary approximation](https://docs.python.org/3/tutorial/floatingpoint.html) falls just short of 29 and conversion to an integer drops the fraction. That error comes from the conversion step. Simply displaying a dollar amount to two places wouldn’t demonstrate it.

For this ledger the agency specifies nonnegative dollar amounts, up to ten digits before the point and exactly two after. The script checks the spelling before doing arithmetic.

```python
require(re.fullmatch(r"(0|[1-9][0-9]{0,9})\.[0-9]{2}", amount), n, "usd")
dollars, cents = amount.split(".")
value = int(dollars) * 100 + int(cents)
```

Change the last payment to `0.29` and the ledger comes to 30,059 cents. Change it to `0.295` and the script stops. A refund would also stop this run. If your data includes reversals, establish how the agency signs them and whether the cover sheet reports gross or net spending before extending the rule.

## Check what readers will see

The script holds everything in memory, limits input to 8 MiB and prints only a summary after validation. The demo’s county totals reconcile because every accepted payment enters one bucket. That’s a useful check on the code. It can’t detect an entire missing batch or a valid county code attached to the wrong school.

For publication, compare the original row count and total with an independent agency figure for the same reporting period. Then inspect the data **after** the last join in your map tool. Count matched payment IDs before aggregation, flag IDs that appear twice, and sum the amounts attached to the final features. An omitted payment and a duplicate of equal value can cancel each other out.

This experiment borrows a technique from [Engineering Notes](https://github.com/osukeaso/engineering-notes), where one example checks whether a PDF link still lands on the intended page after a cover is added. Here, the equivalent check is to pick a specific payment and follow it all the way to its destination.

Start with P01. Open Autauga County on the finished map. The roof payment should be there along with the windows, for a total of $300.30. If you see a blank, you have a reporting question about the data. You don’t yet have evidence that the county received nothing.
