from __future__ import annotations

from dataclasses import dataclass

from foodleague_bot.config import GameConfig

TIERS = ["Iron", "Bronze", "Silver", "Gold", "Platinum", "Emerald", "Diamond"]
DIVISIONS = ["IV", "III", "II", "I"]


@dataclass(frozen=True)
class RankResult:
    rank_name: str
    division_lp: int
    total_lp: int

    @property
    def display(self) -> str:
        return f"{self.rank_name} {self.division_lp} LP"


class RankService:
    def __init__(self, config: GameConfig):
        self.config = config

    def rank_for_lp(self, total_lp: int) -> RankResult:
        total_lp = max(0, total_lp)
        apex = sorted(self.config.apex_rank_thresholds.items(), key=lambda item: item[1])
        chosen_apex: tuple[str, int] | None = None
        for name, threshold in apex:
            if total_lp >= threshold:
                chosen_apex = (name, threshold)
        if chosen_apex:
            name, threshold = chosen_apex
            return RankResult(name, total_lp - threshold, total_lp)

        division_index = total_lp // self.config.numbered_division_lp
        max_division_index = (len(TIERS) * len(DIVISIONS)) - 1
        division_index = min(division_index, max_division_index)
        tier = TIERS[division_index // len(DIVISIONS)]
        division = DIVISIONS[division_index % len(DIVISIONS)]
        division_lp = total_lp % self.config.numbered_division_lp
        return RankResult(f"{tier} {division}", division_lp, total_lp)
