# Fitness Ranked — Official Game Manual v1.1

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
Before each Season, update your profile, select Class and calorie modifier, confirm calorie/protein targets, and lock your Build. Class and modifier remain locked during the Season. Appropriate health-related changes may be approved by an administrator prospectively. At Season end, archive final standings and reset seasonal LP, Rank, leaderboard, seasonal statistics and Build selection. Preserve Lifetime XP, achievements, Class Mastery, historical ranks, leaderboard records, fitness data and personal records. Reset the seasonal streak bonus and shield inventory; preserve the ongoing lifetime logging streak and historical best. New players may enroll mid-season at Iron IV, zero LP, without catch-up points or pre-enrollment AFK penalties.

## 4. Classes
| Class | Objective | Suggested modifier |
|---|---|---:|
| Assassin | Cut; preserve muscle | −15% |
| Fighter | Recomp, maintain, lean gain | 0% |
| Tank | Controlled bulk | +15% |

Class modifiers are recommendations, not mandatory ranges. Before the Season, the player confirms an appropriate personal modifier and nutrition targets (e.g. Assassin −10%). All classes use identical scoring relative to their own locked Build. No bonus for selecting a more aggressive goal.

## 5. Creating a Build
Collect age, height, weight, sex where required by the chosen metabolic equation, activity level, class, chosen modifier and optional body composition (body fat and muscle mass). Calculate estimated BMR and TDEE using documented deterministic formulas; do not require AI. Avoid false precision in body composition estimates.

Daily calorie target = estimated TDEE × (1 + modifier).

Example: TDEE 2,000 kcal, Assassin chooses −10% instead of the suggested −15% → target 1,800 kcal. Protein is individualized and confirmed at lock-in. Exact BMR/TDEE and protein formulas remain implementation decisions. Targets must be appropriate for the individual.

## 6. Build integrity and monthly recalibration
The Class, chosen modifier and protein target remain locked for the Season. Once per month, review updated weight and optional body fat/muscle mass estimates; recalculate maintenance and absolute calorie target only, keeping the original modifier. Use consistent measurement methods and smoothed trends rather than reacting to one scale reading. If reliable new data is unavailable, retain the current target. Record the new target and effective date; never change completed grades retrospectively. Appropriate health-related exceptions or participation pauses may be approved at any time.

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

## 9. Nutrition scoring
Grade is based solely on adherence to the active predetermined calorie and protein targets, not class, activity XP, meal type, AI confidence or logging quality. Logging eligibility is separate.

Calorie deviation (%) = 100 × abs(logged calories − target calories) / target calories.

| Absolute calorie deviation | Calorie component points |
|---:|---:|
| 0–5% | 100 |
| 10% | 90 |
| 20% | 60 |
| 30% | 30 |
| 50% or greater | 0 |

Use linear interpolation between anchors, based on unrounded deviation. Under- and over-target deviations are treated symmetrically. Example: 1,970 kcal against a 1,800 kcal target is 9.44% above target, giving about 91.11 calorie points; exactly 20% deviation gives 60 points. These are component points, not XP.

Protein component = 100 × min(1, logged protein / locked protein target). Extra protein never increases credit. Overall score = 0.60 × calorie points + 0.40 × protein points.

Grade thresholds: S ≥90; A ≥80; B ≥65; otherwise C for an eligible log. For S, require both calorie and protein component scores ≥90; otherwise cap at A. Use unrounded values for grade decisions. These minimum component thresholds are the initial implementation interpretation of the agreed S eligibility guard and can be balanced before launch. Extreme undereating cannot improve the grade; secondary macros are informational only. No additional numerical score for completeness or AI confidence.

## 10. Food logging
Send a food photo. AI estimates food items, portions, calories, protein, carbs and fat; communicate confidence and uncertainty. Confirm, edit or delete entries. Natural-language corrections such as “double chicken,” “half the rice,” “add one egg,” or “that's salmon” should recalculate the entry. Support manual logging when photos are unavailable.

Example: chicken rice, approximately 850 kcal, 48g protein, 95g carbs, 28g fat, medium confidence.

First meaningful food log: +5 XP once per day. Additional meals do not separately award XP. Deleting and relogging does not duplicate rewards.

