import random
from vkbottle.bot import Message
import db
from config import ADMIN_IDS


def is_admin(user_id: int) -> bool:
    return user_id in ADMIN_IDS


def extract_attachment_string(msg) -> str | None:
    atts = getattr(msg, "attachments", None)
    if not atts and getattr(msg, "reply_message", None):
        atts = getattr(msg.reply_message, "attachments", None)
    if not atts:
        return None

    for att in atts:
        if isinstance(att, dict):
            t = att.get("type")
            if t == "sticker":
                st = att.get("sticker", {})
                sid = st.get("id") or st.get("sticker_id")
                if sid:
                    return f"sticker{sid}"
            elif t == "photo":
                ph = att.get("photo", {})
                oid, pid = ph.get("owner_id"), ph.get("id")
                key = ph.get("access_key")
                if oid and pid:
                    return f"photo{oid}_{pid}" + (f"_{key}" if key else "")
            elif t == "doc":
                dc = att.get("doc", {})
                oid, did = dc.get("owner_id"), dc.get("id")
                if oid and did:
                    return f"doc{oid}_{did}"
        else:
            t = getattr(att, "type", None)
            if t == "sticker":
                st = getattr(att, "sticker", None)
                sid = getattr(st, "id", None) or getattr(att, "sticker_id", None)
                if sid:
                    return f"sticker{sid}"
            elif t == "photo":
                ph = getattr(att, "photo", None)
                oid = getattr(ph, "owner_id", None)
                pid = getattr(ph, "id", None)
                key = getattr(ph, "access_key", None)
                if oid and pid:
                    return f"photo{oid}_{pid}" + (f"_{key}" if key else "")
            elif t == "doc":
                dc = getattr(att, "doc", None)
                oid = getattr(dc, "owner_id", None)
                did = getattr(dc, "id", None)
                if oid and did:
                    return f"doc{oid}_{did}"
            elif isinstance(att, str) and (att.startswith("sticker") or att.startswith("photo") or att.startswith("doc")):
                return att
    return None


def install_style_wrapper(bot):
    if getattr(bot, "_style_wrapped", False):
        return
    if not hasattr(bot, "api") or not hasattr(bot.api, "messages"):
        return

    orig_send = bot.api.messages.send

    async def styled_send(*args, **kwargs):
        peer_id = kwargs.get("peer_id")
        if peer_id is None:
            peer_ids = kwargs.get("peer_ids")
            if isinstance(peer_ids, (list, tuple)) and len(peer_ids) == 1:
                peer_id = peer_ids[0]
        if peer_id is None and args and isinstance(args[0], int):
            peer_id = args[0]

        if peer_id and isinstance(peer_id, int) and 0 < peer_id < 2_000_000_000:
            try:
                profile = await db.get_special_user(peer_id)
            except Exception:
                profile = None

            if profile and profile[1]:
                chance = profile[2] or 0
                prefix = profile[3] or ""
                suffix = profile[4] or ""
                msg_text = kwargs.get("message") or ""
                if prefix:
                    msg_text = f"{prefix} {msg_text}".strip()
                if suffix:
                    msg_text = f"{msg_text} {suffix}".strip()
                if msg_text:
                    kwargs["message"] = msg_text

                if random.randint(1, 100) <= chance:
                    try:
                        meme = await db.get_random_meme(peer_id)
                    except Exception:
                        meme = None
                    if meme:
                        kind, value = meme[0], meme[1]
                        if kind in ("sticker", "attachment"):
                            att = value
                            if kind == "sticker" and not att.startswith("sticker"):
                                att = f"sticker{att}"
                            existing = kwargs.get("attachment")
                            kwargs["attachment"] = f"{existing},{att}" if existing else att
                            if not kwargs.get("message"):
                                kwargs["message"] = "😎"
                        elif kind == "text":
                            current = kwargs.get("message") or ""
                            kwargs["message"] = f"{current}\n{value}".strip() if current else value

        return await orig_send(*args, **kwargs)

    bot.api.messages.send = styled_send
    bot._style_wrapped = True


def register_handlers(bot, dm_only, active):
    @bot.on.message(dm_only, active, func=lambda m: (m.text or "").startswith("/addmeme"))
    async def cmd_addmeme(message: Message):
        raw = (message.text or "").strip()[len("/addmeme"):].strip()
        target = message.from_id
        desc = ""

        parts = raw.split(maxsplit=1)
        if parts and parts[0].lstrip("-").isdigit() and (is_admin(message.from_id) or int(parts[0]) == message.from_id):
            target = int(parts[0])
            raw = parts[1].strip() if len(parts) > 1 else ""
            desc = raw

        if not is_admin(message.from_id) and target != message.from_id:
            await message.answer("Недостаточно прав для добавления мема другому пользователю.")
            return

        att = extract_attachment_string(message)
        if att:
            kind = "sticker" if att.startswith("sticker") else "attachment"
            await db.add_meme(target, kind, att, desc)
            await message.answer(f"Сохранено для {target}: {att}")
            return

        if raw:
            await db.add_meme(target, "text", raw, "")
            await message.answer("Текстовый мем сохранён.")
            return

        await message.answer(
            "Ответьте на стикер/фото командой /addmeme или напишите текст: /addmeme [user_id] ваш мем."
        )

    @bot.on.message(dm_only, active, func=lambda m: (m.text or "").startswith("/special"))
    async def cmd_special(message: Message):
        if not is_admin(message.from_id):
            return
        raw = (message.text or "").strip()[len("/special"):].strip()
        if not raw:
            await message.answer("Формат: /special <user_id> <chance 0-100> | off")
            return
        parts = raw.split()
        try:
            uid = int(parts[0])
        except (ValueError, IndexError):
            await message.answer("Укажите числовой user_id.")
            return
        if len(parts) >= 2 and parts[1].lower() in ("off", "0"):
            await db.set_special_user(uid, enabled=0, chance=0)
            await message.answer(f"Особый стиль для {uid} отключён.")
            return
        try:
            chance = int(parts[1]) if len(parts) >= 2 else 50
        except ValueError:
            chance = 50
        chance = max(0, min(100, chance))
        await db.set_special_user(uid, enabled=1, chance=chance)
        await message.answer(f"Особый стиль для {uid} включён, вероятность {chance}%.")


def setup(bot, dm_only, active):
    install_style_wrapper(bot)
    register_handlers(bot, dm_only, active)