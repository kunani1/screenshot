"""
database.py — Synchronous pymongo backend wrapped for async use.

All public methods are async (via asyncio.to_thread) so existing bot code
needs zero changes.  The singleton pattern is preserved.
"""

import asyncio
import datetime
import os

from pymongo import MongoClient

from bot.config import Config


class Singleton(type):
    __instances__ = {}

    def __call__(cls, *args, **kwargs):
        if cls not in cls.__instances__:
            cls.__instances__[cls] = super().__call__(*args, **kwargs)
        return cls.__instances__[cls]


class Database(metaclass=Singleton):
    def __init__(self):
        mongo_uri = os.getenv("MONGO_URI", Config.DATABASE_URL)
        self._client = MongoClient(mongo_uri)
        db_name = Config.SESSION_NAME if Config.SESSION_NAME != ":memory:" else "screenshotbot"
        self.db = self._client[db_name]
        self.col = self.db.users
        self.cache: dict = {}

    # ------------------------------------------------------------------
    # Internal sync helpers
    # ------------------------------------------------------------------
    def _new_user(self, uid: int) -> dict:
        return dict(
            userid=str(uid),
            id=uid,
            join_date=datetime.date.today().isoformat(),
            last_used_on=datetime.date.today().isoformat(),
            as_file=False,
            watermark_text="",
            sample_duration=30,
            as_round=False,
            watermark_color=0,
            screenshot_mode=0,
            font_size=1,
            banned=False,
            ban_status=dict(
                is_banned=False,
                ban_duration=0,
                banned_on=datetime.date.max.isoformat(),
                ban_reason="",
            ),
        )

    def _get_user_sync(self, uid: int):
        cached = self.cache.get(uid)
        if cached is not None:
            return cached
        user = self.col.find_one({"id": uid})
        if user:
            self.cache[uid] = user
        return user

    def _parse_expiry(self, expiry):
        if expiry is None:
            return None
        if isinstance(expiry, str):
            try:
                return datetime.datetime.fromisoformat(expiry)
            except ValueError:
                return None
        return expiry

    # ------------------------------------------------------------------
    # Public async API
    # ------------------------------------------------------------------

    async def get_user(self, uid: int):
        return await asyncio.to_thread(self._get_user_sync, uid)

    async def add_user(self, uid: int):
        def _add():
            user = self._new_user(uid)
            self.col.insert_one(user)
            self.cache[uid] = user
        await asyncio.to_thread(_add)

    async def is_user_exist(self, uid: int) -> bool:
        return (await self.get_user(uid)) is not None

    async def total_users_count(self) -> int:
        return await asyncio.to_thread(self.col.count_documents, {})

    # ---- File / round -------------------------------------------------
    async def is_as_file(self, uid: int) -> bool:
        user = await self.get_user(uid)
        return user.get("as_file", False) if user else False

    async def is_as_round(self, uid: int) -> bool:
        user = await self.get_user(uid)
        return user.get("as_round", False) if user else False

    async def update_as_file(self, uid: int, as_file: bool):
        def _upd():
            if uid in self.cache:
                self.cache[uid]["as_file"] = as_file
            self.col.update_one({"id": uid}, {"$set": {"as_file": as_file}})
        await asyncio.to_thread(_upd)

    async def update_as_round(self, uid: int, as_round: bool):
        def _upd():
            if uid in self.cache:
                self.cache[uid]["as_round"] = as_round
            self.col.update_one({"id": uid}, {"$set": {"as_round": as_round}})
        await asyncio.to_thread(_upd)

    # ---- Watermark ----------------------------------------------------
    async def get_watermark_text(self, uid: int) -> str:
        user = await self.get_user(uid)
        return user.get("watermark_text", "") if user else ""

    async def update_watermark_text(self, uid: int, watermark_text: str = ""):
        def _upd():
            if uid in self.cache:
                self.cache[uid]["watermark_text"] = watermark_text
            self.col.update_one({"id": uid}, {"$set": {"watermark_text": watermark_text}})
        await asyncio.to_thread(_upd)

    async def get_watermark_color(self, uid: int) -> int:
        user = await self.get_user(uid)
        return user.get("watermark_color", 0) if user else 0

    async def update_watermark_color(self, uid: int, watermark_color: int):
        def _upd():
            if uid in self.cache:
                self.cache[uid]["watermark_color"] = watermark_color
            self.col.update_one({"id": uid}, {"$set": {"watermark_color": watermark_color}})
        await asyncio.to_thread(_upd)

    async def get_watermark_position(self, uid: int) -> int:
        user = await self.get_user(uid)
        return user.get("watermark_position", 6) if user else 6

    async def update_watermark_position(self, uid: int, watermark_position: int):
        def _upd():
            if uid in self.cache:
                self.cache[uid]["watermark_position"] = watermark_position
            self.col.update_one({"id": uid}, {"$set": {"watermark_position": watermark_position}})
        await asyncio.to_thread(_upd)

    async def get_font_size(self, uid: int) -> int:
        user = await self.get_user(uid)
        return user.get("font_size", 1) if user else 1

    async def update_font_size(self, uid: int, font_size: int):
        def _upd():
            if uid in self.cache:
                self.cache[uid]["font_size"] = font_size
            self.col.update_one({"id": uid}, {"$set": {"font_size": font_size}})
        await asyncio.to_thread(_upd)

    # ---- Screenshot mode ----------------------------------------------
    async def get_screenshot_mode(self, uid: int) -> int:
        user = await self.get_user(uid)
        return user.get("screenshot_mode", 0) if user else 0

    async def update_screenshot_mode(self, uid: int, screenshot_mode: int):
        def _upd():
            if uid in self.cache:
                self.cache[uid]["screenshot_mode"] = screenshot_mode
            self.col.update_one({"id": uid}, {"$set": {"screenshot_mode": screenshot_mode}})
        await asyncio.to_thread(_upd)

    # ---- Sample duration ----------------------------------------------
    async def get_sample_duration(self, uid: int) -> int:
        user = await self.get_user(uid)
        return user.get("sample_duration", 30) if user else 30

    async def update_sample_duration(self, uid: int, sample_duration: int):
        def _upd():
            if uid in self.cache:
                self.cache[uid]["sample_duration"] = sample_duration
            self.col.update_one({"id": uid}, {"$set": {"sample_duration": sample_duration}})
        await asyncio.to_thread(_upd)

    # ---- Last used ----------------------------------------------------
    async def get_last_used_on(self, uid: int) -> str:
        user = await self.get_user(uid)
        return user.get("last_used_on", datetime.date.today().isoformat()) if user else datetime.date.today().isoformat()

    async def update_last_used_on(self, uid: int):
        today = datetime.date.today().isoformat()
        def _upd():
            if uid in self.cache:
                self.cache[uid]["last_used_on"] = today
            self.col.update_one({"id": uid}, {"$set": {"last_used_on": today}})
        await asyncio.to_thread(_upd)

    # ---- Ban system ---------------------------------------------------
    async def ban_user(self, uid: int, ban_duration: int, ban_reason: str):
        ban_status = dict(
            is_banned=True,
            ban_duration=ban_duration,
            banned_on=datetime.date.today().isoformat(),
            ban_reason=ban_reason,
        )
        def _upd():
            if uid in self.cache:
                self.cache[uid]["ban_status"] = ban_status
                self.cache[uid]["banned"] = True
            self.col.update_one(
                {"id": uid},
                {"$set": {"ban_status": ban_status, "banned": True}},
                upsert=True,
            )
        await asyncio.to_thread(_upd)

    async def remove_ban(self, uid: int):
        ban_status = dict(
            is_banned=False,
            ban_duration=0,
            banned_on=datetime.date.max.isoformat(),
            ban_reason="",
        )
        def _upd():
            if uid in self.cache:
                self.cache[uid]["ban_status"] = ban_status
                self.cache[uid]["banned"] = False
            self.col.update_one(
                {"id": uid},
                {"$set": {"ban_status": ban_status, "banned": False}},
            )
        await asyncio.to_thread(_upd)

    async def get_ban_status(self, uid: int) -> dict:
        default = dict(
            is_banned=False,
            ban_duration=0,
            banned_on=datetime.date.max.isoformat(),
            ban_reason="",
        )
        user = await self.get_user(uid)
        return user.get("ban_status", default) if user else default

    async def get_all_banned_users(self):
        def _fetch():
            return list(self.col.find({"ban_status.is_banned": True}))
        return await asyncio.to_thread(_fetch)

    # ---- Paid system --------------------------------------------------
    async def is_user_paid(self, uid: int) -> bool:
        user = await self.get_user(uid)
        if not user:
            return False
        expiry = self._parse_expiry(user.get("paid_until"))
        return bool(expiry and expiry > datetime.datetime.utcnow())

    async def add_paid_user(self, uid: int, days: int):
        paid_until = datetime.datetime.utcnow() + datetime.timedelta(days=days)
        def _upd():
            if uid in self.cache:
                self.cache[uid]["paid_until"] = paid_until
            self.col.update_one(
                {"id": uid},
                {"$set": {"paid_until": paid_until, "updated_at": datetime.datetime.utcnow()}},
                upsert=True,
            )
        await asyncio.to_thread(_upd)

    async def remove_paid_user(self, uid: int):
        def _upd():
            if uid in self.cache:
                self.cache[uid].pop("paid_until", None)
            self.col.update_one(
                {"id": uid},
                {"$unset": {"paid_until": ""}, "$set": {"updated_at": datetime.datetime.utcnow()}},
            )
        await asyncio.to_thread(_upd)

    async def get_days_left(self, uid: int) -> int:
        user = await self.get_user(uid)
        if not user:
            return 0
        expiry = self._parse_expiry(user.get("paid_until"))
        if not expiry:
            return 0
        return max((expiry - datetime.datetime.utcnow()).days, 0)

    async def get_all_paid_users_with_days_left(self) -> list:
        now = datetime.datetime.utcnow()
        def _fetch():
            cursor = self.col.find(
                {"paid_until": {"$exists": True, "$gt": now}},
                {"id": 1, "paid_until": 1, "_id": 0},
            )
            result = []
            for doc in cursor:
                expiry = self._parse_expiry(doc.get("paid_until"))
                if expiry:
                    result.append({
                        "userid": doc["id"],
                        "days_left": max((expiry - now).days, 0),
                    })
            return result
        return await asyncio.to_thread(_fetch)

    # ---- Misc ---------------------------------------------------------
    async def get_all_users(self):
        def _fetch():
            return list(self.col.find({}))
        return await asyncio.to_thread(_fetch)

    async def get_all_user_ids(self) -> list:
        def _fetch():
            return [doc["id"] for doc in self.col.find({}, {"id": 1, "_id": 0})]
        return await asyncio.to_thread(_fetch)

    async def delete_user(self, uid: int):
        def _del():
            self.cache.pop(uid, None)
            self.col.delete_many({"id": uid})
        await asyncio.to_thread(_del)

    async def remove_expired_users(self):
        now = datetime.datetime.utcnow()
        def _upd():
            self.col.update_many(
                {"paid_until": {"$lte": now}},
                {"$unset": {"paid_until": ""}},
            )
            for uid in list(self.cache.keys()):
                self.cache[uid].pop("paid_until", None)
        await asyncio.to_thread(_upd)
