"""Diagnostic handlers: no_internet and low_speed flows."""

import json

from aiogram import Router, F
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery

import texts
from database import queries
from engine import olt_data_from_db_row, evaluate, evaluate_led, compute_result_hash, Diagnosis
from keyboards import kb_resolved, kb_led_pwr, kb_led_pon, kb_led_los, kb_main_menu
from states import DiagnosticStates

router = Router()


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _build_diagnosis_text(diagnoses: list[Diagnosis]) -> str:
    """Format non-info diagnoses into a readable message."""
    lines = [texts.DIAGNOSIS_HEADER]
    for d in diagnoses:
        msg = texts.MESSAGES.get(d.message_key, "")
        if msg and d.severity != "info":
            lines.append(msg)
    for d in diagnoses:
        if d.code == "TRAFFIC_PRESENT":
            msg = texts.MESSAGES.get("traffic_present", "")
            if msg and msg not in "\n".join(lines):
                lines.append(msg)
            break
    if len(lines) == 1:
        lines.append("✅ Усі параметри в нормі. Якщо проблема залишається — "
                     "перезавантажте роутер та термінал.")
    return "\n\n".join(lines)


async def _check_and_maybe_create_ticket(
    pool,
    tg_user_id: int,
    client_id: int,
    issue_type: str,
    diagnoses: list[Diagnosis],
) -> tuple[bool, int | None]:
    """Returns (ticket_was_just_created, ticket_id_or_None)."""
    existing = await queries.get_open_ticket(pool, client_id)
    if existing:
        return False, existing["id"]

    result_hash = compute_result_hash(diagnoses)
    run_count = await queries.upsert_diagnostic_session(
        pool, tg_user_id, client_id, issue_type, result_hash
    )

    if run_count >= 2:
        diag_json = json.dumps([d.code for d in diagnoses], ensure_ascii=False)
        ticket_id = await queries.create_ticket(pool, client_id, issue_type, diag_json)
        return True, ticket_id

    return False, None


# ---------------------------------------------------------------------------
# No Internet flow
# ---------------------------------------------------------------------------

async def _run_no_internet_diagnostic(
    callback: CallbackQuery,
    state: FSMContext,
    pool,
) -> None:
    await callback.message.answer(texts.DIAGNOSTIC_START)

    data = await state.get_data()
    client_id = data.get("client_id")

    client = await queries.get_client_by_id(pool, client_id)

    if not client or not client.get("onu_id"):
        ticket_id = await queries.create_ticket(pool, client_id, "no_internet", "{}")
        await callback.message.answer(
            texts.NO_ONU_DATA + "\n\n" + texts.TICKET_CREATED.format(ticket_id=ticket_id)
        )
        return

    onu_row = await queries.get_onu_data(pool, client["onu_id"])
    if not onu_row:
        ticket_id = await queries.create_ticket(pool, client_id, "no_internet", "{}")
        await callback.message.answer(
            texts.NO_ONU_DATA + "\n\n" + texts.TICKET_CREATED.format(ticket_id=ticket_id)
        )
        return

    olt = olt_data_from_db_row(onu_row)
    diagnoses = evaluate(olt, client["tariff_speed"])

    if any(d.code == "ONU_OFFLINE" for d in diagnoses):
        await state.update_data(issue_type="no_internet")
        await state.set_state(DiagnosticStates.led_pwr_question)
        await callback.message.answer(texts.LED_INTRO, reply_markup=kb_led_pwr())
        return

    msg = _build_diagnosis_text(diagnoses)
    if olt.raw_lines:
        log_lines = "\n".join(olt.raw_lines)
        msg += f"\n\n📄 <b>Останні події на терміналі:</b>\n<code>{log_lines}</code>"

    created, ticket_id = await _check_and_maybe_create_ticket(
        pool, callback.from_user.id, client_id, "no_internet", diagnoses
    )

    if ticket_id and not created:
        msg += "\n\n" + texts.TICKET_ALREADY_OPEN
    elif created and ticket_id:
        msg += "\n\n" + texts.TICKET_CREATED.format(ticket_id=ticket_id)

    msg += texts.RESOLVED_QUESTION
    await state.set_state(DiagnosticStates.no_internet_result)
    await callback.message.answer(msg, reply_markup=kb_resolved())


@router.callback_query(F.data == "menu:no_internet")
async def no_internet_start(callback: CallbackQuery, state: FSMContext, pool) -> None:
    await callback.answer()
    await _run_no_internet_diagnostic(callback, state, pool)


@router.callback_query(F.data == "resolved:no", DiagnosticStates.no_internet_result)
async def no_internet_retry(callback: CallbackQuery, state: FSMContext, pool) -> None:
    await callback.answer()
    await _run_no_internet_diagnostic(callback, state, pool)


# ---------------------------------------------------------------------------
# LED indicator flow
# ---------------------------------------------------------------------------

@router.callback_query(F.data.startswith("led_pwr:"), DiagnosticStates.led_pwr_question)
async def led_pwr_answer(callback: CallbackQuery, state: FSMContext) -> None:
    await callback.answer()
    pwr = callback.data.split(":")[1]
    await state.update_data(led_pwr=pwr)
    await state.set_state(DiagnosticStates.led_pon_question)
    await callback.message.answer(texts.LED_PON_QUESTION, reply_markup=kb_led_pon())


