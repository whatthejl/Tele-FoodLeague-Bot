# Fitness Ranked — Official Game Manual v1.0

**Consistency > Perfection**

## 1. Game overview
Fitness Ranked is a League of Legends-inspired Telegram fitness game for friends. Each calendar day is one Match. Players track nutrition and fitness activities, earn XP, convert XP to League Points (LP), and climb a three-month seasonal ladder. Compete on adherence to your own plan, not absolute weight loss, calories eaten or athletic ability.

## 2. Terminology
| Term | Meaning |
|---|---|
| Season | Three calendar months of competition |
| Class | Fitness strategy |
| Build | Personalized nutrition targets and calorie modifier |
| Match | One calendar day |
| Grade | Daily nutrition performance: S/A/B/C/AFK |
| XP | Points earned from activities |
| LP | Seasonal competitive points |
| Rank | Position on the ranked ladder |
| Streak | Consecutive completed nutrition Matches |
| Mastery | Permanent experience with a Class |
| Achievement | Cosmetic accomplishment |
| Lifetime XP | Permanent accumulated XP |

## 3. Seasons and lock-in
Before each Season, update your profile, select Class and calorie modifier, confirm calorie/protein targets, and lock your Build. Class and modifier remain locked during the Season. Appropriate health-related changes may be approved by an administrator prospectively. At Season end, archive final standings and reset seasonal LP, Rank, leaderboard, seasonal statistics and Build selection. Preserve Lifetime XP, achievements, Class Mastery, historical ranks, leaderboard records, fitness data and personal records. Streak carryover remains to be finalized.

## 4. Classes
| Class | Objective | Default modifier | Proposed allowed range | Weight trajectory |
|---|---|---:|---:|---|
| Assassin | Cut; preserve muscle | −20% | −25% to −10% | Gradual decrease |
| Fighter | Recomp, maintain, lean gain | 0% | −5% to +5% | Relatively stable |
| Tank | Controlled bulk | +10% | +5% to +15% | Gradual increase |

All classes prioritize adequate protein. No class has an inherent XP/LP advantage. Modifiers must suit individual nutrition requirements; the largest deficit or surplus is not necessarily best.

## 5. Creating a Build
Onboarding collects age, height, weight, sex where required for metabolic equations, activity level, class, modifier and optional body composition information. Estimate BMR (resting energy expenditure) and TDEE (daily maintenance including activity).

Daily calorie target = estimated TDEE × (1 + modifier).

For TDEE 2,300 kcal: Assassin −20% = 1,840 kcal; Fighter 0% = 2,300 kcal; Tank +10% = 2,530 kcal. Protein is individualized using appropriate body composition and fitness objectives; avoid blindly scaling targets with high total bodyweight. Estimates are approximate.

## 6. Build integrity
Do not retroactively adjust targets to improve grades. Future adaptive maintenance estimation may update absolute targets using sufficient reliable nutrition data and smoothed weight trends while retaining the locked modifier. Example: TDEE 2,300 → 2,200 at −20% changes target 1,840 → 1,760 kcal. Adjustments must be appropriate and prospective. Players can request health-related changes or pauses.

## 7. Daily Matches
Log food, complete the first food log, optionally submit gym evidence, weight and steps. At settlement calculate Grade, Daily XP, base LP, streak bonus, AFK penalty, Rank and Lifetime XP. Archive the result.

## 8. Grades
| Grade | Meaning | XP |
|---|---|---:|
| S | Excellent adherence | 100 |
| A | Strong adherence | 75 |
| B | Reasonable adherence | 45 |
| C | Meaningfully logged but missed targets | 20 |
| AFK | Insufficient meaningful nutrition tracking | 0 |

An imperfect day is not AFK. Honest tracking earns C even when targets are substantially missed.

## 9. Nutrition scoring (provisional)
| Component | Weight |
|---|---:|
| Calories | 45% |
| Protein | 35% |
| Secondary macros | 10% |
| Logging completeness | 10% |

Proposed thresholds: S ≥90, A ≥80, B ≥65, C below 65 with complete tracking; AFK if insufficient logging. Exact curves require balancing and testing. Use reasonable target ranges, not exact calorie precision. Extreme undereating cannot improve scores; protein credit caps at the target. Do not penalize players solely because AI struggles to estimate their meal. All classes are judged against their own targets.

## 10. Food logging
Send a food photo. AI estimates food items, portions, calories, protein, carbs and fat; communicate confidence and uncertainty. Confirm, edit or delete entries. Natural-language corrections such as “double chicken,” “half the rice,” “add one egg,” or “that's salmon” should recalculate the entry. Support manual logging when photos are unavailable.

