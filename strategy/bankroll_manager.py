"""
Kelly Criterion & Autonomous Dynamic Bankroll Manager (with Adaptive Calibrations)
"""
import math
from typing import Dict, Any, List
import config

class BankrollManager:
    def __init__(self):
        pass

    def determine_effective_risk_mode(self, bankroll_state: Dict[str, Any], recent_drawdown: float = 0.0) -> str:
        """
        Autonomous risk profile determination based on experience & portfolio health:
        - If Drawdown > 12% -> Shift to 'conservative' (capital preservation mode)
        - If Bankroll up > 15% and Drawdown < 4% -> Shift to 'aggressive' (growth acceleration)
        - Otherwise -> 'balanced' (quarter Kelly optimum)
        """
        if config.DEFAULT_RISK_MODE != "auto":
            return config.DEFAULT_RISK_MODE

        dd = bankroll_state.get("drawdown_percentage", recent_drawdown)
        roi = bankroll_state.get("roi_percentage", 0.0)

        if dd > 12.0:
            return "conservative"
        elif roi > 15.0 and dd < 4.0:
            return "aggressive"
        else:
            return "balanced"

    def calculate_stake(
        self,
        bankroll_state: Dict[str, Any],
        model_prob: float,
        odds: float,
        ev_percent: float,
        risk_mode: str = "auto",
        league: str = "Global",
        market: str = "1X2"
    ) -> Dict[str, Any]:
        """
        Computes the mathematically optimal stake using the Fractional Kelly Criterion + Adaptive Feedback:
        f* = ((b * p - q) / b) * AdaptiveMultiplier
        """
        free_capital = bankroll_state.get("free_capital_huf", config.STARTING_BANKROLL)
        total_bankroll = bankroll_state.get("bankroll_huf", config.STARTING_BANKROLL)
        
        if free_capital <= 1000.0 or odds <= 1.0 or model_prob <= 0.0:
            return {"stake_huf": 0.0, "kelly_fraction": 0.0, "effective_mode": "conservative"}

        effective_mode = self.determine_effective_risk_mode(bankroll_state) if risk_mode == "auto" else risk_mode
        kelly_fraction_multiplier = config.KELLY_FRACTION_MAP.get(effective_mode, 0.25)
        max_stake_percent = config.MAX_STAKE_PERCENT_MAP.get(effective_mode, 0.04)

        b = odds - 1.0
        p = model_prob
        q = 1.0 - p

        raw_kelly = (b * p - q) / b

        if raw_kelly <= 0:
            return {"stake_huf": 0.0, "kelly_fraction": 0.0, "effective_mode": effective_mode}

        # Apply fractional Kelly
        fractional_kelly = raw_kelly * kelly_fraction_multiplier

        # Cap by maximum allowed single-bet percentage
        final_stake_fraction = min(fractional_kelly, max_stake_percent)
        
        # Calculate raw HUF stake based on total bankroll
        calculated_huf = total_bankroll * final_stake_fraction
        
        # Apply adaptive feedback calibration from past wins/losses
        from auditor.adaptive_learning import adaptive_learner
        calib_mult = adaptive_learner.get_market_multiplier(league, market)
        calculated_huf = calculated_huf * calib_mult

        # Ensure it does not exceed available free capital
        stake_huf = min(calculated_huf, free_capital * 0.90)

        # Round to reasonable HUF (minimum 500 HUF, rounded to nearest 100 HUF)
        if stake_huf < 500.0:
            if ev_percent > 8.0 and free_capital >= 500.0:
                stake_huf = 500.0
            else:
                stake_huf = 0.0
        else:
            stake_huf = round(stake_huf / 100.0) * 100.0

        return {
            "stake_huf": float(stake_huf),
            "raw_kelly_pct": round(raw_kelly * 100.0, 2),
            "fractional_kelly_pct": round(final_stake_fraction * 100.0, 2),
            "effective_mode": effective_mode,
            "calibration_multiplier": calib_mult
        }

bankroll_manager = BankrollManager()
