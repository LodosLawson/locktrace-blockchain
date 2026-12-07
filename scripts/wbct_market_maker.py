"""
LockTrace wBCT Live Market Maker & Multi-Asset Basket Engine (Base Mainnet)
===========================================================================
v2.1 — Anti-Barcode Histerezis + Doğal Trend Dalgaları + Çoklu Sepet Endeksi:
- Havuz: wBCT / USDC (%0.9 Fee, TickSpacing 90)
- PoolId: 0xf38d2770459e2c4b5fa14af657c8726f1e96242af36d75ba4db1e57a911a9139
- Uniswap V4 Universal Router: 0xd6145b2D3F379919E8CdEda7B97e37c4b2Ca9c40
- Sepet Endeksi: (ΔBTC% + ΔETH% + ΔXRP%) / 3 (Binance birincil, Coinbase yedek)
- Kümülatif Hedef + Kontrollü Beta (2.5x ±%22 asimetrik jitter): Doğal altcoin gövdesi
- Barkod Kırıcı Histerezis & Yön Kilidi (%0.9 havuz makasında ping-pong engeli):
    * Aynı yön devam eşiği : %0.20 (doğal trend merdivenleri)
    * Ters yön dönüş eşiği : %0.55 + 20–40 dk rastgele yön kilidi (şok override: >= %1.25)
    * Değişken pencere     : 6–22 dk arası rastgele değerlendirme aralığı
- Dinamik 1-3 Asimetrik Parçalı Bölme (farklı büyüklüklerde doğal mum gövdeleri)
- Güvenlik Kalkanları:
    * DRY_RUN gerçek koruması, MAX_GAS_GWEI tavanı, MAX_SINGLE_TRADE_USD & MAX_DAILY_TXS devre kesici
    * Toz işlem (sub-dust) engeli, otomatik .env yükleyici, private key log koruması
- Bakiye Sorgulama: `python scripts/wbct_market_maker.py --balances`
"""

import argparse
import json
import logging
import math
import os
import random
import re
import sys
import time
import urllib.error
import urllib.request
from typing import Any, Dict, List, Optional, Tuple

try:
    from eth_abi import encode
    from eth_account import Account
    from web3 import Web3
    HAS_WEB3 = True
except ImportError:
    Web3 = None
    Account = None
    encode = None
    HAS_WEB3 = False


def _load_dotenv():
    """Load workspace .env safely without overwriting existing env vars."""
    root_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    env_path = os.path.join(root_dir, ".env")
    if not os.path.exists(env_path):
        return
    try:
        with open(env_path, "r", encoding="utf-8") as f:
            for raw_line in f:
                line = raw_line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                k, v = line.split("=", 1)
                k = k.strip()
                v = v.strip()
                if not (v.startswith('"') or v.startswith("'")):
                    v = v.split("#")[0].strip()
                else:
                    q = v[0]
                    end_idx = v.find(q, 1)
                    v = v[1:end_idx] if end_idx != -1 else v.strip("'\"")
                if k and k not in os.environ:
                    os.environ[k] = v
    except Exception:
        pass


_load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] [wBCT-AMM]: %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger("wBCT-AMM")


def _checksum(addr: str) -> str:
    return Web3.to_checksum_address(addr) if HAS_WEB3 and Web3 else addr


CONFIG: Dict[str, Any] = {
    "CHAIN_ID": 8453,
    "RPC_URL": os.getenv("BASE_RPC_URL", "https://mainnet.base.org"),

    # Sözleşme Adresleri (Base Mainnet)
    "WBCT_ADDRESS": _checksum("0xCa6152Ae0E785F90ED65cd706B386E5B83D0EB28"),
    "USDC_ADDRESS": _checksum("0x833589fCD6eDb6E08f4c7C32D4f71b54bdA02913"),
    "UNIVERSAL_ROUTER": _checksum("0xd6145b2D3F379919E8CdEda7B97e37c4b2Ca9c40"),
    "PERMIT2_ADDRESS": _checksum(os.getenv("BOT_PERMIT2_ADDRESS", "0x000000000022D473030F116dDEE9F6B43aC78BA3")),
    "V4_STATE_VIEW": _checksum(os.getenv("BOT_V4_STATE_VIEW", "0xA3c0c9b65baD0b08107Aa264b0f3dB444b867A71")),
    "POOL_ID": "0xf38d2770459e2c4b5fa14af657c8726f1e96242af36d75ba4db1e57a911a9139",
    "STATE_FILE": os.getenv(
        "BOT_STATE_FILE",
        os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "mm_state.json"),
    ),

    # Havuz Rezerv Parametreleri
    "POOL_WBCT_RESERVE": float(os.getenv("BOT_POOL_WBCT_RESERVE", "2391.0")),
    "WBCT_UNIT_PRICE_USD": float(os.getenv("BOT_WBCT_PRICE_USD", "0.001048")),

    # Sepet & Beta Parametreleri (BTC + ETH + XRP)
    "BASKET_SYMBOLS": ("BTC", "ETH", "XRP"),
    "BETA_MULTIPLIER": float(os.getenv("BOT_BETA_MULTIPLIER", "2.5")),
    "JITTER_MIN": 0.78,
    "JITTER_MAX": 1.24,

    # Zamanlama (Doğal 2–10 dakikalık rastgele değerlendirme penceresi)
    "POLL_INTERVAL_SECONDS": 10,
    "WINDOW_MIN_SECONDS": int(os.getenv("BOT_WINDOW_MIN_SECONDS", "120")),   # 2 dk
    "WINDOW_MAX_SECONDS": int(os.getenv("BOT_WINDOW_MAX_SECONDS", "600")),   # 10 dk
    "WINDOW_SECONDS": 360,  # Parça yayılımı için ortalama pencere referansı (6 dk)

    # Dengeli Anti-Barkod Histerezis & Yön Kilidi (BTC+ETH+XRP Senkron)
    "MIN_DELTA_THRESHOLD_PCT": 0.08,          # Aynı yönde devam eşiği (%0.08)
    "REVERSE_DELTA_THRESHOLD_PCT": 0.22,      # Ters yöne dönüş eşiği (%0.22 - dengeli anti-barkod)
    "SHOCK_OVERRIDE_PCT": 0.65,               # %0.65+ sert piyasa hareketinde yön kilidini kır
    "DIRECTION_LOCK_MIN_SECONDS": int(os.getenv("BOT_DIR_LOCK_MIN_SECONDS", "360")),   # 6 dk
    "DIRECTION_LOCK_MAX_SECONDS": int(os.getenv("BOT_DIR_LOCK_MAX_SECONDS", "720")),   # 12 dk

    # Dinamik 1-3 Parçalı Çoklu Cüzdan Bölme Eşikleri (Ham Sepet % Değişimi)
    "SPLIT_2_THRESHOLD_PCT": 0.14,            # %0.14 - %0.30 -> 2 farklı cüzdan
    "SPLIT_3_THRESHOLD_PCT": 0.30,            # >= %0.30      -> 3 farklı cüzdan (Alpha, Beta, Gamma)
    "MAX_IMPACT_CAP_PCT": 4.00,               # Tek pencerede maksimum fiyat etkisi tavanı

    # Güvenlik & Devre Kesiciler
    "MAX_GAS_GWEI": float(os.getenv("BOT_MAX_GAS_GWEI", "0.5")),
    "MAX_SINGLE_TRADE_USD": float(os.getenv("BOT_MAX_SINGLE_TRADE_USD", "0.50")),
    "MAX_SLIPPAGE_BPS": int(os.getenv("BOT_MAX_SLIPPAGE_BPS", "300")),  # %3 maksimum slippage koruması (MEV/sandwich savunması)
    "MIN_SLICE_WBCT": 0.50,            # 0.50 wBCT altı toz işlemleri tek parçada topla
    "MIN_SLICE_USD": 0.0005,           # $0.0005 altı toz işlemleri tek parçada topla
    "MIN_WALLET_ETH_GAS": 0.0002,      # Cüzdan başına güvenli minimum ETH gas tamponu (L1 data fee dahil)
    "MAX_DAILY_TXS": int(os.getenv("BOT_MAX_DAILY_TXS", "240")),

    # Simülasyon / Canlı Mod
    "DRY_RUN": os.getenv("BOT_DRY_RUN", "false").lower() in ("true", "1", "yes"),
}

