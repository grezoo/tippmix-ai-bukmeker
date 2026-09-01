"""
Auditor Performance Metrics & Probabilistic Calibration
"""
import numpy as np
from typing import Dict, Any, List
from database.db import db
import config

class PerformanceAuditor:
    def __init__(self):
        pass

    def compute_full_audit(self) -> Dict[str, Any]:
        """
        Calculates all financial, risk, and quantitative audit metrics.
        """
        all_bets = db.get_all_bets(limit=1000)
        settled_bets = [b for b in all_bets if b["status"] in ("WON", "LOST", "VOID")]
        
        bankroll_summary = db.get_current_bankroll_summary()
        current_bankroll = bankroll_summary.get("bankroll_huf", config.STARTING_BANKROLL)
        free_capital = bankroll_summary.get("free_capital_huf", config.STARTING_BANKROLL)
        locked_capital = bankroll_summary.get("locked_capital_huf", 0.0)

        total_settled_count = len(settled_bets)
        won_bets = [b for b in settled_bets if b["status"] == "WON"]
        lost_bets = [b for b in settled_bets if b["status"] == "LOST"]

        total_staked_huf = sum(b["stake_huf"] for b in settled_bets)
        total_pnl_huf = sum(b["profit_loss_huf"] for b in settled_bets)
        
        # Win Rate
        win_rate = (len(won_bets) / total_settled_count * 100.0) if total_settled_count > 0 else 0.0
        
        # ROI % on starting capital
        roi_percentage = ((current_bankroll - config.STARTING_BANKROLL) / config.STARTING_BANKROLL) * 100.0
        
        # Yield % on total turnover/staked volume
        yield_percentage = (total_pnl_huf / total_staked_huf * 100.0) if total_staked_huf > 0 else 0.0

        # Max Drawdown from Bankroll History based on Total Net Worth
        history = db.get_bankroll_history(limit=500)
        max_drawdown = 0.0
        if history:
            balances = [h.get("total_net_worth_huf", config.STARTING_BANKROLL + float(h.get("total_pnl_huf", 0.0))) for h in history]
            peak = balances[0]
            for b in balances:
                if b > peak:
                    peak = b
                dd = ((peak - b) / peak) * 100.0 if peak > 0 else 0.0
                if dd > max_drawdown:
                    max_drawdown = dd

        # Brier Score (Probabilistic Calibration: lower is better, 0.0 is perfect)
        brier_score = 0.0
        if total_settled_count > 0:
            brier_sum = 0.0
            for b in settled_bets:
                forecast_p = b["model_probability"]
                actual_o = 1.0 if b["status"] == "WON" else 0.0
                brier_sum += (forecast_p - actual_o) ** 2
            brier_score = round(brier_sum / total_settled_count, 4)

        # Sharpe & Sortino Ratio estimation
        sharpe_ratio = 0.0
        sortino_ratio = 0.0
        if len(settled_bets) >= 3:
            returns = [b["profit_loss_huf"] / b["stake_huf"] for b in settled_bets if b["stake_huf"] > 0]
            avg_ret = float(np.mean(returns))
            std_ret = float(np.std(returns))
            if std_ret > 0:
                sharpe_ratio = round((avg_ret / std_ret) * np.sqrt(len(returns)), 2)

            downside_returns = [r for r in returns if r < 0]
            if downside_returns:
                down_std = float(np.std(downside_returns))
                if down_std > 0:
                    sortino_ratio = round((avg_ret / down_std) * np.sqrt(len(returns)), 2)

        vault_profit_huf = bankroll_summary.get("vault_profit_huf", 0.0)
        total_net_worth_huf = bankroll_summary.get("total_net_worth_huf", current_bankroll + vault_profit_huf)
        roi_percentage = ((total_net_worth_huf - config.STARTING_BANKROLL) / config.STARTING_BANKROLL) * 100.0

        return {
            "starting_bankroll_huf": config.STARTING_BANKROLL,
            "current_bankroll_huf": current_bankroll,
            "active_bankroll_huf": current_bankroll,
            "vault_profit_huf": vault_profit_huf,
            "total_net_worth_huf": total_net_worth_huf,
            "free_capital_huf": free_capital,
            "locked_capital_huf": locked_capital,
            "total_pnl_huf": total_pnl_huf,
            "roi_percentage": round(roi_percentage, 2),
            "yield_percentage": round(yield_percentage, 2),
            "total_bets_count": len(all_bets),
            "settled_bets_count": total_settled_count,
            "won_count": len(won_bets),
            "lost_count": len(lost_bets),
            "win_rate_percentage": round(win_rate, 2),
            "max_drawdown_percentage": round(max_drawdown, 2),
            "brier_score": brier_score,
            "sharpe_ratio": sharpe_ratio,
            "sortino_ratio": sortino_ratio,
            "currency": config.CURRENCY
        }

performance_auditor = PerformanceAuditor()
