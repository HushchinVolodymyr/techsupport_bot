from decimal import Decimal

import asyncpg


def _row(record) -> dict | None:
    """Convert asyncpg Record to plain dict, or return None."""
    return dict(record) if record is not None else None


async def get_client_by_contract(pool: asyncpg.Pool, contract: str) -> dict | None:
    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            "SELECT * FROM clients WHERE contract_number = $1", contract
        )
        return _row(row)


async def get_client_by_address(pool: asyncpg.Pool, address: str) -> dict | None:
    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            "SELECT * FROM clients WHERE address ILIKE $1 LIMIT 1",
            f"%{address}%",
        )
        return _row(row)


async def get_client_by_id(pool: asyncpg.Pool, client_id: int) -> dict | None:
    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            "SELECT * FROM clients WHERE id = $1", client_id
        )
        return _row(row)


async def get_onu_data(pool: asyncpg.Pool, onu_id: str) -> dict | None:
    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            "SELECT * FROM onu_states WHERE onu_id = $1", onu_id
        )
        return _row(row)


async def create_ticket(
    pool: asyncpg.Pool,
    client_id: int,
    issue_type: str,
    diagnostic_json: str,
) -> int:
    async with pool.acquire() as conn:
        ticket_id = await conn.fetchval(
            "INSERT INTO tickets (client_id, issue_type, status, diagnostic_json) "
            "VALUES ($1, $2, 'open', $3) RETURNING id",
            client_id, issue_type, diagnostic_json,
        )
        return ticket_id


async def close_ticket(pool: asyncpg.Pool, client_id: int) -> None:
    async with pool.acquire() as conn:
        await conn.execute(
            "UPDATE tickets SET status = 'closed', closed_at = NOW() "
            "WHERE client_id = $1 AND status = 'open'",
            client_id,
        )


async def get_open_ticket(pool: asyncpg.Pool, client_id: int) -> dict | None:
    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            "SELECT * FROM tickets WHERE client_id = $1 AND status = 'open' "
            "ORDER BY created_at DESC LIMIT 1",
            client_id,
        )
        return _row(row)


async def upsert_diagnostic_session(
    pool: asyncpg.Pool,
    tg_user_id: int,
    client_id: int,
    issue_type: str,
    result_hash: str,
) -> int:
    """Upserts session row. Returns the updated run_count."""
    async with pool.acquire() as conn:
        run_count = await conn.fetchval(
            """
            INSERT INTO diagnostic_sessions
                (telegram_user_id, client_id, issue_type, result_hash, run_count)
            VALUES ($1, $2, $3, $4, 1)
            ON CONFLICT (telegram_user_id, issue_type) DO UPDATE SET
                run_count   = CASE
                                WHEN diagnostic_sessions.result_hash = EXCLUDED.result_hash
                                THEN diagnostic_sessions.run_count + 1
                                ELSE 1
                              END,
                result_hash = EXCLUDED.result_hash,
                client_id   = EXCLUDED.client_id,
                last_run_at = NOW()
            RETURNING run_count
            """,
            tg_user_id, client_id, issue_type, result_hash,
        )
        return run_count or 1


async def mock_payment(pool: asyncpg.Pool, client_id: int, amount: Decimal) -> None:
    async with pool.acquire() as conn:
        await conn.execute(
            "UPDATE clients SET balance = balance + $1, status = 'active' "
            "WHERE id = $2",
            float(amount), client_id,
        )


async def reset_diagnostic_session(
    pool: asyncpg.Pool, tg_user_id: int, issue_type: str
) -> None:
    async with pool.acquire() as conn:
        await conn.execute(
            "DELETE FROM diagnostic_sessions "
            "WHERE telegram_user_id = $1 AND issue_type = $2",
            tg_user_id, issue_type,
        )