ERC20_BALANCE_ABI = [
    {
        "constant": True,
        "inputs": [{"name": "_owner", "type": "address"}],
        "name": "balanceOf",
        "outputs": [{"name": "balance", "type": "uint256"}],
        "type": "function",
    },
    {
        "constant": True,
        "inputs": [
            {"name": "_owner", "type": "address"},
            {"name": "_spender", "type": "address"},
        ],
        "name": "allowance",
        "outputs": [{"name": "remaining", "type": "uint256"}],
        "type": "function",
    },
]

PERMIT2_ALLOWANCE_ABI = [
    {
        "inputs": [
            {"internalType": "address", "name": "owner", "type": "address"},
            {"internalType": "address", "name": "token", "type": "address"},
            {"internalType": "address", "name": "spender", "type": "address"},
        ],
        "name": "allowance",
        "outputs": [
            {"internalType": "uint160", "name": "amount", "type": "uint160"},
            {"internalType": "uint48", "name": "expiration", "type": "uint48"},
            {"internalType": "uint48", "name": "nonce", "type": "uint48"},
        ],
        "stateMutability": "view",
        "type": "function",
    }
]

V4_STATE_VIEW_ABI = [
    {
        "inputs": [{"internalType": "bytes32", "name": "poolId", "type": "bytes32"}],
        "name": "getSlot0",
        "outputs": [
            {"internalType": "uint160", "name": "sqrtPriceX96", "type": "uint160"},
            {"internalType": "int24", "name": "tick", "type": "int24"},
            {"internalType": "uint24", "name": "protocolFee", "type": "uint24"},
            {"internalType": "uint24", "name": "lpFee", "type": "uint24"},
        ],
        "stateMutability": "view",
        "type": "function",
    }
]


def compute_wbct_price_from_sqrt_price_x96(sqrt_price_x96: int) -> Optional[float]:
    """
    Computes live wBCT unit price in USD (USDC) from Uniswap V4 slot0 sqrtPriceX96.
    Pool order: token0 = USDC (6 decimals), token1 = wBCT (18 decimals).
    raw_token1 / raw_token0 = (sqrtPriceX96 / 2^96)^2
    human_wbct_per_usdc = (raw_token1 / raw_token0) / 10^(18 - 6)
    wbct_price_usd = 1 / human_wbct_per_usdc
    """
    try:
        sp = int(sqrt_price_x96)
        if sp <= 0:
            return None
        from decimal import Decimal
        ratio = (Decimal(sp) / Decimal(1 << 96)) ** 2
        if ratio <= 0:
            return None
        wbct_per_usdc = ratio / Decimal(10 ** 12)
        if wbct_per_usdc <= 0:
            return None
        price_usd = float(Decimal(1) / wbct_per_usdc)
        if 1e-7 <= price_usd <= 1000.0:
            return price_usd
        return None
    except Exception:
        return None


class PriceFeed:
    """BTC + ETH + XRP fiyat sağlayıcı (Binance birincil, Coinbase yedek)."""

    @staticmethod
    def _http_json(url: str, timeout: int = 5) -> Optional[Any]:
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                if resp.status == 200:
                    return json.loads(resp.read().decode("utf-8"))
        except Exception:
            return None
        return None

    @classmethod
    def get_basket_prices(cls, symbols: Tuple[str, ...] = ("BTC", "ETH", "XRP")) -> Optional[Dict[str, float]]:
        # 1. Binance toplu sorgu (tek HTTP isteği)
        binance_syms = json.dumps([f"{s}USDT" for s in symbols], separators=(",", ":"))
        url = f"https://api.binance.com/api/v3/ticker/price?symbols={urllib.request.quote(binance_syms)}"
        data = cls._http_json(url)
        if isinstance(data, list):
            prices: Dict[str, float] = {}
            for item in data:
                sym = str(item.get("symbol", ""))
                for s in symbols:
                    if sym == f"{s}USDT":
                        try:
                            val = float(item["price"])
                            if math.isfinite(val) and val > 0:
                                prices[s] = val
                        except (TypeError, ValueError):
                            pass
            if len(prices) == len(symbols):
                return prices

        # 2. Coinbase yedek (tek tek spot fiyat)
        fallback: Dict[str, float] = {}
        for s in symbols:
            cb = cls._http_json(f"https://api.coinbase.com/v2/prices/{s}-USD/spot")
            if isinstance(cb, dict) and isinstance(cb.get("data"), dict) and "amount" in cb["data"]:
                try:
                    val = float(cb["data"]["amount"])
                    if math.isfinite(val) and val > 0:
                        fallback[s] = val
                except (TypeError, ValueError):
                    pass
        if len(fallback) == len(symbols):
            return fallback

        return None

    @classmethod
    def get_eth_price(cls) -> Optional[float]:
        prices = cls.get_basket_prices(("ETH",))
        return prices.get("ETH") if prices else None


