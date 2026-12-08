from pyrogram import Client
from pyrogram.errors import PeerIdInvalid, UsernameInvalid, UsernameNotOccupied


class OSINTExtractor:
    def __init__(self, client: Client) -> None:
        self.client = client

    async def get_user_raw_data(self, target: str | int) -> dict[str, object]:
        """
        Username yoki ID orqali foydalanuvchining to'liq ma'lumotlarini va RAW formatini oladi.
        """
        try:
            # Agar ID berilsa va u cache'da bo'lmasa xato berishi mumkin (PeerIdInvalid)
            # Ammo odatda Pyrogram 2.0+ resolve_peer orqali izlaydi.
            user = await self.client.get_users(target)
            if user is None:
                raise ValueError("foydalanuvchi ma'lumoti olinmadi")

            # Asosiy ochiq ma'lumotlarni yig'ish
            data: dict[str, object] = {
                "id": user.id,
                "is_bot": user.is_bot,
                "is_premium": user.is_premium,
                "first_name": user.first_name,
                "last_name": user.last_name,
                "username": user.username,
                "phone_number": user.phone_number,
                "status": str(user.status) if user.status else None,
                "raw_json": str(user),  # Frontend uchun yoki baza uchun to'liq stringified obyekt
            }

            # Agar foydalanuvchining rasmi bo'lsa
            if user.photo:
                data["photo_id"] = user.photo.big_file_id

            return {"status": "success", "data": data}

        except (PeerIdInvalid, UsernameNotOccupied, UsernameInvalid) as e:
            return {
                "status": "error",
                "message": f"Foydalanuvchi topilmadi yoki ID xato kiritildi. ({e})",
            }
        except Exception as e:
            return {"status": "error", "message": f"Noma'lum xato: {e}"}