@router.callback_query(F.data.startswith("led_pon:"), DiagnosticStates.led_pon_question)
async def led_pon_answer(callback: CallbackQuery, state: FSMContext) -> None:
    await callback.answer()
    pon = callback.data.split(":")[1]
    await state.update_data(led_pon=pon)
    await state.set_state(DiagnosticStates.led_los_question)
    await callback.message.answer(texts.LED_LOS_QUESTION, reply_markup=kb_led_los())


@router.callback_query(F.data.startswith("led_los:"), DiagnosticStates.led_los_question)
async def led_los_answer(callback: CallbackQuery, state: FSMContext, pool) -> None:
    await callback.answer()
    los = callback.data.split(":")[1]
    data = await state.get_data()
    pwr = data.get("led_pwr", "on")
    pon = data.get("led_pon", "on")
    client_id = data.get("client_id")

    diagnosis = evaluate_led(pwr, pon, los)
    msg = texts.MESSAGES.get(diagnosis.message_key, texts.LED_UNKNOWN)

    created, ticket_id = await _check_and_maybe_create_ticket(
        pool, callback.from_user.id, client_id, "no_internet", [diagnosis]
    )
    if ticket_id and not created:
        msg += "\n\n" + texts.TICKET_ALREADY_OPEN
    elif created and ticket_id:
        msg += "\n\n" + texts.TICKET_CREATED.format(ticket_id=ticket_id)

    msg += texts.RESOLVED_QUESTION
    await state.set_state(DiagnosticStates.led_result)
    await callback.message.answer(msg, reply_markup=kb_resolved())


@router.callback_query(F.data == "resolved:no", DiagnosticStates.led_result)
async def led_retry(callback: CallbackQuery, state: FSMContext) -> None:
    await callback.answer()
    await state.update_data(led_pwr=None, led_pon=None)
    await state.set_state(DiagnosticStates.led_pwr_question)
    await callback.message.answer(texts.LED_INTRO, reply_markup=kb_led_pwr())


# ---------------------------------------------------------------------------
# Low Speed flow
# ---------------------------------------------------------------------------

async def _run_low_speed_diagnostic(
    callback: CallbackQuery,
    state: FSMContext,
    pool,
) -> None:
    await callback.message.answer(texts.DIAGNOSTIC_START)

    data = await state.get_data()
    client_id = data.get("client_id")

    client = await queries.get_client_by_id(pool, client_id)

    if not client or not client.get("onu_id"):
        ticket_id = await queries.create_ticket(pool, client_id, "low_speed", "{}")
        await callback.message.answer(
            texts.NO_ONU_DATA + "\n\n" + texts.TICKET_CREATED.format(ticket_id=ticket_id)
        )
        return

    onu_row = await queries.get_onu_data(pool, client["onu_id"])
    if not onu_row:
        ticket_id = await queries.create_ticket(pool, client_id, "low_speed", "{}")
        await callback.message.answer(
            texts.NO_ONU_DATA + "\n\n" + texts.TICKET_CREATED.format(ticket_id=ticket_id)
        )
        return

    olt = olt_data_from_db_row(onu_row)
    diagnoses = evaluate(olt, client["tariff_speed"])

    msg = _build_diagnosis_text(diagnoses)
    msg += texts.LOW_SPEED_EXTRA

    created, ticket_id = await _check_and_maybe_create_ticket(
        pool, callback.from_user.id, client_id, "low_speed", diagnoses
    )
    if ticket_id and not created:
        msg += "\n\n" + texts.TICKET_ALREADY_OPEN
    elif created and ticket_id:
        msg += "\n\n" + texts.TICKET_CREATED.format(ticket_id=ticket_id)

    msg += texts.RESOLVED_QUESTION
    await state.set_state(DiagnosticStates.low_speed_result)
    await callback.message.answer(msg, reply_markup=kb_resolved())


@router.callback_query(F.data == "menu:low_speed")
async def low_speed_start(callback: CallbackQuery, state: FSMContext, pool) -> None:
    await callback.answer()
    await _run_low_speed_diagnostic(callback, state, pool)


@router.callback_query(F.data == "resolved:no", DiagnosticStates.low_speed_result)
async def low_speed_retry(callback: CallbackQuery, state: FSMContext, pool) -> None:
    await callback.answer()
    await _run_low_speed_diagnostic(callback, state, pool)


# ---------------------------------------------------------------------------
# Resolved (yes) — shared by all diagnostic states
# ---------------------------------------------------------------------------

@router.callback_query(
    F.data == "resolved:yes",
    StateFilter(
        DiagnosticStates.no_internet_result,
        DiagnosticStates.led_result,
        DiagnosticStates.low_speed_result,
    ),
)
async def resolved_yes(callback: CallbackQuery, state: FSMContext, pool) -> None:
    await callback.answer()
    data = await state.get_data()
    client_id = data.get("client_id")
    if client_id:
        await queries.close_ticket(pool, client_id)
    await state.clear()
    if client_id:
        await state.update_data(client_id=client_id)
    await callback.message.answer(texts.ISSUE_RESOLVED)
    await callback.message.answer(texts.MAIN_MENU, reply_markup=kb_main_menu())