## 11. Complete Matches
This is a trust-based self-reporting game. A day with at least one meaningful food entry qualifies for automatic grading; no mandatory Finish Day button, minimum meal count, AI completeness investigation or intake minimum. No meaningful food entry means AFK. Players are expected to report honestly, but the bot cannot establish whether everything was logged. Deliberate cheating is not investigated. Prevent duplicate rewards and invalid inputs as normal application integrity, not surveillance.

## 12. Gym check-in
+20 XP once per calendar day for a plausible gym selfie, workout photograph or Telegram round video message (tele bubble), where supported. Accept the submitted evidence on trust; no AI gym verification required. No weekly gym attendance cap; each calendar day is independent. No rewards for extra sessions, duration, intensity, weight lifted or physique. Rest days are legitimate; do not train through illness, pain or inadequate recovery for points.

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

Only the highest reported tier counts, not cumulative tiers. A later screenshot upgrading 10,200 to 15,300 steps adds 10 XP to the original 15 XP, for 25 XP total. No rewards above 15,000. These are reward brackets, not exercise prescriptions.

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

No artificial daily XP or positive LP cap. Individual activities have limits. Current V1 maximum activity-plus-grade XP is 160. New XP sources can be introduced in future seasons. XP is earned per day; no weekly XP quota or gym cap. Freeze reward values, scoring rules and rank thresholds for the Season; ordinary balancing applies next Season.

## 16. LP conversion
Base LP = floor(Daily XP / 5). Convert at settlement, once per Match. Examples: 50 XP = 10 LP, 75 = 15, 100 = 20, 125 = 25, 160 = 32. Apply streak bonus and AFK rules separately. All legitimate XP contributes to Lifetime XP; streak LP and AFK penalties do not.

## 17. Streaks and shields
S, A, B and C continue a streak. Unprotected AFK breaks it. Bonus activates on the milestone day:
| Consecutive completed days | Daily bonus LP |
|---:|---:|
| 1–6 | 0 |
| 7–13 | 1 |
| 14–20 | 2 |
| 21–27 | 3 |
| 28–34 | 4 |
| 35+ | 5 |

Daily bonus = min(5, floor(seasonal streak / 7)). Add after XP conversion. Example: 125 XP, 24-day streak → 25 + 3 = 28 LP. No separate milestone XP.

Earn one Streak Shield per 30 completed Matches within the Season, holding at most two. Automatically consume one on a missed Match when available. Shielded day freezes the streak (does not increment it), earns no competitive LP, and does not waive the consecutive AFK penalty from day two onward. The AFK counter still advances; return to a completed Match resets it. Without a shield, AFK resets the streak. Reset seasonal streak and shield inventory each Season; preserve lifetime logging streak and best historical streak. Approved pauses freeze both streaks and AFK counter without consuming a shield.

## 18. AFK
Day 1: no grade XP, no LP penalty, unprotected streak resets. Day 2 and every consecutive day thereafter: −5 LP, even if a shield preserves the streak. Returning to a completed Match resets AFK counter. Lifetime XP never decreases from absence. Seasonal LP floor: zero.

Valid activity XP on AFK days counts toward Lifetime XP but not positive seasonal LP. Administrator-approved breaks for illness, injury, travel or personal circumstances freeze streak and AFK counter, earn no competitive LP and consume no shield. No automated outage/remake mechanic in V1.

## 19. Rank ladder
Start Iron IV at zero LP. Each numbered division requires 100 LP. Iron, Bronze, Silver, Gold, Platinum, Emerald and Diamond each have IV → III → II → I. Apex ranks: Master, Grandmaster, Challenger.

| Rank | Starting seasonal LP (90-day reference) |
|---|---:|
| Iron IV | 0 |
| Bronze IV | 400 |
| Silver IV | 800 |
| Gold IV | 1200 |
| Platinum IV | 1600 |
| Emerald IV | 2000 |
| Diamond IV | 2400 |
| Master | 2800 |
| Grandmaster | 2900 |
| Challenger | 3000 |

Use Master 2,800, Grandmaster 2,900 and Challenger 3,000 as 90-day reference thresholds. Normalize apex thresholds for actual season length before lock-in (round reference × calendar days / 90; keep Master at least 2,800 so numbered divisions remain intact, and enforce increasing apex thresholds). Do not display missed theoretical LP. No placement games, promotion series, hidden MMR or display of theoretical missed LP. Rank rewards accumulated consistency; high grades climb faster.

## 20. Promotions and demotions
Automatically cross thresholds. Gold III 87 LP +28 = Gold II 15 LP. Gold II 3 LP −5 = Gold III 98 LP. No promotion series or demotion protection.