class BasketImpactEngine:
    """
    BTC + ETH + XRP Kümülatif Sepet Endeksi + Kontrollü Beta + Dinamik 1-3 Parçalı Zamanlayıcı.
    - Fiyatı başlangıç referansına göre kümülatif sepet endeksine bağlar (uzun vadede drift/kayma yapmaz).
    - Hareket büyüklüğüne göre 5 dakikalık pencere içine yayılmış 1, 2 veya 3 rastgele parçalı emir planlar.
    """

    def __init__(self, config: Dict[str, Any], wallet_count: int = 3, state_file: Optional[str] = None):
        self.config = config
        self.wallet_count = max(1, wallet_count)
        self.state_file = state_file if state_file is not None else config.get("STATE_FILE", "")
        self.initial_prices: Optional[Dict[str, float]] = None
        self.last_eval_time: float = 0.0
        self.next_eval_at: float = 0.0
        self.cumulative_executed_pct: float = 0.0
        self.pending_slices: List[Dict[str, Any]] = []
        self.last_direction: Optional[str] = None
        self.direction_lock_until: float = 0.0
        self.load_state()

    def load_state(self) -> bool:
        """v2.27.0: Restores persistent basket reference, cumulative executed impact & direction lock across restarts."""
        if not self.state_file or not os.path.exists(self.state_file):
            return False
        try:
            with open(self.state_file, "r", encoding="utf-8") as f:
                st = json.load(f)
            if not isinstance(st, dict):
                return False
            ip = st.get("initial_prices")
            if isinstance(ip, dict) and all(
                sym in ip and math.isfinite(float(ip[sym])) and float(ip[sym]) > 0
                for sym in self.config["BASKET_SYMBOLS"]
            ):
                self.initial_prices = {sym: float(ip[sym]) for sym in self.config["BASKET_SYMBOLS"]}
            cum_val = float(st.get("cumulative_executed_pct", 0.0) or 0.0)
            self.cumulative_executed_pct = cum_val if math.isfinite(cum_val) else 0.0
            ld = st.get("last_direction")
            self.last_direction = ld if ld in ("BUY", "SELL") else None
            dl_val = float(st.get("direction_lock_until", 0.0) or 0.0)
            self.direction_lock_until = dl_val if math.isfinite(dl_val) else 0.0
            le_val = float(st.get("last_eval_time", 0.0) or 0.0)
            self.last_eval_time = le_val if math.isfinite(le_val) else 0.0
            ne_val = float(st.get("next_eval_at", 0.0) or 0.0)
            self.next_eval_at = ne_val if math.isfinite(ne_val) else 0.0
            logger.info(
                f"[STATE YÜKLENDİ] Kümülatif={self.cumulative_executed_pct:+.3f}% | "
                f"Son Yön={self.last_direction or 'YOK'} ({self.state_file})"
            )
            return True
        except Exception as e:
            logger.warning(f"[STATE OKUMA HATASI] {e}")
            return False

    def save_state(self) -> bool:
        """v2.27.0: Atomically persists engine state to disk so restarts never reset cumulative basket tracking."""
        if not self.state_file:
            return False
        try:
            parent = os.path.dirname(os.path.abspath(self.state_file))
            if parent and not os.path.exists(parent):
                os.makedirs(parent, exist_ok=True)
            payload = {
                "initial_prices": self.initial_prices,
                "cumulative_executed_pct": self.cumulative_executed_pct,
                "last_direction": self.last_direction,
                "direction_lock_until": self.direction_lock_until,
                "last_eval_time": self.last_eval_time,
                "next_eval_at": self.next_eval_at,
                "updated_at": time.time(),
            }
            tmp_path = f"{self.state_file}.{os.getpid()}.tmp"
            with open(tmp_path, "w", encoding="utf-8") as f:
                json.dump(payload, f, indent=2)
            os.replace(tmp_path, self.state_file)
            return True
        except Exception as e:
            logger.warning(f"[STATE YAZMA HATASI] {e}")
            return False

    def _roll_next_window(self, now: float) -> float:
        w_min = int(self.config.get("WINDOW_MIN_SECONDS", 360))
        w_max = int(self.config.get("WINDOW_MAX_SECONDS", 1320))
        span = random.uniform(w_min, max(w_min + 60, w_max))
        self.next_eval_at = now + span
        return span

    @staticmethod
    def _random_weights(n: int) -> List[float]:
        if n <= 1:
            return [1.0]
        # Asimetrik (kuadratik) ağırlıklar: mum boylarının tekdüze barkod olmasını önler
        raw = [random.uniform(0.20, 1.0) ** 1.8 for _ in range(n)]
        total = sum(raw)
        return [r / total for r in raw]

    def _choose_slice_count(self, abs_raw_delta_pct: float, total_wbct: float, total_usd: float) -> int:
        if abs_raw_delta_pct >= self.config["SPLIT_3_THRESHOLD_PCT"]:
            n = 3
        elif abs_raw_delta_pct >= self.config["SPLIT_2_THRESHOLD_PCT"]:
            n = 2
        else:
            n = 1
        n = min(n, self.wallet_count)

        # Toz (sub-dust) koruması: parça başına minimum eşik sağlanmıyorsa parça sayısını düşür
        while n > 1:
            if (total_wbct / n) >= self.config["MIN_SLICE_WBCT"] and (total_usd / n) >= self.config["MIN_SLICE_USD"]:
                break
            n -= 1
        return n

    def compute_cumulative_basket_pct(self, prices: Dict[str, float]) -> float:
        assert self.initial_prices is not None
        deltas = []
        for sym in self.config["BASKET_SYMBOLS"]:
            p0 = self.initial_prices[sym]
            pt = prices[sym]
            deltas.append(((pt - p0) / p0) * 100.0)
        return sum(deltas) / len(deltas)

    def evaluate_market(self, prices: Dict[str, float], current_time: float) -> Tuple[str, Optional[Dict[str, Any]]]:
        """
        Dönüş:
          ("EXECUTE_SLICE", slice_dict) -> Zamanı gelmiş parçayı yürüt
          ("PENDING_WAIT", None)        -> Kuyrukta zamanı bekleyen parçalar var
          ("HOLD", None)                -> Pasif / eşik altı
        """
        # 1. Kuyrukta bekleyen parça varsa bayat olanları temizle, zamanı geleni çıkar
        if self.pending_slices:
            self.pending_slices = [
                s for s in self.pending_slices
                if (current_time - s["execute_at"]) <= 600.0
            ]
        if self.pending_slices:
            self.pending_slices.sort(key=lambda s: s["execute_at"])
            if current_time >= self.pending_slices[0]["execute_at"]:
                return "EXECUTE_SLICE", self.pending_slices.pop(0)
            return "PENDING_WAIT", None

        # 2. İlk referans sepet fiyatlarını sabitle
        if self.initial_prices is None:
            self.initial_prices = dict(prices)
            self.last_eval_time = current_time
            span = self._roll_next_window(current_time)
            self.save_state()
            summary = " | ".join(f"{k}=${v:.4f}" if v < 10 else f"{k}=${v:.2f}" for k, v in prices.items())
            logger.info(f"[REFERANS SEPET] Başlangıç endeksi sabitlendi: {summary} (İlk kontrol: {span/60:.1f} dk sonra)")
            return "HOLD", None

        # 3. Değişken değerlendirme penceresi dolmadan yeni plan yapma
        if current_time < self.next_eval_at:
            return "HOLD", None

        self.last_eval_time = current_time
        next_span = self._roll_next_window(current_time)

        # 4. Kümülatif sepet değişimi & drift-free hedef etki hesabı
        cum_basket_pct = self.compute_cumulative_basket_pct(prices)
        target_cum_impact = cum_basket_pct * self.config["BETA_MULTIPLIER"]
        needed_impact = target_cum_impact - self.cumulative_executed_pct
        proposed_action = "BUY" if needed_impact > 0 else "SELL"

        # Eşdeğer ham sepet hareketi (asimetrik histerezis & barkod kırıcı kontrol)
        equiv_raw_delta = abs(needed_impact) / max(0.1, self.config["BETA_MULTIPLIER"])
        is_reversal = (self.last_direction is not None and proposed_action != self.last_direction)
        required_threshold = (
            self.config.get("REVERSE_DELTA_THRESHOLD_PCT", 0.55)
            if is_reversal
            else self.config["MIN_DELTA_THRESHOLD_PCT"]
        )

        # Yön kilidi aktifken ters yönde küçük salınımları yoksay (barkod / ping-pong engeli)
        if is_reversal and current_time < self.direction_lock_until:
            shock_pct = self.config.get("SHOCK_OVERRIDE_PCT", 1.25)
            if equiv_raw_delta < shock_pct:
                rem_min = max(0.1, (self.direction_lock_until - current_time) / 60.0)
                logger.info(
                    f"[YÖN KİLİDİ / ANTI-BARKOD] {self.last_direction} -> {proposed_action} bekletiliyor "
                    f"(Kalan: {rem_min:.1f} dk | Fark={equiv_raw_delta:.3f}% < Şok %{shock_pct} | Sonraki: {next_span/60:.1f} dk)"
                )
                return "HOLD", None

        if equiv_raw_delta < required_threshold:
            logger.info(
                f"[PASIF] Kontrol ({'Ters Yön' if is_reversal else 'Aynı Yön'}): Sepet={cum_basket_pct:+.3f}% | "
                f"Hedef={target_cum_impact:+.3f}% | Uygulanan={self.cumulative_executed_pct:+.3f}% | "
                f"Fark={equiv_raw_delta:.3f}% (<%{required_threshold}) | Sonraki: {next_span/60:.1f} dk"
            )
            return "HOLD", None

        # Kontrollü küçük jitter (±%12) + tavan koruması
        jitter = random.uniform(self.config["JITTER_MIN"], self.config["JITTER_MAX"])
        capped_impact = min(abs(needed_impact) * jitter, self.config["MAX_IMPACT_CAP_PCT"])
        signed_impact = capped_impact if needed_impact > 0 else -capped_impact

        # AMM Fiyat Etkisi Formülü: Delta_wBCT = (Impact% / 100) / 2 * Pool_wBCT_Reserve
        total_wbct = round((capped_impact / 100.0) / 2.0 * self.config["POOL_WBCT_RESERVE"], 2)
        total_usd = round(total_wbct * self.config["WBCT_UNIT_PRICE_USD"], 4)

        # Güvenlik: Tek pencere üst harcama sınırı
        max_usd = self.config["MAX_SINGLE_TRADE_USD"]
        if total_usd > max_usd:
            scale = max_usd / total_usd
            total_usd = round(max_usd, 4)
            total_wbct = round(total_wbct * scale, 2)
            signed_impact = signed_impact * scale

        if total_wbct < self.config["MIN_SLICE_WBCT"] or total_usd < self.config["MIN_SLICE_USD"]:
            return "HOLD", None

        action = "BUY" if signed_impact > 0 else "SELL"
        n_slices = self._choose_slice_count(equiv_raw_delta, total_wbct, total_usd)
        weights = self._random_weights(n_slices)
        # Her ağırlıklı parçanın gerçekte MIN_SLICE_WBCT ve MIN_SLICE_USD üstünde kalmasını garanti et
        while n_slices > 1 and any(
            round(total_wbct * w, 2) < self.config["MIN_SLICE_WBCT"]
            or round(total_usd * w, 4) < self.config["MIN_SLICE_USD"]
            for w in weights
        ):
            # Eşit bölme geçiyorsa eşit ağırlığa dön, geçmiyorsa parça sayısını 1 azalt
            eq_w = [1.0 / n_slices] * n_slices
            if all(
                round(total_wbct * w, 2) >= self.config["MIN_SLICE_WBCT"]
                and round(total_usd * w, 4) >= self.config["MIN_SLICE_USD"]
                for w in eq_w
            ):
                weights = eq_w
                break
            n_slices -= 1
            weights = self._random_weights(n_slices)

        # Pencere içine yayılmış rastgele yürütme zamanları (15s .. next_span-20s)
        window_span = max(90, min(int(next_span) - 15, self.config["WINDOW_SECONDS"]))
        slot_width = window_span / n_slices
        wallet_order = list(range(self.wallet_count))
        random.shuffle(wallet_order)

        self.pending_slices = []
        for i in range(n_slices):
            w = weights[i]
            s_wbct = round(total_wbct * w, 2)
            s_usd = round(total_usd * w, 4)
            s_impact = signed_impact * w
            low_delay = 10.0 + i * slot_width
            high_delay = min(float(window_span), (i + 1) * slot_width - 5.0)
            delay = random.uniform(low_delay, max(low_delay + 5.0, high_delay))
            self.pending_slices.append({
                "action": action,
                "wbct_amount": s_wbct,
                "usd_amount": s_usd,
                "signed_impact": s_impact,
                "preferred_wallet_idx": wallet_order[i % len(wallet_order)],
                "execute_at": current_time + delay,
                "delay": delay,
                "slice_no": i + 1,
                "slice_total": n_slices,
            })

        self.pending_slices.sort(key=lambda s: s["execute_at"])
        delays_str = ", ".join(f"#{s['slice_no']}:{s['delay']:.0f}s(${s['usd_amount']:.4f})" for s in self.pending_slices)
        logger.info(
            f"[PLANLANDI] Sepet={cum_basket_pct:+.2f}% (Beta {self.config['BETA_MULTIPLIER']}x) -> "
            f"{action} {total_wbct:.2f} wBCT (${total_usd:.4f}) | {n_slices} parça: [{delays_str}]"
        )
        return "PENDING_WAIT", None

    def commit_slice(self, slice_info: Dict[str, Any]):
        self.cumulative_executed_pct += float(slice_info["signed_impact"])
        action = str(slice_info.get("action") or "").upper()
        if action in ("BUY", "SELL"):
            now = time.time()
            lock_min = int(self.config.get("DIRECTION_LOCK_MIN_SECONDS", 1200))
            lock_max = int(self.config.get("DIRECTION_LOCK_MAX_SECONDS", 2400))
            if self.last_direction != action or now >= self.direction_lock_until:
                self.direction_lock_until = now + random.uniform(lock_min, max(lock_min + 60, lock_max))
            self.last_direction = action
        self.save_state()


