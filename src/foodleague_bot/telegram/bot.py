"""Private chat adapter. Only the game services decide rewards."""

import asyncio
import logging
from datetime import date

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, ReplyKeyboardMarkup
from telegram.ext import Application, CallbackQueryHandler, MessageHandler, filters

from foodleague_bot.config import FitnessClass
from foodleague_bot.services.management import manage, recalibrate, request_pause
from foodleague_bot.services.vision import CaptionFoodVisionService, CaptionStepScreenshotService
from foodleague_bot.timeutils import utc_now

from .reports import report

MENU = ReplyKeyboardMarkup(
    [
        ["/food", "/meals", "/today"],
        ["/gym", "/steps", "/weight"],
        ["/profile", "/history", "/trends"],
        ["/leaderboard", "/weekly", "/season"],
        ["/achievements", "/build", "/help"],
    ],
    resize_keyboard=True,
    is_persistent=True,
)
HELP = """FoodLeague · Singapore time
/build to join · /nextbuild to preselect next season · /profile or /rank
/food 850 48 95 28 (kcal protein carbs fat)
/meals · /edit ID kcal protein carbs fat · /delete ID
/gym then photo or round video
/steps then screenshot captioned steps YYYY-MM-DD count
/weight 75.2 · /composition fatPercent muscleKg
/trends · /recalibrate · /today · /history
/season · /leaderboard · /weekly · /podiums [seasonID]
/honours [seasonID] · /achievements
/pause startDate endDate · /cancel
Matches close automatically at midnight. Health comes first."""
FIELDS = [
    ("Choose a class", ["Assassin", "Fighter", "Tank"]),
    (
        "Calorie modifier in percent. Suggested Assassin −15, Fighter 0, Tank +15. Enter your own or select one.",
        ["-15", "0", "15"],
    ),
    ("Age in years", []),
    ("Sex for the BMR equation", ["male", "female"]),
    ("Height in cm", []),
    ("Weight in kg", []),
    ("Activity level", ["sedentary", "light", "moderate", "active", "very_active"]),
]
REPORTS = [
    "today",
    "profile",
    "rank",
    "history",
    "meals",
    "achievements",
    "leaderboard",
    "weekly",
    "season",
    "podiums",
    "honours",
    "trends",
    "composition",
]
ADMIN = ["admin", "approve", "deny", "audit", "target", "correct"]


def buttons(*choices):
    return InlineKeyboardMarkup(
        [[InlineKeyboardButton(label, callback_data=value)] for label, value in choices]
    )


def macros(args):
    if len(args) not in (2, 4):
        raise ValueError("Enter kcal protein [carbs fat]. Example 850 48 95 28")
    return (int(args[0]), float(args[1]), *map(float, args[2:] or [0, 0]))


def build_args(args):
    if len(args) not in (7, 8):
        raise ValueError("Use /build to start guided setup.")
    return (
        FitnessClass.parse(args[0]),
        float(args[1]),
        int(args[2]),
        args[3],
        float(args[4]),
        float(args[5]),
        args[6],
    )


def preview(service, state, args):
    cls, pct, *measurements = build_args(args)
    calc = service.builds.calculate(cls, pct / 100, *measurements)
    protein = int(args[7]) if len(args) == 8 else calc.protein_target
    if not 0 < protein <= 1000:
        raise ValueError("Enter a positive protein target in grams.")
    state.update(build=args, mode="protein")
    period = "Next season" if state.get("next") else "Current season"
    return (
        (
            f"{period} · {cls.value} {pct:+g}% · estimated maintenance {calc.maintenance_calories:.0f} kcal\n"
            f"{calc.calorie_target} kcal · {protein}g protein per day\nEnter a different protein target or lock this build."
        ),
        buttons(
            ("Lock build", "lock"),
            ("Start over", "/nextbuild" if state.get("next") else "/build"),
            ("Cancel", "/cancel"),
        ),
    )


