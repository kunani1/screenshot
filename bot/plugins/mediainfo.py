import tempfile
import logging
import os

from pyrogram import filters
from pyrogram.types import InlineKeyboardButton, InlineKeyboardMarkup
import aiohttp

from bot.screenshotbot import ScreenShotBot
from bot.messages import Messages as ms
from bot.config import Config
from bot.utils import ProcessTypes
from bot.processes import ProcessFactory


logger = logging.getLogger(__name__)


@ScreenShotBot.on_callback_query(
    filters.create(lambda _, __, query: query.data.startswith("mi"))
)
async def _(c, m):
    try:
        await m.answer()
    except Exception:
        pass

    await m.edit_message_text(
        ms.ADDED_TO_QUEUE.format(per_user_process_count=Config.MAX_PROCESSES_PER_USER),
    )
    c.process_pool.new_task(
        (
            m.from_user.id,
            ProcessFactory(
                process_type=ProcessTypes.MEDIAINFO, client=c, input_message=m
            ),
        )
    )


async def _upload_to_paste(content: str) -> str | None:
    """Try multiple paste services, return URL or None."""

    # 1. Try dpaste.com
    try:
        async with aiohttp.ClientSession() as session:
            async with session.post(
                "https://dpaste.com/api/v2/",
                data={
                    "content": content,
                    "syntax": "text",
                    "expiry_days": 7,
                },
                timeout=aiohttp.ClientTimeout(total=15),
            ) as resp:
                if resp.status == 201:
                    url = (await resp.text()).strip().strip('"')
                    if url.startswith("http"):
                        logger.info("dpaste URL: %s", url)
                        return url
    except Exception as e:
        logger.warning("dpaste failed: %s", e)

    # 2. Try hastebin (toptal mirror)
    try:
        async with aiohttp.ClientSession() as session:
            async with session.post(
                "https://hastebin.com/documents",
                data=content.encode(),
                headers={"Content-Type": "text/plain"},
                timeout=aiohttp.ClientTimeout(total=15),
            ) as resp:
                data = await resp.json(content_type=None)
                key = data.get("key")
                if key:
                    url = f"https://hastebin.com/{key}"
                    logger.info("Hastebin URL: %s", url)
                    return url
    except Exception as e:
        logger.warning("Hastebin failed: %s", e)

    return None


@ScreenShotBot.on_callback_query(
    filters.create(lambda _, __, query: query.data.startswith("webmi"))
)
async def __(c, m):
    try:
        await m.answer()
    except Exception:
        pass

    with tempfile.TemporaryDirectory() as temp_dir:
        temp_file_name = os.path.join(temp_dir, "mediainfo.txt")
        media_info = await m.message.download(temp_file_name)

        try:
            content = open(media_info, "r", errors="replace").read()
            url = await _upload_to_paste(content)

            if not url:
                await m.answer("All paste services failed. Try again later.", show_alert=True)
                return

            await m.edit_message_reply_markup(
                InlineKeyboardMarkup([[InlineKeyboardButton("Web URL", url=url)]])
            )

        except Exception as e:
            logger.error("Web URL generation failed: %s", e, exc_info=True)
            await m.answer("Failed to generate web URL.", show_alert=True)
