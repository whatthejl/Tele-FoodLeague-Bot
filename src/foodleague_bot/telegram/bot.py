from __future__ import annotations

from datetime import date, datetime

from foodleague_bot.config import DailyGrade, FitnessClass
from foodleague_bot.services.game import FoodLeagueService
from foodleague_bot.services.vision import (
    CaptionFoodVisionService,
    CaptionStepScreenshotService,
    FoodVisionService,
    StepScreenshotService,
)

USER_VISIBLE_ERRORS = (LookupError, PermissionError, ValueError)


def run_bot(
    service: FoodLeagueService,
    token: str,
    food_vision: FoodVisionService | None = None,
    step_vision: StepScreenshotService | None = None,
) -> None:
    try:
        from telegram import Update
        from telegram.ext import (
            Application,
            CommandHandler,
            ContextTypes,
            MessageHandler,
            filters,
        )
    except ImportError as exc:
        raise SystemExit(
            "Install Telegram dependencies with: python -m pip install -e \".[bot]\""
        ) from exc

    food_vision = food_vision or CaptionFoodVisionService()
    step_vision = step_vision or CaptionStepScreenshotService()

    async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        user = update.effective_user
        assert update.message is not None
        assert user is not None
        service.register_user(
            telegram_user_id=user.id,
            username=user.username,
            display_name=user.full_name,
        )
        await update.message.reply_text(
            "Welcome to FoodLeague. Lock your Season Build with:\n"
            "/build Assassin -20 30 male 175 83 moderate"
        )

    async def build(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        assert update.message is not None
        user = update.effective_user
        assert user is not None
        try:
            if len(context.args) != 7:
                raise ValueError(
                    "Use: /build <Assassin|Fighter|Tank> <modifier%> <age> "
                    "<male|female> <height_cm> <weight_kg> <activity>"
                )
            result = service.enroll_build(
                telegram_user_id=user.id,
                fitness_class=FitnessClass.parse(context.args[0]),
                calorie_modifier_percent=float(context.args[1]),
                age=int(context.args[2]),
                sex=context.args[3],
                height_cm=float(context.args[4]),
                weight_kg=float(context.args[5]),
                activity_level=context.args[6],
            )
            enrollment = result["enrollment"]
            await update.message.reply_text(
                "Build locked.\n"
                f"{enrollment['class_name']} {enrollment['calorie_modifier']:.0%}\n"
                f"{enrollment['calorie_target']} kcal/day\n"
                f"{enrollment['protein_target']}g protein/day"
            )
        except USER_VISIBLE_ERRORS as exc:
            await update.message.reply_text(str(exc))

    async def food(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        assert update.message is not None
        user = update.effective_user
        assert user is not None
        try:
            if len(context.args) < 2:
                raise ValueError("Use: /food <calories> <protein_g> [carbs_g] [fat_g]")
            result = service.log_food(
                telegram_user_id=user.id,
                calories=int(float(context.args[0])),
                protein_g=float(context.args[1]),
                carbs_g=float(context.args[2]) if len(context.args) > 2 else 0,
                fat_g=float(context.args[3]) if len(context.args) > 3 else 0,
                telegram_message_id=update.message.message_id,
            )
            food_log = result["food"]
            xp = result["xp_transaction"]
            xp_text = f"\nFirst food: +{xp['xp_amount']} XP" if xp else ""
            await update.message.reply_text(
                f"Logged {food_log['calories']} kcal, {food_log['protein_g']:.0f}g protein."
                f"{xp_text}"
            )
        except USER_VISIBLE_ERRORS as exc:
            await update.message.reply_text(str(exc))

    async def today(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        assert update.message is not None
        user = update.effective_user
        assert user is not None
        try:
            summary = service.today(user.id)
            await update.message.reply_text(format_today(summary))
        except USER_VISIBLE_ERRORS as exc:
            await update.message.reply_text(str(exc))

    async def finalize(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        assert update.message is not None
        user = update.effective_user
        assert user is not None
        try:
            local_day = (
                datetime.now(service.community_timezone).date()
                if not context.args
                else date.fromisoformat(context.args[0])
            )
            match = service.finalize_day(user.id, local_day)
            await update.message.reply_text(
                "MATCH COMPLETE\n"
                f"{match.grade.value} GRADE\n"
                f"{match.daily_xp} XP\n"
                f"Base LP: +{match.base_lp}\n"
                f"Streak bonus: +{match.streak_bonus_lp}\n"
                f"AFK penalty: {match.afk_penalty_lp}\n"
                f"Total LP: {match.total_lp:+d}\n"
                f"Rank: {match.rank.display}"
            )
        except USER_VISIBLE_ERRORS as exc:
            await update.message.reply_text(str(exc))

    async def profile(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        assert update.message is not None
        user = update.effective_user
        assert user is not None
        try:
            result = service.profile(user.id)
            enrollment = result["enrollment"]
            profile_row = result["profile"]
            rank = result["rank"]
            await update.message.reply_text(
                f"{result['user']['display_name'] or user.full_name}\n"
                f"{rank.display}\n"
                f"{enrollment['class_name']}\n"
                f"Build: {enrollment['calorie_modifier']:.0%} maintenance\n"
                f"{enrollment['calorie_target']} kcal, {enrollment['protein_target']}g protein\n"
                f"Current streak: {enrollment['current_streak']} days\n"
                f"Best streak: {profile_row.get('best_streak', 0)} days\n"
                f"Lifetime XP: {profile_row.get('lifetime_xp', 0)}"
            )
        except USER_VISIBLE_ERRORS as exc:
            await update.message.reply_text(str(exc))

    async def weight(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        assert update.message is not None
        user = update.effective_user
        assert user is not None
        try:
            if len(context.args) != 1:
                raise ValueError("Use: /weight <kg>")
            result = service.record_weight(user.id, float(context.args[0]), update.message.message_id)
            await update.message.reply_text(
                f"Weight logged: {result['weight']['weight_kg']}kg. "
                f"+{result['xp_transaction']['xp_amount']} XP"
            )
        except USER_VISIBLE_ERRORS as exc:
            await update.message.reply_text(str(exc))

    async def gym(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        assert update.message is not None
        user = update.effective_user
        assert user is not None
        try:
            result = service.record_gym(user.id, update.message.message_id)
            await update.message.reply_text(
                f"Gym check-in accepted. +{result['xp_transaction']['xp_amount']} XP"
            )
        except USER_VISIBLE_ERRORS as exc:
            await update.message.reply_text(str(exc))

    async def steps(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        assert update.message is not None
        user = update.effective_user
        assert user is not None
        try:
            if len(context.args) != 1:
                raise ValueError("Use: /steps <count>")
            result = service.record_steps(
                telegram_user_id=user.id,
                detected_steps=int(context.args[0].replace(",", "")),
                telegram_message_id=update.message.message_id,
            )
            await update.message.reply_text(
                f"Steps logged: {result['steps']['detected_steps']}. "
                f"+{result['incremental_xp']} XP"
            )
        except USER_VISIBLE_ERRORS as exc:
            await update.message.reply_text(str(exc))

    async def photo(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        assert update.message is not None
        user = update.effective_user
        assert user is not None
        photos = update.message.photo or []
        if not photos:
            return
        file_id = photos[-1].file_id
        caption = update.message.caption or ""
        try:
            telegram_file = await context.bot.get_file(file_id)
            image_bytes = bytes(await telegram_file.download_as_bytearray())
            if caption.lower().startswith("steps"):
                estimate = step_vision.extract_steps(
                    file_id,
                    caption,
                    image_bytes=image_bytes,
                    mime_type="image/jpeg",
                )
                result = service.record_steps(
                    telegram_user_id=user.id,
                    detected_steps=estimate.steps,
                    telegram_message_id=update.message.message_id,
                    screenshot_file_id=file_id,
                    screenshot_date=estimate.screenshot_date,
                    confidence=estimate.confidence,
                    verification_result=estimate.verification_result,
                )
                await update.message.reply_text(
                    f"Step screenshot read as {estimate.steps} steps. "
                    f"+{result['incremental_xp']} XP"
                )
                return
            estimate = food_vision.estimate_food(
                file_id,
                caption,
                image_bytes=image_bytes,
                mime_type="image/jpeg",
            )
            if estimate.calories <= 0:
                await update.message.reply_text(
                    "I need a reviewable estimate. For now, caption photos like: 850 48 95 28"
                )
                return
            result = service.log_food(
                telegram_user_id=user.id,
                calories=estimate.calories,
                protein_g=estimate.protein_g,
                carbs_g=estimate.carbs_g,
                fat_g=estimate.fat_g,
                telegram_message_id=update.message.message_id,
                image_file_id=file_id,
                detected_foods=estimate.foods,
                confidence=estimate.confidence,
            )
            xp = result["xp_transaction"]
            xp_text = f" +{xp['xp_amount']} XP" if xp else ""
            await update.message.reply_text(
                f"Estimated {estimate.calories} kcal, {estimate.protein_g:.0f}g protein."
                f"{xp_text}\nConfidence: {estimate.confidence}"
            )
        except USER_VISIBLE_ERRORS as exc:
            await update.message.reply_text(str(exc))

    application = Application.builder().token(token).build()
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("build", build))
    application.add_handler(CommandHandler("food", food))
    application.add_handler(CommandHandler("today", today))
    application.add_handler(CommandHandler("finalize", finalize))
    application.add_handler(CommandHandler("profile", profile))
    application.add_handler(CommandHandler("weight", weight))
    application.add_handler(CommandHandler("gym", gym))
    application.add_handler(CommandHandler("steps", steps))
    application.add_handler(MessageHandler(filters.PHOTO, photo))
    application.run_polling()


def format_today(summary: object) -> str:
    projected = summary.projected_grade
    if projected == DailyGrade.AFK:
        grade_text = "AFK unless more meaningful food is logged"
    else:
        grade_text = projected.value
    remaining_calories = summary.calorie_target - summary.calories
    remaining_protein = max(0, summary.protein_target - summary.protein_g)
    return (
        "TODAY\n"
        f"Calories: {summary.calories} / {summary.calorie_target} kcal\n"
        f"Protein: {summary.protein_g:.0f} / {summary.protein_target}g\n"
        f"Projected Grade: {grade_text}\n"
        f"Remaining: {remaining_calories} kcal, {remaining_protein:.0f}g protein\n"
        f"XP so far: {summary.xp_so_far} XP + pending Grade XP\n"
        f"Rank: {summary.rank.display}"
    )
