"""Randomises ONU state in the DB for demo and testing purposes."""

import random

import aiomysql

_ONU_STATES = ["ready", "offline"]
_PHASE_STATES = ["working", "standby"]
_SPEEDS = ["full-1000", "full-100", "full-10"]
_EVENTS = [None, None, None, "DyingGasp", "LOSi"]   # weighted towards no event


async def seed_random_onu_state(pool: aiomysql.Pool, onu_id: str) -> dict:
    """Randomises onu_states row for given onu_id and returns the new values."""
    onu_state   = random.choice(_ONU_STATES)
    phase_state = "working" if onu_state == "ready" else "standby"
    mac_count   = random.choice([0, 0, 1, 1, 1, 2, 3]) if onu_state == "ready" else 0
    speed       = random.choice(_SPEEDS) if onu_state == "ready" else "full-100"
    rx_power    = round(random.uniform(-18.0, -35.0), 3)
    in_rate     = random.randint(0, 500) if onu_state == "ready" else 0
    out_rate    = random.randint(0, 500) if onu_state == "ready" else 0
    last_event  = random.choice(_EVENTS)

    async with pool.acquire() as conn:
        async with conn.cursor() as cur:
            await cur.execute(
                """
                UPDATE onu_states SET
                    onu_state=%s, phase_state=%s, mac_count=%s,
                    speed_status=%s, rx_power_dbm=%s,
                    input_rate_pps=%s, output_rate_pps=%s, last_event=%s
                WHERE onu_id=%s
                """,
                (onu_state, phase_state, mac_count, speed,
                 rx_power, in_rate, out_rate, last_event, onu_id),
            )

    return {
        "onu_id": onu_id,
        "onu_state": onu_state,
        "phase_state": phase_state,
        "mac_count": mac_count,
        "speed_status": speed,
        "rx_power_dbm": rx_power,
        "input_rate_pps": in_rate,
        "output_rate_pps": out_rate,
        "last_event": last_event,
    }


async def seed_all_onu_states(pool: aiomysql.Pool) -> None:
    """Randomises every row in onu_states — useful for demo resets."""
    async with pool.acquire() as conn:
        async with conn.cursor() as cur:
            await cur.execute("SELECT onu_id FROM onu_states")
            rows = await cur.fetchall()
    for (onu_id,) in rows:
        await seed_random_onu_state(pool, onu_id)
