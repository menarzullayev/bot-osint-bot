from pyrogram import Client
from pyrogram.errors import InviteHashExpired, InviteHashInvalid, UserAlreadyParticipant
from pyrogram.types import Chat


def _member_user_id(member: object) -> int:
    user = getattr(member, "user", None)
    if user is None or getattr(user, "id", None) is None:
        raise ValueError("a'zo ma'lumotida foydalanuvchi yo'q")
    return int(user.id)


def _chat_ref(value: object) -> tuple[int, str | None]:
    if not isinstance(value, Chat) or value.id is None:
        raise ValueError("guruh ma'lumoti olinmadi (qo'shilish so'rovi kutilmoqda bo'lishi mumkin)")
    return value.id, value.title


class GroupScanner:
    def __init__(self, client: Client) -> None:
        self.client = client

    async def scan_private_group(
        self, invite_link: str, target_user_id: int | None = None
    ) -> dict[str, object]:
        """
        Sessiya yopiq guruhga taklifnoma orqali kiradi va barcha a'zolarni skaner qiladi.
        Agar target_user_id berilgan bo'lsa, faqat o'shani guruhda bor-yo'qligini tekshiradi.
        """
        try:
            chat_id, chat_title = _chat_ref(await self.client.join_chat(invite_link))
        except UserAlreadyParticipant:
            # Agar bot allaqachon a'zo bo'lsa
            chat_id, chat_title = _chat_ref(await self.client.get_chat(invite_link))
        except InviteHashExpired, InviteHashInvalid:
            return {
                "status": "error",
                "message": "Taklifnoma havolasi yaroqsiz yoki muddati tugagan.",
            }
        except Exception as e:
            return {"status": "error", "message": f"Kutilmagan xato: {e}"}

        found_members: list[int] = []
        target_found = False

        try:
            print(f"[{chat_title}] Guruhi skaner qilinmoqda...")
            async for member in self.client.get_chat_members(chat_id):
                member_id = _member_user_id(member)
                if target_user_id and member_id == target_user_id:
                    target_found = True
                    found_members.append(member_id)
                    break  # Agar aniq maqsadli odam qidirilayotgan bo'lsa, topgach to'xtatish
                elif not target_user_id:
                    found_members.append(member_id)

            # Majburiy emas, lekin xavfsizlik uchun ish tugagach guruhdan chiqib ketishi ham mumkin:
            # await self.client.leave_chat(chat_id)

            return {
                "status": "success",
                "chat_id": chat_id,
                "chat_title": chat_title,
                "members_scanned": len(found_members),
                "target_found": target_found if target_user_id else None,
            }
        except Exception as e:
            return {"status": "error", "message": str(e)}
