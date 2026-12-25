# AGENTS.md

Desktop app (Python 3.13, PySide6) that shows Taiwan stock quotes in a table. Quotes come from Yahoo Finance Taiwan's unofficial API and refresh every 10 seconds during market hours. Released for Windows and macOS with Nuitka.

This file covers what the code does not make obvious. Read the code for signatures, columns and layout, and keep such details out of here.

## Working rules

- **Do not implement anything before the user explicitly approves.**
- Make targeted edits. Do not rewrite a whole existing file unless the user asks for it.
- Commit only when asked, one commit per concern. Messages are a single English line: `type: summary` or `type(scope): summary`, e.g. `feat: add turnover`, `refactor(ui): remove deprecated code`.
- UI text is Traditional Chinese. `README.md` is for end users; update it when visible behavior changes.

## Run and verify

The local `.venv` is managed by uv and has no `pip`.

```powershell
uv venv --python 3.13
uv pip install -r requirements.txt
.venv\Scripts\python.exe main.py
```

Check the API without the UI:

```powershell
.venv\Scripts\python.exe -c "from src.data import stock_fetcher; print(stock_fetcher.fetch_batch(['^TWII', '2330', '6488']))"
```

There is no test suite. When scripting UI checks:

- `SettingsManager` reads and writes the user's real `settings.json`. Replace it or redirect its `filepath`.
- `QT_QPA_PLATFORM=offscreen` works for most checks but does not run drag and drop; use `minimal` for that.
- `QTest.qWait()` can starve the Python worker threads, so results seem never to arrive. Loop over `app.processEvents()` with a short `time.sleep()` instead.

## Architecture

| File | Role |
|---|---|
| `main.py` | Entry point |
| `src/main_ui.py` | `StockUI`: builds the window, wires signals, owns the 10 s timer |
| `src/upper.py` | `AddStocks`: input bar; validates, saves, then emits signals |
| `src/stock_table.py` | `StockTable`: fetching, window sizing, market hours; `StockTableView`: row dragging |
| `src/stock_table_model.py` | `StockTableModel`: row data, order and price color; no widgets |
| `src/data.py` | `StockFetcher` (shared `stock_fetcher` instance) and its `QRunnable` wrappers |
| `src/app_settings.py` | `SettingsManager`: JSON settings |
| `src/settings_dialog.py` | `SettingsDialog`: preferences |

Every quote follows the same path:

```
startup / settings change / timer / added stock
  → QThreadPool runs FetchBatchStockData or FetchStockData
  → stock_fetcher (HTTP, worker thread)
  → StockTable.data_signal, one emit per stock
  → StockTable.handle_stock_data (main thread) → StockTableModel.update_stock_data
```

## Constraints and pitfalls

**Threading**
- Never touch widgets or the model from `QRunnable.run()`; send results through a signal.
- Pass workers a copy of `model.stock_order`, not the list itself. The main thread changes it.
- All workers share one `requests.Session`. Do not change its headers at runtime.

**Fetching**
- A row is a 10-element list in the same order as `StockTable.headers`. The first element is the stock ID.
- Fetch errors are printed, not raised, and return a row of `"-"`. An unknown symbol looks the same.
- Query OTC stocks with `.TW` too; Yahoo answers with `.TWO`. Results are therefore matched on the part before the dot.
- Volume is in lots (張) and turnover in hundred million TWD (億).

**Stock list and settings**
- The list exists in three places: `settings.json`, `AddStocks.stock_list` and `StockTableModel.stock_order`. Any new way to change it must update all three, or the next save restores the old list. See `order_changed` for an example.
- Change index visibility only through `save_show_market_index()`, which also adds or removes `^TWII` in `stock_ids`.
- `^TWII` stays in the first row: `move_stock()` refuses to move it or to place anything above it.

**Table UI**
- Selection and keyboard focus are disabled on purpose; focus draws a white frame around the clicked cell. Qt only drags selected rows, so `StockTableView` detects the drag itself.
- Window sizing is deferred with `QTimer.singleShot(0, ...)` because Qt must finish its layout before anything is measured. Keep it deferred. After startup the width only grows, while the height follows the row count.
- Colors follow the Taiwan convention: red is up, green is down.

**Market hours**
- `is_market_open()` means Monday to Friday, 09:00–13:40, in fixed UTC+8. It ignores public holidays.

**Packaging**
- `.github/workflows/python-app.yml` is started manually with a tag name and publishes a GitHub Release.
- Its Nuitka commands exclude many Qt modules (`QtNetwork`, `QtCharts`, `QtSvg`, ...). Before importing a new one, remove its `--nofollow-import-to` line from both the Windows and the macOS command, or the packaged app breaks while the source version works.

## Common changes

**Add a setting**
1. Add a default to `SettingsManager.default_settings`, so existing settings files keep working.
2. Add `save_xxx()` and `load_xxx()`.
3. Add the control to `SettingsDialog` and save it in `accept_settings()`.
4. Apply it in `StockTable.update_table_content()`, which runs after the dialog is accepted.

**Add a table column**
1. Add the value to `_parse_stock_item()` and to every `"-"` placeholder row in `src/data.py`.
2. Add the header at the same position in `StockTable.headers`.
3. Update the column constants in `StockTableModel` if existing columns moved.