class Controller:
    def __init__(self, service, food=None, steps=None, admins=frozenset(), players=frozenset()):
        self.service = service
        self.food = food or CaptionFoodVisionService()
        self.steps = steps or CaptionStepScreenshotService()
        self.admins = admins
        self.players = players

    def allowed(self, tg):
        return not (self.players or self.admins) or tg in self.players or tg in self.admins

    async def handle(self, update, context):
        message = update.effective_message
        query = update.callback_query
        user = update.effective_user
        if query:
            await query.answer()
        if not message or not user or message.chat.type != "private" or not self.allowed(user.id):
            return
        state = context.user_data
        if query and query.message.message_id != state.get("prompt"):
            return
        state.pop("prompt", None)
        try:
            now = utc_now()
            zone = self.service.community_timezone
            today = now.astimezone(zone).date()
            if state.get("day") != today:
                state.clear()
                state["day"] = today
            if message.date.astimezone(zone).date() != today:
                raise ValueError("Previous day closed. Please submit a new message.")
            self.service.settle(now)
            text = query.data if query else message.text or ""
            if not query and text in ("lock", "save", "discard"):
                raise ValueError("Use the confirmation buttons.")
            result = await self.dispatch(user, message, text.strip(), state, now)
            body, markup = result if isinstance(result, tuple) else (result, MENU)
        except (ValueError, LookupError, PermissionError, OverflowError) as error:
            body = (
                str(error)
                if isinstance(error, (ValueError, PermissionError, LookupError))
                and not isinstance(error, (IndexError, KeyError))
                else "Check the arguments with /help."
            )
            markup = MENU
        except Exception:
            logging.getLogger(__name__).exception("Telegram action failed")
            body, markup = "Unable to complete that action. Check /today before retrying.", MENU
        for i in range(0, len(body), 3500):
            sent = await message.reply_text(body[i : i + 3500], reply_markup=markup)
        if isinstance(markup, InlineKeyboardMarkup):
            state["prompt"] = sent.message_id

    async def dispatch(self, user, msg, text, state, now):
        service = self.service
        tg = user.id
        d = now.astimezone(service.community_timezone).date()
        mid = msg.message_id
        mode = state.get("mode")
        if msg.photo or msg.video_note:
            return await self.media(msg, state, tg, d, now)
        if text.startswith("/"):
            command, *args = text.split()
            cmd = command[1:].split("@")[0].lower()
            state.clear()
            state["day"] = d
        elif text == "lock" and mode == "protein":
            args = state["build"]
            service.enroll_build(
                tg,
                *build_args(args),
                now=now,
                protein_target=int(args[7]) if len(args) > 7 else None,
                next_season=state.get("next", False),
            )
            if state.get("next"):
                state.clear()
                return "Next season build saved. Use /nextbuild to replace it before rollover."
            state.clear()
            return "Build locked.\n" + report(service, tg, "profile", [], now)
        elif text == "save" and mode == "confirm":
            data = state["meal"]
            service.log_food(tg, **data, logged_at_utc=now)
            state.clear()
            return "Meal saved.\n" + report(service, tg, "today", [], now)
        elif text == "discard":
            state.clear()
            return "Discarded."
        elif mode == "protein":
            return preview(service, state, state["build"][:7] + [text])
        elif mode == "build":
            args = state["answers"] + [text]
            cmd = "build"
        elif mode in ("food", "weight", "confirm"):
            cmd = "food" if mode == "confirm" else mode
            args = text.split()
        else:
            return HELP
        if cmd == "start":
            service.register_user(tg, user.username, user.full_name, now=now)
            return "Welcome to FoodLeague! Use /build to join this season.\n" + HELP
        if cmd == "cancel":
            return "Cancelled."
        if cmd == "nextbuild":
            state["next"] = True
            cmd = "build"
        if cmd == "build":
            if len(args) == 7 or len(args) == 8:
                return preview(service, state, args)
            if len(args) >= len(FIELDS):
                raise ValueError("Use /build for guided setup.")
            state.update(mode="build", answers=args)
            prompt, options = FIELDS[len(args)]
            return (prompt, buttons(*[(x, x) for x in options])) if options else prompt
        if cmd in REPORTS:
            return report(service, tg, cmd, args, now)
        if cmd in ADMIN:
            return manage(service, self.admins, tg, cmd, args, now)
        if cmd == "pause":
            return request_pause(
                service, tg, date.fromisoformat(args[0]), date.fromisoformat(args[1]), now
            )
        if cmd == "recalibrate":
            return recalibrate(service, tg, now)
        if cmd in ("food", "weight", "gym", "steps") and not args:
            state["mode"] = cmd
            return {
                "food": "Send a food photo or type kcal protein [carbs fat].",
                "weight": "Enter weight in kg.",
                "gym": "Send a gym photo or round video.",
                "steps": f"Send today’s screenshot captioned steps {d} 10500, using your actual count.",
            }[cmd]
        if cmd in ("gym", "steps"):
            raise ValueError("Attach evidence. Use /gym or /steps for instructions.")
        if cmd == "weight":
            service.record_weight(tg, float(args[0]), mid, now)
            state.clear()
            return report(service, tg, "trends", [], now)
        if cmd == "food":
            values = macros(args)
            if mode == "confirm" and "meal" in state:
                state["meal"].update(zip(("calories", "protein_g", "carbs_g", "fat_g"), values))
                return self.confirm(state)
            service.log_food(tg, *values, telegram_message_id=mid, logged_at_utc=now)
            state.clear()
            return report(service, tg, "today", [], now)
        if cmd in ("edit", "delete"):
            service.change_food(tg, int(args[0]), macros(args[1:]) if cmd == "edit" else None, now)
            return report(service, tg, "meals", [], now)
        return HELP

    def confirm(self, state):
        m = state["meal"]
        state["mode"] = "confirm"
        return (
            f"{m['calories']} kcal · protein {m['protein_g']:g}g · carbs {m['carbs_g']:g}g · fat {m['fat_g']:g}g\nConfidence {m['confidence']} · Type four replacement numbers to edit.",
            buttons(("Confirm", "save"), ("Discard", "discard")),
        )

    async def media(self, msg, state, tg, d, now):
        caption = (msg.caption or "").strip()
        kind = caption.lower().split()[:1]
        mid = msg.message_id
        file_id = msg.video_note.file_id if msg.video_note else msg.photo[-1].file_id
        if msg.video_note or kind == ["gym"] or state.get("mode") == "gym":
            self.service.record_gym(tg, mid, file_id, checked_in_at_utc=now)
            state.clear()
            return "Gym logged.\n" + report(self.service, tg, "today", [], now)
        steps = kind == ["steps"] or state.get("mode") == "steps"
        fields = caption.split()
        if kind == ["steps"]:
            fields = fields[1:]
        if steps and len(fields) == 2:
            stamp = date.fromisoformat(fields[0])
            count = int(fields[1].replace(",", ""))
        else:
            data = bytes(await (await msg.get_bot().get_file(file_id)).download_as_bytearray())
            if steps:
                estimate = await asyncio.to_thread(
                    self.steps.extract_steps, file_id, caption, data, "image/jpeg"
                )
                stamp, count = estimate.screenshot_date, estimate.steps
            else:
                estimate = await asyncio.to_thread(
                    self.food.estimate_food, file_id, caption, data, "image/jpeg"
                )
                if estimate.calories <= 0:
                    return "Use /food kcal protein carbs fat to log manually."
                state.update(
                    meal={
                        "telegram_message_id": mid,
                        "image_file_id": file_id,
                        "detected_foods": estimate.foods,
                        "confidence": estimate.confidence,
                        "calories": estimate.calories,
                        "protein_g": estimate.protein_g,
                        "carbs_g": estimate.carbs_g,
                        "fat_g": estimate.fat_g,
                    }
                )
                return self.confirm(state)
        if stamp != d:
            raise ValueError(f"Submit a dated screenshot captioned steps {d} COUNT.")
        result = self.service.record_steps(tg, count, mid, file_id, stamp, checked_in_at_utc=now)
        state.clear()
        return f"{count:,} steps · +{result['incremental_xp']} XP"


def run_bot(
    service, token, food_vision=None, step_vision=None, admins=frozenset(), players=frozenset()
):
    from .worker import Worker

    controller = Controller(service, food_vision, step_vision, admins, players)
    worker = Worker(controller)
    app = Application.builder().token(token).post_init(worker.start).post_stop(worker.stop).build()
    app.add_handler(CallbackQueryHandler(controller.handle))
    app.add_handler(
        MessageHandler(
            filters.ChatType.PRIVATE & (filters.PHOTO | filters.VIDEO_NOTE | filters.TEXT),
            controller.handle,
        )
    )
    app.run_polling()