class LiveOnChainExecutor:
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        if not HAS_WEB3:
            raise RuntimeError("web3 / eth_account / eth_abi paketleri kurulu değil.")

        self.w3 = Web3(
            Web3.HTTPProvider(
                self.config["RPC_URL"],
                request_kwargs={"headers": {"User-Agent": "Mozilla/5.0"}, "timeout": 15},
            )
        )

        raw_wallets = [
            ("Bot Alpha", os.getenv("BOT_KEY_1", "").strip(), os.getenv("BOT_ADDRESS_1", "").strip()),
            ("Bot Beta", os.getenv("BOT_KEY_2", "").strip(), os.getenv("BOT_ADDRESS_2", "").strip()),
            ("Bot Gamma", os.getenv("BOT_KEY_3", "").strip(), os.getenv("BOT_ADDRESS_3", "").strip()),
        ]
        self.wallets: List[Tuple[str, str, str]] = []
        for name, key, addr_hint in raw_wallets:
            if key:
                derived = Account.from_key(key).address
                if addr_hint and derived.lower() != addr_hint.lower():
                    logger.warning(f"[UYARI] {name} için BOT_ADDRESS ile private key türetimi uyuşmuyor; türetilen adres kullanılıyor.")
                self.wallets.append((name, key, derived))
            elif addr_hint:
                # Sadece bakiye okuma modu için salt-okunur adres
                self.wallets.append((name, "", _checksum(addr_hint)))

        self.last_wallet_idx = -1
        self.daily_tx_day = time.strftime("%Y-%m-%d", time.gmtime())
        self.daily_tx_count = 0

        self.pool_key = (
            self.config["USDC_ADDRESS"],
            self.config["WBCT_ADDRESS"],
            9000,
            90,
            _checksum("0x0000000000000000000000000000000000000000"),
        )
        self.usdc_contract = self.w3.eth.contract(address=self.config["USDC_ADDRESS"], abi=ERC20_BALANCE_ABI)
        self.wbct_contract = self.w3.eth.contract(address=self.config["WBCT_ADDRESS"], abi=ERC20_BALANCE_ABI)
        self.permit2_contract = self.w3.eth.contract(address=self.config["PERMIT2_ADDRESS"], abi=PERMIT2_ALLOWANCE_ABI)
        self.state_view_contract = self.w3.eth.contract(address=self.config["V4_STATE_VIEW"], abi=V4_STATE_VIEW_ABI)
        self._cached_pool_price: Optional[float] = None
        self._cached_pool_price_at: float = 0.0

    def get_live_pool_wbct_price_usd(self, max_age_seconds: float = 45.0, fail_closed: bool = True) -> Optional[float]:
        """v2.34.0: Queries live Uniswap V4 StateView.getSlot0(poolId); fails closed (returns None) on RPC/zero-price errors."""
        now = time.time()
        if self._cached_pool_price is not None and (now - self._cached_pool_price_at) < max_age_seconds:
            return self._cached_pool_price
        try:
            pool_id_hex = str(self.config.get("POOL_ID") or "").strip()
            pool_id_bytes = bytes.fromhex(pool_id_hex[2:] if pool_id_hex.startswith("0x") else pool_id_hex)
            slot0 = self.state_view_contract.functions.getSlot0(pool_id_bytes).call()
            sqrt_price_x96 = int(slot0[0])
            if sqrt_price_x96 <= 0:
                logger.warning("[V4 SLOT0 FAIL-CLOSED] Zero sqrtPriceX96 returned; aborting swap pricing.")
                return None if fail_closed else float(self.config["WBCT_UNIT_PRICE_USD"])
            live_price = compute_wbct_price_from_sqrt_price_x96(sqrt_price_x96)
            if live_price is not None and live_price > 0:
                self._cached_pool_price = live_price
                self._cached_pool_price_at = now
                return live_price
        except Exception as e:
            logger.warning(f"[V4 SLOT0 FAIL-CLOSED] Canlı havuz fiyatı okunamadı ({type(e).__name__}); işlem iptal ediliyor.")
        return None if fail_closed else float(self.config["WBCT_UNIT_PRICE_USD"])

    def check_permit2_allowance(self, owner: str, token_addr: str, required_raw_amount: int) -> Tuple[bool, str]:
        """v2.27.1: Verifies both ERC-20 -> Permit2 allowance and Permit2 -> Universal Router allowance & expiration."""
        try:
            tok_contract = self.usdc_contract if token_addr.lower() == self.config["USDC_ADDRESS"].lower() else self.wbct_contract
            erc20_allow = int(tok_contract.functions.allowance(owner, self.config["PERMIT2_ADDRESS"]).call())
            if erc20_allow < int(required_raw_amount):
                return False, f"ERC-20 -> Permit2 allowance yetersiz ({erc20_allow} < {required_raw_amount})"
            amount, expiration, _nonce = self.permit2_contract.functions.allowance(
                owner, token_addr, self.config["UNIVERSAL_ROUTER"]
            ).call()
            now_s = int(time.time())
            if int(amount) < int(required_raw_amount):
                return False, f"Permit2 allowance yetersiz ({amount} < {required_raw_amount})"
            if int(expiration) <= now_s + 60:
                return False, f"Permit2 izni süresi dolmuş/dolmak üzere (exp={expiration})"
            return True, "OK"
        except Exception as e:
            return False, f"Permit2 kontrol hatası: {type(e).__name__}"

    def get_wallet_balances(self) -> List[Dict[str, Any]]:
        eth_usd = PriceFeed.get_eth_price() or 0.0
        wbct_usd = self.config["WBCT_UNIT_PRICE_USD"]
        rows: List[Dict[str, Any]] = []
        for name, _key, address in self.wallets:
            eth_bal = float(self.w3.from_wei(self.w3.eth.get_balance(address), "ether"))
            usdc_bal = self.usdc_contract.functions.balanceOf(address).call() / 1e6
            wbct_bal = self.wbct_contract.functions.balanceOf(address).call() / 1e18
            rows.append({
                "name": name,
                "address": address,
                "eth": eth_bal,
                "eth_usd": eth_bal * eth_usd,
                "usdc": usdc_bal,
                "wbct": wbct_bal,
                "wbct_usd": wbct_bal * wbct_usd,
                "eth_price": eth_usd,
            })
        return rows

    def check_wallet_liquidity(self, address: str, action: str, req_wbct: float, req_usd: float, live_price_usd: Optional[float] = None) -> Tuple[bool, str]:
        try:
            eth_bal = float(self.w3.from_wei(self.w3.eth.get_balance(address), "ether"))
            if eth_bal < self.config["MIN_WALLET_ETH_GAS"]:
                return False, f"Yetersiz Gas: {eth_bal:.6f} ETH (Min: {self.config['MIN_WALLET_ETH_GAS']:.6f} ETH)"

            live_price = live_price_usd if (live_price_usd is not None and live_price_usd > 0) else self.get_live_pool_wbct_price_usd()
            if action == "BUY":
                usdc_bal = self.usdc_contract.functions.balanceOf(address).call() / 1e6
                exact_req_usd = max(0.001, (req_wbct * live_price))
                if usdc_bal < exact_req_usd:
                    return False, f"Yetersiz USDC: ${usdc_bal:.4f} (Gereken: ${exact_req_usd:.4f})"
                p2_ok, p2_msg = self.check_permit2_allowance(address, self.config["USDC_ADDRESS"], int(exact_req_usd * 1e6))
                if not p2_ok:
                    return False, p2_msg
            elif action == "SELL":
                wbct_bal = self.wbct_contract.functions.balanceOf(address).call() / 1e18
                if wbct_bal < req_wbct:
                    return False, f"Yetersiz wBCT: {wbct_bal:.2f} wBCT (Gereken: {req_wbct:.2f} wBCT)"
                p2_ok, p2_msg = self.check_permit2_allowance(address, self.config["WBCT_ADDRESS"], int(req_wbct * 1e18))
                if not p2_ok:
                    return False, p2_msg

            return True, "OK"
        except Exception as e:
            return False, f"Bakiye kontrol hatası: {type(e).__name__}"

    def build_v4_swap_calldata(self, action: str, wbct_amount: float, recipient: str, live_price_usd: Optional[float] = None) -> bytes:
        from decimal import Decimal
        deadline = int(time.time()) + 120
        slippage_bps = max(10, min(int(self.config.get("MAX_SLIPPAGE_BPS", 300)), 1500))
        slippage_factor = Decimal(10000 - slippage_bps) / Decimal(10000)
        wbct_dec = Decimal(str(wbct_amount))
        unit_price_val = live_price_usd if (live_price_usd is not None and live_price_usd > 0) else self.get_live_pool_wbct_price_usd()
        unit_price_dec = Decimal(str(unit_price_val))

        pool_fee_factor = Decimal("0.991")  # Deduct 0.90% LP pool fee before slippage floor
        if action == "BUY":
            usd_dec = wbct_dec * unit_price_dec
            amount_in = max(1000, int((usd_dec * Decimal(10**6)).to_integral_value()))
            expected_wbct_out = ((Decimal(amount_in) / Decimal(10**6)) / unit_price_dec) * pool_fee_factor
            min_wbct_out = max(1, int((expected_wbct_out * slippage_factor * Decimal(10**18)).to_integral_value()))
            param0 = encode(["address", "uint256", "bool"], [self.config["USDC_ADDRESS"], amount_in, True])
            exact_input_params = (self.pool_key, True, amount_in, min_wbct_out, 0, b"")
            param1 = encode(["((address,address,uint24,int24,address),bool,uint128,uint128,uint256,bytes)"], [exact_input_params])
            # ActionConstants.OPEN_DELTA (0) sweeps full settled output; slippage is enforced by amountOutMinimum in param1
            param2 = encode(["address", "address", "uint256"], [self.config["WBCT_ADDRESS"], recipient, 0])
        else:
            amount_in = max(1, int((wbct_dec * Decimal(10**18)).to_integral_value()))
            expected_usdc_out = (wbct_dec * unit_price_dec) * pool_fee_factor
            min_usdc_out = max(1, int((expected_usdc_out * slippage_factor * Decimal(10**6)).to_integral_value()))
            param0 = encode(["address", "uint256", "bool"], [self.config["WBCT_ADDRESS"], amount_in, True])
            exact_input_params = (self.pool_key, False, amount_in, min_usdc_out, 0, b"")
            param1 = encode(["((address,address,uint24,int24,address),bool,uint128,uint128,uint256,bytes)"], [exact_input_params])
            # ActionConstants.OPEN_DELTA (0) sweeps full settled output; slippage is enforced by amountOutMinimum in param1
            param2 = encode(["address", "address", "uint256"], [self.config["USDC_ADDRESS"], recipient, 0])

        actions = bytes.fromhex("0b060e")
        v4_swap_input = encode(["bytes", "bytes[]"], [actions, [param0, param1, param2]])
        commands = bytes.fromhex("10")
        exec_selector = bytes.fromhex("3593564c")
        exec_args = encode(["bytes", "bytes[]", "uint256"], [commands, [v4_swap_input], deadline])
        return exec_selector + exec_args

    def execute_live_order(self, slice_info: Dict[str, Any]) -> bool:
        action = slice_info["action"]
        wbct_amount = float(slice_info["wbct_amount"])
        usd_amount = float(slice_info["usd_amount"])
        preferred_idx = int(slice_info.get("preferred_wallet_idx", -1))

        # Güvenlik 1: Günlük işlem devre kesici
        today = time.strftime("%Y-%m-%d", time.gmtime())
        if today != self.daily_tx_day:
            self.daily_tx_day = today
            self.daily_tx_count = 0
        if self.daily_tx_count >= self.config["MAX_DAILY_TXS"]:
            logger.warning(f"[DEVRE KESİCİ] Günlük maksimum işlem limitine ({self.config['MAX_DAILY_TXS']}) ulaşıldı.")
            return False

        # Güvenlik 2: Tek işlem USD tavanı (canlı havuz fiyatıyla doğrulanır — statik fiyat bypass & fail-closed)
        live_price = self.get_live_pool_wbct_price_usd()
        if live_price is None or live_price <= 0:
            logger.warning("[FAIL-CLOSED] Canlı havuz fiyatı alınamadı; swap döngüsü güvenli şekilde atlandı.")
            return False
        actual_usd = round(wbct_amount * live_price, 6)
        if usd_amount <= 0 or actual_usd <= 0 or actual_usd > self.config["MAX_SINGLE_TRADE_USD"]:
            logger.error(
                f"[GÜVENLİK ENGELİ] Canlı işlem tutarı sınır dışı: ${actual_usd:.4f} "
                f"(Plan: ${usd_amount:.4f} | Tavan: ${self.config['MAX_SINGLE_TRADE_USD']})"
            )
            return False

        signable = [(i, w) for i, w in enumerate(self.wallets) if w[1]]
        if not signable:
            logger.error("İmzalanabilir cüzdan anahtarı bulunamadı!")
            return False

        # Önce tercih edilen cüzdan, sonra diğerleri
        candidates: List[int] = []
        if 0 <= preferred_idx < len(self.wallets) and self.wallets[preferred_idx][1]:
            candidates.append(preferred_idx)
        others = [i for i, _ in signable if i not in candidates and i != self.last_wallet_idx]
        random.shuffle(others)
        candidates.extend(others)
        if self.last_wallet_idx >= 0 and self.last_wallet_idx not in candidates and self.wallets[self.last_wallet_idx][1]:
            candidates.append(self.last_wallet_idx)

        # Güvenlik 3: DRY_RUN gerçek koruması
        if self.config["DRY_RUN"]:
            idx = candidates[0]
            name, _k, addr = self.wallets[idx]
            logger.info(
                f"[DRY-RUN] >>> {name} ({addr[:6]}...{addr[-4:]}) | "
                f"Parça {slice_info['slice_no']}/{slice_info['slice_total']} | "
                f"{action} {wbct_amount:.2f} wBCT (${usd_amount:.4f})"
            )
            self.last_wallet_idx = idx
            self.daily_tx_count += 1
            return True

        # Güvenlik 4: Base Gas tavan koruması
        try:
            gas_price = self.w3.eth.gas_price
            gas_gwei = float(self.w3.from_wei(gas_price, "gwei"))
            if gas_gwei > self.config["MAX_GAS_GWEI"]:
                logger.warning(f"[GAS TAVANI] Base gas yüksek ({gas_gwei:.4f} gwei > {self.config['MAX_GAS_GWEI']} gwei); parça atlandı.")
                return False
        except Exception as e:
            logger.error(f"[RPC HATASI] Gas okunamadı: {type(e).__name__}")
            return False

        selected_idx = None
        for cand_idx in candidates:
            name, _key, address = self.wallets[cand_idx]
            has_funds, reason = self.check_wallet_liquidity(address, action, wbct_amount, actual_usd, live_price_usd=live_price)
            if has_funds:
                selected_idx = cand_idx
                break
            logger.warning(f"[BAKİYE YETERSİZ - YEDEK CÜZDANA GEÇİLİYOR] {name} ({address[:6]}...{address[-4:]}): {reason}")

        if selected_idx is None:
            logger.error(f"[TÜM CÜZDANLAR YETERSİZ] {action} ({wbct_amount:.2f} wBCT / ${actual_usd:.4f}) yürütülemedi!")
            return False

        self.last_wallet_idx = selected_idx
        name, key, address = self.wallets[selected_idx]
        account = Account.from_key(key)

        try:
            if live_price is None or live_price <= 0:
                logger.warning("[FAIL-CLOSED] Canlı havuz fiyatı yok; swap iptal edildi.")
                return False
            # Avoid queuing behind stuck pending nonces on the selected wallet
            confirmed_nonce = self.w3.eth.get_transaction_count(address, "latest")
            pending_nonce = self.w3.eth.get_transaction_count(address, "pending")
            if pending_nonce > confirmed_nonce:
                logger.warning(f"[STUCK NONCE GUARD] {name} has {pending_nonce - confirmed_nonce} pending tx(s); skipping cycle.")
                return False
            calldata = self.build_v4_swap_calldata(action, wbct_amount, address, live_price_usd=live_price)
            nonce = confirmed_nonce
            max_fee = int(gas_price * 1.5)
            priority_fee = min(max_fee, max(1_000_000, int(gas_price * 0.1)))
            tx = {
                "from": address,
                "to": self.config["UNIVERSAL_ROUTER"],
                "data": calldata,
                "nonce": nonce,
                "gas": 260000,
                "maxFeePerGas": max_fee,
                "maxPriorityFeePerGas": priority_fee,
                "chainId": self.config["CHAIN_ID"],
            }
            # Pre-flight simulation prevents broadcasting reverting swaps & burning ETH gas
            try:
                est_gas = self.w3.eth.estimate_gas({
                    "from": address,
                    "to": self.config["UNIVERSAL_ROUTER"],
                    "data": calldata,
                })
                tx["gas"] = min(400000, max(120000, int(est_gas * 1.25)))
            except Exception as sim_err:
                logger.warning(f"[PRE-FLIGHT REVERT] {name} swap simulation failed; skipping broadcast: {str(sim_err)[:140]}")
                return False
            signed = account.sign_transaction(tx)
            tx_hash = self.w3.eth.send_raw_transaction(signed.raw_transaction)
            raw_hex = tx_hash.hex()
            tx_hex = raw_hex if raw_hex.startswith("0x") else f"0x{raw_hex}"
            logger.info(
                f"[ON-CHAIN SWAP SENT] >>> {name} ({address[:6]}...{address[-4:]}) | "
                f"Parça {slice_info['slice_no']}/{slice_info['slice_total']} | "
                f"{action} ({wbct_amount:.2f} wBCT / ${usd_amount:.4f}) | Tx: {tx_hex}"
            )
            # Wait timeout >= swap deadline (120s) + 15s buffer so mined swaps are never misclassified as timed out
            rc = self.w3.eth.wait_for_transaction_receipt(tx_hash, timeout=135)
            if rc.get("status") == 1:
                self.daily_tx_count += 1
                logger.info(
                    f"[AMM POOL SWAP SUCCESS] Block: {rc['blockNumber']} | Gas: {rc['gasUsed']} | Tx: {tx_hex}"
                )
                return True
            logger.error(f"[AMM POOL SWAP REVERTED] Tx status 0: {tx_hex}")
            return False
        except Exception as e:
            # Private key ve RPC URL/API key asla loglanmaz
            safe_err = re.sub(r"https?://[^\s'\"]+", "[RPC_URL_REDACTED]", str(e))
            safe_err = re.sub(r"\b0?[xX]?[0-9a-fA-F]{64}\b", "[HEX64_REDACTED]", safe_err)
            logger.error(f"[ON-CHAIN ERROR] {name} işlem hatası: {type(e).__name__}: {safe_err[:160]}")
            return False