Example: chicken rice, approximately 850 kcal, 48g protein, 95g carbs, 28g fat, medium confidence.

First meaningful food log: +5 XP once per day. Additional meals do not separately award XP. Deleting and relogging does not duplicate rewards.

## 11. Complete Matches
A trivial item alone does not qualify for a completed day. Players should confirm that their logs reasonably represent what they consumed. The bot may request clarification if incomplete. Meal frequency alone does not determine completeness; players need not eat extra meals to qualify. Exact completeness criteria remain to be finalized.

## 12. Gym check-in
+20 XP once per calendar day for a plausible gym selfie, workout photograph or Telegram round video message (tele bubble), where supported. Lightweight verification only. No rewards for extra sessions, duration, intensity, weight lifted or physique. Rest days are legitimate; do not train through illness, pain or inadequate recovery for points.

## 13. Weight check-in
+10 XP once per calendar day. Corrections do not duplicate XP. Display current measurement, 7-day and 14-day trends and change since Season start. Weight direction or rate does not affect XP. Weighing is optional; trends are informational.

## 14. Steps
Submit a fitness-app screenshot showing the relevant day and daily step count (e.g. Apple Health, Samsung Health, Garmin, Fitbit).
| Steps | XP | LP equivalent |
|---:|---:|---:|
| 0–4,999 | 0 | 0 |
| 5,000–7,499 | 5 | 1 |
| 7,500–9,999 | 10 | 2 |
| 10,000–12,499 | 15 | 3 |
| 12,500–14,999 | 20 | 4 |
| 15,000+ | 25 | 5 |

Only the highest verified tier counts, not cumulative tiers. A later screenshot upgrading 10,200 to 15,300 steps adds 10 XP to the original 15 XP, for 25 XP total. No rewards above 15,000. These are reward brackets, not exercise prescriptions.

## 15. XP economy
| Source | XP | LP equivalent |
|---|---:|---:|
| S | 100 | 20 |
| A | 75 | 15 |
| B | 45 | 9 |
| C | 20 | 4 |
| AFK grade | 0 | 0 |
| First food log | 5 | 1 |
| Gym | 20 | 4 |
| Weight | 10 | 2 |
| Steps | 0–25 | 0–5 |

No artificial daily XP or positive LP cap. Individual activities have limits. Current V1 maximum activity-plus-grade XP is 160. New XP sources can be introduced in future seasons.

## 16. LP conversion
Base LP = floor(Daily XP / 5). Convert at settlement, once per Match. Examples: 50 XP = 10 LP, 75 = 15, 100 = 20, 125 = 25, 160 = 32. Apply streak bonus and AFK rules separately. All legitimate XP contributes to Lifetime XP; streak LP and AFK penalties do not.

## 17. Streaks
S, A, B and C continue a streak. AFK breaks it. Bonus activates on the milestone day:
| Consecutive completed days | Daily bonus LP |
|---:|---:|
| 1–6 | 0 |
| 7–13 | 1 |
| 14–20 | 2 |
| 21–27 | 3 |
| 28–34 | 4 |
| 35+ | 5 |

Daily bonus = min(5, floor(streak / 7)). Add after XP conversion. Example: 125 XP, 24-day streak → 25 + 3 = 28 LP. No separate streak milestone XP.

## 18. AFK
Day 1: no grade XP, no LP penalty, streak resets. Day 2 and every consecutive day thereafter: −5 LP. Returning to a completed Match resets AFK counter. Lifetime XP is never deducted for absence. Proposed floor: zero seasonal LP.

Proposed V1 settlement: valid activity XP on AFK days is retained as Lifetime XP but does not convert into positive LP. This prevents bypassing nutrition tracking through side activities.

Proposed approved breaks: administrator may pause participation for illness, injury, travel or personal circumstances. No competitive LP or AFK penalty; streak frozen without bonus accrual.

## 19. Rank ladder
Start Iron IV at zero LP. Each numbered division requires 100 LP. Iron, Bronze, Silver, Gold, Platinum, Emerald and Diamond each have IV → III → II → I. Apex ranks: Master, Grandmaster, Challenger.

| Rank | Proposed starting seasonal LP |
|---|---:|
| Iron IV | 0 |
| Bronze IV | 400 |
| Silver IV | 800 |
| Gold IV | 1200 |
| Platinum IV | 1600 |
| Emerald IV | 2000 |
| Diamond IV | 2400 |
| Master | 2800 |
| Grandmaster | 3000 |
| Challenger | 3200 |

