from decimal import Decimal

from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton


def _kb(*rows: list[tuple[str, str]]) -> InlineKeyboardMarkup:
    """Helper: rows is list of lists of (text, callback_data)."""
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text=t, callback_data=c) for t, c in row]
            for row in rows
        ]
    )


def kb_auth_choice() -> InlineKeyboardMarkup:
    return _kb(
        [("📋 Номер договору", "auth:contract")],
        [("🏠 Адреса проживання", "auth:address")],
    )


def kb_main_menu() -> InlineKeyboardMarkup:
    return _kb(
        [("🔴 Немає інтернету", "menu:no_internet")],
        [("🐢 Низька швидкість",  "menu:low_speed")],
        [("💳 Мій рахунок",       "menu:balance")],
        [("❄️ Розморозка договору", "menu:unfreeze")],
    )


def kb_resolved() -> InlineKeyboardMarkup:
    return _kb(
        [("✅ Так, проблему вирішено", "resolved:yes")],
        [("🔄 Ні, спробувати ще раз",  "resolved:no")],
    )


def kb_led_pwr() -> InlineKeyboardMarkup:
    return _kb(
        [("💡 Горить (зелений/синій)", "led_pwr:on")],
        [("⚫ Не горить",              "led_pwr:off")],
        [("🔆 Мигає",                  "led_pwr:blinking")],
    )


def kb_led_pon() -> InlineKeyboardMarkup:
    return _kb(
        [("💡 Горить постійно",  "led_pon:on")],
        [("⚫ Не горить",         "led_pon:off")],
        [("🔆 Мигає",             "led_pon:blinking")],
    )


def kb_led_los() -> InlineKeyboardMarkup:
    return _kb(
        [("🔴 Горить червоним", "led_los:red")],
        [("⚫ Не горить",        "led_los:off")],
    )


def kb_unfreeze_confirm(fee: Decimal) -> InlineKeyboardMarkup:
    return _kb(
        [("✅ Підтвердити оплату", "unfreeze:confirm")],
        [("❌ Скасувати",          "unfreeze:cancel")],
    )


def kb_frozen_account() -> InlineKeyboardMarkup:
    return _kb(
        [("❄️ Активувати послугу", "menu:unfreeze")],
    )


def kb_cancel() -> InlineKeyboardMarkup:
    return _kb([("❌ Скасувати", "cancel")])