def _rpc_call(rpc_url: str, method: str, params: list) -> Any:
    payload = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode("utf-8")
    req = urllib.request.Request(
        rpc_url,
        data=payload,
        headers={"Content-Type": "application/json", "User-Agent": "Mozilla/5.0"},
    )
    with urllib.request.urlopen(req, timeout=12) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    if "error" in data:
        raise RuntimeError(data["error"])
    return data.get("result")


def _get_erc20_balance_rpc(rpc_url: str, token_addr: str, wallet_addr: str, decimals: int) -> float:
    padded = wallet_addr.lower().replace("0x", "").rjust(64, "0")
    call_data = "0x70a08231" + padded  # balanceOf(address)
    res = _rpc_call(rpc_url, "eth_call", [{"to": token_addr, "data": call_data}, "latest"])
    return int(res, 16) / (10 ** decimals) if res and res != "0x" else 0.0


def print_wallet_balances():
    rpc_url = CONFIG["RPC_URL"]
    raw_entries = [
        ("Bot Alpha", os.getenv("BOT_KEY_1", "").strip(), os.getenv("BOT_ADDRESS_1", "").strip()),
        ("Bot Beta", os.getenv("BOT_KEY_2", "").strip(), os.getenv("BOT_ADDRESS_2", "").strip()),
        ("Bot Gamma", os.getenv("BOT_KEY_3", "").strip(), os.getenv("BOT_ADDRESS_3", "").strip()),
    ]
    wallets: List[Tuple[str, str]] = []
    for name, key, addr_hint in raw_entries:
        addr = addr_hint
        if key and HAS_WEB3 and Account is not None:
            addr = Account.from_key(key).address
        if addr:
            wallets.append((name, addr))

    if not wallets:
        print("Hiç bot cüzdanı yapılandırılmamış (.env içinde BOT_ADDRESS_1..3 veya BOT_KEY_1..3 yok).")
        return

    eth_price = PriceFeed.get_eth_price() or 0.0
    print("\n" + "=" * 96)
    print(f"  LOCKTRACE wBCT BOT CÜZDAN BAKİYELERİ (Base Mainnet | ETH = ${eth_price:,.2f})")
    print("=" * 96)
    tot_eth = tot_eth_usd = tot_usdc = tot_wbct = 0.0
    for name, addr in wallets:
        eth_hex = _rpc_call(rpc_url, "eth_getBalance", [addr, "latest"])
        eth_bal = int(eth_hex, 16) / 1e18 if eth_hex else 0.0
        eth_usd = eth_bal * eth_price
        usdc_bal = _get_erc20_balance_rpc(rpc_url, CONFIG["USDC_ADDRESS"], addr, 6)
        wbct_bal = _get_erc20_balance_rpc(rpc_url, CONFIG["WBCT_ADDRESS"], addr, 18)

        tot_eth += eth_bal
        tot_eth_usd += eth_usd
        tot_usdc += usdc_bal
        tot_wbct += wbct_bal
        est_swaps = int(eth_usd / 0.002) if eth_usd > 0 else 0
        print(
            f"  {name:<10} | {addr} | "
            f"ETH: {eth_bal:.6f} (${eth_usd:.2f}, ~{est_swaps} swap) | "
            f"USDC: ${usdc_bal:.4f} | wBCT: {wbct_bal:.2f}"
        )
    print("-" * 96)
    est_days = round((tot_eth_usd / 0.002) / 160.0, 1) if tot_eth_usd > 0 else 0.0
    print(
        f"  {'TOPLAM':<10} | {'3 Cüzdan':<42} | "
        f"ETH: {tot_eth:.6f} (${tot_eth_usd:.2f}, ~{est_days} gün) | "
        f"USDC: ${tot_usdc:.4f} | wBCT: {tot_wbct:.2f}"
    )
    print("=" * 96 + "\n")


