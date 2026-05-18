from aiogram import Router, F
from aiogram.filters import CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import Message, CallbackQuery

import texts
from database import queries
from keyboards import kb_auth_choice, kb_main_menu, kb_frozen_account
from states import AuthStates, AccountStates

router = Router()


@router.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer(texts.WELCOME, reply_markup=kb_auth_choice())


@router.callback_query(F.data == "auth:contract")
async def ask_contract(callback: CallbackQuery, state: FSMContext) -> None:
    await callback.answer()
    await state.set_state(AuthStates.waiting_for_contract)
    await callback.message.answer(texts.ENTER_CONTRACT)


@router.callback_query(F.data == "auth:address")
async def ask_address(callback: CallbackQuery, state: FSMContext) -> None:
    await callback.answer()
    await state.set_state(AuthStates.waiting_for_address)
    await callback.message.answer(texts.ENTER_ADDRESS)


@router.message(AuthStates.waiting_for_contract)
async def handle_contract(message: Message, state: FSMContext, pool) -> None:
    contract = message.text.strip() if message.text else ""
    client = await queries.get_client_by_contract(pool, contract)
    await _process_client(message, state, client)


@router.message(AuthStates.waiting_for_address)
async def handle_address(message: Message, state: FSMContext, pool) -> None:
    address = message.text.strip() if message.text else ""
    client = await queries.get_client_by_address(pool, address)
    await _process_client(message, state, client)


async def _process_client(
    message: Message, state: FSMContext, client: dict | None
) -> None:
    if not client:
        await message.answer(texts.CLIENT_NOT_FOUND)
        return

    if float(client["balance"]) < 0:
        await state.clear()
        await message.answer(
            texts.DEBT.format(balance=float(client["balance"]))
        )
        return

    if client["status"] in ("frozen", "suspended"):
        await state.set_state(AccountStates.unfreeze_confirm)
        await state.update_data(
            client_id=client["id"],
            contract_number=client["contract_number"],
            monthly_fee=float(client["monthly_fee"]),
        )
        await message.answer(texts.FROZEN, reply_markup=kb_frozen_account())
        return

    await state.clear()
    await state.update_data(
        client_id=client["id"],
        contract_number=client["contract_number"],
    )
    await message.answer(
        f"✅ Вітаємо, <b>{client['full_name']}</b>!\n\n" + texts.MAIN_MENU,
        reply_markup=kb_main_menu(),
    )
