import asyncio
from pyrogram import Client
from pyrogram.errors import UserAlreadyParticipant, InviteHashExpired, InviteHashInvalid

class GroupScanner:
    def __init__(self, client: Client):
        self.client = client

    async def scan_private_group(self, invite_link: str, target_user_id: int = None):
        """
        Sessiya yopiq guruhga taklifnoma orqali kiradi va barcha a'zolarni skaner qiladi.
        Agar target_user_id berilgan bo'lsa, faqat o'shani guruhda bor-yo'qligini tekshiradi.
        """
        try:
            chat = await self.client.join_chat(invite_link)
            joined = True
            chat_id = chat.id
            chat_title = chat.title
        except UserAlreadyParticipant:
            # Agar bot allaqachon a'zo bo'lsa
            chat = await self.client.get_chat(invite_link)
            joined = False
            chat_id = chat.id
            chat_title = chat.title
        except (InviteHashExpired, InviteHashInvalid) as e:
            return {"status": "error", "message": "Taklifnoma havolasi yaroqsiz yoki muddati tugagan."}
        except Exception as e:
            return {"status": "error", "message": f"Kutilmagan xato: {e}"}

        found_members = []
        target_found = False

        try:
            print(f"[{chat_title}] Guruhi skaner qilinmoqda...")
            async for member in self.client.get_chat_members(chat_id):
                if target_user_id and member.user.id == target_user_id:
                    target_found = True
                    found_members.append(member.user.id)
                    break # Agar aniq maqsadli odam qidirilayotgan bo'lsa, topgach to'xtatish
                elif not target_user_id:
                    found_members.append(member.user.id)
            
            # Majburiy emas, lekin xavfsizlik uchun ish tugagach guruhdan chiqib ketishi ham mumkin:
            # await self.client.leave_chat(chat_id)

            return {
                "status": "success",
                "chat_id": chat_id,
                "chat_title": chat_title,
                "members_scanned": len(found_members),
                "target_found": target_found if target_user_id else None
            }
        except Exception as e:
            return {"status": "error", "message": str(e)}