def run_live_loop():
    logger.info("=" * 72)
    logger.info("  LockTrace wBCT Market Maker v2.0 (BTC+ETH+XRP Sepet + Dinamik 1-3 Bölme)")
    logger.info(f"  Mod: {'DRY-RUN (Simülasyon)' if CONFIG['DRY_RUN'] else 'CANLI (Base Mainnet)'} | Beta: {CONFIG['BETA_MULTIPLIER']}x | Max Gas: {CONFIG['MAX_GAS_GWEI']} gwei")
    logger.info("=" * 72)

    executor = LiveOnChainExecutor(CONFIG)
    engine = BasketImpactEngine(CONFIG, wallet_count=len(executor.wallets))
    logger.info(f"Aktif bot cüzdanı: {len(executor.wallets)}")

    try:
        while True:
            try:
                now = time.time()
                prices = PriceFeed.get_basket_prices(CONFIG["BASKET_SYMBOLS"])
                if prices is not None:
                    status, slice_info = engine.evaluate_market(prices, now)
                    if status == "EXECUTE_SLICE" and slice_info is not None:
                        ok = executor.execute_live_order(slice_info)
                        if ok:
                            engine.commit_slice(slice_info)
            except Exception as loop_err:
                logger.error(f"Canlı döngü hatası (devam ediliyor): {type(loop_err).__name__}: {loop_err}")
            sleep_time = CONFIG["POLL_INTERVAL_SECONDS"] + random.uniform(-1.0, 2.0)
            time.sleep(max(3.0, sleep_time))
    except KeyboardInterrupt:
        logger.info("Bot durduruldu.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="LockTrace wBCT Market Maker v2.0")
    parser.add_argument("--balances", action="store_true", help="Bot cüzdanlarının Base Mainnet bakiyelerini listele")
    args = parser.parse_args()
    if args.balances:
        print_wallet_balances()
    else:
        run_live_loop()
