import requests
from datetime import datetime
from PySide6.QtCore import QRunnable
from urllib.parse import urlencode


class StockFetcher:

    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update({
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/150.0.0.0 Safari/537.36 Edg/150.0.0.0",
            })

    def fetch(self, stock_id: str):
        return self.fetch_batch([stock_id])[0]

    def turnover_calculator(self, raw_turnover):
        if raw_turnover >= 100:
            return round(raw_turnover / 100, 2)
        else:
            return round(raw_turnover / 100, 3)

    def _parse_stock_item(self, stock_id: str, item: dict):
        try:
            symbol_name = item.get("symbolName")
            latest_price = item.get("price", {}).get("raw", "-")
            change = item.get("change", {}).get("raw", "-")
            percentage = item.get("changePercent", "-")
            day_high = item.get("regularMarketDayHigh", {}).get("raw", "-")
            day_low = item.get("regularMarketDayLow", {}).get("raw", "-")
            raw_volume = item.get("volume")
            volume = divmod(int(raw_volume), 1000)[0] if raw_volume is not None else "-"
            open_price = item.get("regularMarketOpen", {}).get("raw", "-")
            raw_turnover = item.get("turnoverM")
            turnover = self.turnover_calculator(float(raw_turnover)) if raw_turnover is not None else "-"
            return [stock_id, symbol_name, latest_price, change, percentage, day_high, day_low, open_price, volume, turnover]
        except Exception as e:
            print(f'Exception parsing stock {stock_id}: {e}')
            return [stock_id, "-", "-", "-", "-", "-", "-", "-", "-", "-"]

    @staticmethod
    def _yahoo_symbol(stock_id: str) -> str:
        # 指數 (例如 ^TWII) 不需要後綴；上櫃股票用 .TW 查詢時 Yahoo 會自動對應到 .TWO
        return stock_id if stock_id.startswith("^") else f"{stock_id}.TW"

    def fetch_batch(self, stock_ids: list[str]):
        if not stock_ids:
            return []

        try:
            base_url = "https://tw.stock.yahoo.com"
            api_endpoint = "/_td-stock/api/resource/StockServices.stockList"
            symbols_param = ",".join(self._yahoo_symbol(s) for s in stock_ids)

            semicolon_params = {
                "autoRefresh": int(datetime.now().timestamp() * 1000),
                "fields": "avgPrice,orderbook",
                "symbols": symbols_param,
            }

            ampersand_params = {
                "device": "desktop",
                "ecma": "modern",
                "intl": "tw",
                "lang": "zh-Hant-TW",
                "partner": "none",
                "region": "TW",
                "site": "finance",
                "tz": "Asia/Taipei",
                "returnMeta": "true",
            }

            semicolon_string = ";".join(f"{k}={v}" for k, v in semicolon_params.items())
            ampersand_query_string = urlencode(ampersand_params)
            full_url = f"{base_url}{api_endpoint};{semicolon_string}?{ampersand_query_string}"

            header = {"Referer": "https://tw.stock.yahoo.com"}
            resp = self.session.get(url=full_url, headers=header, timeout=5)
            resp.raise_for_status()

            resp_json = resp.json()
            items_data = resp_json.get("data", [])

            data_by_symbol = {}
            for item in items_data:
                sym = item.get("symbol", "")
                base_id = sym.split(".")[0]
                data_by_symbol[base_id] = item

            batch_results = []
            for stock_id in stock_ids:
                if stock_id in data_by_symbol:
                    batch_results.append(self._parse_stock_item(stock_id, data_by_symbol[stock_id]))
                else:
                    batch_results.append([stock_id, "-", "-", "-", "-", "-", "-", "-", "-", "-"])

            return batch_results
        except Exception as e:
            print(f'Exception in fetch_batch: {e}')
            return [[stock_id, "-", "-", "-", "-", "-", "-", "-", "-", "-"] for stock_id in stock_ids]

stock_fetcher = StockFetcher()

class FetchStockData(QRunnable):

    def __init__(self, stock_id, data_signal):
        super().__init__()
        self.stock_id: str = stock_id
        self.data_signal = data_signal

    def run(self):
        stock_data_resp = stock_fetcher.fetch(self.stock_id)
        self.data_signal.emit(stock_data_resp)


class FetchBatchStockData(QRunnable):

    def __init__(self, stock_ids: list[str], data_signal):
        super().__init__()
        self.stock_ids: list[str] = stock_ids
        self.data_signal = data_signal

    def run(self):
        results = stock_fetcher.fetch_batch(self.stock_ids)
        for stock_data in results:
            self.data_signal.emit(stock_data)