## 21. Leaderboards
Seasonal leaderboard ranks current total LP. Weekly leaderboard displays net LP gained during the week (reset Monday), without resetting seasonal LP. No additional XP/LP for leaderboard placement. Preserve final and peak seasonal ranks, seasonal and weekly wins/podiums, longest streak, completed matches and Lifetime XP. Tie-breakers for the relevant period: net LP (seasonal total for season ranking), completed Matches, combined S/A grades, then S grades; share placement if still tied. Season-end cosmetic honours: Champion (final LP), Most Consistent (completed Matches), MVP (S grades), Deathless (longest seasonal streak), Clutch Player (net LP gained in final month), Most Improved (comparable prior-season improvement; omit if no comparable record). No extra XP or LP.

## 22. Lifetime XP
Permanent total of legitimately earned XP. Never reset or deduct for AFK. No competitive advantage for veterans based solely on Lifetime XP.

## 23. Class Mastery
Detailed Class Mastery progression is deferred; retain class history only for V1. No mastery currency, tiers or competitive advantage.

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
Example: Marcus, Diamond II — 64 LP, Assassin, −15% modifier, 2,310 kcal, 185g protein; S18/A31/B9/C3/AFK2; current streak 16, best 41; Lifetime XP 28,450; historical ranks Platinum I, Diamond III, Diamond II.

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
Automatically close each Match at midnight Singapore time (Asia/Singapore, UTC+8). No mandatory confirmation, grace period or ordinary late logging. Use the relevant local calendar date; after midnight start a new Match. Finalize exactly once, including at the season boundary; admin corrections for genuine errors must not duplicate XP or LP. A delayed job should settle the original day, not move it to the next day. Do not introduce a formal Remake system in V1.

## 29. Trust and basic integrity
Players self-report; do not build fraud detection or AI-based gym verification. Request gym photo/video and dated step screenshot as agreed, but accept honest declarations and basic input validation. Step count may be entered manually with screenshot rather than requiring AI extraction. Prevent accidental duplicate rewards from edits, retries and repeated submissions; only one first food, gym and weight reward per day, highest step tier only. No retroactive target changes for competitive advantage. Food estimates are editable. Do not use absolute weight change as XP. Health takes priority over LP.

## 30. Future updates
Potential future sources: sleep, cardio, wearable integrations, additional achievements/mastery and community challenges. Not part of V1. Freeze the gameplay ruleset for each Season; major changes begin with a new Season. Ordinary bug fixes and necessary safety changes are exceptions. No weekly quests, boss battles or paid rewards in V1.

## 31. Fitness Ranked code
Rank measures consistency, not worth, physique or athletic ability. Imperfect Matches are worth completing. Rest and recovery are legitimate. Health takes priority over LP.

**S grades make you climb faster. Streaks keep you climbing. Consistency wins Seasons.**

## Implementation boundary and open decisions
- AI is primarily for food-image recognition, portion estimation and estimated nutrition (calories, protein, carbs, fat). Optional natural-language meal corrections may also use AI. Manual food entry/editing is the fallback; gym and step evidence do not require AI.
- All target formulas, grades, XP, LP, streaks, shield inventory, AFK, rankings, settlement, season rules and records must be deterministic application code backed by a database. Never let an AI response directly award points.
- Hosting, AI provider/model, API budgets, and exact BMR/TDEE and protein formulas remain open. Use a replaceable vision provider; no assumption that a free API is unlimited or reliable. No paid API commitment is made by this manual.
- Mastery tiers and detailed Most Improved metric are deferred. Weight trend is informational only.
- Initial scoring guard and season-length normalization details are implementation defaults, subject to preseason balancing.

## Changelog
### v1.1 — 2026-12-16
- Advisory class modifiers −15% / 0% / +15%; user-selected seasonal targets and monthly calorie-only recalibration.
- 60/40 calorie/protein deviation-based grading; no completeness score or mandatory confirmation.
- Midnight automatic settlement; trust-based reporting; no weekly gym cap.
- Two-shield inventory, seasonal streak reset, zero-LP mid-season entry, AFK activity XP lifetime-only.
- Apex rebalancing, tie-breakers, weekly podium history, peak rank, cosmetic honours and seasonal rulesets.
- No formal Remake or detailed Mastery system in V1; AI limited to nutrition assistance, deterministic scoring and persistence.
