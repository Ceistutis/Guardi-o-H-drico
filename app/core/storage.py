"""Histórico persistente em SQLite: leituras e eventos sobrevivem a reinícios do painel."""
from collections import defaultdict
from datetime import date, datetime
from pathlib import Path
import sqlite3
import threading
from zoneinfo import ZoneInfo

from app.core.models import Event, TelemetryReading

LOCAL_TZ = ZoneInfo("America/Sao_Paulo")


class Storage:
    def __init__(self, path: Path | str) -> None:
        if str(path) != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        self._db = sqlite3.connect(str(path), check_same_thread=False)
        self._lock = threading.Lock()
        with self._lock, self._db:
            self._db.executescript("""
                CREATE TABLE IF NOT EXISTS readings (
                    device_id TEXT, session_id TEXT, sequence INTEGER,
                    measured_at_utc TEXT, flow_l_min REAL, session_volume_l REAL,
                    water_detected INTEGER, valve TEXT, simulated INTEGER,
                    PRIMARY KEY (device_id, session_id, sequence));
                CREATE TABLE IF NOT EXISTS events (
                    event_id TEXT PRIMARY KEY, timestamp_utc TEXT, severity TEXT,
                    category TEXT, message TEXT, state TEXT);
            """)

    def save_reading(self, r: TelemetryReading) -> None:
        with self._lock, self._db:
            self._db.execute("INSERT OR IGNORE INTO readings VALUES (?,?,?,?,?,?,?,?,?)", (
                r.device_id, r.session_id, r.sequence, r.measured_at_utc.isoformat(),
                r.flow_l_min, r.session_volume_l, r.water_detected,
                r.valve_reported_state.value, r.simulated))

    def save_event(self, e: Event) -> None:
        with self._lock, self._db:
            self._db.execute("INSERT OR REPLACE INTO events VALUES (?,?,?,?,?,?)", (
                e.event_id, e.timestamp_utc.isoformat(), e.severity, e.category,
                e.message, e.state.value))

    def daily_volume(self) -> list[dict]:
        """Soma por dia local os incrementos do volume de sessão.

        Volume que diminui indica reinício do ESP ou "zerar consumo": o novo valor
        conta como incremento a partir de zero, sem perder o que já foi medido.
        """
        with self._lock:
            rows = self._db.execute(
                "SELECT session_id, measured_at_utc, session_volume_l FROM readings "
                "WHERE session_volume_l IS NOT NULL ORDER BY measured_at_utc").fetchall()
        totals: dict[date, float] = defaultdict(float)
        last: dict[str, float] = {}
        for session, ts, volume in rows:
            previous = last.get(session)
            delta = volume if previous is None or volume < previous else volume - previous
            if previous is None:
                delta = 0.0  # primeira leitura da sessão só define a referência
            last[session] = volume
            totals[datetime.fromisoformat(ts).astimezone(LOCAL_TZ).date()] += delta
        return [{"Data": d, "Volume (L)": round(v, 2)} for d, v in sorted(totals.items())]