Apex thresholds are provisional pending simulations. No placement games, promotion series, hidden MMR or display of theoretical missed LP. Rank rewards accumulated consistency; high grades climb faster.

## 20. Promotions and demotions
Automatically cross thresholds. Gold III 87 LP +28 = Gold II 15 LP. Gold II 3 LP −5 = Gold III 98 LP. No promotion series or demotion protection.

## 21. Leaderboards
Seasonal leaderboard ranks current total LP. Weekly leaderboard displays net LP gained during the week (proposed reset Monday), without resetting seasonal LP. No additional XP/LP for leaderboard placement. Preserve highest rank, season finishes, seasonal and weekly wins, longest streak, completed matches and Lifetime XP.

## 22. Lifetime XP
Permanent total of legitimately earned XP. Never reset or deduct for AFK. No competitive advantage for veterans based solely on Lifetime XP.

## 23. Class Mastery
Track permanent mastery independently for Assassin, Fighter and Tank. Potential criteria: completed seasons, completed matches, grades and adherence milestones. Exact thresholds remain open. Cosmetic only, no XP/LP advantage.

## 24. Achievements
All achievements grant zero XP and zero LP.
| Achievement | Requirement |
|---|---|
| First Blood | First food log |
| Summoner | First completed Match |
| Locked In | 7-day streak |
| Unstoppable | 14-day streak |
| Deathless | 30-day streak |
| Legendary | 60-day streak |
| Centurion | 100 completed Matches |
| Veteran | First completed Season |
| Season Champion | Finish first in a Season |
| Challenger | Reach Challenger |
| Class Specialist | Complete three seasons as one class |

## 25. Player profile
Example: Marcus, Diamond II — 64 LP, Assassin Mastery III, −15% modifier, 2,310 kcal, 185g protein; S18/A31/B9/C3/AFK2; current streak 16, best 41; Lifetime XP 28,450; historical ranks Platinum I, Diamond III, Diamond II.

## 26. Daily dashboard
Show calorie/protein totals, activities and XP, projected grade, streak and pending LP. Example: Fighter, 1,820/2,200 kcal, 143/165g protein, food +5, gym +20, weight +10, steps 10,843 +15; activity XP 50; Grade pending; streak 23 days +3 LP. Projected grades are not final and never award XP before settlement.

## 27. Match examples
| Match | Grade | Food XP | Gym XP | Weight XP | Step XP | Total XP | Base LP | Streak days | Final LP |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Excellent | S | 5 | 20 | 10 | 25 | 160 | 32 | 35 | 37 |
| Strong | A | 5 | 20 | 10 | 15 | 125 | 25 | 16 | 27 |
| Rest day | A | 5 | 0 | 10 | 10 | 100 | 20 | 28 | 24 |
| Honest poor day | C | 5 | 20 | 10 | 10 | 65 | 13 | 21 | 16 |

Second consecutive AFK: no competitive conversion, no streak bonus, −5 LP, subject to zero floor.

## 28. Settlement
Use the configured community calendar day (proposed Asia/Singapore, UTC+8). Submit evidence for the relevant date. Admin may review late or incorrect submissions. Finalize exactly once; corrections must not duplicate XP or LP. Maintain auditable daily activity and settlement records.

## 29. Anti-cheese
- Reward first food, gym and weight at most once daily.
- Only highest valid step tier, maximum 25 XP.
- No duplicate rewards from edits, repeated submissions or settlement retries.
- Meaningful logging required for streak.
- No retroactive Build changes for competitive advantage.
- No recycled evidence or old screenshots presented as current.
- Correct AI estimates honestly.
- Extreme restriction cannot improve scoring.
- Weight lost or gained does not directly earn XP.
- Lightweight plausibility verification, not sophisticated surveillance.

## 30. Future updates
Potential future sources: sleep, cardio, wearable integrations, additional achievements/mastery and community challenges. Not part of V1. Major scoring changes should normally begin with a new Season. No weekly quests, boss battles or paid rewards in V1.

## 31. Fitness Ranked code
Rank measures consistency, not worth, physique or athletic ability. Imperfect Matches are worth completing. Rest and recovery are legitimate. Health takes priority over LP.

**S grades make you climb faster. Streaks keep you climbing. Consistency wins Seasons.**

## Open decisions before launch
- Exact nutrition score curves, protein formula and complete-day criteria.
- Final apex rank thresholds after economy simulation.
- Confirm proposed AFK activity XP handling, approved pauses, zero LP floor, season-boundary streak behavior, timezone and weekly reset.
- Exact Class Mastery thresholds and adaptive maintenance implementation.
- Weight trend is informational only; no separate weight-trend XP.
